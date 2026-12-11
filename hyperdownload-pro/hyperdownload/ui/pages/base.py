"""Shared page scaffolding: header row, scrollable body and empty-state label."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QFrame, QHBoxLayout, QLabel, QScrollArea, QVBoxLayout, QWidget


def make_header(title: str, subtitle: str, *buttons: QWidget) -> QHBoxLayout:
    row = QHBoxLayout()
    col = QVBoxLayout()
    col.setSpacing(2)
    head = QLabel(title)
    head.setObjectName("title")
    sub = QLabel(subtitle)
    sub.setObjectName("subtitle")
    sub.setWordWrap(True)
    col.addWidget(head)
    col.addWidget(sub)
    row.addLayout(col, 1)
    for button in buttons:
        row.addWidget(button, 0, Qt.AlignTop)
    return row


class PageBase(QWidget):
    """A page with a fixed header area and a vertically scrolling body."""

    def __init__(self, parent: QWidget | None = None):
        super().__init__(parent)
        self.setObjectName("pageHost")
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        self._scroll = QScrollArea()
        self._scroll.setWidgetResizable(True)
        self._scroll.setFrameShape(QFrame.NoFrame)
        self._body = QWidget()
        self._body.setObjectName("pageHost")
        self.body = QVBoxLayout(self._body)
        self.body.setContentsMargins(32, 28, 32, 28)
        self.body.setSpacing(18)
        self._scroll.setWidget(self._body)
        outer.addWidget(self._scroll)

    def add_header(self, layout: QHBoxLayout) -> None:
        self.body.addLayout(layout)


def empty_label(text: str) -> QLabel:
    label = QLabel(text)
    label.setObjectName("subtitle")
    label.setAlignment(Qt.AlignCenter)
    label.setWordWrap(True)
    label.setMinimumHeight(120)
    return label
