"""Main window: sidebar navigation, page stack, status bar and global dialogs."""
from __future__ import annotations

import sys

from PySide6.QtCore import QEasingCurve, QPropertyAnimation, QSize, Qt
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (QGraphicsOpacityEffect, QHBoxLayout, QLabel, QMainWindow, QMessageBox,
                               QStackedWidget, QToolButton, QVBoxLayout, QWidget)

from hyperdownload import __version__
from hyperdownload.config import APP_NAME
from hyperdownload.models import Status
from hyperdownload.ui.icons import icon, logo_pixmap
from hyperdownload.ui.pages.add_page import AddPage
from hyperdownload.ui.pages.dashboard import DashboardPage
from hyperdownload.ui.notifier import Notifier
from hyperdownload.ui.pages.about import AboutPage
from hyperdownload.ui.pages.history_page import HistoryPage
from hyperdownload.ui.pages.performance import PerformancePage
from hyperdownload.ui.pages.settings_page import SettingsPage
from hyperdownload.ui.pages.transfers import ActivePage, CompletedPage
from hyperdownload.ui.theme import COLORS
from hyperdownload.util import fmt_speed

NAV = [
    ("dashboard", "Dashboard", "dashboard"),
    ("add", "Add Download", "add"),
    ("active", "Active Downloads", "active"),
    ("completed", "Completed", "completed"),
    ("history", "Download History", "history"),
    ("performance", "Performance", "cpu"),
    ("settings", "Settings", "settings"),
    ("about", "About", "shield"),
]


