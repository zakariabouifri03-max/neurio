"""Unified computer-control API.

Selects the best available backend (Windows on Windows, headless elsewhere) and
exposes the full NEXORA operation vocabulary as real methods. Every method
returns a structured ``OperationResult`` with an ``ActionStatus``.
"""
from __future__ import annotations

import os
import platform
from typing import Any, List, Optional

from ..core.types import ActionStatus, OperationResult
from .operations import OPS, result
from .headless_backend import HeadlessBackend


class ComputerControl:
    def __init__(self, cfg=None, bus=None, root: str = None, backend=None) -> None:
        self.cfg = cfg
        self.bus = bus
        self.root = root or (os.path.join(cfg.profile_dir, "sandbox")
                             if cfg else os.path.join(os.getcwd(), ".nexora_sandbox"))
        self.backend = backend or self._select()
        self._last_screenshot: Optional[str] = None

    def _select(self):
        if platform.system() == "Windows":
            try:
                from .windows_backend import WindowsBackend
                return WindowsBackend(root=self.root)
            except Exception:
                pass
        return HeadlessBackend(root=self.root)

    @property
    def platform_name(self) -> str:
        return self.backend.platform

    def capabilities(self) -> List[str]:
        return self.backend.capabilities()

    def operate(self, action: str, **kwargs: Any) -> OperationResult:
        res = self.backend.operate(action, **kwargs)
        if self.bus is not None:
            from ..core.events import EventType
            et = EventType.ACTION_EXECUTED if res.ok else EventType.ERROR
            self.bus.emit_simple(et, "computer", action=action,
                                 status=res.status.value, detail=res.detail)
        if action in ("CAPTURE_SCREENSHOT", "OBSERVE_SCREEN") and res.ok:
            self._last_screenshot = res.data.get("path")
        return res

    # ---- convenience wrappers ----
    def capture_screenshot(self, path: str = None) -> OperationResult:
        return self.operate("CAPTURE_SCREENSHOT", path=path)

    def get_open_windows(self) -> OperationResult:
        return self.operate("GET_OPEN_WINDOWS")

    def create_folder(self, name: str, location: str = "") -> OperationResult:
        return self.operate("CREATE_FOLDER", name=name, location=location)

    def write_file(self, path: str, content: str) -> OperationResult:
        return self.operate("WRITE_FILE", path=path, content=content)

    def read_file(self, path: str) -> OperationResult:
        return self.operate("READ_FILE", path=path)

    def find_file(self, pattern: str, location: str = "") -> OperationResult:
        return self.operate("FIND_FILE", pattern=pattern, location=location)

    def run_command(self, command: str, timeout: int = 120) -> OperationResult:
        return self.operate("RUN_COMMAND", command=command, timeout=timeout)

    def write_clipboard(self, text: str) -> OperationResult:
        return self.operate("WRITE_CLIPBOARD", text=text)

    def read_clipboard(self) -> OperationResult:
        return self.operate("READ_CLIPBOARD")

    def open_application(self, app: str, command: str = "") -> OperationResult:
        return self.operate("OPEN_APPLICATION", app=app, command=command)

    def click(self, x: int = None, y: int = None, title: str = "", name: str = "") -> OperationResult:
        return self.operate("CLICK_ELEMENT", x=x, y=y, title=title, name=name)

    def type_text(self, text: str) -> OperationResult:
        return self.operate("TYPE_TEXT", text=text)

    def press_key(self, key: str) -> OperationResult:
        return self.operate("PRESS_KEY", key=key)

    def hotkey(self, keys: str) -> OperationResult:
        return self.operate("HOTKEY", keys=keys)
