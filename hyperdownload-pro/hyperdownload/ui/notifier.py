"""Windows notifications for finished and failed downloads, via the system tray."""
from __future__ import annotations

from typing import Callable

from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QSystemTrayIcon, QWidget


class Notifier:
    def __init__(self, parent: QWidget, icon: QIcon, enabled: Callable[[], bool]):
        self._enabled = enabled
        self.tray: QSystemTrayIcon | None = None
        if QSystemTrayIcon.isSystemTrayAvailable():
            self.tray = QSystemTrayIcon(icon, parent)
            self.tray.setToolTip(parent.windowTitle())
            self.tray.show()

    @property
    def available(self) -> bool:
        return self.tray is not None

    def notify(self, title: str, text: str, error: bool = False) -> bool:
        """Show a balloon notification if the setting is on. Returns True when one was shown."""
        if self.tray is None or not self._enabled():
            return False
        kind = QSystemTrayIcon.MessageIcon.Warning if error else QSystemTrayIcon.MessageIcon.Information
        self.tray.showMessage(title, text, kind, 6000)
        return True
