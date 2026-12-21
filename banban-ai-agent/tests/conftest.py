import os
import sys
from pathlib import Path

# headless Qt for UI tests (minimal platform works without a display)
os.environ.setdefault("QT_QPA_PLATFORM", "minimal")

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import pytest  # noqa: E402


@pytest.fixture()
def workspace(tmp_path):
    ws = tmp_path / "workspace"
    ws.mkdir()
    return ws


@pytest.fixture()
def settings(workspace):
    from app.config import Settings
    s = Settings()
    s.computer_dry_run = True
    s.browser_headless = True
    return s


@pytest.fixture()
def services(tmp_path, workspace, settings):
    from app.factory import build_services
    db_path = tmp_path / "banban-test.db"
    svc = build_services(settings, confirm=lambda t, d: True,
                         db_path=db_path, workspace=workspace)
    # sensitive ops auto-approved here; dedicated tests use their own services
    yield svc
    svc.close()


@pytest.fixture()
def engine(services):
    return services.engine
