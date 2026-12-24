"""Perception package: hybrid screen understanding.

Priority order (per the spec):
  1. Accessibility tree (Windows UIA)  -> accessibility.py
  2. Semantic UI Automation
  3. OCR                              -> ocr.py
  4. Screenshot analysis              -> screenshot.py
  5. Local vision-language model      (routed via ModelManager)

This module binds them into a single ``Perception`` facade used by the VISION
agent and the execution monitor.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, Optional

from ..core.types import ActionStatus, OperationResult
from .operations_helper import result  # local helper
from .ocr import ocr_image, ocr_available
from .screenshot import capture_screenshot, screenshot_available


class Perception:
    def __init__(self, computer=None, bus=None, save_dir: str = None) -> None:
        self.computer = computer
        self.bus = bus
        self.save_dir = save_dir or (os.path.join(computer.root, "shots")
                                     if computer else os.path.join(os.getcwd(), ".nexora_shots"))
        os.makedirs(self.save_dir, exist_ok=True)
        self._last_shot: Optional[str] = None

    def observe(self) -> OperationResult:
        ts = time.time()
        if not screenshot_available():
            return result("OBSERVE_SCREEN", ActionStatus.UNSUPPORTED, False,
                          detail="screenshot capture unavailable on this host",
                          timestamp=ts)
        path = os.path.join(self.save_dir, f"shot_{int(ts)}.png")
        ok, path = capture_screenshot(path)
        wins = []
        if self.computer is not None and "GET_OPEN_WINDOWS" in self.computer.capabilities():
            wr = self.computer.operate("GET_OPEN_WINDOWS")
            wins = (wr.data or {}).get("windows", [])
        self._last_shot = path if ok else self._last_shot
        return result("OBSERVE_SCREEN",
                      ActionStatus.VERIFIED if ok else ActionStatus.FAILED, ok,
                      detail=f"captured {path}" if ok else "capture failed",
                      data={"path": path, "windows": wins},
                      evidence={"path": path, "window_count": len(wins)},
                      timestamp=ts)

    def read_text(self) -> str:
        if self._last_shot is None or not os.path.isfile(self._last_shot):
            obs = self.observe()
            if not obs.ok:
                return ""
        if not ocr_available():
            return ""
        return ocr_image(self._last_shot or "")

    def analyze(self) -> Dict[str, Any]:
        obs = self.observe()
        out: Dict[str, Any] = {"screenshot": obs.data.get("path"),
                               "windows": obs.data.get("windows", []),
                               "text": ""}
        text = self.read_text()
        out["text"] = text
        return out


# Re-export accessibility (Windows-only) for callers that may use it.
try:  # pragma: no cover
    from .accessibility import AccessibilityTree
except Exception:
    AccessibilityTree = None  # type: ignore
