"""Autonomous agent tests: planning, execution, approval, honest failure."""

from __future__ import annotations

import json

from app.ai.base import GenerationRequest
from app.engine import agent as engine
from app.schemas import AgentObjective


def _planner(plan: list[dict]):
    def handler(req: GenerationRequest):
        if "JSON array" in req.messages[-1].content:
            return json.dumps(plan)
        return "print('hello from generated code')"
    return handler


def test_agent_plan_execute_and_verify(fake_provider):
    fake_provider.handler = _planner([
        {"title": "Analyze", "kind": "analyze", "detail": "Assess objective", "requires_approval": False},
        {"title": "Write main.py", "kind": "write_file", "detail": "main.py", "requires_approval": False},
        {"title": "Verify", "kind": "verify", "detail": "Compile project", "requires_approval": False},
    ])
    run = engine.create_run(AgentObjective(objective="Create a hello world Python file"))
    assert run["status"] == "planned"
    assert len(run["steps"]) == 3
    done = engine.execute_run(run["id"])
    assert done["status"] == "completed", done["result"]
    assert all(s["status"] == "done" for s in done["steps"])
    from app.config import WORKSPACE_DIR

    assert (WORKSPACE_DIR / "main.py").is_file()


def test_agent_requires_approval_for_destructive_step(fake_provider):
    fake_provider.handler = _planner([
        {"title": "Push", "kind": "run_command", "detail": "git push origin main", "requires_approval": True},
    ])
    run = engine.create_run(AgentObjective(objective="Push changes"))
    assert run["steps"][0]["requires_approval"] is True
    paused = engine.execute_run(run["id"])
    assert paused["status"] == "awaiting_approval"
    assert paused["steps"][0]["status"] == "blocked"
    engine.decide_approval(run["id"], paused["steps"][0]["id"], "deny")
    done = engine.execute_run(run["id"], auto_approve_safe=False)
    assert done["status"] == "failed"
    assert "denied" in done["result"]


def test_agent_reports_failure_honestly(fake_provider):
    fake_provider.handler = _planner([
        {"title": "Run bad command", "kind": "run_command", "detail": "pytest --nonexistent-flag-xyz", "requires_approval": False},
    ])
    run = engine.create_run(AgentObjective(objective="Run tests"))
    done = engine.execute_run(run["id"])
    assert done["status"] == "failed"
    assert "did not complete" in done["result"]
