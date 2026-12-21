"""BanBan main window: sidebar + workspace + right panel + bottom bar.

Layout (spec §11):
  LEFT   navigation (New Task, AI Chat, Computer Use, Browser, Coding
         Agent, Projects, Task History, Settings)
  CENTER conversation, plan, logs, live screenshot, approvals
  RIGHT  active tools, current task, progress, computer status
  BOTTOM command input, attach, Stop, Send
"""
from __future__ import annotations

import logging
from pathlib import Path

from PySide6.QtCore import Qt, QTimer, Signal
from PySide6.QtGui import QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QDoubleSpinBox, QFileDialog, QHBoxLayout,
    QHeaderView, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
    QPlainTextEdit, QProgressBar, QPushButton, QSpinBox, QStackedWidget,
    QTableWidget, QTableWidgetItem, QTextEdit, QVBoxLayout, QWidget,
)

from ..config import Settings
from ..models.registry import provider_catalog
from ..security import credentials
from ..security.permissions import PermissionManager
from .theme import QSS
from .worker import AgentWorker, ApprovalBridge, BusBridge

log = logging.getLogger("banban.ui")

NAV = ["＋  New Task", "💬  AI Chat", "🖥️  Computer Use", "🌐  Browser",
       "⌨️  Coding Agent", "📁  Projects", "🕘  Task History", "⚙️  Settings"]
# page indices in the stack
PAGE_WORKSPACE, PAGE_COMPUTER, PAGE_BROWSER, PAGE_CODING, PAGE_PROJECTS, PAGE_HISTORY, PAGE_SETTINGS = range(7)