class MainWindow(QMainWindow):
    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller
        self.setWindowTitle(f"{APP_NAME} {__version__}")
        self.setWindowIcon(QIcon(logo_pixmap(64)))
        self.resize(1320, 840)
        self.setMinimumSize(1080, 700)
        self.setAcceptDrops(True)

        root = QWidget()
        root.setObjectName("root")
        layout = QHBoxLayout(root)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(self._build_sidebar())

        self.stack = QStackedWidget()
        self.stack.setObjectName("pageHost")
        self.pages: dict[str, QWidget] = {
            "dashboard": DashboardPage(controller),
            "add": AddPage(controller),
            "active": ActivePage(controller),
            "completed": CompletedPage(controller),
            "history": HistoryPage(controller),
            "performance": PerformancePage(controller),
            "settings": SettingsPage(controller),
            "about": AboutPage(),
        }
        for page in self.pages.values():
            self.stack.addWidget(page)
        self.pages["dashboard"].navigate.connect(self.go)
        layout.addWidget(self.stack, 1)
        self.setCentralWidget(root)

        self.speed_label = QLabel("0.00 MB/s")
        self.speed_label.setStyleSheet(f"color: {COLORS['accent_hi']}; font-weight: 600;")
        self.status_hint = QLabel("Ready")
        self.statusBar().addPermanentWidget(self.status_hint)
        self.statusBar().addPermanentWidget(self.speed_label)
        self.statusBar().showMessage("Ready", 3000)

        self.notifier = Notifier(self, self.windowIcon(), lambda: controller.settings.notifications)
        controller.finished_notice.connect(self._notify)
        controller.message.connect(self._show_message)
        controller.conflict.connect(self._ask_conflict)
        controller.stats.connect(self._on_stats)
        controller.changed.connect(self._update_counts)
        self._update_counts()
        self.go("dashboard", animate=False)

    # ------------------------------------------------------------ building
    def _build_sidebar(self) -> QWidget:
        side = QWidget()
        side.setObjectName("sidebar")
        side.setFixedWidth(256)
        col = QVBoxLayout(side)
        col.setContentsMargins(16, 22, 16, 18)
        col.setSpacing(4)

        brand = QHBoxLayout()
        mark = QLabel()
        mark.setPixmap(logo_pixmap(38))
        names = QVBoxLayout()
        names.setSpacing(0)
        title = QLabel("HyperDownload")
        title.setObjectName("brand")
        edition = QLabel("PRO edition")
        edition.setObjectName("hint")
        names.addWidget(title)
        names.addWidget(edition)
        brand.addWidget(mark)
        brand.addSpacing(8)
        brand.addLayout(names)
        brand.addStretch(1)
        col.addLayout(brand)
        col.addSpacing(26)

        self._nav_buttons: dict[str, QToolButton] = {}
        for key, label, icon_name in NAV:
            button = QToolButton()
            button.setObjectName("nav")
            button.setCheckable(True)
            button.setAutoExclusive(True)
            button.setText(label)
            button.setIcon(icon(icon_name, COLORS["muted"], 20))
            button.setIconSize(QSize(20, 20))
            button.setToolButtonStyle(Qt.ToolButtonTextBesideIcon)
            button.setCursor(Qt.PointingHandCursor)
            button.setMinimumHeight(42)
            button.clicked.connect(lambda _checked=False, k=key: self.go(k))
            self._nav_buttons[key] = button
            col.addWidget(button)
        col.addStretch(1)

        footer = QLabel()
        footer.setObjectName("hint")
        footer.setWordWrap(True)
        footer.setText("Parallel downloads respect server limits. Your connection and the server set the real maximum.")
        col.addWidget(footer)
        return side

    # ---------------------------------------------------------- navigation
    def go(self, key: str, animate: bool = True) -> None:
        page = self.pages.get(key)
        if page is None:
            return
        self._nav_buttons[key].setChecked(True)
        if self.stack.currentWidget() is page:
            return
        self.stack.setCurrentWidget(page)
        if animate:
            effect = QGraphicsOpacityEffect(page)
            page.setGraphicsEffect(effect)
            anim = QPropertyAnimation(effect, b"opacity", page)
            anim.setDuration(220)
            anim.setStartValue(0.0)
            anim.setEndValue(1.0)
            anim.setEasingCurve(QEasingCurve.OutCubic)
            anim.finished.connect(lambda: page.setGraphicsEffect(None))
            anim.start()
        if key == "add":
            self.pages["add"].urls.setFocus()

    def _update_counts(self) -> None:
        active = sum(1 for d in self.controller.all() if d.status != Status.COMPLETED)
        done = sum(1 for d in self.controller.all() if d.status == Status.COMPLETED)
        labels = dict((k, l) for k, l, _ in NAV)
        self._nav_buttons["active"].setText(f"{labels['active']}  ({active})" if active else labels["active"])
        self._nav_buttons["completed"].setText(f"{labels['completed']}  ({done})" if done else labels["completed"])
        running = self.controller.count_running()
        self.status_hint.setText(f"{running} running · {self.controller.count_queued()} queued")

    def _on_stats(self, stats: dict) -> None:
        self.speed_label.setText(f"↓ {fmt_speed(stats['speed'])}")

    def _notify(self, title: str, text: str, error: bool) -> None:
        self.notifier.notify(title, text, error)

    def _show_message(self, level: str, text: str) -> None:
        self.statusBar().showMessage(text, 8000 if level != "error" else 15000)

    # ----------------------------------------------------- global dialogs
    def _ask_conflict(self, rid: int) -> None:
        rec = self.controller.get(rid)
        if rec is None:
            return
        name = rec.filename or "the file"
        folder = rec.dest_dir
        while True:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Warning)
            box.setWindowTitle("File already exists")
            box.setText(f"\u201c{name}\u201d already exists in:\n{folder}")
            box.setInformativeText(
                "Overwrite replaces the existing file (you will be asked to confirm). "
                "Keep both saves this download under a new name. Cancel stops this download "
                "and leaves every file untouched.")
            overwrite = box.addButton("Overwrite…", QMessageBox.DestructiveRole)
            keep = box.addButton("Keep both", QMessageBox.AcceptRole)
            cancel = box.addButton("Cancel download", QMessageBox.RejectRole)
            box.setDefaultButton(keep)
            box.exec()
            clicked = box.clickedButton()
            if clicked is overwrite:
                confirm = QMessageBox(self)
                confirm.setIcon(QMessageBox.Warning)
                confirm.setWindowTitle("Confirm overwrite")
                confirm.setText(f"Permanently replace \u201c{name}\u201d? The old file cannot be recovered.")
                yes = confirm.addButton("Replace file", QMessageBox.DestructiveRole)
                confirm.addButton("Go back", QMessageBox.RejectRole)
                confirm.setDefaultButton(QMessageBox.NoButton)
                confirm.exec()
                if confirm.clickedButton() is yes:
                    self.controller.resolve_conflict(rid, "overwrite")
                    return
                continue
            if clicked is keep:
                self.controller.resolve_conflict(rid, "rename")
            else:
                self.controller.resolve_conflict(rid, "cancel")
            return

    # ---------------------------------------------------------- drag drop
    def dragEnterEvent(self, event):  # noqa: N802 - Qt naming
        mime = event.mimeData()
        if mime.hasUrls() or mime.hasText():
            event.acceptProposedAction()

    def dropEvent(self, event):  # noqa: N802
        mime = event.mimeData()
        text = ""
        if mime.hasUrls():
            text = mime.urls()[0].toString()
        elif mime.hasText():
            text = mime.text().strip()
        if text:
            self.pages["add"].set_url(text)
            self.go("add")
        event.acceptProposedAction()

    # ------------------------------------------------------------ closing
    def closeEvent(self, event):  # noqa: N802
        busy = [d for d in self.controller.all()
                if d.status in (Status.DOWNLOADING, Status.PROBING, Status.WAITING, Status.VERIFYING)]
        if busy:
            box = QMessageBox(self)
            box.setIcon(QMessageBox.Question)
            box.setWindowTitle("Exit HyperDownload Pro")
            box.setText(f"{len(busy)} download(s) are in progress.")
            box.setInformativeText("They will be paused and saved, and you can resume them the next time "
                                   "you open the application.")
            exit_btn = box.addButton("Pause and exit", QMessageBox.AcceptRole)
            box.addButton("Keep running", QMessageBox.RejectRole)
            box.exec()
            if box.clickedButton() is not exit_btn:
                event.ignore()
                return
        self.controller.shutdown()
        event.accept()


def apply_dark_title_bar(window: QWidget) -> None:
    """Ask Windows 10/11 for a dark non-client area. No effect on other platforms."""
    if sys.platform != "win32":
        return
    try:
        import ctypes
        hwnd = int(window.winId())
        value = ctypes.c_int(1)
        for attribute in (20, 19):  # DWMWA_USE_IMMERSIVE_DARK_MODE (newer, then older builds)
            if ctypes.windll.dwmapi.DwmSetWindowAttribute(hwnd, attribute, ctypes.byref(value),
                                                          ctypes.sizeof(value)) == 0:
                break
    except Exception:  # noqa: BLE001 - cosmetic only
        pass
