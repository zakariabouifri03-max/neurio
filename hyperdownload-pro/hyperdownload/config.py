"""Application constants, data paths and persistent user settings."""
from __future__ import annotations

import os
import sys
from dataclasses import dataclass, field, fields
from pathlib import Path

from hyperdownload import __version__

APP_NAME = "HyperDownload Pro"
APP_ID = "HyperDownloadPro"
APP_VERSION = __version__
USER_AGENT = f"HyperDownloadPro/{APP_VERSION}"

KIB = 1024
MIB = 1024 * KIB
GIB = 1024 * MIB

SPLIT_CHOICES = (8, 16, 32)          # segment counts offered to the user
MIN_SPLIT_SIZE = 1 * MIB             # files smaller than this are never split
MIN_SEGMENT_SIZE = 256 * KIB         # never create segments smaller than this
CHUNK_SIZE = 64 * KIB                # socket read / disk write granularity
PART_SUFFIX = ".hdpart"              # temporary file while a download runs
MAX_CONNECTIONS_LIMIT = 32
MAX_SIMULTANEOUS_LIMIT = 10
CONFLICT_POLICIES = ("ask", "rename")


def data_dir() -> Path:
    """Folder for the SQLite database and logs (per-user, no admin rights needed)."""
    override = os.environ.get("HYPERDOWNLOAD_HOME")
    if override:
        base = Path(override)
    elif sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / APP_ID
    else:
        base = Path.home() / ".local" / "share" / APP_ID
    base.mkdir(parents=True, exist_ok=True)
    return base


def default_download_dir() -> Path:
    downloads = Path.home() / "Downloads"
    return downloads if downloads.exists() else Path.home()


def _clamp(value, low, high, default):
    try:
        value = int(value)
    except (TypeError, ValueError):
        return default
    return max(low, min(high, value))


@dataclass
class Settings:
    download_dir: str = field(default_factory=lambda: str(default_download_dir()))
    default_segments: int = 16
    max_connections: int = 8
    max_simultaneous: int = 3
    speed_limit_kbps: int = 0          # 0 = unlimited (shared by all downloads)
    retries: int = 5
    timeout_s: int = 30
    auto_optimize: bool = True
    conflict_policy: str = "ask"       # "ask" = confirm with the user, "rename" = keep both

    def normalized(self) -> "Settings":
        return Settings(
            download_dir=str(self.download_dir or default_download_dir()),
            default_segments=self.default_segments if self.default_segments in SPLIT_CHOICES else 16,
            max_connections=_clamp(self.max_connections, 1, MAX_CONNECTIONS_LIMIT, 8),
            max_simultaneous=_clamp(self.max_simultaneous, 1, MAX_SIMULTANEOUS_LIMIT, 3),
            speed_limit_kbps=_clamp(self.speed_limit_kbps, 0, 10_000_000, 0),
            retries=_clamp(self.retries, 0, 20, 5),
            timeout_s=_clamp(self.timeout_s, 5, 300, 30),
            auto_optimize=bool(self.auto_optimize),
            conflict_policy=self.conflict_policy if self.conflict_policy in CONFLICT_POLICIES else "ask",
        )

    @classmethod
    def from_dict(cls, data: dict | None) -> "Settings":
        known = {f.name for f in fields(cls)}
        values = {k: v for k, v in (data or {}).items() if k in known}
        return cls(**values).normalized()

    def to_dict(self) -> dict:
        return {f.name: getattr(self, f.name) for f in fields(self)}
