"""Domain model: download status, priority and the Download record."""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from enum import Enum, IntEnum
from typing import Optional
from urllib.parse import urlsplit


class Status(str, Enum):
    QUEUED = "queued"
    PROBING = "probing"
    DOWNLOADING = "downloading"
    WAITING = "waiting"          # waiting for the user to resolve a file-name conflict
    VERIFYING = "verifying"
    PAUSED = "paused"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"

    @property
    def label(self) -> str:
        return _STATUS_LABELS[self]

    @property
    def is_active(self) -> bool:
        return self in (Status.PROBING, Status.DOWNLOADING, Status.WAITING, Status.VERIFYING)

    @property
    def is_final(self) -> bool:
        return self in (Status.COMPLETED, Status.FAILED, Status.CANCELLED)


_STATUS_LABELS = {
    Status.QUEUED: "Queued",
    Status.PROBING: "Connecting",
    Status.DOWNLOADING: "Downloading",
    Status.WAITING: "Needs confirmation",
    Status.VERIFYING: "Verifying",
    Status.PAUSED: "Paused",
    Status.COMPLETED: "Completed",
    Status.FAILED: "Failed",
    Status.CANCELLED: "Cancelled",
}


class Priority(IntEnum):
    LOW = 0
    NORMAL = 1
    HIGH = 2

    @property
    def label(self) -> str:
        return {Priority.LOW: "Low", Priority.NORMAL: "Normal", Priority.HIGH: "High"}[self]


@dataclass
class Download:
    url: str
    dest_dir: str
    filename: str = ""
    user_filename: bool = False
    id: Optional[int] = None
    final_url: str = ""
    final_path: str = ""
    part_path: str = ""
    total_size: Optional[int] = None
    downloaded: int = 0
    status: Status = Status.QUEUED
    error: str = ""
    segments_count: int = 16
    max_connections: int = 8
    priority: Priority = Priority.NORMAL
    supports_range: bool = False
    etag: str = ""
    last_modified: str = ""
    sha256: str = ""
    conflict_policy: str = "ask"
    created_at: float = field(default_factory=time.time)
    updated_at: float = field(default_factory=time.time)
    completed_at: Optional[float] = None
    avg_speed: float = 0.0            # bytes/s over the whole transfer (stored on completion)
    speed: float = 0.0                # runtime only, not persisted
    connections: int = 0              # runtime only, not persisted

    @property
    def progress(self) -> float:
        if not self.total_size:
            return 1.0 if self.status == Status.COMPLETED else 0.0
        return min(1.0, self.downloaded / self.total_size)

    @property
    def host(self) -> str:
        return urlsplit(self.url).hostname or ""

    @property
    def remaining(self) -> Optional[int]:
        return None if self.total_size is None else max(0, self.total_size - self.downloaded)
