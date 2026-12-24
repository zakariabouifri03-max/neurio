"""NEXORA PLANNER agent.

Converts a natural-language goal into a structured Task (steps with agent, tool,
args, dependencies). Uses a deterministic intent parser as the reliable path,
and optionally asks a local planner-capable model for decomposition when one is
available. Never invents capabilities; falls back honestly when unclear.
"""
from __future__ import annotations

import re
import time
import uuid
from typing import Dict, List, Optional

from ..core.types import (
    Task, TaskStep, Agent, ModelRole, StepResult, ActionStatus,
)
from .base import Agent as BaseAgent


class PlannerAgent(BaseAgent):
    name = Agent.PLANNER.value
    capabilities = ["PLAN", "DECOMPOSE"]

    def plan(self, goal: str, ctx) -> Task:
        goal = (goal or "").strip()
        if not goal:
            raise ValueError("Empty goal")
        steps = self._intent_to_steps(goal, ctx)
        task = Task(
            id=f"task-{uuid.uuid4().hex[:8]}",
            goal=goal,
            steps=steps,
            plan_summary=self._summarize(goal, steps),
        )
        # Prepend an explicit security/understanding step (cheap, always useful)
        if ctx and ctx.security is not None:
            task.steps.insert(0, TaskStep(
                id="s0-security",
                description="Security review of the request",
                agent=Agent.SECURITY.value,
                tool="SCAN_TEXT",
                args={"text": goal},
                depends_on=[],
            ))
            for s in task.steps[1:]:
                if "s0-security" not in s.depends_on:
                    s.depends_on.insert(0, "s0-security")
        return task

    # ----- intent parsing -----
    def _intent_to_steps(self, goal: str, ctx) -> List[TaskStep]:
        g = goal.lower()
        steps: List[TaskStep] = []

        # 1) Web research / navigation
        browser_open = re.search(r"\b(open|launch|start|use)\s+(chrome|edge|firefox|browser)\b", g)
        navigate = re.search(r"\b(go to|navigate to|open|visit|search)\b.*(https?://\S+|www\.\S+|google|website|youtube|github)\b", g)
        if browser_open or navigate:
            url = self._extract_url(goal)
            steps.append(TaskStep(
                id="s-browser-open",
                description="Open the web browser",
                agent=Agent.BROWSER.value, tool="OPEN_BROWSER",
                args={"browser": self._extract_browser(goal)},
            ))
            if url or "search" in g:
                steps.append(TaskStep(
                    id="s-browser-nav",
                    description=f"Navigate to {url or 'search results'}",
                    agent=Agent.BROWSER.value, tool="NAVIGATE",
                    args={"url": url or "", "query": goal if "search" in g else ""},
                    depends_on=["s-browser-open"],
                ))
            return steps

        # 2) Create folder
        m = re.search(r"\b(create|make|new)\s+(a\s+)?(folder|directory)\b(?:\s+(?:called|named|in)\s+)?(.*)", g)
        if "folder" in g or "directory" in g:
            name = self._extract_name(goal, ["folder", "directory"]) or "NewFolder"
            loc = self._extract_location(goal) or "Documents"
            steps.append(TaskStep(
                id="s-mkfolder",
                description=f"Create folder '{name}' in {loc}",
                agent=Agent.COMPUTER.value, tool="CREATE_FOLDER",
                args={"name": name, "location": loc},
            ))
            return steps

        # 3) Open Notepad and type
        if "notepad" in g and ("type" in g or "write" in g or "text" in g):
            steps.append(TaskStep(
                id="s-open-notepad",
                description="Open Notepad",
                agent=Agent.COMPUTER.value, tool="OPEN_APPLICATION",
                args={"app": "notepad"},
            ))
            steps.append(TaskStep(
                id="s-type",
                description="Type the requested text",
                agent=Agent.COMPUTER.value, tool="TYPE_TEXT",
                args={"text": self._extract_text(goal)},
                depends_on=["s-open-notepad"],
            ))
            return steps

        # 4) Create a project / website
        if re.search(r"\b(create|build|make|generate)\s+(a\s+)?(website|project|app|application|web app)\b", g):
            project = self._extract_name(goal, ["project", "website", "app", "application"]) or "my-project"
            steps.append(TaskStep(
                id="s-create-project",
                description=f"Scaffold project '{project}'",
                agent=Agent.CODER.value, tool="CREATE_PROJECT",
                args={"project": project, "kind": "website" if "website" in g or "web" in g else "app"},
            ))
            steps.append(TaskStep(
                id="s-write-code",
                description="Generate the source code",
                agent=Agent.CODER.value, tool="WRITE_CODE",
                args={"project": project, "goal": goal},
                depends_on=["s-create-project"],
            ))
            steps.append(TaskStep(
                id="s-run",
                description="Run / build the project",
                agent=Agent.CODER.value, tool="RUN_COMMAND",
                args={"command": "echo build-placeholder", "project": project},
                depends_on=["s-write-code"],
            ))
            return steps

        # 5) Run a Python program / command
        if re.search(r"\b(run|execute|start)\b.*\b(python|script|program|command|code)\b", g):
            steps.append(TaskStep(
                id="s-run-cmd",
                description="Run the requested program/command",
                agent=Agent.CODER.value, tool="RUN_COMMAND",
                args={"command": self._extract_command(goal)},
            ))
            return steps

        # 6) Find / open an existing file
        if re.search(r"\b(find|locate|open|search for)\b.*\b(file|document)\b", g):
            steps.append(TaskStep(
                id="s-find-file",
                description="Find the requested file",
                agent=Agent.COMPUTER.value, tool="FIND_FILE",
                args={"pattern": self._extract_name(goal, ["file", "document"]) or "*"},
            ))
            return steps

        # 7) Screenshot / observe
        if "screenshot" in g or "observe screen" in g or "what" in g and "screen" in g:
            steps.append(TaskStep(
                id="s-observe",
                description="Observe the current screen",
                agent=Agent.VISION.value, tool="OBSERVE_SCREEN", args={},
            ))
            return steps

        # 8) Unknown -> ask a model, else fail honestly
        llm_steps = self._model_plan(goal, ctx)
        if llm_steps:
            return llm_steps
        steps.append(TaskStep(
            id="s-clarify",
            description="Request clarification (intent not recognized)",
            agent=Agent.REASONER.value, tool="EXPLAIN",
            args={"goal": goal},
        ))
        return steps

    # ----- helpers -----
    def _extract_url(self, text: str) -> str:
        m = re.search(r"(https?://\S+|www\.\S+)", text)
        if m:
            return m.group(1)
        # named site
        for site in ["google", "youtube", "github", "bing"]:
            if site in text.lower():
                return f"https://www.{site}.com"
        return ""

    def _extract_browser(self, text: str) -> str:
        for b in ["chrome", "edge", "firefox"]:
            if b in text.lower():
                return b
        return "default"

    def _extract_name(self, text: str, keys: List[str]) -> Optional[str]:
        # "called X" / "named X" / "for X"
        for k in keys:
            m = re.search(rf"{k}\s+(?:called|named|for|to)\s+([A-Za-z0-9_\-]+)", text, re.I)
            if m:
                return m.group(1)
        m = re.search(r"\"([^\"]+)\"", text)
        if m:
            return m.group(1)
        return None

    def _extract_location(self, text: str) -> Optional[str]:
        for loc in ["documents", "desktop", "downloads", "pictures", "videos"]:
            if loc in text.lower():
                return loc.capitalize()
        return None

    def _extract_text(self, text: str) -> str:
        m = re.search(r"(?:type|write|say)\s+[\"']?(.+?)[\"']?$", text, re.I)
        return m.group(1) if m else "Hello from NEXORA SKY"

    def _extract_command(self, text: str) -> str:
        m = re.search(r"(?:run|execute|start)\s+(?:the\s+)?(?:python\s+|command\s+|script\s+)?(.+)", text, re.I)
        return m.group(1).strip() if m else "python --version"

    def _model_plan(self, goal: str, ctx) -> List[TaskStep]:
        if not ctx or not ctx.models:
            return []
        try:
            model = ctx.models.select_for_role(ModelRole.PLANNER)
        except Exception:
            model = None
        if model is None:
            return []
        prompt = (
            "Decompose the user request into a JSON list of steps. "
            "Each step: {id, agent, tool, args, depends_on}. "
            f"Request: {goal}\nJSON:"
        )
        out = ctx.models.generate(model.name, prompt, max_tokens=400)
        # best-effort parse; on failure return []
        import json
        try:
            data = json.loads(self._extract_json(out))
            steps = []
            for i, s in enumerate(data):
                steps.append(TaskStep(
                    id=s.get("id", f"m{i}"),
                    description=s.get("description", s.get("tool", "step")),
                    agent=s.get("agent", Agent.COMPUTER.value),
                    tool=s.get("tool", ""),
                    args=s.get("args", {}),
                    depends_on=s.get("depends_on", []),
                ))
            return steps
        except Exception:
            return []

    @staticmethod
    def _extract_json(text: str) -> str:
        s = text.find("[")
        e = text.rfind("]")
        if s != -1 and e != -1:
            return text[s:e + 1]
        s = text.find("{")
        e = text.rfind("}")
        return text[s:e + 1] if s != -1 and e != -1 else text

    def _summarize(self, goal: str, steps: List[TaskStep]) -> str:
        lines = [f"Goal: {goal}", f"Steps ({len(steps)}):"]
        for i, s in enumerate(steps, 1):
            lines.append(f"  {i}. [{s.agent}] {s.description}")
        return "\n".join(lines)

    def execute(self, step: TaskStep, ctx) -> StepResult:
        # The planner is usually invoked via plan(); if used as a step it
        # simply re-states the requested decomposition.
        return StepResult(ok=True, status=ActionStatus.EXECUTED,
                          detail="plan step", agent=self.name)
