"""NEXORA SECURITY agent.

Performs instruction-level threat analysis (prompt-injection / untrusted
content detection) and reports risky steps. The hard enforcement gate lives in
``permissions.policy.SecurityPolicy`` (wired as ``ctx.security``), which the
orchestrator consults before every action.
"""
from __future__ import annotations

from typing import List

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent


class SecurityAgent(BaseAgent):
    name = Agent.SECURITY.value
    capabilities = ["SCAN_TEXT", "SECURITY_REVIEW"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        text = " ".join(str(v) for v in step.args.values())
        findings: List[str] = []
        if ctx.security is not None and hasattr(ctx.security, "scan_for_injection"):
            findings = ctx.security.scan_for_injection(text)
        ok = len(findings) == 0
        return StepResult(
            ok=ok,
            status=ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
            detail="clean" if ok else f"suspicious patterns: {findings}",
            evidence={"findings": findings},
            agent=self.name,
        )

    def analyze(self, text: str, ctx) -> List[str]:
        if ctx.security is not None and hasattr(ctx.security, "scan_for_injection"):
            return ctx.security.scan_for_injection(text)
        return []
