"""NEXORA SKY agents package.

Each agent is a focused, real component. The orchestrator dispatches steps to
the agent named in ``step.agent`` (or one whose ``capabilities`` include the
tool). Agents communicate only through the shared RuntimeContext and the
EventBus - never by calling each other directly.
"""
from .base import Agent, AgentRegistry, make_default_registry  # noqa: F401
