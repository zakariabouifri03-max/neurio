"""NEXORA MEMORY agent.

Stores and retrieves successful workflows, user preferences, application
knowledge, and error/solution pairs via the persistent memory store. Learning is
kept strictly separate from model weights (per the spec): we only record
experiences, never modify neural weights.
"""
from __future__ import annotations

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent


class MemoryAgent(BaseAgent):
    name = Agent.MEMORY.value
    capabilities = ["STORE_WORKFLOW", "RECALL", "STORE_PREFERENCE", "STORE_ERROR"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        if ctx.memory is None:
            return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                              detail="memory store unavailable", agent=self.name)
        tool = step.tool
        try:
            if tool == "STORE_WORKFLOW":
                ctx.memory.store_workflow(
                    step.args.get("name", "workflow"),
                    step.args.get("goal", ""),
                    step.args.get("steps", []),
                )
                return StepResult(ok=True, status=ActionStatus.VERIFIED,
                                  detail="workflow stored", agent=self.name)
            if tool == "RECALL":
                hits = ctx.memory.recall(step.args.get("query", ""))
                return StepResult(ok=True, status=ActionStatus.VERIFIED,
                                  detail=f"{len(hits)} recall hit(s)",
                                  data={"hits": hits}, agent=self.name)
            if tool == "STORE_PREFERENCE":
                ctx.memory.store_preference(
                    step.args.get("key", ""), step.args.get("value", ""))
                return StepResult(ok=True, status=ActionStatus.VERIFIED,
                                  detail="preference stored", agent=self.name)
            if tool == "STORE_ERROR":
                ctx.memory.store_error(
                    step.args.get("error", ""), step.args.get("solution", ""))
                return StepResult(ok=True, status=ActionStatus.VERIFIED,
                                  detail="error stored", agent=self.name)
        except Exception as exc:
            return StepResult(ok=False, status=ActionStatus.FAILED,
                              detail=str(exc), error=str(exc), agent=self.name)
        return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                          detail=f"unknown memory tool {tool}", agent=self.name)

    def learn_from_task(self, task, ctx) -> None:
        """Called by the self-improvement layer after a completed task."""
        if ctx.memory is None:
            return
        try:
            ok = task.status.value == "completed"
            ctx.memory.store_workflow(
                name=task.goal[:60],
                goal=task.goal,
                steps=[{"description": s.description, "agent": s.agent,
                        "tool": s.tool, "status": s.status.value}
                       for s in task.steps],
                outcome="success" if ok else "failure",
            )
        except Exception:
            pass
