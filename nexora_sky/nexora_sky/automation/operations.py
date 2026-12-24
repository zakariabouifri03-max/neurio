"""Computer-control operation catalogue and result helpers.

The spec mandates a strict vocabulary of operations. Every operation returns a
structured ``OperationResult`` carrying an ``ActionStatus`` so the agent can
distinguish "requested" vs "executed" vs "verified".
"""
from __future__ import annotations

from ..core.types import ActionStatus, OperationResult


# Canonical operation names (used by steps and the UI).
OPS = [
    "OBSERVE_SCREEN", "CAPTURE_SCREENSHOT", "GET_ACTIVE_WINDOW",
    "GET_OPEN_WINDOWS", "GET_UI_TREE", "READ_SCREEN_TEXT", "FIND_UI_ELEMENT",
    "CLICK_ELEMENT", "DOUBLE_CLICK_ELEMENT", "RIGHT_CLICK_ELEMENT",
    "MOVE_MOUSE", "SCROLL", "TYPE_TEXT", "PRESS_KEY", "HOTKEY",
    "OPEN_APPLICATION", "CLOSE_APPLICATION", "SWITCH_WINDOW",
    "READ_CLIPBOARD", "WRITE_CLIPBOARD", "WAIT_FOR_STATE", "VERIFY_ACTION",
    # file / process ops (work on any OS through the headless backend)
    "CREATE_FOLDER", "WRITE_FILE", "READ_FILE", "FIND_FILE", "RUN_COMMAND",
]


def result(action: str, status: ActionStatus, ok: bool, detail: str = "",
           data: dict = None, evidence: dict = None, error: str = None,
           agent: str = "computer", timestamp: float = 0.0) -> OperationResult:
    return OperationResult(
        action=action, status=status, ok=ok, detail=detail,
        data=data or {}, evidence=evidence or {}, error=error,
        agent=agent, timestamp=timestamp,
    )
