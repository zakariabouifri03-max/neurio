"""NEXORA BROWSER agent.

Opens a browser, navigates, searches, and manages tabs. On Windows this drives a
real browser via the computer-control backend. On a host without a desktop it
reports UNSUPPORTED honestly (it does not fake navigation).
"""
from __future__ import annotations

import webbrowser
from urllib.parse import quote_plus

from ..core.types import TaskStep, StepResult, ActionStatus, Agent
from .base import Agent as BaseAgent


class BrowserAgent(BaseAgent):
    name = Agent.BROWSER.value
    capabilities = ["OPEN_BROWSER", "NAVIGATE", "SEARCH", "CLOSE_BROWSER"]

    def execute(self, step: TaskStep, ctx) -> StepResult:
        tool = step.tool
        if tool in ("OPEN_BROWSER", "CLOSE_BROWSER"):
            return self._open_close(step, ctx)
        if tool == "NAVIGATE":
            url = step.args.get("url") or ""
            if not url:
                return StepResult(ok=False, status=ActionStatus.FAILED,
                                  detail="no url provided", agent=self.name)
            return self._navigate(url)
        if tool == "SEARCH":
            query = step.args.get("query") or step.args.get("text") or ""
            url = f"https://www.google.com/search?q={quote_plus(query)}"
            return self._navigate(url)
        return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                          detail=f"unknown browser tool {tool}", agent=self.name)

    def _open_close(self, step: TaskStep, ctx) -> StepResult:
        if ctx.computer is not None and "OPEN_APPLICATION" in ctx.computer.capabilities():
            res = ctx.computer.operate("OPEN_APPLICATION",
                                       app=step.args.get("browser", "default"))
            return StepResult(ok=res.ok, status=res.status,
                              detail=res.detail, data=res.data,
                              verify={"operation": "OPEN_APPLICATION", "expect_ok": True},
                              agent=self.name)
        return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                          detail="browser launch requires a desktop backend",
                          agent=self.name)

    def _navigate(self, url: str) -> StepResult:
        try:
            ok = webbrowser.open(url, new=2)
            if ok:
                return StepResult(ok=True, status=ActionStatus.EXECUTED,
                                  detail=f"requested navigation to {url}",
                                  data={"url": url},
                                  verify={"operation": "NAVIGATE",
                                          "note": "requested; effect not verified headless"},
                                  agent=self.name)
            return StepResult(ok=False, status=ActionStatus.FAILED,
                              detail="webbrowser could not launch",
                              agent=self.name)
        except Exception as exc:
            return StepResult(ok=False, status=ActionStatus.UNSUPPORTED,
                              detail=f"navigation unavailable: {exc}",
                              error=str(exc), agent=self.name)
