"""Autonomous agent orchestrator: plan -> act -> verify -> report.

All plans and code come from real model inference. Approval is required for
destructive/sensitive operations. Runs never report success when a step failed.
"""

from __future__ import annotations

import json
import logging
import re
from pathlib import Path
from typing import Any

from ..ai.base import GenerationRequest, Message
from ..ai.manager import manager
from ..db import db, new_id, now, rows_to_dicts
from ..schemas import AgentObjective
from ..sandbox.executor import classify_command, execute_command
from .coding import syntax_check

logger = logging.getLogger("nexora.engine.agent")

PLAN_PROMPT = """You are NEXORA AI's autonomous development agent.
Objective: {objective}

Produce a concise, executable plan as a JSON array of 2 to 6 steps. Each step is an object with:
- "title": short label
- "kind": one of "analyze", "write_file", "run_command", "verify"
- "detail": for "write_file": the target relative filename (e.g. app.py); for "run_command": the exact allowlisted command (python3, node, pytest, ls, cat, mkdir); for others: what to check/design.
- "requires_approval": boolean (true for destructive or risky actions)

Only use safe, allowlisted commands. Do not use rm, sudo, curl, wget, shell chaining, or paths outside the workspace.
Return ONLY valid JSON, no markdown fences or extra text."""

CODE_PROMPT = """You are NEXORA AI's coding agent. Write the COMPLETE contents of the file `{path}` for this objective:
{objective}

Requirements from plan step: {detail}
Return ONLY the raw file contents, with no markdown fences and no commentary. Code must be syntactically valid."""


def _extract_json_array(text: str) -> list[dict] | None:
    cleaned = re.sub(r"^```[a-zA-Z]*\n|```$", "", text.strip()).strip()
    match = re.search(r"\[[\s\S]*\]", cleaned)
    if not match:
        return None
    try:
        data = json.loads(match.group(0))
        return [s for s in data if isinstance(s, dict)] if isinstance(data, list) else None
    except json.JSONDecodeError:
        return None


def _call_model(messages: list[Message], model_id: str | None, max_tokens: int = 700) -> str:
    return manager.generate(
        GenerationRequest(messages=messages, temperature=0.3, max_tokens=max_tokens),
        model_id=model_id,
    )


def _parse_plan_text(raw: str) -> list[dict] | None:
    """Fallback parser for small models that emit numbered/bulleted plans instead of JSON."""
    steps: list[dict] = []
    for line in raw.splitlines():
        m = re.match(r"^\s*(?:\d+[.)]|[-*])\s+(.+)$", line.strip())
        if not m:
            continue
        body = m.group(1).strip()
        lower = body.lower()
        req = False
        if any(k in lower for k in ("delete", "remove", "push", "reset", "overwrite", "sudo", "install")):
            req = True
        match_file = re.search(r"([\w./-]+\.[a-zA-Z0-9]{1,6})", body)
        if any(k in lower for k in ("write", "create", "generate", "save")) and match_file:
            kind, detail = "write_file", match_file.group(1)
        elif any(k in lower for k in ("run ", "execute", "compile", "test")):
            cmd_match = re.search(r"(?:python3?|node|npm|pytest|ls|cat|mkdir)\s+[^\n,;]+", body)
            if cmd_match:
                kind, detail = "run_command", cmd_match.group(0).strip().rstrip(".")
            else:
                kind, detail = "verify", body[:300]
        elif any(k in lower for k in ("verify", "check", "test")):
            kind, detail = "verify", body[:300]
        else:
            kind, detail = "analyze", body[:300]
        steps.append(
            {
                "title": body[:120],
                "kind": kind,
                "detail": detail,
                "requires_approval": req,
            }
        )
    return steps or None


def _get_run(run_id: str) -> dict | None:
    with db() as conn:
        row = conn.execute("SELECT * FROM agent_runs WHERE id=?", (run_id,)).fetchone()
        if not row:
            return None
        steps = conn.execute(
            "SELECT * FROM agent_steps WHERE run_id=? ORDER BY step_index ASC", (run_id,)
        ).fetchall()
    result = dict(row)
    result["steps"] = rows_to_dicts(steps)
    return result


def list_runs() -> list[dict]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM agent_runs ORDER BY created_at DESC LIMIT 50").fetchall()
    out = []
    for r in rows_to_dicts(rows):
        out.append(_get_run(r["id"]))
    return out


