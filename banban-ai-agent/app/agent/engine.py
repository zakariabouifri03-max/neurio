"""Autonomous task engine.

Lifecycle (spec §9):
  IDLE -> UNDERSTANDING -> PLANNING -> WAITING_FOR_PERMISSION ->
  EXECUTING -> OBSERVING -> VERIFYING -> COMPLETED
plus PAUSED / CANCELLED / FAILED / NEEDS_USER_INPUT.

Guarantees:
- Bounded: max_steps + per-step retries; no endless loops.
- Honest: a step only counts as done when its tool reports verified.
- Stoppable: EmergencyStop checked before every action.
- Pausable/resumable from the UI.
- Auditable: every transition + tool call is logged & persisted.
"""
from __future__ import annotations

import enum
import logging
import re
import threading
import time
from dataclasses import dataclass, field
from typing import Any

from ..core.errors import PermissionDenied, ToolError
from ..core.events import Event, EventBus
from ..planner.planner import Step, make_plan
from .tools import TOOLS, ToolContext, tool_available

log = logging.getLogger("banban.agent.engine")


class TaskState(str, enum.Enum):
    IDLE = "IDLE"
    UNDERSTANDING = "UNDERSTANDING"
    PLANNING = "PLANNING"
    WAITING_FOR_PERMISSION = "WAITING_FOR_PERMISSION"
    EXECUTING = "EXECUTING"
    OBSERVING = "OBSERVING"
    VERIFYING = "VERIFYING"
    COMPLETED = "COMPLETED"
    PAUSED = "PAUSED"
    CANCELLED = "CANCELLED"
    FAILED = "FAILED"
    NEEDS_USER_INPUT = "NEEDS_USER_INPUT"


@dataclass
class TaskResult:
    task_id: str
    state: TaskState
    instruction: str
    plan: list[Step] = field(default_factory=list)
    step_results: dict[str, dict] = field(default_factory=dict)
    final_text: str = ""
    error: str = ""

    def to_dict(self) -> dict:
        return {"task_id": self.task_id, "state": self.state.value,
                "instruction": self.instruction,
                "plan": [s.to_dict() for s in self.plan],
                "step_results": {k: _jsonable(v) for k, v in self.step_results.items()},
                "final_text": self.final_text, "error": self.error}


def _jsonable(v: Any) -> Any:
    if isinstance(v, dict):
        return {k: _jsonable(x) for k, x in v.items() if k != "image_bytes"}
    if isinstance(v, list):
        return [_jsonable(x) for x in v]
    if isinstance(v, (str, int, float, bool)) or v is None:
        return v
    return str(v)


_TEMPLATE = re.compile(r"\{\{(\w+)\.(\w+)\}\}|\{(\w+)\.(\w+)\}")


def _resolve_templates(value: Any, outputs: dict) -> Any:
    if isinstance(value, str):
        def repl(m):
            sid = m.group(1) or m.group(3)
            key = m.group(2) or m.group(4)
            out = outputs.get(sid, {})
            return str(out.get(key, m.group(0))) if isinstance(out, dict) else m.group(0)
        return _TEMPLATE.sub(repl, value)
    if isinstance(value, dict):
        return {k: _resolve_templates(v, outputs) for k, v in value.items()}
    if isinstance(value, list):
        return [_resolve_templates(v, outputs) for v in value]
    return value


