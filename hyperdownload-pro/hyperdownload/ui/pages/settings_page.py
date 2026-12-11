"""Settings: folders, connection limits, bandwidth cap, reliability and application data."""
from __future__ import annotations

import os

from PySide6.QtCore import QUrl, Qt
from PySide6.QtGui import QDesktopServices
from PySide6.QtWidgets import (QCheckBox, QComboBox, QFileDialog, QFormLayout, QHBoxLayout, QLabel,
                               QLineEdit, QPushButton, QSpinBox, QWidget, QVBoxLayout)

from hyperdownload.config import (APP_NAME, APP_VERSION, MAX_CONNECTIONS_LIMIT, MAX_SIMULTANEOUS_LIMIT,
                                  SPLIT_CHOICES, Settings, data_dir)
from hyperdownload.ui.icons import icon
from hyperdownload.ui.pages.base import PageBase, make_header
from hyperdownload.ui.theme import COLORS
from hyperdownload.ui.widgets import Card


def _section(title: str, note: str = "") -> tuple[Card, QFormLayout]:
    card = Card()
    layout = QVBoxLayout(card)
    layout.setContentsMargins(22, 18, 22, 18)
    layout.setSpacing(12)
    head = QLabel(title)
    head.setObjectName("sectionTitle")
    layout.addWidget(head)
    if note:
        hint = QLabel(note)
        hint.setObjectName("hint")
        hint.setWordWrap(True)
        layout.addWidget(hint)
    form = QFormLayout()
    form.setHorizontalSpacing(20)
    form.setVerticalSpacing(12)
    form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)
    layout.addLayout(form)
    return card, form