def create_run(payload: AgentObjective) -> dict:
    """Use the real model to generate an implementation plan."""
    rid = new_id("run")
    ts = now()
    model_id = payload.model_id or manager.default_model_id()
    with db() as conn:
        conn.execute(
            "INSERT INTO agent_runs(id, objective, project_id, model_id, status, plan, result, created_at, updated_at) "
            "VALUES(?, ?, ?, ?, 'planning', '[]', '', ?, ?)",
            (rid, payload.objective, payload.project_id, model_id, ts, ts),
        )

    try:
        raw = _call_model(
            [
                Message(role="system", content="You are a precise planning engine. Output valid JSON only."),
                Message(role="user", content=PLAN_PROMPT.format(objective=payload.objective)),
            ],
            model_id=model_id,
            max_tokens=700,
        )
        plan = _extract_json_array(raw)
        if not plan:
            # Retry once with a simpler structured request for smaller models.
            raw2 = _call_model(
                [
                    Message(role="system", content="List concrete steps. Output only a numbered list."),
                    Message(role="user", content=(
                        f"Objective: {payload.objective}\n"
                        "Write 2 to 4 numbered steps. Use exact forms:\n"
                        "1. write file hello.py\n"
                        "2. run python3 -m compileall -q .\n"
                        "3. verify result"
                    )),
                ],
                model_id=model_id,
                max_tokens=250,
            )
            plan = _parse_plan_text(raw2) or _parse_plan_text(raw)
    except Exception as exc:
        plan = None
        plan_error = str(exc)
    else:
        plan_error = None
    if not plan:
        with db() as conn:
            conn.execute(
                "UPDATE agent_runs SET status='failed', result=?, updated_at=? WHERE id=?",
                (f"Model could not produce a valid plan. {plan_error or 'Invalid JSON output.'}", now(), rid),
            )
        return _get_run(rid)

    allowed_kinds = {"analyze", "write_file", "run_command", "verify"}
    normalized: list[dict] = []
    for idx, step in enumerate(plan[:6]):
        kind = str(step.get("kind", "analyze")).strip().lower()
        if kind not in allowed_kinds:
            kind = "analyze"
        detail = str(step.get("detail", ""))[:2000]
        req = bool(step.get("requires_approval", False))
        if kind == "run_command":
            detail = detail.rstrip(" .:,")
            cls = classify_command(detail)
            if not cls["allowed"]:
                # Never enqueue a blocked command; record as analysis instead.
                kind = "analyze"
                detail = f"Blocked command removed: {detail} ({cls['reason']})"
                req = False
            else:
                req = req or cls["requires_approval"]
        normalized.append(
            {
                "title": str(step.get("title", f"Step {idx + 1}"))[:160],
                "kind": kind,
                "detail": detail,
                "requires_approval": req,
            }
        )

    sid_list = []
    with db() as conn:
        for idx, step in enumerate(normalized):
            sid = new_id("step")
            sid_list.append(sid)
            conn.execute(
                "INSERT INTO agent_steps(id, run_id, step_index, title, kind, status, detail, "
                "requires_approval, approval_status, created_at, updated_at) "
                "VALUES(?, ?, ?, ?, ?, 'pending', ?, ?, 'not_required', ?, ?)",
                (sid, rid, idx, step["title"], step["kind"], step["detail"], int(step["requires_approval"]), ts, ts),
            )
        conn.execute("UPDATE agent_runs SET status='planned', plan=?, updated_at=? WHERE id=?", (json.dumps(normalized), now(), rid))
    return _get_run(rid)


def decide_approval(run_id: str, step_id: str, decision: str) -> dict | None:
    with db() as conn:
        step = conn.execute("SELECT * FROM agent_steps WHERE id=? AND run_id=?", (step_id, run_id)).fetchone()
        if not step:
            return None
        conn.execute(
            "UPDATE agent_steps SET approval_status=?, updated_at=? WHERE id=?",
            (decision, now(), step_id),
        )
        conn.execute("UPDATE agent_runs SET status='planned', updated_at=? WHERE id=?", (now(), run_id))
    return _get_run(run_id)


def _write_project_file(project_id: str | None, rel_path: str, content: str) -> None:
    from ..config import WORKSPACE_DIR

    clean = rel_path.strip().lstrip("/")
    if not clean or ".." in Path(clean).parts:
        raise ValueError("Invalid file path")
    target = (WORKSPACE_DIR / clean).resolve()
    if WORKSPACE_DIR.resolve() not in target.parents and target != WORKSPACE_DIR.resolve():
        raise ValueError("Path escapes workspace")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")
    if project_id:
        with db() as conn:
            conn.execute(
                "INSERT INTO project_files(id, project_id, path, content, updated_at) VALUES(?, ?, ?, ?, ?) "
                "ON CONFLICT(project_id, path) DO UPDATE SET content=excluded.content, updated_at=excluded.updated_at",
                (new_id("file"), project_id, clean, content, now()),
            )


