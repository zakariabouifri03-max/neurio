"""One download job: probe, plan segments, fetch them in parallel, verify and finalize.

Design notes
- Segments are written at their byte offsets inside one pre-allocated `.hdpart` file.
  Because every byte lands at its final position, the segments are merged in order
  by construction; finalisation only verifies every range and renames the file.
- Progress per segment is saved to SQLite, so an interrupted job resumes from the
  last saved byte (`Range: bytes=N-`) instead of starting again.
- A file is only split when the server answers a `Range` probe with 206 and a
  Content-Range that names the total size. Anything else uses one connection.
"""
from __future__ import annotations

import asyncio
import logging
import os
import random
import re
import ssl
import time
from collections import deque
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Optional

import aiohttp

from hyperdownload.config import AUTO, CHUNK_SIZE, MAX_CONNECTIONS_LIMIT, PART_SUFFIX, USER_AGENT
from hyperdownload.db import Store
from hyperdownload.engine.errors import (FatalError, RangeNotSupported, RemoteChanged,
                                         RetryableError, UserStop)
from hyperdownload.engine.limiter import RateLimiter, TrafficCounter
from hyperdownload.engine.probe import ProbeResult, probe, raise_for_status
from hyperdownload.engine.profiles import (PROFILE_SPECS, NetworkProfile, auto_ceiling, classify,
                                           step_connections)
from hyperdownload.engine.segments import Segment, plan_segments
from hyperdownload.models import Download, Status
from hyperdownload.util import sha256_file, unique_path

log = logging.getLogger("hyperdownload.engine")

NotifyFn = Callable[[str, int], None]   # (event name, download id); called on the engine thread


@dataclass
class JobSettings:
    max_connections: int = AUTO          # AUTO (0) or a fixed count from the connection ladder
    performance_mode: str = "maximum"
    auto_optimize: bool = True
    retries: int = 5
    timeout_s: float = 30.0
    backoff_base: float = 1.0
    backoff_max: float = 20.0
    sample_interval: float = 1.5
    ssl_context: Optional[ssl.SSLContext] = None


