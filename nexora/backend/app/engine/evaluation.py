"""Measurable evaluation harness for response quality, context, coding and speed.

Scores come from deterministic checks on real model outputs. No claim of model
improvement is made unless a later evaluation shows a higher measured score.
"""

from __future__ import annotations

import json
import re
import time
from typing import Any

from ..ai.base import GenerationRequest, Message
from ..ai.manager import manager
from ..db import db, new_id, now, rows_to_dicts
from .coding import extract_code_blocks, syntax_check

CORE_CASES = [
    {
        "id": "instruction_following",
        "category": "Instruction following",
        "prompt": "Reply with exactly one word: READY",
        "check": lambda out: "ready" in out.strip().lower(),
    },
    {
        "id": "math_reasoning",
        "category": "Logical / mathematical reasoning",
        "prompt": "Compute 17 * 23. Respond with only the number.",
        "check": lambda out: bool(re.search(r"\b391\b", out)),
    },
    {
        "id": "concept_explanation",
        "category": "Concept explanation",
        "prompt": "In two short sentences, explain what a hash table is.",
        "check": lambda out: ("key" in out.lower() and "value" in out.lower()) and len(out.split()) >= 10,
    },
    {
        "id": "context_retention",
        "category": "Context retention",
        "prompt": "What is my project codename?",
        "check": lambda out: "aurora-7" in out.lower(),
    },
]

CODING_CASES = [
    {
        "id": "python_generation",
        "category": "Coding accuracy",
        "prompt": "Write a complete Python function named is_even(n) that returns True if n is even and False otherwise. Put it in a ```python code block.",
        "check_output": True,
        "language": "python",
        "expected_name": "is_even",
    },
    {
        "id": "python_debugging",
        "category": "Debugging accuracy",
        "prompt": "Fix this Python bug and return the corrected complete code in a ```python block:\n```python\ndef add(a, b)\n    return a + b\n```",
        "check_output": True,
        "language": "python",
        "expected_name": "add",
    },
]


def list_eval_runs(limit: int = 30) -> list[dict]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM eval_runs ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
    return rows_to_dicts(rows)


def run_evaluation(model_id: str | None = None, suite: str = "core", max_tokens: int = 160) -> dict:
    mid = model_id or manager.default_model_id()
    if not mid:
        raise RuntimeError("No model available for evaluation")

    cases: list[dict[str, Any]] = []
    if suite in ("core", "all"):
        cases.extend(CORE_CASES)
    if suite in ("coding", "all"):
        cases.extend(CODING_CASES)

    results = []
    latencies = []
    word_counts = []
    for case in cases:
        messages = [Message(role="user", content=case["prompt"])]
        if case["id"] == "context_retention":
            messages = [
                Message(role="user", content="My project codename is Aurora-7. Keep that in mind."),
                Message(role="assistant", content="Noted: Aurora-7."),
                Message(role="user", content="What is my project codename?"),
            ]
        start = time.perf_counter()
        try:
            output = manager.generate(
                GenerationRequest(messages=messages, temperature=0.1, max_tokens=max_tokens),
                model_id=mid,
            )
        except Exception as exc:
            output = ""
            error = str(exc)
        else:
            error = None
        elapsed_ms = int((time.perf_counter() - start) * 1000)
        latencies.append(elapsed_ms)
        words = len(output.split())
        word_counts.append(words)

        if error:
            passed = False
            detail = error
        elif "check" in case:
            passed = bool(case["check"](output))
            detail = "Passed deterministic check" if passed else "Output did not satisfy the check"
        else:
            blocks = extract_code_blocks(output)
            if not blocks:
                passed, detail = False, "No fenced code block found"
            else:
                block = next((b for b in blocks if b["language"] == case["language"]), blocks[0])
                syntax = syntax_check(block["code"], case["language"])
                passed = syntax["ok"] and case["expected_name"] in block["code"]
                # Functional check for the generated Python function
                if passed and case["id"] == "python_generation":
                    passed = _verify_python_function(block["code"], "is_even", [(4, True), (7, False)])
                    detail = "Syntax and functional tests passed" if passed else "Functional tests failed"
                elif passed and case["id"] == "python_debugging":
                    passed = _verify_python_function(block["code"], "add", [((2, 3), 5)])
                    detail = "Syntax and functional tests passed" if passed else "Functional tests failed"
                else:
                    detail = syntax["detail"] if not syntax["ok"] else "Expected function name missing"
        results.append(
            {
                "id": case["id"],
                "category": case["category"],
                "passed": bool(passed),
                "detail": detail,
                "latency_ms": elapsed_ms,
                "output_excerpt": output[:400],
            }
        )

    passed_count = sum(1 for r in results if r["passed"])
    metrics = {
        "score": round(passed_count / len(results), 4) if results else 0.0,
        "passed": passed_count,
        "total": len(results),
        "avg_latency_ms": round(sum(latencies) / max(1, len(latencies))),
        "avg_words_per_sec": round(
            sum(word_counts) / max(0.001, sum(latencies) / 1000), 2
        ),
    }
    eid = new_id("eval")
    ts = now()
    with db() as conn:
        conn.execute(
            "INSERT INTO eval_runs(id, suite, model_id, metrics, cases, created_at) VALUES(?, ?, ?, ?, ?, ?)",
            (eid, suite, mid, json.dumps(metrics), json.dumps(results), ts),
        )
    return {"id": eid, "suite": suite, "model_id": mid, "metrics": metrics, "cases": results, "created_at": ts}


def _verify_python_function(code: str, func_name: str, tests: list[tuple]) -> bool:
    """Run generated pure Python function against test cases in an isolated namespace."""
    try:
        namespace: dict = {}
        exec(compile(code, "<eval>", "exec"), {"__builtins__": __builtins__}, namespace)
        fn = namespace.get(func_name)
        if not callable(fn):
            return False
        for args, expected in tests:
            actual = fn(*args) if isinstance(args, tuple) else fn(args)
            if actual != expected:
                return False
        return True
    except Exception:
        return False
