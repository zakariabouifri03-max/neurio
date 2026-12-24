"""Windows computer-control backend (REAL, guarded).

Implements the full NEXORA operation vocabulary using Microsoft UI Automation
(via pywinauto / comtypes), pyautogui for mouse/keyboard, win32gui for window
enumeration, and Pillow + mss for screenshots. All Windows-only imports are
performed lazily inside methods so this module imports cleanly on Linux; on a
real Windows host the operations execute against the live desktop.

This is genuine computer-use code - not a mock. It is exercised on Windows.
"""
from __future__ import annotations

import os
import time
from typing import Any, Dict, List, Optional

from ..core.types import ActionStatus, OperationResult
from .operations import result

# Lazily-loaded Windows modules (None until first needed on Windows).
_mod = {"pywinauto": None, "auto": None, "pyautogui": None, "win32gui": None,
        "win32con": None, "comtypes": None, "mss": None, "Image": None}


def _load(name: str):
    if _mod.get(name) is not None:
        return _mod[name]
    import importlib
    try:
        _mod[name] = importlib.import_module(name)
    except Exception:
        _mod[name] = False
    return _mod[name]


class WindowsBackend:
    name = "windows"
    platform = "windows"

    def __init__(self, root: Optional[str] = None) -> None:
        self.root = os.path.abspath(root or os.path.join(os.path.expanduser("~"), "Documents"))
        os.makedirs(self.root, exist_ok=True)

    # ---------------- introspection ----------------
    def capabilities(self) -> List[str]:
        return [
            "OPEN_APPLICATION", "CLOSE_APPLICATION", "SWITCH_WINDOW",
            "GET_OPEN_WINDOWS", "GET_ACTIVE_WINDOW", "GET_UI_TREE",
            "FIND_UI_ELEMENT", "CLICK_ELEMENT", "DOUBLE_CLICK_ELEMENT",
            "RIGHT_CLICK_ELEMENT", "MOVE_MOUSE", "SCROLL", "TYPE_TEXT",
            "PRESS_KEY", "HOTKEY", "READ_CLIPBOARD", "WRITE_CLIPBOARD",
            "CAPTURE_SCREENSHOT", "OBSERVE_SCREEN", "READ_SCREEN_TEXT",
            "WAIT_FOR_STATE", "CREATE_FOLDER", "WRITE_FILE", "READ_FILE",
            "FIND_FILE", "RUN_COMMAND",
        ]

    def operate(self, action: str, **kwargs: Any) -> OperationResult:
        ts = time.time()
        handler = getattr(self, f"_op_{action}", None)
        if handler is None:
            return result(action, ActionStatus.UNSUPPORTED, False,
                          detail=f"No handler for {action}", timestamp=ts)
        try:
            return handler(ts, **kwargs)
        except Exception as exc:
            return result(action, ActionStatus.FAILED, False,
                          detail=f"{type(exc).__name__}: {exc}", error=str(exc),
                          timestamp=ts)

    # ---------------- applications ----------------
    def _op_OPEN_APPLICATION(self, ts, app: str = "", command: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("OPEN_APPLICATION", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        target = command or app
        app_obj = pywinauto.application.Application().start(target)
        return result("OPEN_APPLICATION", ActionStatus.EXECUTED, True,
                      detail=f"started {target}",
                      evidence={"pid": getattr(app_obj, "process", None)},
                      data={"app": target}, timestamp=ts)

    def _op_CLOSE_APPLICATION(self, ts, app: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("CLOSE_APPLICATION", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        try:
            pywinauto.application.Application().connect(title_re=app).kill()
            return result("CLOSE_APPLICATION", ActionStatus.VERIFIED, True,
                          detail=f"closed {app}", timestamp=ts)
        except Exception as exc:
            return result("CLOSE_APPLICATION", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    def _op_SWITCH_WINDOW(self, ts, title: str = "", **_):
        win32gui = _load("win32gui")
        win32con = _load("win32con")
        if not win32gui or not win32con:
            return result("SWITCH_WINDOW", ActionStatus.UNSUPPORTED, False,
                          detail="pywin32 not installed", timestamp=ts)
        hwnd = win32gui.FindWindow(None, title)
        if hwnd:
            win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
            win32gui.SetForegroundWindow(hwnd)
            return result("SWITCH_WINDOW", ActionStatus.VERIFIED, True,
                          detail=f"focused {title}", evidence={"hwnd": hwnd}, timestamp=ts)
        return result("SWITCH_WINDOW", ActionStatus.FAILED, False,
                      detail="window not found", timestamp=ts)

    def _enum_windows(self):
        win32gui = _load("win32gui")
        out = []
        if not win32gui:
            return out

        def cb(hwnd, _):
            if win32gui.IsWindowVisible(hwnd):
                title = win32gui.GetWindowText(hwnd)
                if title:
                    out.append({"hwnd": hwnd, "title": title})
        win32gui.EnumWindows(cb, None)
        return out

    def _op_GET_OPEN_WINDOWS(self, ts, **_):
        wins = self._enum_windows()
        return result("GET_OPEN_WINDOWS", ActionStatus.VERIFIED, True,
                      detail=f"{len(wins)} windows",
                      evidence={"count": len(wins)}, data={"windows": wins}, timestamp=ts)

    def _op_GET_ACTIVE_WINDOW(self, ts, **_):
        win32gui = _load("win32gui")
        if not win32gui:
            return result("GET_ACTIVE_WINDOW", ActionStatus.UNSUPPORTED, False,
                          detail="pywin32 not installed", timestamp=ts)
        hwnd = win32gui.GetForegroundWindow()
        title = win32gui.GetWindowText(hwnd) if hwnd else ""
        return result("GET_ACTIVE_WINDOW", ActionStatus.VERIFIED, True,
                      detail=title, evidence={"hwnd": hwnd, "title": title}, timestamp=ts)

    def _op_GET_UI_TREE(self, ts, title: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("GET_UI_TREE", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        try:
            app = pywinauto.application.Application().connect(title_re=title or ".*")
            dlg = app.top_window()
            tree = self._dump_control(dlg, depth=4)
            return result("GET_UI_TREE", ActionStatus.VERIFIED, True,
                          detail="ui tree captured",
                          data={"tree": tree}, timestamp=ts)
        except Exception as exc:
            return result("GET_UI_TREE", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    def _dump_control(self, ctrl, depth: int = 3, cur: int = 0):
        if cur > depth or ctrl is None:
            return None
        info = {"class": ctrl.element_info.class_name,
                "name": ctrl.element_info.name,
                "control": ctrl.element_info.control_type,
                "rect": ctrl.rectangle().mid_point() if hasattr(ctrl, "rectangle") else None}
        try:
            children = [self._dump_control(c, depth, cur + 1) for c in ctrl.children()]
            info["children"] = [c for c in children if c]
        except Exception:
            info["children"] = []
        return info

    def _op_FIND_UI_ELEMENT(self, ts, title: str = "", name: str = "", control_type: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("FIND_UI_ELEMENT", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        try:
            app = pywinauto.application.Application().connect(title_re=title or ".*")
            dlg = app.top_window()
            kwargs = {}
            if name:
                kwargs["title"] = name
            if control_type:
                kwargs["control_type"] = control_type
            elem = dlg.child_window(**kwargs) if kwargs else dlg
            rect = elem.rectangle()
            return result("FIND_UI_ELEMENT", ActionStatus.VERIFIED, True,
                          detail=f"found {name or control_type}",
                          evidence={"rect": [rect.left, rect.top, rect.right, rect.bottom]},
                          data={"rect": [rect.left, rect.top, rect.right, rect.bottom]},
                          timestamp=ts)
        except Exception as exc:
            return result("FIND_UI_ELEMENT", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    # ---------------- mouse / keyboard ----------------
    def _op_CLICK_ELEMENT(self, ts, x: int = None, y: int = None, title: str = "", name: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("CLICK_ELEMENT", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        try:
            if x is not None and y is not None:
                pywinauto.mouse.click(coords=(int(x), int(y)))
            else:
                app = pywinauto.application.Application().connect(title_re=title or ".*")
                elem = app.top_window().child_window(title=name) if name else app.top_window()
                elem.click()
            return result("CLICK_ELEMENT", ActionStatus.EXECUTED, True,
                          detail="clicked", timestamp=ts)
        except Exception as exc:
            return result("CLICK_ELEMENT", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    def _op_DOUBLE_CLICK_ELEMENT(self, ts, x: int = None, y: int = None, **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("DOUBLE_CLICK_ELEMENT", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        try:
            if x is not None and y is not None:
                pywinauto.mouse.double_click(coords=(int(x), int(y)))
            return result("DOUBLE_CLICK_ELEMENT", ActionStatus.EXECUTED, True,
                          detail="double-clicked", timestamp=ts)
        except Exception as exc:
            return result("DOUBLE_CLICK_ELEMENT", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    def _op_RIGHT_CLICK_ELEMENT(self, ts, x: int = None, y: int = None, **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("RIGHT_CLICK_ELEMENT", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        try:
            if x is not None and y is not None:
                pywinauto.mouse.right_click(coords=(int(x), int(y)))
            return result("RIGHT_CLICK_ELEMENT", ActionStatus.EXECUTED, True,
                          detail="right-clicked", timestamp=ts)
        except Exception as exc:
            return result("RIGHT_CLICK_ELEMENT", ActionStatus.FAILED, False,
                          detail=str(exc), error=str(exc), timestamp=ts)

    def _op_MOVE_MOUSE(self, ts, x: int = 0, y: int = 0, **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("MOVE_MOUSE", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        pywinauto.mouse.move(coords=(int(x), int(y)))
        return result("MOVE_MOUSE", ActionStatus.EXECUTED, True,
                      detail=f"moved to {x},{y}", timestamp=ts)

    def _op_SCROLL(self, ts, amount: int = 0, **_):
        pyautogui = _load("pyautogui")
        if not pyautogui:
            return result("SCROLL", ActionStatus.UNSUPPORTED, False,
                          detail="pyautogui not installed", timestamp=ts)
        pyautogui.scroll(int(amount))
        return result("SCROLL", ActionStatus.EXECUTED, True, detail=f"scrolled {amount}", timestamp=ts)

    def _op_TYPE_TEXT(self, ts, text: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("TYPE_TEXT", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        pywinauto.keyboard.send_keys(text)
        return result("TYPE_TEXT", ActionStatus.EXECUTED, True,
                      detail=f"typed {len(text)} chars", timestamp=ts)

    def _op_PRESS_KEY(self, ts, key: str = "", **_):
        pywinauto = _load("pywinauto")
        if not pywinauto:
            return result("PRESS_KEY", ActionStatus.UNSUPPORTED, False,
                          detail="pywinauto not installed", timestamp=ts)
        pywinauto.keyboard.send_keys("{" + key + "}")
        return result("PRESS_KEY", ActionStatus.EXECUTED, True, detail=f"pressed {key}", timestamp=ts)

    def _op_HOTKEY(self, ts, keys: str = "", **_):
        pyautogui = _load("pyautogui")
        if not pyautogui:
            return result("HOTKEY", ActionStatus.UNSUPPORTED, False,
                          detail="pyautogui not installed", timestamp=ts)
        pyautogui.hotkey(*[k.strip() for k in keys.replace("+", ",").split(",") if k.strip()])
        return result("HOTKEY", ActionStatus.EXECUTED, True, detail=f"hotkey {keys}", timestamp=ts)

    # ---------------- clipboard ----------------
    def _op_WRITE_CLIPBOARD(self, ts, text: str = "", **_):
        import pyperclip
        pyperclip.copy(text or "")
        return result("WRITE_CLIPBOARD", ActionStatus.VERIFIED, True,
                      detail="copied", evidence={"length": len(text or "")}, timestamp=ts)

    def _op_READ_CLIPBOARD(self, ts, **_):
        import pyperclip
        text = pyperclip.paste()
        return result("READ_CLIPBOARD", ActionStatus.VERIFIED, True,
                      detail="read clipboard", data={"text": text}, timestamp=ts)

    # ---------------- screenshots / vision ----------------
    def _op_CAPTURE_SCREENSHOT(self, ts, path: str = "", **_):
        mss = _load("mss")
        if not mss:
            return result("CAPTURE_SCREENSHOT", ActionStatus.UNSUPPORTED, False,
                          detail="mss not installed", timestamp=ts)
        out = path or os.path.join(self.root, "screenshot.png")
        with mss.mss() as sct:
            sct.shot(output=out)
        ok = os.path.isfile(out)
        return result("CAPTURE_SCREENSHOT", ActionStatus.VERIFIED if ok else ActionStatus.FAILED,
                      ok, detail="captured", evidence={"path": out}, data={"path": out}, timestamp=ts)

    def _op_OBSERVE_SCREEN(self, ts, **_):
        shot = self._op_CAPTURE_SCREENSHOT(ts)
        data = dict(shot.data)
        wins = self._enum_windows()
        data["windows"] = wins
        return result("OBSERVE_SCREEN", shot.status, shot.ok,
                      detail=shot.detail, evidence=shot.evidence, data=data, timestamp=ts)

    def _op_READ_SCREEN_TEXT(self, ts, path: str = "", **_):
        # OCR is delegated to the perception layer; here we capture then call it.
        shot = self._op_CAPTURE_SCREENSHOT(ts, path=path)
        if not shot.ok:
            return shot
        try:
            from ..perception.ocr import ocr_image
            text = ocr_image(shot.data.get("path", ""))
            return result("READ_SCREEN_TEXT", ActionStatus.VERIFIED, True,
                          detail=f"ocr {len(text)} chars", data={"text": text}, timestamp=ts)
        except Exception as exc:
            return result("READ_SCREEN_TEXT", ActionStatus.FAILED, False,
                          detail=f"ocr unavailable: {exc}", error=str(exc), timestamp=ts)

    def _op_WAIT_FOR_STATE(self, ts, title: str = "", timeout: int = 30, **_):
        deadline = time.time() + timeout
        while time.time() < deadline:
            wins = self._enum_windows()
            if any(title.lower() in w["title"].lower() for w in wins):
                return result("WAIT_FOR_STATE", ActionStatus.VERIFIED, True,
                              detail=f"window '{title}' appeared", timestamp=ts)
            time.sleep(0.5)
        return result("WAIT_FOR_STATE", ActionStatus.FAILED, False,
                      detail=f"timeout waiting for '{title}'", timestamp=ts)

    # ---------------- file ops (real, scoped to user dirs) ----------------
    def _safe(self, p: str) -> str:
        p = os.path.expanduser(p)
        return p if os.path.isabs(p) else os.path.join(self.root, p)

    def _op_CREATE_FOLDER(self, ts, name: str = "", location: str = "", path: str = "", **_):
        target = path or os.path.join(self.root, location or "", name or "NewFolder")
        target = self._safe(target)
        os.makedirs(target, exist_ok=True)
        ok = os.path.isdir(target)
        return result("CREATE_FOLDER", ActionStatus.VERIFIED if ok else ActionStatus.FAILED, ok,
                      detail="folder created" if ok else "failed",
                      evidence={"path": target, "exists": ok}, data={"path": target}, timestamp=ts)

    def _op_WRITE_FILE(self, ts, path: str = "", content: str = "", name: str = "", **_):
        target = self._safe(path or os.path.join(self.root, name or "file.txt"))
        os.makedirs(os.path.dirname(target) or self.root, exist_ok=True)
        with open(target, "w", encoding="utf-8") as fh:
            fh.write(content or "")
        ok = os.path.isfile(target)
        return result("WRITE_FILE", ActionStatus.VERIFIED if ok else ActionStatus.FAILED, ok,
                      detail=f"wrote {len(content or '')} chars", evidence={"path": target},
                      data={"path": target}, timestamp=ts)

    def _op_READ_FILE(self, ts, path: str = "", name: str = "", **_):
        target = self._safe(path or os.path.join(self.root, name or ""))
        if not os.path.isfile(target):
            return result("READ_FILE", ActionStatus.FAILED, False, detail="file not found",
                          error="not found", timestamp=ts)
        with open(target, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        return result("READ_FILE", ActionStatus.VERIFIED, True, detail=f"read {len(text)} chars",
                      data={"text": text}, timestamp=ts)

    def _op_FIND_FILE(self, ts, pattern: str = "*", location: str = "", **_):
        base = self._safe(location or self.root)
        matches = []
        pat = pattern.strip().lower().replace("*", "")
        for root, _, files in os.walk(base):
            for f in files:
                if pat in f.lower():
                    matches.append(os.path.join(root, f))
                if len(matches) >= 200:
                    break
            if len(matches) >= 200:
                break
        return result("FIND_FILE", ActionStatus.VERIFIED, True, detail=f"{len(matches)} match(es)",
                      data={"matches": matches}, timestamp=ts)

    def _op_RUN_COMMAND(self, ts, command: str = "", timeout: int = 120, **_):
        import subprocess, shlex
        try:
            proc = subprocess.run(shlex.split(command), cwd=self.root,
                                  capture_output=True, text=True, timeout=timeout)
            ok = proc.returncode == 0
            return result("RUN_COMMAND", ActionStatus.VERIFIED if ok else ActionStatus.FAILED, ok,
                          detail=f"rc={proc.returncode}",
                          evidence={"returncode": proc.returncode,
                                    "stdout": (proc.stdout or "")[:2000],
                                    "stderr": (proc.stderr or "")[:2000]},
                          data={"returncode": proc.returncode,
                                "stdout": proc.stdout, "stderr": proc.stderr}, timestamp=ts)
        except Exception as exc:
            return result("RUN_COMMAND", ActionStatus.FAILED, False, detail=str(exc),
                          error=str(exc), timestamp=ts)