class SettingsPage(PageBase):
    def __init__(self, controller, parent: QWidget | None = None):
        super().__init__(parent)
        self.controller = controller

        save = QPushButton("Save changes")
        save.setObjectName("primary")
        save.setIcon(icon("check", "#FFFFFF", 16))
        save.clicked.connect(self._save)
        discard = QPushButton("Discard")
        discard.clicked.connect(self._load)
        self.add_header(make_header("Settings",
                                    "Changes apply to new downloads. The speed limit applies immediately.",
                                    discard, save))

        # ---- downloads
        card, form = _section("Downloads", "Where files go and how many transfers run at once.")
        folder_row = QHBoxLayout()
        self.folder = QLineEdit()
        browse = QPushButton("Browse…")
        browse.setIcon(icon("folder", COLORS["text"], 16))
        browse.clicked.connect(self._browse)
        folder_row.addWidget(self.folder, 1)
        folder_row.addWidget(browse)
        form.addRow("Default folder", folder_row)

        self.segments = QComboBox()
        for count in SPLIT_CHOICES:
            self.segments.addItem(f"{count} segments", count)
        form.addRow("Default split", self.segments)

        self.connections = QSpinBox()
        self.connections.setRange(1, MAX_CONNECTIONS_LIMIT)
        self.connections.setSuffix(" per download")
        form.addRow("Connections", self.connections)

        self.simultaneous = QSpinBox()
        self.simultaneous.setRange(1, MAX_SIMULTANEOUS_LIMIT)
        self.simultaneous.setSuffix(" at once")
        form.addRow("Simultaneous downloads", self.simultaneous)

        self.conflict = QComboBox()
        self.conflict.addItem("Ask me first", "ask")
        self.conflict.addItem("Keep both (save as a new name)", "rename")
        form.addRow("If the file already exists", self.conflict)
        self.body.addWidget(card)

        # ---- bandwidth
        card, form = _section("Bandwidth and optimisation",
                              "The limit is shared by all downloads. 0 means unlimited. Your internet "
                              "connection and the server still set the real maximum speed.")
        limit_row = QHBoxLayout()
        self.limit = QSpinBox()
        self.limit.setRange(0, 10_000_000)
        self.limit.setSpecialValueText("Unlimited")
        self.limit_unit = QComboBox()
        self.limit_unit.addItem("KB/s", 1)
        self.limit_unit.addItem("MB/s", 1024)
        limit_row.addWidget(self.limit)
        limit_row.addWidget(self.limit_unit)
        limit_row.addStretch(1)
        form.addRow("Speed limit", limit_row)

        self.auto = QCheckBox("Automatically adjust the number of connections to measured speed")
        form.addRow("Connection optimisation", self.auto)
        self.body.addWidget(card)

        # ---- reliability
        card, form = _section("Reliability")
        self.retries = QSpinBox()
        self.retries.setRange(0, 20)
        self.retries.setSuffix(" retries per connection")
        form.addRow("Retries", self.retries)
        self.timeout = QSpinBox()
        self.timeout.setRange(5, 300)
        self.timeout.setSuffix(" seconds")
        form.addRow("Network timeout", self.timeout)
        self.body.addWidget(card)

        # ---- application
        card, form = _section("Application")
        self.data_path = QLabel(str(data_dir()))
        self.data_path.setObjectName("hint")
        self.data_path.setTextInteractionFlags(Qt.TextSelectableByMouse)
        self.data_path.setWordWrap(True)
        open_data = QPushButton("Open data folder")
        open_data.setIcon(icon("folder", COLORS["text"], 16))
        open_data.clicked.connect(lambda: QDesktopServices.openUrl(QUrl.fromLocalFile(str(data_dir()))))
        restore = QPushButton("Restore defaults")
        restore.setObjectName("danger")
        restore.clicked.connect(self._restore_defaults)
        form.addRow("Data folder", self.data_path)
        form.addRow("", open_data)
        form.addRow("About", QLabel(f"{APP_NAME} {APP_VERSION} · Windows 10 / 11"))
        form.addRow("", restore)
        self.body.addWidget(card)
        self.body.addStretch(1)

        self._load()

    # ------------------------------------------------------------- binding
    def _load(self) -> None:
        s = self.controller.settings
        self.folder.setText(s.download_dir)
        self.segments.setCurrentIndex(max(0, SPLIT_CHOICES.index(s.default_segments)))
        self.connections.setValue(s.max_connections)
        self.simultaneous.setValue(s.max_simultaneous)
        self.conflict.setCurrentIndex(max(0, self.conflict.findData(s.conflict_policy)))
        if s.speed_limit_kbps and s.speed_limit_kbps % 1024 == 0 and s.speed_limit_kbps >= 1024:
            self.limit_unit.setCurrentIndex(1)
            self.limit.setValue(s.speed_limit_kbps // 1024)
        else:
            self.limit_unit.setCurrentIndex(0)
            self.limit.setValue(s.speed_limit_kbps)
        self.auto.setChecked(s.auto_optimize)
        self.retries.setValue(s.retries)
        self.timeout.setValue(s.timeout_s)

    def _collect(self) -> Settings:
        multiplier = int(self.limit_unit.currentData())
        return Settings(
            download_dir=self.folder.text().strip(),
            default_segments=int(self.segments.currentData()),
            max_connections=self.connections.value(),
            max_simultaneous=self.simultaneous.value(),
            speed_limit_kbps=self.limit.value() * multiplier,
            retries=self.retries.value(),
            timeout_s=self.timeout.value(),
            auto_optimize=self.auto.isChecked(),
            conflict_policy=str(self.conflict.currentData()),
        ).normalized()

    def _browse(self) -> None:
        folder = QFileDialog.getExistingDirectory(self, "Choose default download folder", self.folder.text())
        if folder:
            self.folder.setText(folder)

    def _save(self) -> None:
        settings = self._collect()
        if not os.path.isdir(settings.download_dir):
            try:
                os.makedirs(settings.download_dir, exist_ok=True)
            except OSError as exc:
                self.controller.message.emit("error", f"Cannot use that folder: {exc}")
                return
        self.controller.apply_settings(settings)
        self.controller.message.emit("success", "Settings saved.")

    def _restore_defaults(self) -> None:
        defaults = Settings().normalized()
        self.controller.apply_settings(defaults)
        self._load()
        self.controller.message.emit("info", "Defaults restored.")
