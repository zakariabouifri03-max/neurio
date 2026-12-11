"""Built-in end-to-end check of the download engine, runnable without the GUI.

`HyperDownloadPro.exe --self-test [--report FILE]` starts a local HTTP server, downloads a
file with byte ranges and a file from a server without range support, checks the SHA-256
of both results, and exits with 0 on success. It is used by the test suite and by the
Windows build workflow to check the packaged executable.
"""
from __future__ import annotations

import asyncio
import hashlib
import logging
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional

from aiohttp import web

from hyperdownload.config import AUTO, AUTO_SEGMENTS, Settings
from hyperdownload.db import Store
from hyperdownload.engine.service import EngineService
from hyperdownload.models import Download, Status

PAYLOAD_SIZE = 6 * 1024 * 1024 + 12345
PAYLOAD = bytes((i * 131 + i // 251) & 0xFF for i in range(PAYLOAD_SIZE))
PAYLOAD_SHA = hashlib.sha256(PAYLOAD).hexdigest()


RANGE_REQUESTS: list[str] = []   # Range headers seen by the local server (checked by the self-test)


async def _range_file(request: web.Request) -> web.StreamResponse:
    header = request.headers.get("Range", "")
    RANGE_REQUESTS.append(header)
    if not header.startswith("bytes="):
        return web.Response(body=PAYLOAD, headers={"Accept-Ranges": "bytes"})
    start_s, _, end_s = header[6:].partition("-")
    start = int(start_s)
    end = int(end_s) if end_s else PAYLOAD_SIZE - 1
    end = min(end, PAYLOAD_SIZE - 1)
    body = PAYLOAD[start:end + 1]
    return web.Response(status=206, body=body, headers={
        "Accept-Ranges": "bytes",
        "Content-Range": f"bytes {start}-{end}/{PAYLOAD_SIZE}",
    })


async def _plain_file(request: web.Request) -> web.Response:
    # Deliberately ignores Range, like many simple servers.
    return web.Response(body=PAYLOAD)


class _LocalServer:
    def __init__(self) -> None:
        self.base = ""
        self._loop = asyncio.new_event_loop()
        self._ready = threading.Event()
        self._thread = threading.Thread(target=self._run, name="selftest-server", daemon=True)
        self._runner: Optional[web.AppRunner] = None

    def _run(self) -> None:
        asyncio.set_event_loop(self._loop)
        app = web.Application()
        app.router.add_get("/range.bin", _range_file)
        app.router.add_get("/plain.bin", _plain_file)
        self._runner = web.AppRunner(app, access_log=None)
        self._loop.run_until_complete(self._runner.setup())
        site = web.TCPSite(self._runner, "127.0.0.1", 0)
        self._loop.run_until_complete(site.start())
        port = site._server.sockets[0].getsockname()[1]  # noqa: SLF001 - ephemeral port lookup
        self.base = f"http://127.0.0.1:{port}"
        self._ready.set()
        self._loop.run_forever()

    def start(self) -> "_LocalServer":
        self._thread.start()
        self._ready.wait(10)
        return self

    def stop(self) -> None:
        async def close() -> None:
            if self._runner is not None:
                await self._runner.cleanup()
        fut = asyncio.run_coroutine_threadsafe(close(), self._loop)
        try:
            fut.result(10)
        finally:
            self._loop.call_soon_threadsafe(self._loop.stop)
            self._thread.join(5)


def _wait_finished(events: dict[int, threading.Event], rid: int, timeout: float) -> bool:
    return events[rid].wait(timeout)


def run(report: Optional[Path] = None, timeout: float = 120.0) -> int:
    lines: list[str] = []
    try:
        return _run(lines, report, timeout)
    except BaseException:  # noqa: BLE001 - always produce a report, even for unexpected errors
        import traceback
        lines.append("RESULT: ERROR (unexpected exception)")
        lines.append(traceback.format_exc())
        _write_report(lines, report)
        return 1


def _write_report(lines: list[str], report: Optional[Path]) -> None:
    if report is None:
        return
    report.parent.mkdir(parents=True, exist_ok=True)
    report.write_text("\n".join(lines) + "\n", encoding="utf-8")


def _run(lines: list[str], report: Optional[Path], timeout: float) -> int:
    import platform
    import aiohttp as aiohttp_module
    lines.append(f"python {platform.python_version()} on {platform.platform()}; "
                 f"frozen={getattr(sys, 'frozen', False)}; aiohttp {aiohttp_module.__version__}")

    def say(text: str) -> None:
        lines.append(text)
        try:
            print(text, flush=True)
        except (OSError, ValueError, AttributeError):   # windowed EXE has no console
            pass

    failures = 0
    server = _LocalServer().start()
    workdir = Path(tempfile.mkdtemp(prefix="hd-selftest-"))
    store = Store(workdir / "selftest.db")
    done: dict[int, threading.Event] = {}

    def notify(kind: str, rid: int) -> None:
        if kind == "finished" and rid in done:
            done[rid].set()

    service = EngineService(store, notify, backoff_base=0.05)
    settings = Settings(download_dir=str(workdir), speed_limit_kbps=0).normalized()
    service.configure(settings)
    service.start()
    try:
        cases = [
            ("range (segmented)", "/range.bin", True),
            ("no range support (single connection)", "/plain.bin", False),
        ]
        for label, path, expect_range in cases:
            rec = Download(url=server.base + path, dest_dir=str(workdir),
                           filename=Path(path).stem + ".bin", user_filename=True,
                           segments_count=AUTO_SEGMENTS, max_connections=AUTO,
                           conflict_policy="rename", status=Status.QUEUED)
            rec.id = store.insert(rec)
            done[rec.id] = threading.Event()
            RANGE_REQUESTS.clear()
            started = time.monotonic()
            service.start_job(rec)
            ok_wait = _wait_finished(done, rec.id, timeout)
            elapsed = time.monotonic() - started
            final = store.get(rec.id)
            target = Path(final.final_path) if final and final.final_path else None
            digest = hashlib.sha256(target.read_bytes()).hexdigest() if target and target.exists() else ""
            problems = []
            if not ok_wait:
                problems.append("timed out")
            if final is None or final.status != Status.COMPLETED:
                problems.append(f"status {final.status.value if final else 'missing'}: "
                                f"{final.error if final else ''}")
            if digest != PAYLOAD_SHA:
                problems.append("SHA-256 mismatch")
            if final is not None and bool(final.supports_range) != expect_range:
                problems.append(f"range support detected as {final.supports_range}")
            if expect_range and len(RANGE_REQUESTS) < 2:
                problems.append(f"expected a segmented download, saw {len(RANGE_REQUESTS)} range request(s)")
            if not expect_range and RANGE_REQUESTS:
                problems.append("range requests sent to a server without range support")
            if problems:
                failures += 1
                say(f"FAIL {label}: {'; '.join(problems)}")
            else:
                mb = PAYLOAD_SIZE / 1048576
                say(f"PASS {label}: {mb:.2f} MB verified in {elapsed:.2f} s, "
                    f"{len(RANGE_REQUESTS)} request(s)")
    finally:
        service.shutdown(timeout=10)
        server.stop()
        store.close()

    say("RESULT: " + ("OK" if failures == 0 else f"{failures} FAILED"))
    _write_report(lines, report)
    logging.getLogger("hyperdownload").info("self-test finished with %d failures", failures)
    return 0 if failures == 0 else 1


def main(argv: list[str]) -> int:
    report = None
    if "--report" in argv:
        index = argv.index("--report")
        if index + 1 < len(argv):
            report = Path(argv[index + 1])
    return run(report=report)


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
