"""UI smoke tests (offscreen/minimal Qt platform, no display needed)."""
import os
import sys
import time

os.environ.setdefault("QT_QPA_PLATFORM", "minimal")

import pytest

pytest.importorskip("PySide6")


@pytest.fixture(scope="module")
def qapp():
    from PySide6.QtWidgets import QApplication
    app = QApplication.instance() or QApplication(sys.argv[:1])
    yield app


def test_main_window_constructs_and_runs_task(qapp, tmp_path):
    from app.config import Settings
    from app.factory import build_services
    from app.ui.main_window import MainWindow

    ws = tmp_path / "ws"; ws.mkdir()
    settings = Settings(); settings.computer_dry_run = True
    svc = build_services(settings, confirm=lambda t, d: True,
                         db_path=tmp_path / "ui.db", workspace=ws)
    win = MainWindow(svc)
    win.show()
    qapp.processEvents()
    # navigate every page — must not crash
    for i in range(win.stack.count()):
        win.stack.setCurrentIndex(i)
        qapp.processEvents()
    # submit a real task through the UI worker path
    win._submit('Create a file called ui-hello.txt saying hello from the UI test')
    deadline = time.time() + 20
    while time.time() < deadline:
        qapp.processEvents()
        if win._worker is None and (ws / "ui-hello.txt").exists():
            break
        time.sleep(0.05)
    assert (ws / "ui-hello.txt").is_file()
    assert "hello from the UI test" in (ws / "ui-hello.txt").read_text()
    assert "COMPLETED" in win.state_pill.text()
    win.close()
    svc.close()


def test_settings_save_and_provider_test_ui_wiring(qapp, tmp_path):
    from app.config import Settings
    from app.factory import build_services
    from app.ui.main_window import MainWindow

    ws = tmp_path / "ws2"; ws.mkdir()
    settings = Settings(); settings.computer_dry_run = True
    svc = build_services(settings, confirm=lambda t, d: True,
                         db_path=tmp_path / "ui2.db", workspace=ws)
    win = MainWindow(svc)
    win._save_settings()  # must not raise with defaults
    assert svc.ctx.provider.info.name == "offline"
    win.close()
    svc.close()
