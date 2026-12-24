"""Task plan panel: shows the steps of the current task and their status."""
from __future__ import annotations

from PySide6.QtWidgets import QTextEdit


class TaskPanel(QTextEdit):
    def __init__(self) -> None:
        super().__init__()
        self.setReadOnly(True)
        self.setPlaceholderText("Task plans and step status appear here.")

    def show_task(self, lines: list) -> None:
        self.setPlainText("\n".join(lines))
