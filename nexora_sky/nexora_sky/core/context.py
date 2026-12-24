"""RuntimeContext: the shared object passed to every agent.

This is the concrete form of the spec's "shared structured task protocol".
It bundles configuration, the event bus, and live service instances
(models, memory, computer control, perception, security, skills, monitor).
Typed loosely (Any) to avoid import cycles between agents and services.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Optional, Dict

from .config import Config
from .events import EventBus


@dataclass
class RuntimeContext:
    config: Config
    bus: EventBus
    logger: Any = None
    models: Any = None
    memory: Any = None
    computer: Any = None
    perception: Any = None
    security: Any = None
    skills: Any = None
    monitor: Any = None
    workdir: str = "."
    meta: Dict[str, Any] = field(default_factory=dict)

    def log(self, level: str, msg: str, agent: str = "system") -> None:
        if self.logger is not None:
            getattr(self.logger, level.lower(), self.logger.info)(msg)
        if self.bus is not None:
            self.bus.emit_simple(__import__("nexora_sky.core.events", fromlist=["EventType"]).EventType.LOG,
                                 source=agent, level=level.upper(), message=msg)
