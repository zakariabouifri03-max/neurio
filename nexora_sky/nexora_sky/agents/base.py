"""Agent base class and registry.

Every agent exposes a uniform contract:

    agent.name            -> str (one of core.types.Agent values)
    agent.capabilities    -> list[str]
    agent.execute(step, ctx) -> StepResult

Agents never call each other directly; they read shared services from
``ctx`` (computer control, perception, memory, models, security, ...).
This keeps the communication graph explicit and testable.
"""
from __future__ import annotations

from typing import Dict, List, Optional, Type

from ..core.types import TaskStep, StepResult, Agent as AgentEnum


class Agent:
    name: str = "agent"
    capabilities: List[str] = []

    def execute(self, step: TaskStep, ctx) -> StepResult:  # pragma: no cover
        raise NotImplementedError

    def can_handle(self, step: TaskStep) -> bool:
        return step.agent == self.name or step.tool in self.capabilities


class AgentRegistry:
    def __init__(self) -> None:
        self._agents: Dict[str, Agent] = {}

    def register(self, agent: Agent) -> None:
        self._agents[agent.name] = agent

    def get(self, name: str) -> Optional[Agent]:
        return self._agents.get(name)

    def all(self) -> List[Agent]:
        return list(self._agents.values())

    def names(self) -> List[str]:
        return list(self._agents.keys())

    def select_for(self, step: TaskStep) -> Optional[Agent]:
        # exact agent match first
        if step.agent in self._agents:
            return self._agents[step.agent]
        # fall back to capability match
        for agent in self._agents.values():
            if step.tool in agent.capabilities:
                return agent
        return None


def make_default_registry() -> AgentRegistry:
    """Instantiate all agents and register them.

    Imported lazily so that optional GUI/vision dependencies are only touched
    when an agent that needs them is actually constructed.
    """
    from .core_agent import CoreAgent
    from .planner import PlannerAgent
    from .vision import VisionAgent
    from .computer import ComputerAgent
    from .browser import BrowserAgent
    from .coder import CoderAgent
    from .reasoner import ReasonerAgent
    from .memory_agent import MemoryAgent
    from .verifier import VerifierAgent
    from .security import SecurityAgent

    reg = AgentRegistry()
    for cls in (
        CoreAgent, PlannerAgent, VisionAgent, ComputerAgent, BrowserAgent,
        CoderAgent, ReasonerAgent, MemoryAgent, VerifierAgent, SecurityAgent,
    ):
        reg.register(cls())
    return reg