class MainWindow(QMainWindow):
    def __init__(self, services, parent=None):
        super().__init__(parent)
        self.svc = services
        self.settings: Settings = services.settings
        self._worker: AgentWorker | None = None
        self._attachments: list[str] = []
        self._plan_total = 0
        self._plan_done = 0

        self.setWindowTitle("BanBan AI Agent")
        self.resize(1380, 860)
        self.setStyleSheet(QSS)

        # --- bridges (must exist before engine events flow) ---
        self.approval = ApprovalBridge()
        self.approval.ask_handler = self._show_approval_dialog
        self.approval.stop_event = services.stop
        services.permissions.confirm = self.approval.confirm
        self.bus_bridge = BusBridge(self)
        self.bus_bridge.attach(services.bus)
        self.bus_bridge.event.connect(self._on_bus_event)

        root = QWidget()
        root.setObjectName("root")
        self.setCentralWidget(root)
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        layout.addWidget(self._build_sidebar())
        center = QVBoxLayout()
        center.setContentsMargins(0, 0, 0, 0)
        center.setSpacing(0)
        self.stack = QStackedWidget()
        for page in (self._build_workspace_page(), self._build_computer_page(),
                     self._build_browser_page(), self._build_coding_page(),
                     self._build_projects_page(), self._build_history_page(),
                     self._build_settings_page()):
            self.stack.addWidget(page)
        center.addWidget(self.stack, 1)
        center.addWidget(self._build_bottom_bar())
        center_wrap = QWidget()
        center_wrap.setLayout(center)
        layout.addWidget(center_wrap, 1)
        layout.addWidget(self._build_right_panel())

        self._shot_timer = QTimer(self)
        self._shot_timer.timeout.connect(self._refresh_live_screenshot)
        self._shot_timer.start(4000)

        self._append_assistant(
            "Welcome to BanBan. I can work on your computer through verified steps: "
            "files, projects, browser research, terminal commands and desktop control.\n"
            f"Provider: {services.ctx.provider.info.display_name} · "
            f"Workspace: {services.workspace}\n"
            "Try: \"Create a Python project called demo\" or "
            "\"Research the best free video editing software and save a report\".")
        self._update_computer_status()

    # ================================================================ build
    def _build_sidebar(self) -> QWidget:
        w = QWidget(); w.setObjectName("sidebar"); w.setFixedWidth(216)
        lay = QVBoxLayout(w); lay.setContentsMargins(14, 16, 14, 12); lay.setSpacing(4)
        logo = QLabel("BanBan"); logo.setObjectName("logo")
        sub = QLabel("AI AGENT · WINDOWS"); sub.setObjectName("subtitle")
        lay.addWidget(logo); lay.addWidget(sub); lay.addSpacing(14)
        self.nav_buttons = []
        for i, label in enumerate(NAV):
            b = QPushButton(label); b.setObjectName("navbtn")
            b.setProperty("active", i == 0)
            b.clicked.connect(lambda _=False, idx=i: self._navigate(idx))
            lay.addWidget(b); self.nav_buttons.append(b)
        lay.addStretch(1)
        state = QLabel("● STOPPED" if self.svc.stop.is_stopped else "● READY")
        state.setObjectName("pill"); state.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.sidebar_state = state
        lay.addWidget(state)
        ver = QLabel("v1.0.0"); ver.setObjectName("muted")
        lay.addWidget(ver)
        return w

    def _build_workspace_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(10)
        title = QLabel("Task workspace"); title.setObjectName("h1")
        lay.addWidget(title)
        self.transcript = QTextEdit(); self.transcript.setReadOnly(True)
        self.transcript.setMinimumHeight(200)
        lay.addWidget(self.transcript, 3)

        row = QHBoxLayout()
        plan_box = QVBoxLayout()
        plan_box.addWidget(self._muted("EXECUTION PLAN"))
        self.plan_list = QListWidget(); self.plan_list.setMaximumHeight(150)
        plan_box.addWidget(self.plan_list)
        log_box = QVBoxLayout()
        log_box.addWidget(self._muted("LIVE LOG"))
        self.log_view = QPlainTextEdit(); self.log_view.setReadOnly(True)
        self.log_view.setMaximumHeight(150)
        log_box.addWidget(self.log_view)
        row.addLayout(plan_box, 1); row.addLayout(log_box, 1)
        lay.addLayout(row, 2)

        shot_box = QVBoxLayout()
        shot_box.addWidget(self._muted("LIVE COMPUTER VIEW"))
        self.shot_label = QLabel("No screenshot yet — press 📸 Screenshot or run a computer task.")
        self.shot_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.shot_label.setMinimumHeight(120)
        shot_box.addWidget(self.shot_label)
        lay.addLayout(shot_box, 2)
        return w

    def _build_computer_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(10)
        lay.addWidget(self._h1("Computer Use — live view"))
        info = QLabel("Screenshots and input go through the driver in Settings. "
                      "Dry-run mode records actions without touching your desktop. "
                      "Emergency Stop halts all input immediately.")
        info.setObjectName("muted"); info.setWordWrap(True)
        lay.addWidget(info)
        self.live_shot = QLabel("Loading screenshot…")
        self.live_shot.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.live_shot.setMinimumHeight(320)
        lay.addWidget(self.live_shot, 1)
        self.window_list = QPlainTextEdit(); self.window_list.setReadOnly(True)
        self.window_list.setMaximumHeight(140)
        lay.addWidget(self.window_list)
        btns = QHBoxLayout()
        b_shot = QPushButton("📸 Refresh screenshot"); b_shot.clicked.connect(self._refresh_live_screenshot)
        b_wins = QPushButton("🪟 List windows"); b_wins.clicked.connect(self._refresh_windows)
        b_stop = QPushButton("⛔ EMERGENCY STOP"); b_stop.setObjectName("danger")
        b_stop.clicked.connect(self._emergency_stop)
        btns.addWidget(b_shot); btns.addWidget(b_wins); btns.addWidget(b_stop)
        lay.addLayout(btns)
        return w

    def _build_browser_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(10)
        lay.addWidget(self._h1("Browser"))
        info = QLabel("DOM-based automation via Playwright (Chromium). "
                      "Requires: pip install playwright && python -m playwright install chromium")
        info.setObjectName("muted"); info.setWordWrap(True); lay.addWidget(info)
        row = QHBoxLayout()
        self.url_input = QLineEdit(); self.url_input.setPlaceholderText("https://example.com")
        b_open = QPushButton("Open & summarise", ); b_open.setObjectName("primary")
        b_open.clicked.connect(lambda: self._submit(f"Open {self.url_input.text().strip()}, read it and summarise it" if self.url_input.text().strip() else ""))
        row.addWidget(self.url_input, 1); row.addWidget(b_open)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.search_input = QLineEdit(); self.search_input.setPlaceholderText("Search the web for…")
        b_search = QPushButton("Research & save report"); b_search.setObjectName("primary")
        b_search.clicked.connect(lambda: self._submit(f"Research {self.search_input.text().strip()} and save a report" if self.search_input.text().strip() else ""))
        row2.addWidget(self.search_input, 1); row2.addWidget(b_search)
        lay.addLayout(row2)
        lay.addWidget(self._muted("Results appear in the Task workspace (New Task) and the report is saved to workspace/reports/."))
        lay.addStretch(1)
        return w

    def _build_coding_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(10)
        lay.addWidget(self._h1("Coding Agent"))
        info = QLabel(f"Isolated workspace: {self.svc.workspace} — projects are scaffolded there and "
                      "tests run in a confined terminal (no shell, timeout, approval for arbitrary commands).")
        info.setObjectName("muted"); info.setWordWrap(True); lay.addWidget(info)
        row = QHBoxLayout()
        self.proj_kind = QComboBox()
        self.proj_kind.addItems(["python", "website", "react", "nodejs", "android"])
        self.proj_name = QLineEdit(); self.proj_name.setPlaceholderText("Project name, e.g. my-shop")
        b_create = QPushButton("Create project"); b_create.setObjectName("primary")
        b_create.clicked.connect(lambda: self._submit(
            f"Create a {self.proj_kind.currentText()} project called {self.proj_name.text().strip()}"
            if self.proj_name.text().strip() else ""))
        row.addWidget(self.proj_kind); row.addWidget(self.proj_name, 1); row.addWidget(b_create)
        lay.addLayout(row)
        row2 = QHBoxLayout()
        self.test_path = QLineEdit(); self.test_path.setPlaceholderText("Project folder for tests (optional)")
        b_test = QPushButton("Run Python tests")
        b_test.clicked.connect(lambda: self._submit(f'Run the command "python -m pytest -q"'))
        row2.addWidget(self.test_path, 1); row2.addWidget(b_test)
        lay.addLayout(row2)
        self.code_log = QPlainTextEdit(); self.code_log.setReadOnly(True)
        lay.addWidget(self.code_log, 1)
        return w

    def _build_projects_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(10)
        lay.addWidget(self._h1("Projects"))
        self.projects_list = QListWidget()
        self.projects_list.itemDoubleClicked.connect(self._project_activated)
        lay.addWidget(self.projects_list, 1)
        b_refresh = QPushButton("↻ Refresh"); b_refresh.clicked.connect(self._refresh_projects)
        lay.addWidget(b_refresh)
        self._refresh_projects()
        return w

    def _build_history_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(10)
        lay.addWidget(self._h1("Task History & Memory"))
        self.history_table = QTableWidget(0, 3)
        self.history_table.setHorizontalHeaderLabels(["When", "Instruction", "State"])
        self.history_table.horizontalHeader().setSectionResizeMode(1, QHeaderView.ResizeMode.Stretch)
        lay.addWidget(self.history_table, 1)
        lay.addWidget(self._muted("MEMORY (select + Delete to erase)"))
        self.memory_list = QListWidget()
        lay.addWidget(self.memory_list, 1)
        btns = QHBoxLayout()
        b_refresh = QPushButton("↻ Refresh"); b_refresh.clicked.connect(self._refresh_history)
        b_delete = QPushButton("🗑 Delete selected memory"); b_delete.setObjectName("danger")
        b_delete.clicked.connect(self._delete_memory)
        btns.addWidget(b_refresh); btns.addWidget(b_delete)
        lay.addLayout(btns)
        return w

    def _build_settings_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w); lay.setContentsMargins(18, 14, 18, 12); lay.setSpacing(8)
        lay.addWidget(self._h1("Settings"))
        s = self.settings
        form = QVBoxLayout(); form.setSpacing(8)

        self.set_provider = QComboBox()
        for p in provider_catalog():
            self.set_provider.addItem(p["display_name"], p["name"])
        idx = self.set_provider.findData(s.provider)
        if idx >= 0: self.set_provider.setCurrentIndex(idx)
        form.addLayout(self._row("AI provider", self.set_provider))

        self.set_base_url = QLineEdit(s.provider_base_url)
        form.addLayout(self._row("Cloud base URL", self.set_base_url))
        self.set_model = QLineEdit(s.provider_model)
        form.addLayout(self._row("Cloud model", self.set_model))
        self.set_vision = QLineEdit(s.provider_vision_model)
        form.addLayout(self._row("Vision model (opt.)", self.set_vision))

        self.set_ollama_url = QLineEdit(s.ollama_base_url)
        form.addLayout(self._row("Ollama URL", self.set_ollama_url))
        self.set_ollama_model = QLineEdit(s.ollama_model)
        form.addLayout(self._row("Ollama model", self.set_ollama_model))

        keyrow = QHBoxLayout()
        self.set_api_key = QLineEdit(); self.set_api_key.setEchoMode(QLineEdit.EchoMode.Password)
        self.set_api_key.setPlaceholderText("API key — stored in Windows Credential Manager, never in a file")
        b_key = QPushButton("Save key to credential store"); b_key.clicked.connect(self._save_api_key)
        keyrow.addWidget(self.set_api_key, 1); keyrow.addWidget(b_key)
        form.addLayout(keyrow)

        self.set_temperature = QDoubleSpinBox(); self.set_temperature.setRange(0, 2); self.set_temperature.setSingleStep(0.1)
        self.set_temperature.setValue(s.temperature)
        form.addLayout(self._row("Temperature", self.set_temperature))

        self.chk_computer = QCheckBox("Allow computer control (mouse/keyboard/screenshots)")
        self.chk_computer.setChecked(s.computer_control_enabled)
        self.chk_dryrun = QCheckBox("Dry-run computer input (record only — safe for testing)")
        self.chk_dryrun.setChecked(s.computer_dry_run)
        self.chk_browser = QCheckBox("Enable browser automation"); self.chk_browser.setChecked(s.browser_enabled)
        self.chk_headless = QCheckBox("Browser headless"); self.chk_headless.setChecked(s.browser_headless)
        self.chk_terminal = QCheckBox("Allow workspace terminal"); self.chk_terminal.setChecked(s.allow_terminal)
        self.chk_confirm = QCheckBox("Ask before sensitive operations (delete, send, run commands…)")
        self.chk_confirm.setChecked(s.require_confirmation_for_sensitive)
        for c in (self.chk_computer, self.chk_dryrun, self.chk_browser, self.chk_headless,
                  self.chk_terminal, self.chk_confirm):
            form.addWidget(c)

        self.set_max_steps = QSpinBox(); self.set_max_steps.setRange(1, 200); self.set_max_steps.setValue(s.max_steps_per_task)
        form.addLayout(self._row("Max steps per task", self.set_max_steps))
        self.set_retries = QSpinBox(); self.set_retries.setRange(0, 5); self.set_retries.setValue(s.step_retries)
        form.addLayout(self._row("Retries per step", self.set_retries))
        self.set_shot_width = QSpinBox(); self.set_shot_width.setRange(480, 3840); self.set_shot_width.setValue(s.screenshot_max_width)
        form.addLayout(self._row("Screenshot max width", self.set_shot_width))

        lay.addLayout(form)
        btns = QHBoxLayout()
        b_save = QPushButton("💾 Save settings"); b_save.setObjectName("primary"); b_save.clicked.connect(self._save_settings)
        b_test = QPushButton("🔌 Test provider connection"); b_test.clicked.connect(self._test_provider)
        btns.addWidget(b_save); btns.addWidget(b_test); btns.addStretch(1)
        lay.addLayout(btns)
        self.settings_status = QLabel(""); self.settings_status.setObjectName("muted"); self.settings_status.setWordWrap(True)
        lay.addWidget(self.settings_status)
        lay.addStretch(1)
        return w

    def _build_right_panel(self) -> QWidget:
        w = QWidget(); w.setObjectName("rightpanel"); w.setFixedWidth(248)
        lay = QVBoxLayout(w); lay.setContentsMargins(14, 16, 14, 12); lay.setSpacing(8)
        lay.addWidget(self._muted("CURRENT TASK"))
        self.state_pill = QLabel("IDLE"); self.state_pill.setObjectName("pill")
        lay.addWidget(self.state_pill)
        self.current_task = QLabel("No task running"); self.current_task.setObjectName("muted")
        self.current_task.setWordWrap(True); lay.addWidget(self.current_task)
        self.progress = QProgressBar(); self.progress.setRange(0, 100); self.progress.setValue(0)
        lay.addWidget(self.progress)
        lay.addWidget(self._muted("ACTIVE TOOLS"))
        self.tools_list = QListWidget(); self.tools_list.setMaximumHeight(170)
        lay.addWidget(self.tools_list)
        lay.addWidget(self._muted("COMPUTER STATUS"))
        self.computer_status = QLabel("—"); self.computer_status.setObjectName("muted")
        self.computer_status.setWordWrap(True); lay.addWidget(self.computer_status)
        b_shot = QPushButton("📸 Screenshot"); b_shot.clicked.connect(lambda: self._submit("Take a screenshot"))
        b_pause = QPushButton("⏸ Pause / ▶ Resume"); b_pause.clicked.connect(self._toggle_pause)
        b_stop = QPushButton("⏹ Stop task"); b_stop.setObjectName("danger"); b_stop.clicked.connect(self._emergency_stop)
        lay.addWidget(b_shot); lay.addWidget(b_pause); lay.addWidget(b_stop)
        lay.addStretch(1)
        return w

    def _build_bottom_bar(self) -> QWidget:
        w = QWidget(); w.setObjectName("bottombar")
        lay = QHBoxLayout(w); lay.setContentsMargins(14, 10, 14, 10); lay.setSpacing(8)
        b_attach = QPushButton("📎"); b_attach.setToolTip("Attach a file (path is added to your instruction)")
        b_attach.clicked.connect(self._attach_file)
        self.input = QLineEdit()
        self.input.setPlaceholderText("Tell BanBan what to do…  e.g. Create a report about EVs and save it to my workspace")
        self.input.returnPressed.connect(self._send_from_input)
        b_stop = QPushButton("⏹ Stop"); b_stop.setObjectName("danger"); b_stop.clicked.connect(self._emergency_stop)
        b_send = QPushButton("Send ➤"); b_send.setObjectName("primary"); b_send.clicked.connect(self._send_from_input)
        lay.addWidget(b_attach); lay.addWidget(self.input, 1); lay.addWidget(b_stop); lay.addWidget(b_send)
        self._send_btn = b_send
        return w

    # ================================================================ helpers
    def _h1(self, text): lbl = QLabel(text); lbl.setObjectName("h1"); return lbl
    def _muted(self, text): lbl = QLabel(text); lbl.setObjectName("muted"); return lbl

    def _row(self, label, widget):
        lay = QHBoxLayout()
        l = QLabel(label); l.setFixedWidth(190)
        lay.addWidget(l); lay.addWidget(widget, 1)
        return lay

    def _navigate(self, idx: int) -> None:
        for i, b in enumerate(self.nav_buttons):
            b.setProperty("active", i == idx)
            b.style().unpolish(b); b.style().polish(b)
        mapping = {0: PAGE_WORKSPACE, 1: PAGE_WORKSPACE, 2: PAGE_COMPUTER, 3: PAGE_BROWSER,
                   4: PAGE_CODING, 5: PAGE_PROJECTS, 6: PAGE_HISTORY, 7: PAGE_SETTINGS}
        page = mapping.get(idx, PAGE_WORKSPACE)
        self.stack.setCurrentIndex(page)
        if idx == 0:
            self.input.setFocus()
        if page == PAGE_HISTORY:
            self._refresh_history()
        if page == PAGE_PROJECTS:
            self._refresh_projects()
        if page == PAGE_COMPUTER:
            self._refresh_live_screenshot(); self._refresh_windows()

    # ================================================================ actions
    def _attach_file(self):
        path, _ = QFileDialog.getOpenFileName(self, "Attach file")
        if path:
            self._attachments.append(path)
            self.input.setText((self.input.text() + " " if self.input.text() else "") + f"[attached file: {path}]")

    def _send_from_input(self):
        text = self.input.text().strip()
        if not text:
            return
        self.input.clear()
        self._submit(text)

    def _submit(self, instruction: str) -> None:
        instruction = (instruction or "").strip()
        if not instruction:
            return
        if self._worker is not None and self._worker.isRunning():
            self._append_assistant("⏳ A task is already running — press Stop if you want to cancel it first.")
            return
        self.stack.setCurrentIndex(PAGE_WORKSPACE)
        self._navigate(0)
        self._append_user(instruction)
        self.current_task.setText(instruction[:120])
        self.progress.setValue(0)
        self.plan_list.clear(); self.tools_list.clear()
        self._plan_total = 0; self._plan_done = 0
        self._send_btn.setEnabled(False)
        self._worker = AgentWorker(self.svc.engine, instruction, self)
        self._worker.finished_result.connect(self._on_task_finished)
        self._worker.failed.connect(self._on_task_failed)
        self._worker.start()

    def _toggle_pause(self):
        eng = self.svc.engine
        # engine exposes _paused flag via pause()/resume()
        if getattr(eng, "_paused", False):
            eng.resume(); self._append_assistant("▶ Resumed.")
        else:
            eng.pause(); self._append_assistant("⏸ Paused. Press Resume to continue.")

    def _emergency_stop(self):
        self.svc.stop.stop()
        try:
            self.svc.engine.resume()
        except Exception:
            pass
        self.sidebar_state.setText("⛔ STOPPED")
        self._append_assistant("⛔ Emergency stop activated — the agent will not perform further actions.")

    def _show_approval_dialog(self, title: str, description: str) -> bool:
        from PySide6.QtWidgets import QMessageBox as MB
        box = MB(self)
        box.setIcon(MB.Icon.Question)
        box.setWindowTitle(title)
        box.setText(description)
        box.setInformativeText("Allow this sensitive operation?")
        box.setStandardButtons(MB.StandardButton.Yes | MB.StandardButton.No)
        box.setDefaultButton(MB.StandardButton.No)
        return box.exec() == MB.StandardButton.Yes

    # ================================================================ events
    def _on_bus_event(self, etype: str, data: dict, task_id: str) -> None:
        if etype == "log":
            self.log_view.appendPlainText(str(data.get("message", "")))
        elif etype == "task.state":
            state = str(data.get("state", ""))
            self.state_pill.setText(state)
            self.sidebar_state.setText("⛔ STOPPED" if self.svc.stop.is_stopped else f"● {state}")
        elif etype == "plan.ready":
            plan = data.get("plan", [])
            self._plan_total = len(plan); self._plan_done = 0
            self.plan_list.clear()
            for s in plan:
                self.plan_list.addItem(f"○ {s.get('title','')}  [{s.get('tool','')}]")
            self._update_progress()
        elif etype == "step.started":
            step = data.get("step", {})
            self.tools_list.addItem(f"▶ {step.get('tool','')}")
            if self.tools_list.count() > 8:
                self.tools_list.takeItem(0)
        elif etype == "step.completed":
            self._plan_done += 1
            self._mark_plan_step(data.get("step", {}), done=True)
            self._update_progress()
        elif etype == "step.failed":
            self._mark_plan_step(data.get("step", {}), done=False)
        elif etype == "approval.requested":
            self._append_assistant("🔐 Approval needed — see the dialog.")
        elif etype == "screenshot":
            path = data.get("path")
            if path:
                self._show_screenshot(path)

    def _mark_plan_step(self, step: dict, done: bool) -> None:
        sid = step.get("id", "")
        for i in range(self.plan_list.count()):
            item = self.plan_list.item(i)
            if sid and sid in item.text():
                pass
        # simple: mark by order of completion using current row index tracking
        marker = "✓" if done else "✗"
        # find first unmarked row
        for i in range(self.plan_list.count()):
            t = self.plan_list.item(i).text()
            if t.startswith("○"):
                self.plan_list.item(i).setText(marker + t[1:])
                return

    def _update_progress(self):
        if self._plan_total:
            self.progress.setValue(int(self._plan_done * 100 / max(1, self._plan_total)))

    def _on_task_finished(self, result: dict) -> None:
        self._send_btn.setEnabled(True)
        self.state_pill.setText(str(result.get("state", "")))
        self._append_assistant(result.get("final_text", "") or "(no output)")
        if result.get("state") == "COMPLETED":
            self.progress.setValue(100)
        self._refresh_projects()
        self._update_computer_status()
        self._worker = None

    def _on_task_failed(self, message: str) -> None:
        self._send_btn.setEnabled(True)
        self.state_pill.setText("FAILED")
        self._append_assistant(f"❌ Task failed: {message}")
        self._worker = None

    # ================================================================ transcript
    def _append_user(self, text: str):
        self.transcript.append(f'<p style="color:#A78BFA"><b>You:</b> {self._esc(text)}</p>')

    def _append_assistant(self, text: str):
        html = self._esc(text).replace("\n", "<br>")
        self.transcript.append(f'<p style="color:#EDEDF2"><b>BanBan:</b><br>{html}</p>')
        from PySide6.QtGui import QTextCursor
        self.transcript.moveCursor(QTextCursor.MoveOperation.End)

    @staticmethod
    def _esc(text: str) -> str:
        return (str(text).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))

    # ================================================================ computer
    def _update_computer_status(self):
        drv = self.svc.driver
        size = None
        try:
            size = drv.screen_size()
        except Exception:
            pass
        self.computer_status.setText(
            f"Driver: {getattr(drv, 'name', '?')}"
            + (" (dry-run)" if getattr(drv, "dry_run", False) else "")
            + f"\nScreen: {size or 'unknown'}"
            + f"\nControl: {'on' if self.settings.computer_control_enabled else 'OFF'}"
            + f"\nWorkspace: {self.svc.workspace.name}/")

    def _refresh_live_screenshot(self):
        if self.stack.currentIndex() != PAGE_COMPUTER and not self._worker:
            # still keep workspace preview fresh occasionally is wasteful; only on computer page
            if self.stack.currentIndex() != PAGE_COMPUTER:
                return
        try:
            from ..computer.observation import take_screenshot
            shot = take_screenshot(max_width=self.settings.screenshot_max_width, save=False)
        except Exception as exc:
            self.live_shot.setText(f"Screenshot unavailable: {exc}")
            return
        from PySide6.QtGui import QImage
        img = QImage.fromData(shot["image_bytes"])
        pix = QPixmap.fromImage(img)
        if not pix.isNull():
            scaled = pix.scaled(self.live_shot.width() or 900, 420,
                                Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            self.live_shot.setPixmap(scaled)

    def _show_screenshot(self, path: str):
        pix = QPixmap(path)
        if not pix.isNull():
            scaled = pix.scaled(760, 300, Qt.AspectRatioMode.KeepAspectRatio,
                                Qt.TransformationMode.SmoothTransformation)
            self.shot_label.setPixmap(scaled)

    def _refresh_windows(self):
        try:
            from ..computer.observation import list_windows
            res = list_windows()
        except Exception as exc:
            self.window_list.setPlainText(f"Could not list windows: {exc}")
            return
        lines = [f"Backend: {res.get('backend')}  Count: {res.get('count')}"]
        if res.get("note"):
            lines.append(res["note"])
        for w in res.get("windows", [])[:40]:
            lines.append(f"• {w.get('title','')}  [{w.get('class','')}]")
        self.window_list.setPlainText("\n".join(lines))

    # ================================================================ projects/history
    def _refresh_projects(self):
        if not hasattr(self, "projects_list"):
            return
        self.projects_list.clear()
        ws = self.svc.workspace
        for p in sorted(ws.iterdir(), key=lambda x: x.name.lower()) if ws.is_dir() else []:
            if p.name in ("downloads",):
                continue
            kind = "📁" if p.is_dir() else "📄"
            self.projects_list.addItem(f"{kind} {p.name}")
            self.projects_list.item(self.projects_list.count() - 1).setData(Qt.ItemDataRole.UserRole, str(p))

    def _project_activated(self, item):
        path = item.data(Qt.ItemDataRole.UserRole)
        p = Path(path)
        if p.is_dir():
            self._submit(f"List files in {p.name}")

    def _refresh_history(self):
        if not hasattr(self, "history_table"):
            return
        tasks = self.svc.db.list_tasks(60)
        self.history_table.setRowCount(len(tasks))
        import datetime
        for r, t in enumerate(tasks):
            when = datetime.datetime.fromtimestamp(t["created_at"]).strftime("%d %b %H:%M")
            self.history_table.setItem(r, 0, QTableWidgetItem(when))
            self.history_table.setItem(r, 1, QTableWidgetItem(t["instruction"][:90]))
            self.history_table.setItem(r, 2, QTableWidgetItem(t["state"]))
        self.memory_list.clear()
        for m in self.svc.memory.list(limit=100):
            label = f"[{m['kind']}] {m['key']}: {m['content'][:80]}"
            item = self.memory_list.addItem(label)
            self.memory_list.item(item).setData(Qt.ItemDataRole.UserRole, m["id"])

    def _delete_memory(self):
        item = self.memory_list.currentItem()
        if not item:
            return
        mid = item.data(Qt.ItemDataRole.UserRole)
        if self.svc.memory.delete(mid):
            self.memory_list.takeItem(self.memory_list.row(item))
            self._append_assistant("Memory deleted.")

    # ================================================================ settings
    def _save_api_key(self):
        key = self.set_api_key.text().strip()
        if not key:
            self.settings_status.setText("Paste a key first.")
            return
        persisted = credentials.set_secret("openai-compatible", key)
        self.set_api_key.clear()
        self.settings_status.setText(
            "Key saved to Windows Credential Manager." if persisted else
            "Saved for this session only — no OS keyring was available (nothing written to disk).")

    def _save_settings(self):
        s = self.settings
        s.provider = self.set_provider.currentData() or "offline"
        s.provider_base_url = self.set_base_url.text().strip()
        s.provider_model = self.set_model.text().strip()
        s.provider_vision_model = self.set_vision.text().strip()
        s.ollama_base_url = self.set_ollama_url.text().strip()
        s.ollama_model = self.set_ollama_model.text().strip()
        s.temperature = float(self.set_temperature.value())
        s.computer_control_enabled = self.chk_computer.isChecked()
        s.computer_dry_run = self.chk_dryrun.isChecked()
        s.browser_enabled = self.chk_browser.isChecked()
        s.browser_headless = self.chk_headless.isChecked()
        s.allow_terminal = self.chk_terminal.isChecked()
        s.require_confirmation_for_sensitive = self.chk_confirm.isChecked()
        s.max_steps_per_task = int(self.set_max_steps.value())
        s.step_retries = int(self.set_retries.value())
        s.screenshot_max_width = int(self.set_shot_width.value())
        s.save()
        # live-apply
        from ..computer.driver import build_driver
        from ..models.registry import build_provider
        self.svc.ctx.provider = build_provider(s)
        self.svc.driver = build_driver(s, emergency_stop=self.svc.stop)
        self.svc.ctx.driver = self.svc.driver
        self.svc.browser.headless = s.browser_headless
        self.svc.permissions.require_confirmation = s.require_confirmation_for_sensitive
        self.settings_status.setText(f"Settings saved. Provider: {s.provider}. "
                                     "Restarting is not required for provider/model changes.")
        self._update_computer_status()
        self._append_assistant(f"Settings saved (provider: {s.provider}).")

    def _test_provider(self):
        self._save_settings()
        self.settings_status.setText("Testing connection…")
        from ..models.registry import build_provider
        provider = build_provider(self.settings)

        class _T(QThread):
            done = Signal(str)
            def run(self_inner):
                ok, msg = provider.test_connection()
                self_inner.done.emit(("✅ " if ok else "❌ ") + msg)
        self._test_thread = _T(self)
        self._test_thread.done.connect(self.settings_status.setText)
        self._test_thread.finished.connect(self._test_thread.deleteLater)
        self._test_thread.start()

    # ================================================================ close
    def closeEvent(self, event):
        self.svc.stop.stop()
        if self._worker is not None and self._worker.isRunning():
            self._worker.wait(3000)
        self.svc.close()
        super().closeEvent(event)
