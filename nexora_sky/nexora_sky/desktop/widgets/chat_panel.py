"""Chat / command panel: natural-language input, history, and run controls."""
from __future__ import annotations

from typing import Callable

from PySide6.QtWidgets import (
    QWidget, QVBoxLayout, QHBoxLayout, QTextEdit, QLineEdit, QPushButton,
)


class ChatPanel(QWidget):
    def __init__(self, on_execute: Callable[[str], None], on_pause: Callable[[], None],
                 on_resume: Callable[[], None], on_stop: Callable[[], None]) -> None:
        super().__init__()
        lay = QVBoxLayout(self)
        self.history = QTextEdit()
        self.history.setReadOnly(True)
        lay.addWidget(self.history, 1)

        row = QHBoxLayout()
        self.input = QLineEdit()
        self.input.setPlaceholderText("Describe what NEXORA SKY should do on this PC…")
        self.input.returnPressed.connect(lambda: self._submit(on_execute))
        row.addWidget(self.input, 1)
        lay.addLayout(row)

        ctrl = QHBoxLayout()
        self.btn_execute = QPushButton("Execute")
        self.btn_execute.clicked.connect(lambda: self._submit(on_execute))
        self.btn_pause = QPushButton("Pause")
        self.btn_pause.clicked.connect(on_pause)
        self.btn_resume = QPushButton("Resume")
        self.btn_resume.clicked.connect(on_resume)
        self.btn_stop = QPushButton("STOP")
        self.btn_stop.setStyleSheet("background:#b42318;")
        self.btn_stop.clicked.connect(on_stop)
        for b in (self.btn_execute, self.btn_pause, self.btn_resume, self.btn_stop):
            ctrl.addWidget(b)
        ctrl.addStretch(1)
        lay.addLayout(ctrl)

    def _submit(self, on_execute: Callable[[str], None]) -> None:
        text = self.input.text().strip()
        if text:
            self.input.clear()
            on_execute(text)

    def append_user(self, text: str) -> None:
        self.history.append(f"<b style='color:#5ad1ff'>You</b>: {_esc(text)}")

    def append_system(self, text: str) -> None:
        self.history.append(f"<span style='color:#8b949e'>{_esc(text)}</span>")


def _esc(s: str) -> str:
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
