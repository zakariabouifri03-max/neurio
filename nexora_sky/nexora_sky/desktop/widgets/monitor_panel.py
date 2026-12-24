"""Right-hand execution observer: active step, timeline, screenshot, resources."""
from __future__ import annotations

import os
from datetime import datetime

from PySide6.QtWidgets import QWidget, QVBoxLayout, QLabel, QTextEdit
from PySide6.QtGui import QPixmap
from PySide6.QtCore import Qt


class MonitorPanel(QWidget):
    def __init__(self) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        self.step_label = QLabel("Idle")
        self.step_label.setWordWrap(True)
        self.resource_label = QLabel("CPU — · RAM —")
        self.shot = QLabel("No screenshot yet")
        self.shot.setAlignment(Qt.AlignCenter)
        self.shot.setMinimumHeight(150)
        self.timeline = QTextEdit()
        self.timeline.setReadOnly(True)
        for w in (QLabel("<b>CURRENT STEP</b>"), self.step_label,
                  QLabel("<b>SYSTEM</b>"), self.resource_label,
                  QLabel("<b>LATEST SCREENSHOT</b>"), self.shot,
                  QLabel("<b>TIMELINE</b>"), self.timeline):
            lay.addWidget(w)
        lay.addStretch(0)

    def set_step(self, text: str) -> None:
        self.step_label.setText(text)
        self.append_log(text)

    def set_resource(self, text: str) -> None:
        self.resource_label.setText(text)

    def append_log(self, text: str) -> None:
        self.timeline.append(f"{datetime.now():%H:%M:%S}  {text}")

    def show_screenshot(self, path: str) -> None:
        if path and os.path.isfile(path):
            pix = QPixmap(path)
            if not pix.isNull():
                self.shot.setPixmap(pix.scaled(260, 150, Qt.KeepAspectRatio,
                                               Qt.SmoothTransformation))
                return
        self.shot.setText("No screenshot yet")
