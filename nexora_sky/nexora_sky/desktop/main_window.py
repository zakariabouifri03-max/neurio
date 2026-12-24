"""NEXORA SKY main window (premium dark desktop UI, PySide6).

Layout (per spec):
  - Top bar: product name, model status, system status, settings.
  - Left sidebar: Chat / Tasks / Agents / Skills / Memory / Models / Settings.
  - Center: command input + conversation history + live task plan.
  - Right panel: agent activity, current step, screenshot preview, resources.
  - Bottom controls: Execute / Pause / Resume / STOP.

The UI subscribes to the shared EventBus and updates via thread-safe signals.
Commands run in a worker thread so the interface never blocks.
"""
from __future__ import annotations

import os
import sys
from typing import Optional

from PySide6.QtWidgets import (
    QMainWindow, QWidget, QHBoxLayout, QVBoxLayout, QSplitter, QLabel,
    QLineEdit, QPushButton, QTextEdit, QListWidget, QListWidgetItem,
    QStackedWidget, QFrame, QMessageBox, QApplication,
)
from PySide6.QtCore import Qt, QThread, Signal, QObject, QSize, QTimer
from PySide6.QtGui import QFont, QPixmap, QPalette, QColor

from ..core.context import RuntimeContext
from ..core.events import EventType
from ..orchestrator.orchestrator import Orchestrator
from .widgets.chat_panel import ChatPanel
from .widgets.task_panel import TaskPanel
from .widgets.monitor_panel import MonitorPanel


# ---- thread-safe bridge from the bus to the GUI ----
class _Bridge(QObject):
    log = Signal(str)
    step = Signal(str)
    resource = Signal(str)
    screenshot = Signal(str)
    status = Signal(str)
    complete = Signal(str)


class _Worker(QThread):
    def __init__(self, ctx: RuntimeContext, orch: Orchestrator, goal: str, parent=None) -> None:
        super().__init__(parent)
        self.ctx = ctx
        self.goal = goal
        self.orch = orch  # shared instance so pause/resume/cancel reach the running task

    def run(self) -> None:
        try:
            self.orch.execute_goal(self.goal)
        except Exception as exc:  # surface but don't crash the thread
            self.ctx.bus.emit_simple(EventType.ERROR, "orchestrator", error=str(exc))


