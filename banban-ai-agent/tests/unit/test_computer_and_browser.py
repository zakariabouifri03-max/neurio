from app.computer.driver import DryRunDriver
from app.security.permissions import EmergencyStop
from app.core.errors import ToolError
import pytest

from app.browser.engine import BrowserEngine


def test_dry_run_driver_records_without_touching():
    d = DryRunDriver()
    r = d.click(10, 20)
    assert r["dry_run"] is True and r["verified"] is False
    r = d.type_text("hello")
    assert r["chars"] == 5
    assert len(d.history) == 2


def test_real_driver_path_with_fake_pyautogui(monkeypatch):
    """Exercise PyAutoGuiDriver logic with a fake backend (real one needs a display)."""
    import app.computer.driver as drv_mod

    calls = []

    class FakePos:
        x, y = 640, 480

    class FakePag:
        FAILSAFE = True

        def size(self):
            class S: width, height = 1920, 1080
            return S()

        def position(self):
            return FakePos()

        def moveTo(self, x, y, duration=0):
            calls.append(("moveTo", x, y)); FakePos.x, FakePos.y = x, y
            return FakePos()

        def click(self, *a, **k):
            calls.append(("click", a, k))

        def scroll(self, amt):
            calls.append(("scroll", amt))

        def dragTo(self, x, y, duration=0, button="left"):
            calls.append(("dragTo", x, y)); FakePos.x, FakePos.y = x, y

        def write(self, text, interval=0):
            calls.append(("write", text))

        def hotkey(self, *keys):
            calls.append(("hotkey", keys))

        def press(self, key):
            calls.append(("press", key))

    monkeypatch.setattr(drv_mod, "_load_pyautogui", lambda: FakePag())
    drv = drv_mod.PyAutoGuiDriver(pause=0)
    assert drv.dry_run is False
    assert drv.move(640, 480)["verified"] is True
    assert drv.click(100, 200)["verified"] is True
    assert drv.type_text("hi")["verified"] is True
    assert drv.hotkey("ctrl", "s")["verified"] is True
    with pytest.raises(ToolError):
        drv.move(99999, 10)  # outside screen


def test_driver_respects_emergency_stop():
    stop = EmergencyStop(); stop.stop()
    d = DryRunDriver(emergency_stop=stop)
    with pytest.raises(ToolError):
        d.move(1, 1)


# ---------------------------------------------------------------- fake browser
class FakeResponse:
    status = 200


class FakePage:
    def __init__(self):
        self.url = "about:blank"
        self._title = ""
        self.filled = {}

    def goto(self, url, **kw):
        self.url = url
        self._title = "Example Domain"
        return FakeResponse()

    def title(self):
        return self._title

    def inner_text(self, selector):
        return "Example Domain\nThis domain is for use in examples.\n"

    def content(self):
        return "<html><body><a href='https://example.com/a'>A</a></body></html>"

    def fill(self, selector, value, **kw):
        self.filled[selector] = value

    def input_value(self, selector):
        return self.filled.get(selector, "")

    def click(self, selector=None, **kw):
        self.url = "https://example.com/clicked"

    def get_by_text(self, text, exact=False):
        outer = self

        class _First:
            def click(self, timeout=None):
                outer.url = "https://example.com/text-click"

        obj = type("O", (), {})()
        obj.first = _First()
        return obj

    def eval_on_selector_all(self, sel, script):
        return ["https://example.com/a"]


class FakeDriver:
    def __init__(self):
        self.page = FakePage()
        self.started = False

    def start(self):
        self.started = True

    def close(self):
        pass


def test_browser_engine_with_fake_driver(tmp_path):
    drv = FakeDriver()
    eng = BrowserEngine(tmp_path / "dl", driver=drv)
    r = eng.open("example.com")
    assert r["verified"] is True and r["url"].startswith("https://")
    assert eng.read_text()["verified"] is True
    assert "Example Domain" in eng.read_text()["text"]
    assert eng.fill("#q", "hello")["verified"] is True
    assert eng.extract_links()["links"] == ["https://example.com/a"]
    eng.close()


def test_browser_without_playwright_is_honest(tmp_path, monkeypatch):
    import app.browser.engine as be
    monkeypatch.setattr(be, "playwright_available", lambda: (False, "not installed"))
    eng = BrowserEngine(tmp_path / "dl")
    with pytest.raises(ToolError, match="not installed"):
        eng.open("https://example.com")
