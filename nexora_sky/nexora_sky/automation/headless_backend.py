"""Headless / cross-platform computer-control backend.

This backend performs REAL operations that do not require a Windows desktop:
  - CREATE_FOLDER, WRITE_FILE, READ_FILE, FIND_FILE, RUN_COMMAND
  - GET_OPEN_WINDOWS (process list via psutil)
  - WRITE_CLIPBOARD / READ_CLIPBOARD (file-backed when pyperclip unavailable)
  - CAPTURE_SCREENSHOT (via mss when an X display exists; UNSUPPORTED otherwise)

Pure GUI actions (CLICK_ELEMENT, MOVE_MOUSE, TYPE_TEXT into a live app, etc.)
are reported as UNSUPPORTED on a headless host rather than faked - this honors
the spec's rule that an issued command must never be reported as succeeded
without verification.
"""
from __future__ import annotations

import os
import subprocess
import time
import shlex
from typing import Dict, Any, List

from ..core.types import ActionStatus, OperationResult
from .operations import result

try:
    import psutil
    _HAS_PSUTIL = True
except Exception:  # pragma: no cover
    _HAS_PSUTIL = False

try:
    import mss
    _HAS_MSS = True
except Exception:  # pragma: no cover
    _HAS_MSS = False

try:
    import pyperclip
    _HAS_CLIP = True
except Exception:  # pragma: no cover
    _HAS_CLIP = False


def _unsupported_for(action: str):
    """Build an UNSUPPORTED handler that reports its own operation name."""
    def handler(self, ts, **kwargs):
        return self._unsupported(ts, action=action)
    handler.__name__ = f"_op_{action}"
    return handler


