"""Engine thread: owns the asyncio loop that runs every download job.

The UI thread talks to this service through thread-safe methods only. Events
("status", "conflict", "finished") are reported through the `notify` callback,
which is invoked on the engine thread.
"""
from __future__ import annotations

import asyncio
import concurrent.futures
import logging
import ssl
import sys
import threading
from typing import Callable, Optional

import aiohttp

from hyperdownload.config import USER_AGENT, Settings
from hyperdownload.db import Store
from hyperdownload.engine.job import DownloadJob, JobSettings
from hyperdownload.engine.limiter import RateLimiter, TrafficCounter
from hyperdownload.engine.probe import ProbeResult, probe
from hyperdownload.models import Download

log = logging.getLogger("hyperdownload.engine")
NotifyFn = Callable[[str, int], None]


def make_ssl_context() -> ssl.SSLContext:
    """Windows uses its own certificate store; elsewhere prefer the certifi bundle."""
    if sys.platform != "win32":
        try:
            import certifi
            return ssl.create_default_context(cafile=certifi.where())
        except Exception:  # noqa: BLE001 - certifi is optional
            pass
    return ssl.create_default_context()


class EngineService:
    def __init__(self, store: Store, notify: NotifyFn, ssl_context: ssl.SSLContext | None = None,
                 backoff_base: float = 1.0):
        self.store = store
        self.backoff_base = backoff_base
        self._notify_cb = notify
        self._ssl = ssl_context or make_ssl_context()
        self.loop = asyncio.new_event_loop()
        self._thread = threading.Thread(target=self._run_loop, name="hd-engine", daemon=True)
        self.limiter = RateLimiter(0)
        self.traffic = TrafficCounter()
        self._lock = threading.Lock()
        self._jobs: dict[int, tuple[concurrent.futures.Future, DownloadJob]] = {}
        self._settings = JobSettings(ssl_context=self._ssl)
        self._started = False
        self._closed = False

    # ----------------------------------------------------------- lifecycle
    def start(self) -> None:
        if not self._started:
            self._started = True
            self._thread.start()

    def _run_loop(self) -> None:
        asyncio.set_event_loop(self.loop)
        self.loop.run_forever()
        self.loop.close()

    def configure(self, settings: Settings) -> None:
        """Apply settings. Bandwidth changes take effect immediately; others apply to new jobs."""
        self.limiter.set_rate(settings.speed_limit_kbps * 1024)
        self._settings = JobSettings(
            max_connections=settings.max_connections,
            performance_mode=settings.performance_mode,
            auto_optimize=settings.auto_optimize,
            retries=settings.retries,
            timeout_s=float(settings.timeout_s),
            backoff_base=self.backoff_base,
            ssl_context=self._ssl,
        )

    def shutdown(self, timeout: float = 10.0) -> None:
        """Pause every running job, wait briefly for them to save state, then stop the loop."""
        if self._closed:
            return
        self._closed = True
        with self._lock:
            entries = list(self._jobs.values())
        for _, job in entries:
            job.stop_reason = job.stop_reason or "pause"
            self.loop.call_soon_threadsafe(self._cancel_task, job)
        concurrent.futures.wait([fut for fut, _ in entries], timeout=timeout)
        if self._started:
            self.loop.call_soon_threadsafe(self.loop.stop)
            self._thread.join(timeout=3)

    # ------------------------------------------------------------- jobs
    def start_job(self, rec: Download) -> None:
        cfg = JobSettings(
            max_connections=rec.max_connections,
            performance_mode=self._settings.performance_mode,
            auto_optimize=self._settings.auto_optimize,
            retries=self._settings.retries,
            timeout_s=self._settings.timeout_s,
            backoff_base=self.backoff_base,
            ssl_context=self._ssl,
        )
        job = DownloadJob(rec, store=self.store, limiter=self.limiter, traffic=self.traffic,
                          settings=cfg, notify=self._notify_cb)
        fut = asyncio.run_coroutine_threadsafe(self._runner(job), self.loop)
        with self._lock:
            self._jobs[rec.id] = (fut, job)
        fut.add_done_callback(lambda _f, rid=rec.id: self._finished(rid))

    async def _runner(self, job: DownloadJob) -> None:
        job.task = asyncio.current_task()
        await job.run()

    def _finished(self, rid: int) -> None:
        with self._lock:
            self._jobs.pop(rid, None)
        self._notify_cb("finished", rid)

    @staticmethod
    def _cancel_task(job: DownloadJob) -> None:
        if job.task is not None:
            job.task.cancel()

    def _stop(self, rid: int, reason: str) -> bool:
        with self._lock:
            entry = self._jobs.get(rid)
        if entry is None:
            return False
        _, job = entry
        job.stop_reason = reason
        self.loop.call_soon_threadsafe(self._cancel_task, job)
        return True

    def pause(self, rid: int) -> bool:
        """Stop a running job and keep its partial file. Returns False if it was not running."""
        return self._stop(rid, "pause")

    def cancel(self, rid: int) -> bool:
        return self._stop(rid, "cancel")

    def job_details(self, rid: int) -> Optional[dict]:
        """Live engine state for one running download (thread-safe snapshot)."""
        with self._lock:
            entry = self._jobs.get(rid)
        if entry is None:
            return None
        job = entry[1]
        return {"profile": job.profile.value, "ceiling": job.ceiling(),
                "connections": job.rec.connections, "latency": job._latency}

    def is_running(self, rid: int) -> bool:
        with self._lock:
            return rid in self._jobs

    def running_ids(self) -> list[int]:
        with self._lock:
            return list(self._jobs)

    def resolve_conflict(self, rid: int, choice: str) -> bool:
        with self._lock:
            entry = self._jobs.get(rid)
        if entry is None:
            return False
        self.loop.call_soon_threadsafe(entry[1].resolve_conflict, choice)
        return True

    # ------------------------------------------------------------ probing
    def probe(self, url: str) -> concurrent.futures.Future:
        """Inspect a URL without downloading it. Resolves to a ProbeResult."""
        return asyncio.run_coroutine_threadsafe(self._probe(url), self.loop)

    async def _probe(self, url: str) -> ProbeResult:
        timeout = aiohttp.ClientTimeout(total=None, sock_connect=self._settings.timeout_s,
                                        sock_read=self._settings.timeout_s)
        connector = aiohttp.TCPConnector(ssl=self._ssl)
        async with aiohttp.ClientSession(connector=connector, timeout=timeout,
                                         headers={"User-Agent": USER_AGENT,
                                                  "Accept-Encoding": "identity"}) as session:
            return await probe(session, url, timeout)

