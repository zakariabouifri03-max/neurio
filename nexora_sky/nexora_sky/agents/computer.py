"""NEXORA COMPUTER agent.

Wraps the unified computer-control API and dispatches a step's tool to a real
operation. It records verification evidence (e.g. the created path, command
return code) so the Verifier can confirm the effect actually happened.
"""
from __future__ import annotations

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent

# tool -> (operation name, args extractor)
_TOOL_OP = {
    "CREATE_FOLDER": "CREATE_FOLDER",
    "WRITE_FILE": "WRITE_FILE",
    "READ_FILE": "READ_FILE",
    "FIND_FILE": "FIND_FILE",
    "RUN_COMMAND": "RUN_COMMAND",
    "OPEN_APPLICATION": "OPEN_APPLICATION",
    "CLOSE_APPLICATION": "CLOSE_APPLICATION",
    "SWITCH_WINDOW": "SWITCH_WINDOW",
    "CLICK_ELEMENT": "CLICK_ELEMENT",
    "DOUBLE_CLICK_ELEMENT": "DOUBLE_CLICK_ELEMENT",
    "RIGHT_CLICK_ELEMENT": "RIGHT_CLICK_ELEMENT",
    "MOVE_MOUSE": "MOVE_MOUSE",
    "SCROLL": "SCROLL",
    "TYPE_TEXT": "TYPE_TEXT",
    "PRESS_KEY": "PRESS_KEY",
    "HOTKEY": "HOTKEY",
    "GET_OPEN_WINDOWS": "GET_OPEN_WINDOWS",
    "READ_CLIPBOARD": "READ_CLIPBOARD",
    "WRITE_CLIPBOARD": "WRITE_CLIPBOARD",
    "CAPTURE_SCREENSHOT": "CAPTURE_SCREENSHOT",
}


class ComputerAgent(BaseAgent):
    name = Agent.COMPUTER.value
    capabilities = list(_TOOL_OP.keys()) + ["CONTROL"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        op = _TOOL_OP.get(step.tool)
        if op is None or ctx.computer is None:
            return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                              detail=f"tool {step.tool} not supported", agent=self.name)
        res = ctx.computer.operate(op, **step.args)
        return StepResult(
            ok=res.ok,
            status=res.status,
            detail=res.detail,
            data=res.data,
            evidence={"operation": op, "status": res.status.value, **res.evidence},
            verify={"operation": op, "expect_ok": True, "evidence": res.evidence},
            agent=self.name,
        )
