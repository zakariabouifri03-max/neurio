"""NEXORA CORE agent (main intelligence coordinator).

Owns high-level understanding and routing: it interprets a user request,
selects the responsible agent(s), tracks progress, and decides when additional
reasoning is required. In this implementation the heavy lifting of step
execution is delegated to the orchestrator + specialized agents; CORE provides
the "understand" layer and a fallback for unsupported requests.
"""
from __future__ import annotations

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent


class CoreAgent(BaseAgent):
    name = Agent.CORE.value
    capabilities = ["UNDERSTAND", "ROUTE", "SUMMARIZE"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        tool = step.tool
        if tool == "UNDERSTAND":
            intent = self.understand(step.args.get("goal", ""))
            return StepResult(ok=True, status=ActionStatus.VERIFIED,
                              detail=f"intent={intent}",
                              data={"intent": intent}, agent=self.name)
        if tool == "SUMMARIZE":
            return StepResult(ok=True, status=ActionStatus.VERIFIED,
                              detail=step.args.get("text", ""),
                              agent=self.name)
        # default: pass-through acknowledgement
        return StepResult(ok=True, status=ActionStatus.EXECUTED,
                          detail="core coordination", agent=self.name)

    def understand(self, goal: str) -> str:
        g = (goal or "").lower()
        if any(k in g for k in ("folder", "directory")):
            return "filesystem.create_folder"
        if "notepad" in g and ("type" in g or "write" in g):
            return "computer.notepad_type"
        if any(k in g for k in ("chrome", "edge", "browser", "website", "navigate")):
            return "browser.navigate"
        if any(k in g for k in ("project", "website", "app", "code")):
            return "coder.create_project"
        if "run" in g and ("python" in g or "command" in g or "script" in g):
            return "coder.run_command"
        if "find" in g and "file" in g:
            return "computer.find_file"
        if "screenshot" in g or "observe" in g:
            return "vision.observe"
        return "unknown"
