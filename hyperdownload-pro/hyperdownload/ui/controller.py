"""Application controller: owns records, the scheduler, statistics and engine callbacks.

Everything the UI does to downloads goes through this class. Engine events arrive on
the engine thread and are re-emitted as Qt signals, so all UI-facing state changes
happen on the GUI thread.
"""
from __future__ import annotations

import logging
import os
import shutil
import time
from collections import deque
from typing import Optional

from PySide6.QtCore import QObject, QTimer, Signal

from hyperdownload.config import AUTO_SEGMENTS, PART_SUFFIX, Settings
from hyperdownload.db import Store
from hyperdownload.engine.service import EngineService
from hyperdownload.models import Download, Priority, Status
from hyperdownload.system_stats import SystemStats
from hyperdownload.util import validate_url

log = logging.getLogger("hyperdownload.controller")

HISTORY_POINTS = 120
LIFETIME_KEY = "lifetime_bytes"
_INTERRUPTED = (Status.PROBING, Status.DOWNLOADING, Status.VERIFYING, Status.WAITING)


class _EngineBridge(QObject):
    event = Signal(str, int)


class DownloadController(QObject):
    changed = Signal()                 # statuses / membership changed
    message = Signal(str, str)         # (level: info|success|warn|error, text)
    conflict = Signal(int)             # a download needs a file-name decision
    stats = Signal(dict)               # emitted once per second
    finished_notice = Signal(str, str, bool)   # (title, text, is_error) for tray notifications

    def __init__(self, store: Store, settings: Settings, parent: QObject | None = None):
        super().__init__(parent)
        self.store = store
        self.settings = settings.normalized()
        self.downloads: dict[int, Download] = {}
        self._pending_cancel: set[int] = set()
        self._pending_remove: dict[int, bool] = {}

        self._bridge = _EngineBridge(self)
        self._bridge.event.connect(self._on_engine_event)
        self.engine = EngineService(store, self._from_engine_thread)
        self.engine.configure(self.settings)
        self.engine.start()

        self.system = SystemStats()
        self._traffic_last = 0
        self._last_tick = time.monotonic()
        self._active_seconds = 0.0
        self._lifetime_base = int(self.store.kv_get(LIFETIME_KEY, 0) or 0)
        self._lifetime_saved_at = time.monotonic()
        self.speed_history: deque[float] = deque([0.0] * HISTORY_POINTS, maxlen=HISTORY_POINTS)
        self.current_speed = 0.0
        self.average_speed = 0.0

        self._load()
        self._timer = QTimer(self)
        self._timer.setInterval(1000)
        self._timer.timeout.connect(self._tick)
        self._timer.start()

    # ------------------------------------------------------------ loading
    def _load(self) -> None:
        for rec in self.store.all():
            if rec.status in _INTERRUPTED:
                # The app was closed mid-transfer: keep the partial file. With Auto Resume the
                # download is queued again at once; otherwise the user resumes it manually.
                rec.status = Status.QUEUED if self.settings.auto_resume else Status.PAUSED
                rec.error = ("" if self.settings.auto_resume else
                             "Interrupted when the application closed. Resume to continue.")
                rec.speed = 0.0
                self.store.update(rec)
            self.downloads[rec.id] = rec
        self._pump()

    def _from_engine_thread(self, kind: str, rid: int) -> None:
        self._bridge.event.emit(kind, rid)

    # ----------------------------------------------------------- queries
    def get(self, rid: int) -> Optional[Download]:
        return self.downloads.get(rid)

    def all(self) -> list[Download]:
        return sorted(self.downloads.values(), key=lambda d: (d.created_at, d.id))

    def active(self) -> list[Download]:
        return [d for d in self.all() if d.status not in (Status.COMPLETED, Status.FAILED, Status.CANCELLED)]

    def completed(self) -> list[Download]:
        return [d for d in self.all() if d.status == Status.COMPLETED]

    def history(self) -> list[Download]:
        return sorted(self.downloads.values(), key=lambda d: (-d.created_at, -d.id))

    def count_running(self) -> int:
        return len(self.engine.running_ids())

    def count_queued(self) -> int:
        return sum(1 for d in self.downloads.values() if d.status == Status.QUEUED)

    # ------------------------------------------------------------ actions
    def add(self, url: str, dest_dir: str, filename: str = "", segments: int | None = None,
            connections: int | None = None, priority: Priority = Priority.NORMAL,
            sha256: str = "", start: bool = True) -> Download:
        """Validate and queue a download. Raises ValueError with a user-facing message."""
        url = validate_url(url)
        dest_dir = (dest_dir or self.settings.download_dir).strip()
        if not dest_dir:
            raise ValueError("Choose a folder to save the file in.")
        os.makedirs(dest_dir, exist_ok=True)
        sha256 = (sha256 or "").strip().lower()
        if sha256 and (len(sha256) != 64 or any(c not in "0123456789abcdef" for c in sha256)):
            raise ValueError("The SHA-256 checksum must be 64 hexadecimal characters.")
        filename = (filename or "").strip()
        rec = Download(
            url=url,
            dest_dir=dest_dir,
            filename=filename,
            user_filename=bool(filename),
            segments_count=segments or self.settings.default_segments or AUTO_SEGMENTS,
            max_connections=connections or self.settings.max_connections,
            priority=priority,
            sha256=sha256,
            conflict_policy=self.settings.conflict_policy,
            status=Status.QUEUED if start else Status.PAUSED,
        )
        if not start:
            rec.error = "Added to the list. Resume when you are ready."
        self.store.insert(rec)
        self.downloads[rec.id] = rec
        self.changed.emit()
        self._pump()
        return rec

    def pause(self, rid: int) -> None:
        rec = self.get(rid)
        if rec is None:
            return
        if self.engine.pause(rid):
            return  # the job reports PAUSED itself once it has stopped
        if rec.status == Status.QUEUED:
            rec.status = Status.PAUSED
            rec.error = ""
            self.store.update(rec)
            self.changed.emit()
            self._pump()

    def resume(self, rid: int) -> None:
        rec = self.get(rid)
        if rec is None or self.engine.is_running(rid):
            return
        if rec.status not in (Status.PAUSED, Status.FAILED, Status.CANCELLED):
            return
        rec.status = Status.QUEUED
        rec.error = ""
        self.store.update(rec)
        self.changed.emit()
        self._pump()

    def pause_all(self) -> None:
        for rec in self.all():
            if rec.status in (Status.QUEUED, Status.PROBING, Status.DOWNLOADING, Status.WAITING):
                self.pause(rec.id)

    def resume_all(self) -> None:
        for rec in self.all():
            if rec.status == Status.PAUSED:
                self.resume(rec.id)

    def cancel(self, rid: int) -> None:
        rec = self.get(rid)
        if rec is None:
            return
        if self.engine.is_running(rid):
            self._pending_cancel.add(rid)
            self.engine.cancel(rid)
            return
        self._discard_partial(rec)
        rec.status = Status.CANCELLED
        rec.error = ""
        rec.speed = 0.0
        self.store.update(rec)
        self.changed.emit()
        self._pump()

    def set_priority(self, rid: int, priority: Priority) -> None:
        rec = self.get(rid)
        if rec is None:
            return
        rec.priority = priority
        self.store.update(rec)
        self._pump()
        self.changed.emit()

    def remove(self, rid: int, delete_file: bool = False) -> None:
        """Remove a download from the list. Files are only deleted when `delete_file` is True."""
        rec = self.get(rid)
        if rec is None:
            return
        if self.engine.is_running(rid):
            self._pending_remove[rid] = delete_file
            self._pending_cancel.add(rid)
            self.engine.cancel(rid)
            return
        self._forget(rec, delete_file)

    def _forget(self, rec: Download, delete_file: bool) -> None:
        self._discard_partial(rec)
        if delete_file and rec.final_path and os.path.exists(rec.final_path):
            try:
                os.remove(rec.final_path)
            except OSError as exc:
                self.message.emit("error", f"Could not delete {rec.filename}: {exc}")
        self.store.delete(rec.id)
        self.downloads.pop(rec.id, None)
        self.changed.emit()

    def _discard_partial(self, rec: Download) -> None:
        part = rec.part_path or (rec.final_path + PART_SUFFIX if rec.final_path else "")
        if part and os.path.exists(part):
            try:
                os.remove(part)
            except OSError as exc:
                log.warning("Could not remove partial file %s: %s", part, exc)
        if rec.id is not None:
            self.store.delete_segments(rec.id)
        rec.part_path = ""
        rec.downloaded = 0 if rec.status != Status.COMPLETED else rec.downloaded

    def retry(self, rid: int) -> None:
        rec = self.get(rid)
        if rec is None or rec.status not in (Status.FAILED, Status.CANCELLED):
            return
        if rec.status == Status.CANCELLED and not rec.part_path:
            # nothing to resume: start the download from scratch
            rec.final_path = ""
            rec.part_path = ""
            rec.downloaded = 0
        self.resume(rid)

    def resolve_conflict(self, rid: int, choice: str) -> None:
        if choice not in ("overwrite", "rename", "cancel"):
            return
        if not self.engine.resolve_conflict(rid, choice):
            self.message.emit("warn", "That download is no longer waiting for a decision.")

    def clear_history(self) -> int:
        """Forget every finished download. Files on disk are kept."""
        removed = 0
        for rec in list(self.downloads.values()):
            if rec.status.is_final:
                self.store.delete(rec.id)
                self.downloads.pop(rec.id, None)
                removed += 1
        self.changed.emit()
        return removed

    def remove_completed(self, rid: int) -> None:
        rec = self.get(rid)
        if rec is not None and rec.status.is_final:
            self._forget(rec, delete_file=False)

    def open_location(self, rid: int, select: bool = False) -> bool:
        from PySide6.QtCore import QUrl
        from PySide6.QtGui import QDesktopServices
        rec = self.get(rid)
        if rec is None:
            return False
        path = rec.final_path or os.path.join(rec.dest_dir, rec.filename)
        if select and os.path.exists(path):
            return reveal_in_folder(path)
        target = path if os.path.exists(path) and not select else os.path.dirname(path)
        return QDesktopServices.openUrl(QUrl.fromLocalFile(target))

    def apply_settings(self, settings: Settings) -> None:
        self.settings = settings.normalized()
        self.store.kv_set("settings", self.settings.to_dict())
        self.engine.configure(self.settings)
        self._pump()
        self.changed.emit()

    def shutdown(self) -> None:
        self.engine.shutdown(timeout=10)
        for rec in self.downloads.values():
            if rec.status in _INTERRUPTED or rec.status == Status.QUEUED:
                rec.status = Status.PAUSED
                rec.speed = 0.0
                self.store.update(rec)
        self.store.kv_set(LIFETIME_KEY, self._lifetime())

    # ---------------------------------------------------------- scheduler
    def _pump(self) -> None:
        """Start queued downloads, highest priority and oldest first, up to the concurrency limit."""
        slots = self.settings.max_simultaneous - self.count_running()
        if slots <= 0:
            return
        queued = sorted((d for d in self.downloads.values()
                         if d.status == Status.QUEUED and not self.engine.is_running(d.id)),
                        key=lambda d: (-int(d.priority), d.created_at, d.id))
        for rec in queued[:slots]:
            self.engine.start_job(rec)

    # ------------------------------------------------------- engine events
    def _on_engine_event(self, kind: str, rid: int) -> None:
        rec = self.downloads.get(rid)
        if kind == "status":
            self.changed.emit()
        elif kind == "conflict":
            self.conflict.emit(rid)
        elif kind == "finished":
            self._on_finished(rid, rec)

    def _on_finished(self, rid: int, rec: Optional[Download]) -> None:
        if rec is None:
            return
        pending_remove = self._pending_remove.pop(rid, None)
        if rid in self._pending_cancel:
            self._pending_cancel.discard(rid)
            if pending_remove is not None:
                self._forget(rec, pending_remove)
                self._pump()
                return
            if rec.status != Status.COMPLETED:  # a cancel that arrived after completion is ignored
                self._discard_partial(rec)
                rec.status = Status.CANCELLED
                self.store.update(rec)
        if rec.status == Status.COMPLETED:
            self.message.emit("success", f"Download complete: {rec.filename}")
            self.finished_notice.emit("Download complete", rec.filename, False)
        elif rec.status == Status.FAILED:
            self.message.emit("error", f"{rec.filename or rec.url}: {rec.error}")
            self.finished_notice.emit("Download failed", f"{rec.filename or rec.url}: {rec.error}", True)
        elif rec.status == Status.PAUSED and rec.error == "":
            self.message.emit("info", f"Paused: {rec.filename or rec.url}")
        self.changed.emit()
        self._pump()

    # ------------------------------------------------------------- ticking
    def _lifetime(self) -> int:
        return self._lifetime_base + self.engine.traffic.total

    def _tick(self) -> None:
        now = time.monotonic()
        dt = max(1e-3, now - self._last_tick)
        self._last_tick = now
        total = self.engine.traffic.total
        delta = total - self._traffic_last
        self._traffic_last = total
        self.current_speed = delta / dt
        running = self.count_running()
        if running:
            self._active_seconds += dt
        self.average_speed = total / self._active_seconds if self._active_seconds > 0 else 0.0
        self.speed_history.append(self.current_speed)

        if now - self._lifetime_saved_at >= 10:
            self.store.kv_set(LIFETIME_KEY, self._lifetime())
            self._lifetime_saved_at = now

        sysinfo = self.system.sample()
        remaining = sum(max(0, d.total_size - d.downloaded) for d in self.active()
                        if d.total_size and d.status == Status.DOWNLOADING)
        eta = remaining / self.current_speed if self.current_speed > 0 and remaining else None
        disk_free = disk_total = None
        try:
            usage = shutil.disk_usage(self.settings.download_dir)
            disk_free, disk_total = usage.free, usage.total
        except OSError:
            pass
        details = []
        for rec in self.active():
            if rec.status == Status.DOWNLOADING:
                info = self.engine.job_details(rec.id) or {}
                details.append({"id": rec.id, "name": rec.filename or rec.url, "speed": rec.speed,
                                "connections": rec.connections, "ceiling": info.get("ceiling"),
                                "profile": info.get("profile")})
        self.stats.emit({
            "eta": eta,
            "remaining": remaining,
            "disk_free": disk_free,
            "disk_total": disk_total,
            "details": details,
            "speed": self.current_speed,
            "average": self.average_speed,
            "lifetime": self._lifetime(),
            "session": total,
            "active": running,
            "queued": self.count_queued(),
            "completed": sum(1 for d in self.downloads.values() if d.status == Status.COMPLETED),
            "cpu": sysinfo["cpu"],
            "ram_percent": sysinfo["ram_percent"],
            "ram_used": sysinfo["ram_used"],
            "ram_total": sysinfo["ram_total"],
            "app_ram": sysinfo["app_ram"],
            "app_cpu": sysinfo["app_cpu"],
            "net_rate": sysinfo["net_rate"],
            "history": list(self.speed_history),
        })


def reveal_in_folder(path: str) -> bool:
    """Open Explorer with the file selected (Windows); elsewhere open its folder."""
    import subprocess
    import sys
    if sys.platform == "win32":
        subprocess.Popen(["explorer", "/select,", os.path.normpath(path)])
        return True
    from PySide6.QtCore import QUrl
    from PySide6.QtGui import QDesktopServices
    return QDesktopServices.openUrl(QUrl.fromLocalFile(os.path.dirname(path)))
