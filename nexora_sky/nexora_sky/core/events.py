"""Lightweight synchronous event bus for agent <-> UI communication.

The bus is the single coordination channel required by the spec
("All agents must communicate through a shared structured task protocol").
Agents emit structured events; the desktop UI and monitoring subscribe.
"""
from __future__ import annotations

import enum
import time
import threading
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


class EventType(enum.Enum):
    LOG = "log"
    AGENT_START = "agent_start"
    AGENT_DONE = "agent_done"
    TASK_CREATED = "task_created"
    TASK_STATUS = "task_status"
    STEP_START = "step_start"
    STEP_DONE = "step_done"
    OBSERVATION = "observation"
    ACTION_REQUESTED = "action_requested"
    ACTION_EXECUTED = "action_executed"
    ACTION_VERIFIED = "action_verified"
    SCREENSHOT = "screenshot"
    RESOURCE = "resource"
    PERMISSION = "permission"
    ERROR = "error"
    COMPLETE = "complete"


@dataclass
class Event:
    type: EventType
    source: str
    payload: Dict[str, Any] = field(default_factory=dict)
    ts: float = field(default_factory=time.time)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "type": self.type.value,
            "source": self.source,
            "payload": self.payload,
            "ts": self.ts,
        }


Handler = Callable[[Event], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: Dict[EventType, List[Handler]] = {}
        self._all: List[Handler] = []
        self._lock = threading.RLock()

    def subscribe(self, event_type: EventType, handler: Handler) -> None:
        with self._lock:
            self._handlers.setdefault(event_type, []).append(handler)

    def subscribe_all(self, handler: Handler) -> None:
        with self._lock:
            self._all.append(handler)

    def unsubscribe(self, event_type: EventType, handler: Handler) -> None:
        with self._lock:
            handlers = self._handlers.get(event_type)
            if handlers and handler in handlers:
                handlers.remove(handler)

    def emit(self, event: Event) -> None:
        with self._lock:
            specific = list(self._handlers.get(event.type, ()))
            all_handlers = list(self._all)
        for h in specific:
            try:
                h(event)
            except Exception:  # handlers must never break the bus
                pass
        for h in all_handlers:
            try:
                h(event)
            except Exception:
                pass

    def emit_simple(self, etype: EventType, source: str, **payload: Any) -> None:
        self.emit(Event(type=etype, source=source, payload=payload))
