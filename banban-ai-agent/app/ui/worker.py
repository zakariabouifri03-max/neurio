"""Bridge between the (Qt-free) engine and the UI thread.

- AgentWorker runs engine.run() on a QThread.
- Permission asks from the worker thread are forwarded to the main
  thread via a queued signal; the worker blocks on an Event until the
  user answers the dialog.
- Engine bus events are re-emitted as Qt signals (thread-safe).
"""
from __future__ import annotations

import threading

from PySide6.QtCore import QObject, QThread, Signal


class ApprovalBridge(QObject):
    ask = Signal(str, str)          # title, description -> main thread

    def __init__(self):
        super().__init__()
        self._event = threading.Event()
        self._answer = False
        self.ask.connect(self._on_main_thread_fallback)

    def _on_main_thread_fallback(self, title: str, description: str) -> None:
        # Replaced by MainWindow via `ask_handler`.
        if getattr(self, "ask_handler", None):
            self._answer = bool(self.ask_handler(title, description))
        self._event.set()

    def confirm(self, title: str, description: str) -> bool:
        """Called from the worker thread; blocks until the user decides."""
        self._event.clear()
        self.ask.emit(title, description)
        # safety: never block forever if UI vanished / emergency stop hit
        while not self._event.wait(timeout=0.25):
            if getattr(self, "stop_event", None) is not None and self.stop_event.is_stopped:
                return False
        return self._answer


class BusBridge(QObject):
    event = Signal(str, dict, str)   # type, data, task_id

    def attach(self, bus) -> None:
        bus.subscribe_all(lambda e: self.event.emit(e.type, e.data, e.task_id))


class AgentWorker(QThread):
    finished_result = Signal(object)   # TaskResult dict
    failed = Signal(str)

    def __init__(self, engine, instruction: str, parent=None):
        super().__init__(parent)
        self.engine = engine
        self.instruction = instruction

    def run(self):  # noqa: D102 - QThread entry
        try:
            result = self.engine.run(self.instruction)
            self.finished_result.emit(result.to_dict())
        except Exception as exc:  # engine guards internally; belt & braces
            self.failed.emit(f"{type(exc).__name__}: {exc}")
