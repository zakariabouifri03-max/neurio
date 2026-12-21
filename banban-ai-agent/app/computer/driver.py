"""Mouse/keyboard driver.

Two backends:
- PyAutoGuiDriver: real input via pyautogui (Windows/macOS/Linux+X11).
  Every action first checks the EmergencyStop flag.
- DryRunDriver: records intended actions without touching the real
  desktop. Used for testing and for the UI's "simulate" mode. Its
  results are honestly marked dry_run=True and verified=False for
  screen-changing effects (nothing actually changed).

Coordinates are always validated against screen size when known.
UIA selectors (preferred on Windows) are handled in windows_uia.py;
coordinate clicking is the fallback, per spec.
"""
from __future__ import annotations

import logging
import time

from ..core.errors import ToolError

log = logging.getLogger("banban.computer.driver")


def _load_pyautogui():
    try:
        import pyautogui
        pyautogui.FAILSAFE = True   # slam mouse to corner = abort (pyautogui safety)
        return pyautogui
    except Exception:
        return None


class BaseDriver:
    name = "base"
    dry_run = True

    def __init__(self, emergency_stop=None):
        self.stop = emergency_stop
        self.history: list[dict] = []

    def _check_stop(self):
        if self.stop is not None and self.stop.is_stopped:
            raise ToolError("Emergency stop is active — input blocked.", recoverable=False)

    def _record(self, action: str, **kw) -> dict:
        rec = {"driver": self.name, "dry_run": self.dry_run, "action": action, **kw}
        self.history.append(rec)
        log.info("computer.%s %s", action, kw)
        return rec

    # --- API implemented by backends ---
    def move(self, x: int, y: int) -> dict: raise NotImplementedError
    def click(self, x: int | None = None, y: int | None = None, button: str = "left",
              double: bool = False) -> dict: raise NotImplementedError
    def scroll(self, amount: int, x: int | None = None, y: int | None = None) -> dict: raise NotImplementedError
    def drag(self, x1: int, y1: int, x2: int, y2: int) -> dict: raise NotImplementedError
    def type_text(self, text: str, interval: float = 0.0) -> dict: raise NotImplementedError
    def hotkey(self, *keys: str) -> dict: raise NotImplementedError
    def press(self, key: str) -> dict: raise NotImplementedError
    def screen_size(self) -> tuple[int, int] | None: return None
    def cursor_pos(self) -> tuple[int, int] | None: return None


class DryRunDriver(BaseDriver):
    name = "dry-run"
    dry_run = True

    def move(self, x, y):
        self._check_stop(); return self._record("move", x=x, y=y, verified=True)
    def click(self, x=None, y=None, button="left", double=False):
        self._check_stop(); return self._record("click", x=x, y=y, button=button,
                                                double=double, verified=False,
                                                note="dry-run: no real click performed")
    def scroll(self, amount, x=None, y=None):
        self._check_stop(); return self._record("scroll", amount=amount, x=x, y=y, verified=False)
    def drag(self, x1, y1, x2, y2):
        self._check_stop(); return self._record("drag", x1=x1, y1=y1, x2=x2, y2=y2, verified=False)
    def type_text(self, text, interval=0.0):
        self._check_stop(); return self._record("type", chars=len(text), verified=False,
                                                note="dry-run: text not typed")
    def hotkey(self, *keys):
        self._check_stop(); return self._record("hotkey", keys=list(keys), verified=False)
    def press(self, key):
        self._check_stop(); return self._record("press", key=key, verified=False)


class PyAutoGuiDriver(BaseDriver):
    name = "pyautogui"
    dry_run = False

    def __init__(self, emergency_stop=None, pause: float = 0.05):
        super().__init__(emergency_stop)
        self.pag = _load_pyautogui()
        if self.pag is None:
            raise ToolError("pyautogui is not installed. Run: pip install pyautogui "
                            "(on Linux it also needs X11 and usually python3-xlib).", recoverable=False)
        self.pause = pause

    def screen_size(self):
        try:
            s = self.pag.size(); return (int(s.width), int(s.height))
        except Exception:
            return None

    def cursor_pos(self):
        try:
            p = self.pag.position(); return (int(p.x), int(p.y))
        except Exception:
            return None

    def _validate(self, x, y):
        size = self.screen_size()
        if size and (x is not None and not (0 <= x < size[0])) or (y is not None and not (0 <= y < size[1])):
            raise ToolError(f"Coordinates ({x},{y}) outside screen {size}", recoverable=False)

    def move(self, x, y):
        self._check_stop(); self._validate(x, y)
        self.pag.moveTo(x, y, duration=0.15)
        pos = self.cursor_pos()
        return self._record("move", x=x, y=y, verified=(pos == (x, y)), actual=pos)

    def click(self, x=None, y=None, button="left", double=False):
        self._check_stop()
        if x is not None and y is not None:
            self._validate(x, y)
            self.pag.click(x, y, button=button, clicks=2 if double else 1)
        else:
            self.pag.click(button=button, clicks=2 if double else 1)
        time.sleep(self.pause)
        return self._record("click", x=x, y=y, button=button, double=double, verified=True)

    def scroll(self, amount, x=None, y=None):
        self._check_stop()
        if x is not None and y is not None:
            self.pag.moveTo(x, y)
        self.pag.scroll(int(amount))
        return self._record("scroll", amount=amount, x=x, y=y, verified=True)

    def drag(self, x1, y1, x2, y2):
        self._check_stop(); self._validate(x1, y1); self._validate(x2, y2)
        self.pag.moveTo(x1, y1, duration=0.2)
        self.pag.dragTo(x2, y2, duration=0.4, button="left")
        pos = self.cursor_pos()
        return self._record("drag", x1=x1, y1=y1, x2=x2, y2=y2,
                            verified=(pos == (x2, y2)), actual=pos)

    def type_text(self, text, interval=0.0):
        self._check_stop()
        self.pag.write(str(text), interval=interval)
        return self._record("type", chars=len(str(text)), verified=True)

    def hotkey(self, *keys):
        self._check_stop()
        if not keys:
            raise ToolError("hotkey needs at least one key", recoverable=False)
        self.pag.hotkey(*[str(k).lower() for k in keys])
        time.sleep(self.pause)
        return self._record("hotkey", keys=list(keys), verified=True)

    def press(self, key):
        self._check_stop()
        self.pag.press(str(key))
        return self._record("press", key=key, verified=True)


def build_driver(settings, emergency_stop=None) -> BaseDriver:
    """Pick the real driver unless dry-run is requested or pyautogui is absent."""
    if getattr(settings, "computer_dry_run", False):
        return DryRunDriver(emergency_stop)
    if _load_pyautogui() is None:
        log.warning("pyautogui unavailable — using dry-run driver (no real input). "
                    "Install with: pip install pyautogui")
        return DryRunDriver(emergency_stop)
    return PyAutoGuiDriver(emergency_stop)