def execute_run(run_id: str, auto_approve_safe: bool = True) -> dict | None:
    run = _get_run(run_id)
    if not run:
        return None
    if run["status"] == "running":
        return run
    model_id = run["model_id"]

    with db() as conn:
        conn.execute("UPDATE agent_runs SET status='running', updated_at=? WHERE id=?", (now(), run_id))

    failures: list[str] = []
    outputs: list[str] = []
    paused = False
    steps = run["steps"]

    for step in steps:
        sid = step["id"]
        kind = step["kind"]
        detail = step["detail"]
        with db() as conn:
            conn.execute("UPDATE agent_steps SET status='running', updated_at=? WHERE id=?", (now(), sid))

        # Approval gate: destructive or sensitive steps always require an explicit decision.
        if step["requires_approval"] and step["approval_status"] == "not_required":
            with db() as conn:
                conn.execute(
                    "UPDATE agent_steps SET status='blocked', detail=?, updated_at=? WHERE id=?",
                    (f"Awaiting user approval: {detail}", now(), sid),
                )
            paused = True
            failures.append(f"Step '{step['title']}' awaits approval")
            continue
        if step["approval_status"] == "deny":
            with db() as conn:
                conn.execute("UPDATE agent_steps SET status='skipped', updated_at=? WHERE id=?", (now(), sid))
            failures.append(f"Step '{step['title']}' denied by user")
            continue

        try:
            if kind == "analyze":
                out = _call_model(
                    [
                        Message(role="system", content="You are NEXORA AI's analysis agent. Be concise and concrete."),
                        Message(role="user", content=f"Objective: {run['objective']}\n\nTask: {detail}\n\nProvide a short technical analysis."),
                    ],
                    model_id,
                    max_tokens=300,
                )
                with db() as conn:
                    conn.execute("UPDATE agent_steps SET status='done', detail=?, updated_at=? WHERE id=?", (out[:4000], now(), sid))
                outputs.append(out[:1000])

            elif kind == "write_file":
                code = _call_model(
                    [
                        Message(role="system", content="You output only raw, syntactically valid source code."),
                        Message(role="user", content=CODE_PROMPT.format(path=detail, objective=run["objective"], detail=detail)),
                    ],
                    model_id,
                    max_tokens=900,
                )
                code = re.sub(r"^```[a-zA-Z]*\n|```$", "", code.strip()).strip()
                check = syntax_check(code, _lang_from_path(detail))
                if not check["ok"]:
                    raise RuntimeError(f"Generated code failed syntax check: {check['detail']}")
                _write_project_file(run["project_id"], detail, code)
                with db() as conn:
                    conn.execute(
                        "UPDATE agent_steps SET status='done', detail=?, updated_at=? WHERE id=?",
                        (f"Wrote {detail} ({len(code)} chars). {check['detail']}", now(), sid),
                    )
                outputs.append(f"Wrote {detail}")

            elif kind == "run_command":
                cls = classify_command(detail)
                if not cls["allowed"]:
                    raise RuntimeError(cls["reason"])
                result = execute_command(detail)
                if not result["ok"]:
                    raise RuntimeError(f"Command failed ({result['returncode']}): {result['stderr'] or result['stdout']}")
                with db() as conn:
                    conn.execute(
                        "UPDATE agent_steps SET status='done', detail=?, updated_at=? WHERE id=?",
                        ((result["stdout"] or "Command succeeded")[:4000], now(), sid),
                    )
                outputs.append(f"Ran {detail}")

            elif kind == "verify":
                result = execute_command("python3 -m compileall -q .", timeout=30)
                summary = result["stdout"] or result["stderr"] or "Verification passed"
                if not result["ok"]:
                    raise RuntimeError(f"Verification failed: {summary}")
                with db() as conn:
                    conn.execute("UPDATE agent_steps SET status='done', detail=?, updated_at=? WHERE id=?", (summary[:4000], now(), sid))
                outputs.append("Verification passed")
        except Exception as exc:
            logger.warning("Agent step %s failed: %s", sid, exc)
            with db() as conn:
                conn.execute("UPDATE agent_steps SET status='failed', detail=?, updated_at=? WHERE id=?", (str(exc)[:4000], now(), sid))
            failures.append(f"{step['title']}: {exc}")

    if paused:
        status = "awaiting_approval"
        summary = "Agent paused: approval required before continuing."
    elif failures:
        status = "failed"
        summary = "Agent did not complete all steps:\n- " + "\n- ".join(failures)
    else:
        status = "completed"
        summary = "All planned steps completed and verified:\n- " + "\n- ".join(outputs)

    with db() as conn:
        conn.execute("UPDATE agent_runs SET status=?, result=?, updated_at=? WHERE id=?", (status, summary, now(), run_id))
    return _get_run(run_id)


def _lang_from_path(path: str) -> str:
    from .coding import detect_language

    return detect_language("", path)
