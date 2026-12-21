"""Tiny synchronous event bus.

The agent engine publishes events; the UI (and CLI) subscribe. The engine
itself never imports Qt, which keeps it unit-testable headless.
"""
from __future__ import annotations

import threading
from collections import defaultdict
from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass
class Event:
    type: str                      # e.g. "task.state", "step.started", "log", "approval.request"
    data: dict[str, Any] = field(default_factory=dict)
    task_id: str = ""


Handler = Callable[[Event], None]


class EventBus:
    def __init__(self) -> None:
        self._handlers: dict[str, list[Handler]] = defaultdict(list)
        self._lock = threading.Lock()

    def subscribe(self, event_type: str, handler: Handler) -> None:
        with self._lock:
            self._handlers[event_type].append(handler)

    def subscribe_all(self, handler: Handler) -> None:
        self.subscribe("*", handler)

    def publish(self, event: Event) -> None:
        with self._lock:
            handlers = list(self._handlers.get(event.type, [])) + list(self._handlers.get("*", []))
        for h in handlers:
            try:
                h(event)
            except Exception:  # a broken listener must never kill the agent
                pass
