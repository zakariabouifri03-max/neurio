"""NEXORA SKY PySide6 desktop application entry point."""
from __future__ import annotations

import sys
from typing import Optional

from PySide6.QtWidgets import QApplication
from PySide6.QtGui import QIcon
from PySide6.QtCore import Qt

from ..core.build_runtime import build_runtime
from ..core.events import EventType
from .main_window import MainWindow


def main(ctx=None, profile_dir: str = None) -> int:
    app = QApplication(sys.argv)
    app.setApplicationName("NEXORA SKY")
    app.setStyle("Fusion")

    if ctx is None:
        ctx = build_runtime(profile_dir=profile_dir, auto_approve=False)

    window = MainWindow(ctx)
    window.resize(1280, 800)
    window.setWindowTitle("NEXORA SKY — Local Autonomous Windows Computer Agent")
    window.show()
    return app.exec()