class DownloadJob:
    """Runs a single Download record. Created and driven entirely on the engine loop."""

    def __init__(self, rec: Download, *, store: Store, limiter: RateLimiter,
                 traffic: TrafficCounter, settings: JobSettings, notify: NotifyFn):
        self.rec = rec
        self.store = store
        self.limiter = limiter
        self.traffic = traffic
        self.cfg = settings
        self.notify = notify
        self.stop_reason: Optional[str] = None      # "pause" or "cancel", set by the service
        self.task: Optional[asyncio.Task] = None    # the task running this job, set on the loop
        self.segments: list[Segment] = []
        self.range_mode = False
        self.total: Optional[int] = rec.total_size
        self._fh: Any = None
        self._session: Optional[aiohttp.ClientSession] = None
        self._timeout: Optional[aiohttp.ClientTimeout] = None
        self._tasks: set[asyncio.Task] = set()
        self._target = 1
        self._retire = 0
        self._error_events = 0
        self._decision: Optional[asyncio.Future] = None
        self._loop: Optional[asyncio.AbstractEventLoop] = None
        self._window = 0
        self._best = 0.0
        self._frozen_until = 0.0
        self._sample_time = 0.0
        self._started = 0.0
        self.profile: NetworkProfile = NetworkProfile.NORMAL
        self._error_times: deque[float] = deque(maxlen=64)   # monotonic times of recent errors
        self._latency: Optional[float] = None                # smoothed time to response headers

    # ------------------------------------------------------------------ entry
    def resolve_conflict(self, choice: str) -> None:
        """Answer a file-name conflict. Must be called on the engine loop."""
        if self._decision is not None and not self._decision.done():
            self._decision.set_result(choice)

    async def run(self) -> None:
        self._loop = asyncio.get_running_loop()
        self._started = time.monotonic()
        rec = self.rec
        self._timeout = aiohttp.ClientTimeout(total=None, sock_connect=self.cfg.timeout_s,
                                              sock_read=self.cfg.timeout_s)
        connector_kwargs: dict[str, Any] = {"limit": MAX_CONNECTIONS_LIMIT + 4}
        if self.cfg.ssl_context is not None:
            connector_kwargs["ssl"] = self.cfg.ssl_context
        try:
            connector = aiohttp.TCPConnector(**connector_kwargs)
            async with aiohttp.ClientSession(
                    connector=connector, timeout=self._timeout,
                    headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"}) as session:
                self._session = session
                await self._prepare()
                await self._download()
                await self._finalize()
        except UserStop:
            rec.error = ""
            self._set_status(Status.CANCELLED)
        except asyncio.CancelledError:
            # Cancelled by the service: a pause keeps the partial file, a cancel is cleaned up
            # by the controller once the job has ended.
            self._set_status(Status.CANCELLED if self.stop_reason == "cancel" else Status.PAUSED)
        except FatalError as exc:
            log.warning("Download %s failed: %s", rec.id, exc)
            rec.error = str(exc)
            self._set_status(Status.FAILED)
        except Exception as exc:  # noqa: BLE001 - a job must never crash the engine
            log.exception("Unexpected error in download %s", rec.id)
            rec.error = f"Unexpected error: {exc}"
            self._set_status(Status.FAILED)
        finally:
            await self._cancel_workers()
            self._close_file()
            rec.speed = 0.0
            rec.connections = 0
            self._save()

    # ----------------------------------------------------------------- helpers
    def _set_status(self, status: Status) -> None:
        self.rec.status = status
        self.rec.updated_at = time.time()
        self._save()
        self.notify("status", self.rec.id)

    def _save(self) -> None:
        try:
            if self._fh is not None:
                self._fh.flush()  # never persist progress that is still in a Python buffer
            if self.rec.id is None:
                return
            self.store.update(self.rec)
            if self.segments and self.rec.status != Status.COMPLETED:
                self.store.save_segments(self.rec.id, [(s.index, s.start, s.end, s.done)
                                                       for s in self.segments])
        except Exception:  # noqa: BLE001 - a DB hiccup must not kill the transfer
            log.exception("Could not save state for download %s", self.rec.id)

    def _close_file(self) -> None:
        if self._fh is not None:
            try:
                self._fh.close()
            finally:
                self._fh = None

    def ceiling(self) -> int:
        """Highest connection count this job may use right now."""
        if self.cfg.max_connections != AUTO:
            return self.cfg.max_connections
        return auto_ceiling(self.profile, self.cfg.performance_mode)

    def _note_error(self) -> None:
        self._error_events += 1
        self._error_times.append(time.monotonic())

    def _note_latency(self, seconds: float) -> None:
        self._latency = seconds if self._latency is None else 0.8 * self._latency + 0.2 * seconds

    def _backoff(self, attempt: int, retry_after: float | None) -> float:
        # Retry delays follow the network profile: slow links back off longer.
        spec = PROFILE_SPECS[self.profile]
        scale_base = spec.retry_base_s / PROFILE_SPECS[NetworkProfile.NORMAL].retry_base_s
        scale_max = spec.retry_max_s / PROFILE_SPECS[NetworkProfile.NORMAL].retry_max_s
        if retry_after is not None:
            return min(retry_after, self.cfg.backoff_max * 3 * scale_max)
        cap = self.cfg.backoff_max * scale_max
        base = min(cap, self.cfg.backoff_base * scale_base * (2 ** (attempt - 1)))
        return base * random.uniform(0.8, 1.2)

    async def _with_retries(self, label: str, factory: Callable[[], Awaitable[Any]]) -> Any:
        attempt = 0
        while True:
            try:
                return await factory()
            except (RetryableError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
                attempt += 1
                self._note_error()
                if attempt > self.cfg.retries:
                    raise FatalError(f"{label} failed after {self.cfg.retries} retries: {exc}") from exc
                self.rec.error = f"{label}: connection problem, retry {attempt}/{self.cfg.retries}"
                await asyncio.sleep(self._backoff(attempt, getattr(exc, "retry_after", None)))

    def _open_part(self, existing: bool) -> None:
        part = self.rec.part_path
        try:
            os.makedirs(os.path.dirname(part) or ".", exist_ok=True)
            if existing:
                self._fh = open(part, "r+b")
            else:
                self._fh = open(part, "wb")
                if self.total:
                    self._fh.truncate(self.total)  # pre-allocate so every offset is writable
        except OSError as exc:
            raise FatalError(f"Cannot write the file {part}: {exc}") from exc

    # ------------------------------------------------------------------ phases
    async def _await_decision(self) -> str:
        self._decision = self._loop.create_future()
        self._set_status(Status.WAITING)
        self.notify("conflict", self.rec.id)
        try:
            choice = await self._decision
        finally:
            self._decision = None
        if choice == "cancel":
            raise UserStop()
        return choice

    async def _prepare(self) -> None:
        rec = self.rec
        self._set_status(Status.PROBING)
        res: ProbeResult = await self._with_retries(
            "Connecting", lambda: probe(self._session, rec.url, self._timeout))

        changed = (
            (rec.total_size is not None and res.total_size is not None
             and rec.total_size != res.total_size)
            or (bool(rec.etag) and bool(res.etag) and rec.etag != res.etag)
            or (bool(rec.last_modified) and bool(res.last_modified)
                and rec.last_modified != res.last_modified))

        rec.final_url = res.final_url
        rec.total_size = res.total_size
        rec.etag = res.etag
        rec.last_modified = res.last_modified
        rec.supports_range = res.supports_range
        self.total = res.total_size
        if not rec.user_filename:
            rec.filename = res.filename or rec.filename or "download.bin"
        self.range_mode = bool(res.supports_range and res.total_size)
        if not self.range_mode and res.total_size and res.total_size > 1 and rec.segments_count > 1:
            log.info("Download %s: server does not support ranges, using one connection", rec.id)

        plan = plan_segments(res.total_size, rec.segments_count if self.range_mode else 1)

        if not rec.final_path:  # first start: decide where the file will be saved
            target = os.path.join(rec.dest_dir, rec.filename or "download.bin")
            if os.path.exists(target):
                if rec.conflict_policy == "ask":
                    rec.conflict_policy = await self._await_decision()
                if rec.conflict_policy == "rename":
                    target = unique_path(target)
            rec.final_path = target
            rec.part_path = target + PART_SUFFIX

        saved = self.store.load_segments(rec.id) if rec.id is not None else []
        resumable = (
            self.range_mode and bool(saved) and not changed
            and os.path.exists(rec.part_path)
            and [(s[1], s[2]) for s in saved] == [(s.start, s.end) for s in plan])
        if resumable:
            self.segments = [Segment(idx, st, en, done=done) for idx, st, en, done in saved]
            self._open_part(existing=True)
            log.info("Resuming download %s from %d bytes", rec.id, sum(s.done for s in self.segments))
        else:
            if changed and rec.downloaded:
                log.info("Download %s: remote file changed, restarting", rec.id)
            self.segments = plan
            self._open_part(existing=False)
        rec.downloaded = sum(s.done for s in self.segments)
        rec.error = ""
        self._save()

    async def _download(self) -> None:
        if self._all_complete():
            return
        self._set_status(Status.DOWNLOADING)
        if self.range_mode:
            ceiling = self.ceiling()
            self._target = min(4, ceiling) if self.cfg.auto_optimize else ceiling
        else:
            self._target = 1
        while True:
            try:
                await self._run_pool()
                return
            except RangeNotSupported as exc:
                log.warning("Download %s: %s; falling back to one connection", self.rec.id, exc)
                self.range_mode = False
                self.rec.supports_range = False
                self.rec.error = "Server does not support parallel ranges; using one connection."
                self.segments = [Segment(0, 0, (self.total - 1) if self.total is not None else None)]
                self.rec.downloaded = 0
                self._target = 1
                self._save()

    async def _run_pool(self) -> None:
        self._apply_target()
        last_save = time.monotonic()
        self._sample_time = last_save
        try:
            while True:
                for task in [t for t in self._tasks if t.done()]:
                    self._tasks.discard(task)
                    if not task.cancelled() and task.exception() is not None:
                        raise task.exception()
                if self._all_complete():
                    return
                if not self._tasks:
                    self._apply_target()
                    if not self._tasks:
                        raise FatalError("Internal error: no worker available for remaining data.")
                await asyncio.sleep(0.2)
                now = time.monotonic()
                if now - self._sample_time >= self.cfg.sample_interval:
                    self._sample(now)
                if now - last_save >= 2.0:
                    self._save()
                    last_save = now
        finally:
            await self._cancel_workers()

    async def _cancel_workers(self) -> None:
        tasks = list(self._tasks)
        for task in tasks:
            task.cancel()
        if tasks:
            await asyncio.gather(*tasks, return_exceptions=True)
        self._tasks.clear()

    def _unfinished(self) -> int:
        return sum(1 for s in self.segments if not s.complete)

    def _all_complete(self) -> bool:
        return all(s.complete for s in self.segments)

    def _apply_target(self) -> None:
        """Start or retire workers so that the number of connections matches `_target`."""
        if len(self._tasks) > self._target:
            self._retire = len(self._tasks) - self._target
            return
        self._retire = 0
        wanted = min(self._target, self._unfinished())
        for _ in range(wanted - len(self._tasks)):
            self._tasks.add(asyncio.create_task(self._worker()))

    def _claim(self) -> Optional[Segment]:
        for seg in self.segments:
            if not seg.active and not seg.complete:
                seg.active = True
                return seg
        return None

    async def _worker(self) -> None:
        while True:
            if self._retire > 0:
                self._retire -= 1
                return
            seg = self._claim()
            if seg is None:
                return
            try:
                await self._fetch(seg)
            finally:
                seg.active = False

    async def _fetch(self, seg: Segment) -> None:
        attempt = 0
        while True:
            try:
                await self._stream(seg)
                return
            except (RetryableError, aiohttp.ClientError, asyncio.TimeoutError) as exc:
                attempt += 1
                self._note_error()
                if attempt > self.cfg.retries:
                    raise FatalError(
                        f"Segment {seg.index + 1} failed after {self.cfg.retries} retries: {exc}") from exc
                if not self.range_mode:
                    self._rollback(seg)  # a single stream cannot resume, so it restarts
                self.rec.error = (f"Connection problem on segment {seg.index + 1}, "
                                  f"retry {attempt}/{self.cfg.retries}")
                await asyncio.sleep(self._backoff(attempt, getattr(exc, "retry_after", None)))

    def _rollback(self, seg: Segment) -> None:
        self.rec.downloaded -= seg.done
        seg.done = 0
        seg.eof = False

    async def _stream(self, seg: Segment) -> None:
        if seg.complete:
            return
        headers = {}
        if self.range_mode:
            headers["Range"] = f"bytes={seg.position}-{seg.end}"
        requested = time.monotonic()
        async with self._session.get(self.rec.url, headers=headers, allow_redirects=True) as resp:
            self._note_latency(time.monotonic() - requested)
            status = resp.status
            if self.range_mode and status == 416:
                raise RemoteChanged("The server rejected the byte range; the file may have changed. "
                                    "Restart the download.")
            raise_for_status(status, resp.headers)
            if self.range_mode:
                if status != 206:
                    raise RangeNotSupported(f"server ignored the Range request (HTTP {status})")
                self._check_content_range(resp.headers.get("Content-Range", ""), seg)
            else:
                if status != 200:
                    raise FatalError(f"Unexpected HTTP status {status}.")
                if self.total is not None and resp.content_length not in (None, self.total):
                    raise RemoteChanged("The remote file size changed during download.")

            async for chunk in resp.content.iter_chunked(CHUNK_SIZE):
                remaining = seg.remaining
                if remaining is not None:
                    if remaining <= 0:
                        break
                    if len(chunk) > remaining:      # never write past this segment
                        chunk = chunk[:remaining]
                n = len(chunk)
                await self.limiter.acquire(n)
                self._write(seg.position, chunk)
                seg.done += n
                self.rec.downloaded += n
                self.traffic.total += n
                self._window += n

        if seg.length is not None and seg.done < seg.length:
            raise RetryableError("connection closed before the segment was complete")
        seg.eof = True

    def _check_content_range(self, value: str, seg: Segment) -> None:
        match = re.match(r"^\s*bytes\s+(\d+)-(\d+)/(\d+|\*)\s*$", value or "", re.I)
        if not match:
            raise RangeNotSupported("the Content-Range header is missing or invalid")
        first, last, total = int(match.group(1)), int(match.group(2)), match.group(3)
        if first != seg.position or (seg.end is not None and last != seg.end):
            raise RangeNotSupported("the server returned an unexpected byte range")
        if total != "*" and self.total is not None and int(total) != self.total:
            raise RemoteChanged("The remote file size changed during download.")

    def _write(self, position: int, data: bytes) -> None:
        try:
            self._fh.seek(position)
            self._fh.write(data)
        except OSError as exc:
            raise FatalError(f"Disk write failed: {exc}") from exc

    def _sample(self, now: float) -> None:
        dt = now - self._sample_time
        self._sample_time = now
        inst = self._window / dt if dt > 0 else 0.0
        self._window = 0
        rec = self.rec
        rec.speed = inst if rec.speed == 0 else 0.5 * rec.speed + 0.5 * inst
        rec.connections = sum(1 for s in self.segments if s.active)
        if inst > 0 and rec.error and rec.status == Status.DOWNLOADING:
            rec.error = ""
        recent_errors = sum(1 for t in self._error_times if now - t <= 60)
        profile = classify(inst, recent_errors, self._latency)
        if profile != self.profile:
            log.info("Download %s: network profile %s -> %s", rec.id, self.profile.value, profile.value)
            self.profile = profile
        if self.cfg.auto_optimize:
            self._optimize(inst, now)
        self._apply_target()

    def _optimize(self, inst: float, now: float) -> None:
        """Adjust the connection count from measured throughput.

        Errors lower the count at once. Otherwise the count grows while throughput
        improves by more than 10%, and shrinks when it falls below 85% of the best seen.
        Changes are followed by a 20 s pause so the measurement can settle.
        """
        ceiling = self.ceiling()
        if self._target > ceiling:            # e.g. the network profile dropped to slow
            self._target = ceiling
        if self._error_events:
            self._error_events = 0
            self._target = step_connections(self._target, -1, ceiling)
            self._best = inst
            self._frozen_until = now + 20
            return
        if now < self._frozen_until or inst <= 0:
            return
        cap = min(ceiling, self._unfinished())
        if self._target < cap and (self._best == 0 or inst > self._best * 1.10):
            self._best = max(self._best, inst)
            self._target = step_connections(self._target, +1, cap)
        elif self._target > 1 and self._best and inst < self._best * 0.85:
            self._target = step_connections(self._target, -1, ceiling)
            self._best = inst
            self._frozen_until = now + 20

    async def _finalize(self) -> None:
        rec = self.rec
        self._set_status(Status.VERIFYING)
        if not self._all_complete():
            raise FatalError("Some parts of the file are missing. Retry the download to fetch them.")
        if self.total is None:  # unknown size: the received length is now the file size
            received = sum(s.done for s in self.segments)
            self._fh.truncate(received)
            self.total = rec.total_size = received
        try:
            self._fh.flush()
            os.fsync(self._fh.fileno())
        except OSError:
            pass  # fsync is best effort; the size and checksum checks below still apply
        self._close_file()

        part = rec.part_path
        try:
            actual = os.path.getsize(part)
        except OSError as exc:
            raise FatalError(f"The downloaded data is missing: {exc}") from exc
        expected = rec.total_size if rec.total_size is not None else actual
        if actual != expected:
            self._discard_part()
            raise FatalError(f"Size mismatch: expected {expected} bytes, got {actual}. "
                             "The partial file was discarded; retry the download.")
        if rec.sha256:
            self._set_status(Status.VERIFYING)
            digest = await asyncio.to_thread(sha256_file, part)
            if digest.lower() != rec.sha256.strip().lower():
                self._discard_part()
                raise FatalError("SHA-256 mismatch: the file is corrupted and was discarded. "
                                 "Retry the download.")

        final = rec.final_path
        if rec.conflict_policy != "overwrite" and os.path.exists(final):
            final = unique_path(final)  # never overwrite a file the user has not confirmed
        try:
            os.replace(part, final)
        except OSError as exc:
            raise FatalError(f"Could not save the file: {exc}") from exc

        elapsed = max(1e-6, time.monotonic() - self._started)
        rec.final_path = final
        rec.filename = os.path.basename(final)
        rec.part_path = ""
        rec.downloaded = actual
        rec.completed_at = time.time()
        rec.avg_speed = actual / elapsed
        rec.speed = 0.0
        rec.connections = 0
        rec.error = ""
        if rec.id is not None:
            self.store.delete_segments(rec.id)
        self._set_status(Status.COMPLETED)

    def _discard_part(self) -> None:
        self._close_file()
        try:
            os.remove(self.rec.part_path)
        except OSError:
            pass
        self.segments = []
        self.rec.downloaded = 0
        if self.rec.id is not None:
            self.store.delete_segments(self.rec.id)