class MainWindow(QMainWindow):
    def __init__(self, ctx: RuntimeContext) -> None:
        super().__init__()
        self.ctx = ctx
        self.orch: Optional[Orchestrator] = None
        self.worker: Optional[_Worker] = None
        self._bridge = _Bridge()
        self._wire_bus()
        self._build_ui()
        self._refresh_sidebar_data()
        self._set_status("Ready")
        # Sample CPU/RAM every second; sample() publishes RESOURCE events to the bus.
        self._res_timer = QTimer(self)
        self._res_timer.timeout.connect(self._tick_resources)
        self._res_timer.start(1000)

    def _tick_resources(self) -> None:
        if self.ctx.monitor is not None:
            self.ctx.monitor.sample()

    # ---------------- bus wiring ----------------
    def _wire_bus(self) -> None:
        b = self._bridge
        b.log.connect(lambda s: self.monitor.append_log(s))
        b.step.connect(lambda s: self.monitor.set_step(s))
        b.resource.connect(lambda s: self.monitor.set_resource(s))
        b.screenshot.connect(lambda p: self.monitor.show_screenshot(p))
        b.status.connect(self._set_status)
        b.complete.connect(lambda s: self._on_complete(s))

        bus = self.ctx.bus
        bus.subscribe(EventType.LOG, lambda e: b.log.emit(
            f"[{e.payload.get('level','INFO')}] {e.payload.get('message','')}"))
        bus.subscribe(EventType.STEP_START, lambda e: b.step.emit(
            f"▶ {e.payload.get('agent')}: {e.payload.get('tool')}"))
        bus.subscribe(EventType.ACTION_VERIFIED, lambda e: b.step.emit(
            f"✓ verified step {e.payload.get('step_id')}"))
        bus.subscribe(EventType.ERROR, lambda e: b.log.emit(
            f"[ERROR] {e.payload.get('error','')}"))
        bus.subscribe(EventType.RESOURCE, lambda e: b.resource.emit(
            f"CPU {e.payload.get('cpu_percent',0):.0f}% · RAM "
            f"{e.payload.get('memory_used_mb',0)}/{e.payload.get('memory_total_mb',0)} MB"))
        bus.subscribe(EventType.SCREENSHOT, lambda e: b.screenshot.emit(
            e.payload.get("path", "")))
        bus.subscribe(EventType.TASK_STATUS, lambda e: b.status.emit(
            e.payload.get("status", "")))
        bus.subscribe(EventType.COMPLETE, lambda e: b.complete.emit(
            "success" if e.payload.get("success") else "failed"))

    # ---------------- UI build ----------------
    def _build_ui(self) -> None:
        self.setStyleSheet(self._dark_stylesheet())

        root = QWidget()
        self.setCentralWidget(root)
        outer = QVBoxLayout(root)
        outer.setContentsMargins(0, 0, 0, 0)

        # top bar
        top = QFrame()
        top.setObjectName("topbar")
        top.setFixedHeight(46)
        tl = QHBoxLayout(top)
        tl.setContentsMargins(12, 4, 12, 4)
        title = QLabel("NEXORA SKY")
        title.setObjectName("title")
        self.model_status = QLabel("Model: offline fallback")
        self.sys_status = QLabel("System: local")
        self.settings_btn = QPushButton("⚙")
        self.settings_btn.setFixedWidth(34)
        self.settings_btn.clicked.connect(self._on_settings)
        tl.addWidget(title)
        tl.addStretch(1)
        tl.addWidget(self.model_status)
        tl.addWidget(self.sys_status)
        tl.addWidget(self.settings_btn)
        outer.addWidget(top)

        # main splitter
        split = QSplitter(Qt.Horizontal)

        # sidebar
        side = QWidget()
        sl = QVBoxLayout(side)
        self.nav = QListWidget()
        self.nav.setFixedWidth(170)
        for name in ["Chat", "Tasks", "Agents", "Skills", "Memory", "Models", "Settings"]:
            self.nav.addItem(QListWidgetItem(name))
        self.nav.currentRowChanged.connect(self._switch_page)
        sl.addWidget(self.nav)

        # center stacked
        self.stack = QStackedWidget()
        self.chat = ChatPanel(self._on_execute, self._on_pause, self._on_resume, self._on_stop)
        self.tasks = TaskPanel()
        self.agents = QTextEdit()
        self.skills = QTextEdit()
        self.memory = QTextEdit()
        self.models = QTextEdit()
        self.settings = QTextEdit()
        for w in (self.agents, self.skills, self.memory, self.models, self.settings):
            w.setReadOnly(True)
        for w in (self.chat, self.tasks, self.agents, self.skills,
                  self.memory, self.models, self.settings):
            self.stack.addWidget(w)

        # right monitor
        self.monitor = MonitorPanel()

        split.addWidget(side)
        split.addWidget(self.stack)
        split.addWidget(self.monitor)
        split.setStretchFactor(0, 0)
        split.setStretchFactor(1, 3)
        split.setStretchFactor(2, 1)
        outer.addWidget(split, 1)

        self.nav.setCurrentRow(0)

    def _switch_page(self, idx: int) -> None:
        self.stack.setCurrentIndex(idx)
        if idx == 5:  # Models
            self._refresh_models()

    # ---------------- actions ----------------
    def _on_execute(self, goal: str) -> None:
        if not goal.strip():
            return
        self.chat.append_user(goal)
        self.orch = Orchestrator(self.ctx)  # one orchestrator per task, shared with the worker
        self.worker = _Worker(self.ctx, self.orch, goal)
        self.worker.start()
        self._set_status("Running")

    def _on_pause(self) -> None:
        if self.orch:
            self.orch.pause()
            self._set_status("Paused")

    def _on_resume(self) -> None:
        if self.orch:
            self.orch.resume()
            self._set_status("Running")

    def _on_stop(self) -> None:
        if self.orch:
            self.orch.cancel()
            self._set_status("Stopped")

    def _on_complete(self, outcome: str) -> None:
        self.chat.append_system(f"Task {outcome}.")
        self._set_status("Ready")

    def _on_settings(self) -> None:
        from ..core.config import config_path
        QMessageBox.information(self, "NEXORA SKY",
                                "Settings are stored locally in:\n" + config_path(self.ctx.config.profile_dir) +
                                "\n\nEdit require_confirmation, models_dir, and "
                                "auto_load_max_billions there.")

    # ---------------- data refresh ----------------
    def _refresh_sidebar_data(self) -> None:
        self.agents.setText(
            "AGENTS (multi-agent local AI):\n"
            "  • Core — coordinator\n  • Planner — NL → tasks\n"
            "  • Vision — screen understanding\n  • Computer — mouse/keyboard\n"
            "  • Browser — web automation\n  • Coder — code & terminal\n"
            "  • Reasoner — failure diagnosis\n  • Memory — persistent store\n"
            "  • Verifier — evidence checks\n  • Security — permission gate"
        )
        reg = getattr(self.ctx, "skills", None)
        if reg is not None:
            names = "\n".join(f"  • {s.name} ({s.id})" for s in reg.list())
            self.skills.setText("SKILLS:\n" + (names or "  (none)"))
        mem = getattr(self.ctx, "memory", None)
        if mem is not None:
            self.memory.setText(
                "MEMORY (SQLite, local):\n  • workflows, preferences, errors, history\n"
                "  Path: " + getattr(mem, "db_path", "n/a")
            )

    def _refresh_models(self) -> None:
        mm = self.ctx.models
        if mm is None:
            self.models.setText("Model manager unavailable.")
            return
        lines = ["LOCAL MODELS (no external API):", ""]
        for m in mm.list_models():
            note = m["notes"] or ("available" if m["available"] else "unavailable")
            lines.append(
                f"  • {m['name']}  [{m['format']}]  "
                f"roles={','.join(m['roles'])}  {note}"
            )
        self.models.setText("\n".join(lines))

    def _set_status(self, text: str) -> None:
        self.sys_status.setText(f"Status: {text}")
        if self.ctx.models is not None:
            loaded = list(getattr(self.ctx.models, "_backends", {}).keys())
            self.model_status.setText(
                "Model: " + (",".join(loaded) if loaded else "offline fallback"))

    # ---------------- styling ----------------
    def _dark_stylesheet(self) -> str:
        return """
        QMainWindow, QWidget { background:#0f1117; color:#e6e6e6; font-family:'Segoe UI',sans-serif; }
        #topbar { background:#161a23; border-bottom:1px solid #232a36; }
        #title { font-size:16px; font-weight:700; color:#5ad1ff; }
        QListWidget { background:#12151d; border:1px solid #232a36; }
        QListWidget::item:selected { background:#1f6feb; color:#fff; }
        QTextEdit, QLineEdit { background:#0c0e14; border:1px solid #232a36;
            border-radius:6px; padding:8px; }
        QPushButton { background:#1f6feb; color:#fff; border:none;
            border-radius:6px; padding:8px 14px; font-weight:600; }
        QPushButton:hover { background:#388bfd; }
        QPushButton:disabled { background:#2a2f3a; color:#777; }
        QLabel#title { color:#5ad1ff; }
        """