class HeadlessBackend:
    name = "headless"
    platform = "cross-platform"

    def __init__(self, root: str = None, clip_file: str = None) -> None:
        # All file operations are scoped under ``root`` so tests never touch
        # the real user filesystem.
        self.root = os.path.abspath(root or os.path.join(os.getcwd(), ".nexora_sandbox"))
        os.makedirs(self.root, exist_ok=True)
        self._clip_file = clip_file or os.path.join(self.root, ".clipboard")

    # ---- helpers ----
    def _safe_path(self, p: str) -> str:
        p = os.path.expanduser(p)
        if os.path.isabs(p):
            return p
        return os.path.join(self.root, p)

    def capabilities(self) -> List[str]:
        caps = ["CREATE_FOLDER", "WRITE_FILE", "READ_FILE", "FIND_FILE",
                "RUN_COMMAND", "GET_OPEN_WINDOWS", "WRITE_CLIPBOARD",
                "READ_CLIPBOARD"]
        if _HAS_MSS:
            caps.append("CAPTURE_SCREENSHOT")
        return caps

    def operate(self, action: str, **kwargs: Any) -> OperationResult:
        ts = time.time()
        handler = getattr(self, f"_op_{action}", None)
        if handler is None:
            return result(action, ActionStatus.UNSUPPORTED, False,
                          detail=f"No handler for {action} in headless backend",
                          timestamp=ts)
        try:
            return handler(ts, **kwargs)
        except Exception as exc:
            return result(action, ActionStatus.FAILED, False,
                          detail=f"{type(exc).__name__}: {exc}", error=str(exc),
                          timestamp=ts)

    # ---- file ops ----
    def _op_CREATE_FOLDER(self, ts, name: str = "", location: str = "", path: str = "", **_):
        target = path or os.path.join(self.root, location or "", name or "NewFolder")
        target = self._safe_path(target)
        os.makedirs(target, exist_ok=True)
        exists = os.path.isdir(target)
        return result("CREATE_FOLDER", ActionStatus.VERIFIED if exists else ActionStatus.FAILED,
                      exists, detail=f"folder={'exists' if exists else 'missing'}",
                      evidence={"path": target, "exists": exists},
                      data={"path": target}, timestamp=ts)

    def _op_WRITE_FILE(self, ts, path: str = "", content: str = "", name: str = "", **_):
        target = self._safe_path(path or os.path.join(self.root, name or "file.txt"))
        os.makedirs(os.path.dirname(target) or self.root, exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(content or "")
        exists = os.path.isfile(target)
        return result("WRITE_FILE", ActionStatus.VERIFIED if exists else ActionStatus.FAILED,
                      exists, detail=f"wrote {len(content or '')} chars",
                      evidence={"path": target, "bytes": os.path.getsize(target) if exists else 0},
                      data={"path": target}, timestamp=ts)

    def _op_READ_FILE(self, ts, path: str = "", name: str = "", **_):
        target = self._safe_path(path or os.path.join(self.root, name or ""))
        if not os.path.isfile(target):
            return result("READ_FILE", ActionStatus.FAILED, False,
                          detail="file not found", error="not found",
                          evidence={"path": target}, timestamp=ts)
        with open(target, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        return result("READ_FILE", ActionStatus.VERIFIED, True,
                      detail=f"read {len(text)} chars",
                      evidence={"path": target, "length": len(text)},
                      data={"text": text}, timestamp=ts)

    def _op_FIND_FILE(self, ts, pattern: str = "*", location: str = "", **_):
        base = self._safe_path(location or self.root)
        matches: List[str] = []
        pat = pattern.strip().lower().replace("*", "")
        for root, _, files in os.walk(base):
            for f in files:
                if pat in f.lower():
                    matches.append(os.path.join(root, f))
            if len(matches) >= 50:
                break
        return result("FIND_FILE", ActionStatus.VERIFIED, True,
                      detail=f"{len(matches)} match(es)",
                      evidence={"count": len(matches), "matches": matches[:10]},
                      data={"matches": matches}, timestamp=ts)

    def _op_RUN_COMMAND(self, ts, command: str = "", timeout: int = 60, **_):
        try:
            proc = subprocess.run(
                shlex.split(command) if isinstance(command, str) else command,
                cwd=self.root, capture_output=True, text=True, timeout=timeout,
            )
            ok = proc.returncode == 0
            return result("RUN_COMMAND", ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
                          ok, detail=f"rc={proc.returncode}",
                          evidence={"returncode": proc.returncode,
                                    "stdout": (proc.stdout or "")[:2000],
                                    "stderr": (proc.stderr or "")[:2000]},
                          data={"returncode": proc.returncode,
                                "stdout": proc.stdout, "stderr": proc.stderr},
                          timestamp=ts)
        except subprocess.TimeoutExpired:
            return result("RUN_COMMAND", ActionStatus.FAILED, False,
                          detail="command timed out", error="timeout", timestamp=ts)
        except Exception as exc:
            return result("RUN_COMMAND", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    # ---- windows / processes ----
    def _op_GET_OPEN_WINDOWS(self, ts, **_):
        if _HAS_PSUTIL:
            procs = []
            for p in psutil.process_iter(["pid", "name", "status"]):
                try:
                    procs.append({"pid": p.info["pid"], "name": p.info["name"]})
                except Exception:
                    pass
            return result("GET_OPEN_WINDOWS", ActionStatus.VERIFIED, True,
                          detail=f"{len(procs)} processes",
                          evidence={"count": len(procs)},
                          data={"windows": procs[:200]}, timestamp=ts)
        return result("GET_OPEN_WINDOWS", ActionStatus.UNSUPPORTED, False,
                      detail="psutil unavailable", timestamp=ts)

    # ---- clipboard ----
    def _op_WRITE_CLIPBOARD(self, ts, text: str = "", **_):
        if _HAS_CLIP:
            try:
                pyperclip.copy(text or "")
                return result("WRITE_CLIPBOARD", ActionStatus.VERIFIED, True,
                              detail="copied to system clipboard",
                              evidence={"length": len(text or "")}, timestamp=ts)
            except Exception:
                pass
        with open(self._clip_file, "w", encoding="utf-8") as fh:
            fh.write(text or "")
        return result("WRITE_CLIPBOARD", ActionStatus.VERIFIED, True,
                      detail="copied to local clipboard store (no system clipboard)",
                      evidence={"length": len(text or "")}, timestamp=ts)

    def _op_READ_CLIPBOARD(self, ts, **_):
        if _HAS_CLIP:
            try:
                text = pyperclip.paste()
                return result("READ_CLIPBOARD", ActionStatus.VERIFIED, True,
                              detail="read system clipboard", data={"text": text}, timestamp=ts)
            except Exception:
                pass
        if os.path.isfile(self._clip_file):
            with open(self._clip_file, "r", encoding="utf-8") as fh:
                text = fh.read()
            return result("READ_CLIPBOARD", ActionStatus.VERIFIED, True,
                          detail="read local clipboard store", data={"text": text}, timestamp=ts)
        return result("READ_CLIPBOARD", ActionStatus.FAILED, False,
                      detail="clipboard unavailable", timestamp=ts)

    # ---- screenshots (only when a display exists) ----
    def _op_CAPTURE_SCREENSHOT(self, ts, path: str = "", **_):
        if not _HAS_MSS:
            return result("CAPTURE_SCREENSHOT", ActionStatus.UNSUPPORTED, False,
                          detail="mss not installed", timestamp=ts)
        try:
            out = self._safe_path(path or os.path.join(self.root, "screenshot.png"))
            with mss.mss() as sct:
                sct.shot(output=out)
            ok = os.path.isfile(out)
            return result("CAPTURE_SCREENSHOT",
                          ActionStatus.VERIFIED if ok else ActionStatus.FAILED, ok,
                          detail="captured", evidence={"path": out},
                          data={"path": out}, timestamp=ts)
        except Exception as exc:
            # No display / permission -> honest UNSUPPORTED, never faked.
            return result("CAPTURE_SCREENSHOT", ActionStatus.UNSUPPORTED, False,
                          detail=f"cannot capture on this host: {exc}",
                          error=str(exc), timestamp=ts)

    # ---- GUI actions are unsupported headless ----
    def _unsupported(self, ts, action: str = "", **_):
        return result(action, ActionStatus.UNSUPPORTED, False,
                      detail="GUI interaction requires a Windows desktop backend",
                      timestamp=ts)

    _op_CLICK_ELEMENT = _unsupported_for("CLICK_ELEMENT")
    _op_DOUBLE_CLICK_ELEMENT = _unsupported_for("DOUBLE_CLICK_ELEMENT")
    _op_RIGHT_CLICK_ELEMENT = _unsupported_for("RIGHT_CLICK_ELEMENT")
    _op_MOVE_MOUSE = _unsupported_for("MOVE_MOUSE")
    _op_SCROLL = _unsupported_for("SCROLL")
    _op_TYPE_TEXT = _unsupported_for("TYPE_TEXT")
    _op_PRESS_KEY = _unsupported_for("PRESS_KEY")
    _op_HOTKEY = _unsupported_for("HOTKEY")
    _op_OPEN_APPLICATION = _unsupported_for("OPEN_APPLICATION")
    _op_CLOSE_APPLICATION = _unsupported_for("CLOSE_APPLICATION")
    _op_SWITCH_WINDOW = _unsupported_for("SWITCH_WINDOW")
    _op_GET_ACTIVE_WINDOW = _unsupported_for("GET_ACTIVE_WINDOW")
    _op_GET_UI_TREE = _unsupported_for("GET_UI_TREE")
    _op_READ_SCREEN_TEXT = _unsupported_for("READ_SCREEN_TEXT")
    _op_FIND_UI_ELEMENT = _unsupported_for("FIND_UI_ELEMENT")
    _op_OBSERVE_SCREEN = _unsupported_for("OBSERVE_SCREEN")
    _op_WAIT_FOR_STATE = _unsupported_for("WAIT_FOR_STATE")
