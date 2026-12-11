"""Shared fixtures: an isolated database, an engine service and a live local test server."""
from __future__ import annotations

import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "tests"))

from hyperdownload.db import Store  # noqa: E402
from hyperdownload.engine.job import JobSettings  # noqa: E402
from hyperdownload.engine.service import EngineService  # noqa: E402
from hyperdownload.models import Download, Priority, Status  # noqa: E402
from testserver import TestServer  # noqa: E402


@pytest.fixture(scope="session")
def server():
    srv = TestServer().start()
    yield srv
    srv.stop()


class Env:
    def __init__(self, tmp: Path):
        self.tmp = tmp
        self.dest = tmp / "downloads"
        self.dest.mkdir()
        self.store = Store(tmp / "test.db")
        self.events: list[tuple[str, int]] = []
        self.engine = EngineService(self.store, lambda kind, rid: self.events.append((kind, rid)),
                                    backoff_base=0.05)
        self.engine.start()
        self.engine.configure(_defaults())

    def add(self, url: str, segments: int = 16, connections: int = 8, **kw) -> Download:
        rec = Download(url=url, dest_dir=str(self.dest), segments_count=segments,
                       max_connections=connections, priority=kw.pop("priority", Priority.NORMAL),
                       **kw)
        self.store.insert(rec)
        return rec

    def start(self, rec: Download) -> None:
        self.engine.start_job(rec)

    def wait_idle(self, rec: Download, timeout: float = 90.0) -> Download:
        """Block until the job has ended (completed, failed, cancelled or paused)."""
        deadline = time.time() + timeout
        while time.time() < deadline:
            if not self.engine.is_running(rec.id):
                break
            time.sleep(0.02)
        else:
            raise TimeoutError(f"download {rec.id} still running after {timeout}s")
        return self.store.get(rec.id)

    def run(self, rec: Download, timeout: float = 90.0) -> Download:
        self.start(rec)
        return self.wait_idle(rec, timeout)

    def close(self) -> None:
        self.engine.shutdown(timeout=10)
        self.store.close()


def _defaults():
    from hyperdownload.config import Settings
    s = Settings().normalized()
    s.retries = 3
    s.timeout_s = 10
    return s


@pytest.fixture
def env(tmp_path):
    e = Env(tmp_path)
    yield e
    e.close()


__all__ = ["Env", "JobSettings", "Status"]
