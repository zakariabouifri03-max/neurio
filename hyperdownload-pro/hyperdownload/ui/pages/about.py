"""About page: version, what the app does and does not do, and where its data lives."""
from __future__ import annotations

import sys

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import QHBoxLayout, QLabel, QPushButton, QVBoxLayout, QWidget

from hyperdownload.config import APP_NAME, APP_VERSION, data_dir
from hyperdownload.ui.icons import icon, logo_pixmap
from hyperdownload.ui.pages.base import PageBase, make_header
from hyperdownload.ui.theme import COLORS
from hyperdownload.ui.widgets import Card

FEATURES = [
    "Segmented downloads in 1 to 64 connections, using HTTP Range requests",
    "Only splits a file when the server confirms Range support; otherwise one connection",
    "Automatic network profiles (slow Wi-Fi, normal internet, high-speed fiber)",
    "Smart Boost raises or lowers connections based on measured speed",
    "Pause, resume across restarts, automatic retries with back-off",
    "SHA-256 verification, size checks, and no overwrite without your confirmation",
    "Queue with priorities, bandwidth limit shared by all downloads",
]

LIMITS = [
    "Speed is limited by your internet connection and by the server. The app cannot exceed either.",
    "Login-protected pages, paywalls and server-imposed limits are not bypassed.",
    "Downloaded files are never run automatically.",
]


class AboutPage(PageBase):
    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.add_header(make_header("About", "Version information, capabilities and limits."))

        hero = Card()
        row = QHBoxLayout(hero)
        row.setContentsMargins(24, 20, 24, 20)
        row.setSpacing(18)
        logo = QLabel()
        logo.setPixmap(logo_pixmap(64))
        text = QVBoxLayout()
        name = QLabel(APP_NAME)
        name.setStyleSheet(f"font-size: 20pt; font-weight: 700; color: {COLORS['text']};")
        version = QLabel(f"Version {APP_VERSION} · Windows 10 and 11 · Python {sys.version_info.major}."
                         f"{sys.version_info.minor} · PySide6 · aiohttp · SQLite")
        version.setObjectName("hint")
        version.setWordWrap(True)
        text.addWidget(name)
        text.addWidget(version)
        row.addWidget(logo, 0, Qt.AlignTop)
        row.addLayout(text, 1)
        self.body.addWidget(hero)

        for title, items, icon_name in (("Capabilities", FEATURES, "check"),
                                        ("Limits", LIMITS, "shield")):
            card = Card()
            layout = QVBoxLayout(card)
            layout.setContentsMargins(22, 18, 22, 18)
            layout.setSpacing(8)
            head = QLabel(title)
            head.setObjectName("sectionTitle")
            layout.addWidget(head)
            for item in items:
                line = QHBoxLayout()
                mark = QLabel()
                mark.setPixmap(icon(icon_name, COLORS["accent_hi"], 16).pixmap(16, 16))
                label = QLabel(item)
                label.setWordWrap(True)
                line.addWidget(mark, 0, Qt.AlignTop)
                line.addWidget(label, 1)
                layout.addLayout(line)
            self.body.addWidget(card)

        card = Card()
        layout = QVBoxLayout(card)
        layout.setContentsMargins(22, 18, 22, 18)
        layout.setSpacing(10)
        head = QLabel("Data and logs")
        head.setObjectName("sectionTitle")
        layout.addWidget(head)
        where = QLabel(f"Database and logs: {data_dir()}")
        where.setObjectName("hint")
        where.setWordWrap(True)
        where.setTextInteractionFlags(Qt.TextSelectableByMouse)
        layout.addWidget(where)
        buttons = QHBoxLayout()
        open_data = QPushButton("Open data folder")
        open_data.setIcon(icon("folder", COLORS["text"], 16))
        open_data.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        open_logs = QPushButton("Open log folder")
        open_logs.setIcon(icon("file", COLORS["text"], 16))
        open_logs.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir() / "logs"))))
        buttons.addWidget(open_data)
        buttons.addWidget(open_logs)
        buttons.addStretch(1)
        layout.addLayout(buttons)
        self.body.addWidget(card)
        self.body.addStretch(1)
