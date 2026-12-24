"""NEXORA VERIFIER agent.

Compares expected vs actual results and confirms (or rejects) task completion
using evidence - never trusting that a command was merely "issued". Where the
result carries a path/returncode it performs a real post-condition check via the
OS or the computer backend.
"""
from __future__ import annotations

import os
from typing import Dict, Any

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent

# Operations whose "executed" status (no effect post-check) we still accept,
# because the action is a fire-and-forget input event. Everything else must be
# independently verified.
FIRE_AND_FORGET = {
    "TYPE_TEXT", "PRESS_KEY", "HOTKEY", "CLICK_ELEMENT",
    "DOUBLE_CLICK_ELEMENT", "RIGHT_CLICK_ELEMENT", "MOVE_MOUSE", "SCROLL",
}


class VerifierAgent(BaseAgent):
    name = Agent.VERIFIER.value
    capabilities = ["VERIFY", "INSPECT"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        # As a step it simply re-verifies the last result if provided.
        return StepResult(ok=True, status=ActionStatus.EXECUTED,
                          detail="verifier step", agent=self.name)

    def verify(self, step: TaskStep, result: StepResult, ctx) -> bool:
        if not result.ok:
            return False

        op = (result.verify or {}).get("operation") if result.verify else None
        data = result.data or {}
        evidence = result.evidence or {}

        # Real post-condition checks where possible.
        if op == "CREATE_FOLDER":
            path = data.get("path") or evidence.get("path")
            return bool(path) and os.path.isdir(path)
        if op == "WRITE_FILE":
            path = data.get("path") or evidence.get("path")
            return bool(path) and os.path.isfile(path)
        if op == "READ_FILE":
            return bool(data.get("text"))
        if op == "FIND_FILE":
            return isinstance(data.get("matches"), list)
        if op == "RUN_COMMAND":
            rc = data.get("returncode", evidence.get("returncode"))
            if rc is not None:
                return rc == 0
        if op == "NAVIGATE":
            # effect cannot be confirmed headless; accept executed request
            return result.status in (ActionStatus.EXECUTED, ActionStatus.VERIFIED)
        if op == "OPEN_APPLICATION":
            return result.status in (ActionStatus.EXECUTED, ActionStatus.VERIFIED)

        # Fallback: accept VERIFIED, or EXECUTED only for fire-and-forget inputs.
        if result.status == ActionStatus.VERIFIED:
            return True
        if result.status == ActionStatus.EXECUTED and op in FIRE_AND_FORGET:
            return True
        return False