class AgentEngine:
    def __init__(self, ctx: ToolContext, permissions, emergency_stop,
                 bus: EventBus | None = None):
        self.ctx = ctx
        self.permissions = permissions
        self.stop = emergency_stop
        self.bus = bus or EventBus()
        self._pause_cond = threading.Condition()
        self._paused = False
        self._current: TaskResult | None = None

    # ---------------------------------------------------------------- utils
    def _publish(self, type_: str, data: dict, task_id: str = "") -> None:
        self.bus.publish(Event(type=type_, data=data, task_id=task_id))

    def _log(self, msg: str, task_id: str = "") -> None:
        log.info(msg)
        self._publish("log", {"message": msg}, task_id)
        if self.ctx.db is not None:
            self.ctx.db.audit("agent", "log", msg)

    def _set_state(self, result: TaskResult, state: TaskState) -> None:
        result.state = state
        self._publish("task.state", {"state": state.value, "instruction": result.instruction},
                      result.task_id)
        if self.ctx.db is not None:
            self.ctx.db.update_task(result.task_id, state=state.value,
                                    plan=[s.to_dict() for s in result.plan],
                                    result=result.to_dict())

    def pause(self) -> None:
        with self._pause_cond:
            self._paused = True
        if self._current:
            self._set_state(self._current, TaskState.PAUSED)
        self._log("Task paused by user.")

    def resume(self) -> None:
        with self._pause_cond:
            self._paused = False
            self._pause_cond.notify_all()
        self._log("Task resumed.")

    def _wait_if_paused(self, task_id: str) -> bool:
        """Return False if cancelled while paused."""
        with self._pause_cond:
            while self._paused and not self.stop.is_stopped:
                self._pause_cond.wait(timeout=0.2)
        return not self.stop.is_stopped

    # ---------------------------------------------------------------- main
    def run(self, instruction: str, task_id: str | None = None) -> TaskResult:
        settings = self.ctx.settings
        max_steps = int(getattr(settings, "max_steps_per_task", 40))
        retries = int(getattr(settings, "step_retries", 2))
        self.stop.reset()

        if self.ctx.db is not None:
            task_id = task_id or self.ctx.db.create_task(instruction)
            self.ctx.db.add_message("user", instruction, task_id)
        else:
            task_id = task_id or "task_local"
        result = TaskResult(task_id=task_id, state=TaskState.IDLE, instruction=instruction)
        self._current = result

        try:
            self._set_state(result, TaskState.UNDERSTANDING)
            self._log(f"Understanding request: {instruction[:160]}", task_id)

            self._set_state(result, TaskState.PLANNING)
            plan = make_plan(instruction, provider=self.ctx.provider,
                             known_tools=set(TOOLS), max_steps=max_steps)
            result.plan = plan
            self._publish("plan.ready", {"plan": [s.to_dict() for s in plan]}, task_id)
            self._log(f"Plan ({len(plan)} steps): " +
                      " → ".join(s.tool for s in plan), task_id)

            outputs: dict[str, dict] = {}
            self.ctx.last_memory["step_outputs"] = outputs
            summary: list[str] = []
            chat_texts: list[str] = []

            for step in plan:
                if self.stop.is_stopped:
                    self._set_state(result, TaskState.CANCELLED)
                    result.final_text = "Task cancelled by user (emergency stop)."
                    self._finish(result)
                    return result
                if not self._wait_if_paused(task_id):
                    self._set_state(result, TaskState.CANCELLED)
                    result.final_text = "Task cancelled while paused."
                    self._finish(result)
                    return result

                ok, outcome = self._run_step(result, step, outputs, retries)
                if outcome and outcome.get("text"):
                    chat_texts.append(str(outcome["text"]))
                if ok:
                    summary.append(f"✓ {step.title}")
                else:
                    summary.append(f"✗ {step.title} — {outcome.get('error', 'failed') if outcome else 'failed'}")
                    # stop at first hard failure: later steps depend on it
                    result.error = str((outcome or {}).get("error", "step failed"))
                    self._set_state(result, TaskState.NEEDS_USER_INPUT)
                    result.final_text = self._compose_final(summary, chat_texts, result.error)
                    self._finish(result, remember=False)
                    return result

            self._set_state(result, TaskState.COMPLETED)
            result.final_text = self._compose_final(summary, chat_texts, "")
            self._finish(result)
            return result
        except Exception as exc:  # last-resort guard: never crash the host app
            log.exception("Engine crashed")
            result.error = f"{type(exc).__name__}: {exc}"
            result.final_text = f"Task failed unexpectedly: {result.error}"
            self._set_state(result, TaskState.FAILED)
            self._finish(result, remember=False)
            return result
        finally:
            self._current = None

    def _compose_final(self, summary: list[str], chat_texts: list[str], error: str) -> str:
        parts: list[str] = []
        if chat_texts:
            parts.append("\n\n".join(chat_texts).strip())
        # surface substantive tool output (e.g. browser research/read) in the answer
        if self._current is not None:
            for sid, out in self._current.step_results.items():
                if not isinstance(out, dict):
                    continue
                text = out.get("results_text") or out.get("text") or out.get("stdout") or ""
                if text and text.strip() and not any(text.strip()[:60] in c for c in chat_texts):
                    parts.append(str(text).strip()[:4000])
        if summary and len(summary) > 1 or (summary and chat_texts):
            parts.append("Steps:\n" + "\n".join(summary))
        if error:
            parts.append(f"I could not complete this step: {error}\n"
                         "Tell me how you'd like to proceed (e.g. rephrase, grant permission, "
                         "or install the missing prerequisite) and I'll continue.")
        return "\n\n".join(p for p in parts if p).strip() or "Done."

    def _finish(self, result: TaskResult, remember: bool = True) -> None:
        if self.ctx.db is not None:
            self.ctx.db.update_task(result.task_id, state=result.state.value,
                                    plan=[s.to_dict() for s in result.plan],
                                    result=result.to_dict())
            self.ctx.db.add_message("assistant", result.final_text, result.task_id)
            self.ctx.db.audit("agent", f"task.{result.state.value.lower()}",
                              f"{result.instruction[:120]} -> {result.state.value}")
            if remember and self.ctx.memory is not None:
                self.ctx.memory.remember_task_summary(
                    result.task_id, result.instruction,
                    f"State: {result.state.value}. {result.final_text[:300]}")
        self._publish("task.finished", {"state": result.state.value,
                                        "final_text": result.final_text,
                                        "error": result.error}, result.task_id)

    # ---------------------------------------------------------------- step
    def _run_step(self, result: TaskResult, step: Step, outputs: dict,
                  retries: int) -> tuple[bool, dict | None]:
        task_id = result.task_id
        available, why = tool_available(step.tool, self.ctx.settings)
        if not available:
            self._log(f"Tool unavailable: {step.tool} — {why}", task_id)
            return False, {"error": why, "verified": False}

        args = _resolve_templates(step.args, outputs)
        last_error = ""
        outcome: dict | None = None

        for attempt in range(retries + 1):
            if self.stop.is_stopped:
                return False, {"error": "cancelled", "verified": False}
            self._publish("step.started",
                          {"step": step.to_dict(), "attempt": attempt + 1}, task_id)
            self._set_state(result, TaskState.EXECUTING)
            self._log(f"Step {step.id}: {step.title} [{step.tool}] attempt {attempt + 1}", task_id)
            if self.ctx.db is not None:
                self.ctx.db.audit("agent", f"tool.call:{step.tool}", str(args)[:300])

            # permission gate (UI confirm callback may block here)
            if step.sensitive or self.permissions.is_sensitive(step.tool, args):
                self._set_state(result, TaskState.WAITING_FOR_PERMISSION)
                self._publish("approval.requested",
                              {"step": step.to_dict(), "args": args}, task_id)
                approved = self.permissions.approve(
                    step.tool, args, f"{step.title}: {args}")
                self._publish("approval.resolved", {"step": step.id, "approved": approved}, task_id)
                if not approved:
                    if self.stop.is_stopped:
                        return False, {"error": "cancelled while awaiting permission", "verified": False}
                    last_error = "User denied permission for this sensitive operation."
                    self._log(last_error, task_id)
                    return False, {"error": last_error, "verified": False}

            try:
                fn = TOOLS.get(step.tool)
                if fn is None:
                    raise ToolError(f"Unknown tool: {step.tool}", recoverable=False)
                outcome = fn(self.ctx, args) or {}
            except PermissionDenied as exc:
                last_error = str(exc)
                self._log(last_error, task_id)
                return False, {"error": last_error, "verified": False}
            except ToolError as exc:
                last_error = str(exc)
                outcome = {"error": last_error, "verified": False}
                if not exc.recoverable:
                    self._log(f"Step failed (unrecoverable): {last_error}", task_id)
                    self._publish("step.failed", {"step": step.to_dict(), "error": last_error,
                                                  "attempt": attempt + 1}, task_id)
                    return False, outcome
            except Exception as exc:
                last_error = f"{type(exc).__name__}: {exc}"
                outcome = {"error": last_error, "verified": False}

            self._set_state(result, TaskState.OBSERVING)
            self._set_state(result, TaskState.VERIFYING)
            verified = outcome.get("verified")
            if verified is False:
                last_error = str(outcome.get("error") or
                                 f"{step.tool} ran but its result could not be verified")
                self._log(f"Step {step.id} not verified: {last_error}", task_id)
            elif verified is None:
                # tool returned no verdict -> treat as unverified (honesty rule)
                last_error = f"{step.tool} returned no verification result"
                outcome = dict(outcome); outcome["verified"] = False; outcome["error"] = last_error
                self._log(last_error, task_id)

            if outcome.get("verified"):
                outputs[step.id] = outcome
                result.step_results[step.id] = outcome
                self._publish("step.completed", {"step": step.to_dict(), "result": _jsonable(outcome)}, task_id)
                if outcome.get("path") and step.tool == "computer.screenshot":
                    self._publish("screenshot", {"path": outcome["path"]}, task_id)
                self._log(f"Step {step.id} verified ✓", task_id)
                if self.ctx.db is not None:
                    self.ctx.db.update_task(task_id, result=result.to_dict())
                return True, outcome

            self._publish("step.failed", {"step": step.to_dict(), "error": last_error,
                                          "attempt": attempt + 1}, task_id)
            # one-shot recovery: search engines often block scrapers differently
            if step.tool == "browser.search" and attempt == 0 and args.get("engine", "bing") == "bing":
                args = dict(args); args["engine"] = "duckduckgo"
                self._log("Retrying search with DuckDuckGo…", task_id)
                continue
            if attempt < retries:
                self._log(f"Retrying step {step.id} ({attempt + 1}/{retries})…", task_id)
                time.sleep(0.3)
                continue
            return False, outcome

        return False, outcome or {"error": last_error, "verified": False}

    # ---------------------------------------------------------------- chat
    def chat_once(self, text: str) -> str:
        """Plain conversation without a task record churn is avoided:
        callers generally use run(); this is for lightweight UI chat."""
        from ..models.base import ChatMessage
        history = []
        if self.ctx.db is not None:
            history = self.ctx.db.recent_context(10)
        msgs = [ChatMessage("system", "You are BanBan, a helpful Windows desktop AI agent.")]
        msgs += [ChatMessage(m["role"], m["content"]) for m in history
                 if m["role"] in ("user", "assistant")]
        msgs.append(ChatMessage("user", text))
        return self.ctx.provider.chat(msgs)
