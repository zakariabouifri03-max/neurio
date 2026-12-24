"""NEXORA REASONER agent.

Diagnoses failures and proposes recovery plans. It is deliberately conservative:
it only suggests recovery steps it can actually perform with existing agents,
and returns ``None`` when it cannot propose a safe recovery (so the orchestrator
marks the step failed honestly rather than guessing).
"""

from __future__ import annotations

import os
from typing import Optional

from ..core.types import TaskStep, StepResult, Agent, ModelRole
from .base import Agent as BaseAgent


class ReasonerAgent(BaseAgent):
    name = Agent.REASONER.value
    capabilities = ["DIAGNOSE", "EVALUATE", "EXPLAIN"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        # Used as a step only for EXPLAIN (honest "cannot proceed" path).
        if step.tool == "EXPLAIN":
            return StepResult(ok=False, status=ActionStatus.FAILED,
                              detail="Intent not recognized; clarify the request.",
                              evidence={"goal": step.args.get("goal")},
                              agent=self.name)
        return StepResult(ok=True, status=ActionStatus.EXECUTED,
                          detail="reasoning step", agent=self.name)

    def diagnose(self, step: TaskStep, result: StepResult, ctx) -> Optional[dict]:
        tool = step.tool
        detail = (result.detail or "").lower()
        err = (getattr(result, "error", "") or "").lower()

        # Missing file -> search for it (never fabricate an empty file as "recovery":
        # that would make a failed read look successful).
        if "not found" in detail or "no such file" in err or "file not found" in detail:
            name = step.args.get("path") or step.args.get("name") or ""
            pattern = os.path.basename(str(name)) or "*"
            return {
                "summary": f"File '{pattern}' not at expected path; search for it",
                "steps": [{
                    "id": f"rec-find-{step.id}",
                    "description": f"Locate file {pattern}",
                    "agent": Agent.COMPUTER.value,
                    "tool": "FIND_FILE",
                    "args": {"pattern": pattern},
                    "depends_on": [],
                }],
            }

        # Command failed -> re-run a diagnostic, then retry with more info
        if tool == "RUN_COMMAND" or "rc=" in detail:
            rc = result.data.get("returncode")
            return {
                "summary": f"Command failed (rc={rc}); re-run with diagnostics",
                "steps": [{
                    "id": f"rec-diag-{step.id}",
                    "description": "Re-run command capturing full output",
                    "agent": Agent.CODER.value,
                    "tool": "RUN_COMMAND",
                    "args": step.args,
                    "depends_on": [],
                }],
            }

        # Timeout -> retry with larger timeout
        if "timed out" in detail or "timeout" in detail:
            args = dict(step.args)
            args["timeout"] = int(args.get("timeout", 60)) * 2
            return {
                "summary": "Step timed out; retry with doubled timeout",
                "steps": [{
                    "id": f"rec-timeout-{step.id}",
                    "description": "Retry with larger timeout",
                    "agent": step.agent,
                    "tool": step.tool,
                    "args": args,
                    "depends_on": [],
                }],
            }

        # Folder creation failed -> ensure parent exists
        if tool == "CREATE_FOLDER" and not result.ok:
            target = result.data.get("path") or step.args.get("path")
            if target:
                return {
                    "summary": f"Ensure parent directory exists for {target}",
                    "steps": [{
                        "id": f"rec-mkdir-{step.id}",
                        "description": "Create parent directories",
                        "agent": Agent.COMPUTER.value,
                        "tool": "CREATE_FOLDER",
                        "args": {"path": target},
                        "depends_on": [],
                    }],
                }

        # No safe recovery known
        return None
