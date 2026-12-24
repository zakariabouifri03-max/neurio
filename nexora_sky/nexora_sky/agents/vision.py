"""NEXORA VISION agent.

Captures the screen, lists open windows, and (where available) runs OCR and a
local vision model. Perception is hybrid per the spec: accessibility/UI tree
first, then OCR, then screenshot analysis. On a headless host the screen
capture is reported honestly as UNSUPPORTED.
"""
from __future__ import annotations

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent


class VisionAgent(BaseAgent):
    name = Agent.VISION.value
    capabilities = ["OBSERVE_SCREEN", "READ_SCREEN_TEXT", "GET_OPEN_WINDOWS",
                    "GET_UI_TREE", "CAPTURE_SCREENSHOT"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        tool = step.tool
        if ctx.perception is None and ctx.computer is None:
            return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                              detail="no perception backend", agent=self.name)
        perc = ctx.perception

        if tool in ("OBSERVE_SCREEN", "CAPTURE_SCREENSHOT"):
            res = (ctx.computer.operate("OBSERVE_SCREEN")
                   if ctx.computer else perc.observe())
            return StepResult(
                ok=res.ok, status=res.status,
                detail=res.detail,
                data=res.data,
                evidence=res.evidence,
                verify={"operation": "OBSERVE_SCREEN", "expect_ok": True},
                agent=self.name,
            )

        if tool == "READ_SCREEN_TEXT":
            if perc is not None and hasattr(perc, "read_text"):
                text = perc.read_text()
                return StepResult(ok=bool(text), status=ActionStatus.VERIFIED,
                                  detail=f"ocr {len(text)} chars",
                                  data={"text": text}, agent=self.name)
            return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                              detail="OCR unavailable", agent=self.name)

        if tool == "GET_OPEN_WINDOWS":
            res = ctx.computer.operate("GET_OPEN_WINDOWS") if ctx.computer else None
            if res is None or not res.ok:
                return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                                  detail="cannot list windows", agent=self.name)
            return StepResult(ok=True, status=ActionStatus.VERIFIED,
                              detail=f"{res.evidence.get('count')} windows",
                              data=res.data, agent=self.name)

        if tool == "GET_UI_TREE":
            res = ctx.computer.operate("GET_UI_TREE", **step.args) if ctx.computer else None
            if res is None or not res.ok:
                return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                                  detail="UI tree unsupported here", agent=self.name)
            return StepResult(ok=True, status=ActionStatus.VERIFIED,
                              detail="ui tree captured", data=res.data, agent=self.name)

        return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                          detail=f"unknown vision tool {tool}", agent=self.name)
