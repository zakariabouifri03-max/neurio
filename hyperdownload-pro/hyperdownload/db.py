"""SQLite persistence for downloads, segment progress, settings and lifetime statistics."""
from __future__ import annotations

import json
import sqlite3
import threading
from pathlib import Path
from typing import Any, Iterable

from hyperdownload.models import Download, Priority, Status

_FIELDS = [
    "url", "dest_dir", "filename", "user_filename", "final_url", "final_path", "part_path",
    "total_size", "downloaded", "status", "error", "segments_count", "max_connections",
    "priority", "supports_range", "etag", "last_modified", "sha256", "conflict_policy",
    "created_at", "updated_at", "completed_at", "avg_speed",
]

_SCHEMA = """
CREATE TABLE IF NOT EXISTS downloads (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    url TEXT NOT NULL,
    dest_dir TEXT NOT NULL,
    filename TEXT NOT NULL DEFAULT '',
    user_filename INTEGER NOT NULL DEFAULT 0,
    final_url TEXT NOT NULL DEFAULT '',
    final_path TEXT NOT NULL DEFAULT '',
    part_path TEXT NOT NULL DEFAULT '',
    total_size INTEGER,
    downloaded INTEGER NOT NULL DEFAULT 0,
    status TEXT NOT NULL,
    error TEXT NOT NULL DEFAULT '',
    segments_count INTEGER NOT NULL DEFAULT 16,
    max_connections INTEGER NOT NULL DEFAULT 8,
    priority INTEGER NOT NULL DEFAULT 1,
    supports_range INTEGER NOT NULL DEFAULT 0,
    etag TEXT NOT NULL DEFAULT '',
    last_modified TEXT NOT NULL DEFAULT '',
    sha256 TEXT NOT NULL DEFAULT '',
    conflict_policy TEXT NOT NULL DEFAULT 'ask',
    created_at REAL NOT NULL,
    updated_at REAL NOT NULL,
    completed_at REAL,
    avg_speed REAL NOT NULL DEFAULT 0
);
CREATE TABLE IF NOT EXISTS segments (
    download_id INTEGER NOT NULL REFERENCES downloads(id) ON DELETE CASCADE,
    idx INTEGER NOT NULL,
    start INTEGER NOT NULL,
    end INTEGER,
    done INTEGER NOT NULL,
    PRIMARY KEY (download_id, idx)
);
CREATE TABLE IF NOT EXISTS kv (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);
"""


class Store:
    """Thread-safe SQLite wrapper: the engine thread and the UI thread share one connection."""

    def __init__(self, path: str | Path):
        self.path = str(path)
        self._lock = threading.RLock()
        self._conn = sqlite3.connect(self.path, check_same_thread=False, timeout=15,
                                     isolation_level=None)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=NORMAL")
        self._conn.executescript(_SCHEMA)

    def close(self) -> None:
        with self._lock:
            self._conn.close()

    # ----- downloads -------------------------------------------------------
    @staticmethod
    def _to_row(d: Download) -> dict[str, Any]:
        return {
            "url": d.url, "dest_dir": d.dest_dir, "filename": d.filename,
            "user_filename": int(d.user_filename), "final_url": d.final_url,
            "final_path": d.final_path, "part_path": d.part_path, "total_size": d.total_size,
            "downloaded": d.downloaded, "status": Status(d.status).value, "error": d.error,
            "segments_count": d.segments_count, "max_connections": d.max_connections,
            "priority": int(d.priority), "supports_range": int(d.supports_range),
            "etag": d.etag, "last_modified": d.last_modified, "sha256": d.sha256,
            "conflict_policy": d.conflict_policy, "created_at": d.created_at,
            "updated_at": d.updated_at, "completed_at": d.completed_at,
            "avg_speed": d.avg_speed,
        }

    @staticmethod
    def _from_row(row: sqlite3.Row) -> Download:
        return Download(
            id=row["id"], url=row["url"], dest_dir=row["dest_dir"], filename=row["filename"],
            user_filename=bool(row["user_filename"]), final_url=row["final_url"],
            final_path=row["final_path"], part_path=row["part_path"],
            total_size=row["total_size"], downloaded=row["downloaded"],
            status=Status(row["status"]), error=row["error"],
            segments_count=row["segments_count"], max_connections=row["max_connections"],
            priority=Priority(row["priority"]), supports_range=bool(row["supports_range"]),
            etag=row["etag"], last_modified=row["last_modified"], sha256=row["sha256"],
            conflict_policy=row["conflict_policy"], created_at=row["created_at"],
            updated_at=row["updated_at"], completed_at=row["completed_at"],
            avg_speed=row["avg_speed"],
        )

    def insert(self, d: Download) -> int:
        row = self._to_row(d)
        names = ", ".join(row)
        marks = ", ".join("?" for _ in row)
        with self._lock:
            cur = self._conn.execute(f"INSERT INTO downloads ({names}) VALUES ({marks})",
                                     list(row.values()))
            d.id = cur.lastrowid
        return d.id

    def update(self, d: Download) -> None:
        if d.id is None:
            raise ValueError("Download has not been stored yet")
        row = self._to_row(d)
        assignments = ", ".join(f"{k} = ?" for k in row)
        with self._lock:
            self._conn.execute(f"UPDATE downloads SET {assignments} WHERE id = ?",
                               [*row.values(), d.id])

    def get(self, download_id: int) -> Download | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM downloads WHERE id = ?",
                                     (download_id,)).fetchone()
        return self._from_row(row) if row else None

    def all(self) -> list[Download]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM downloads ORDER BY created_at, id").fetchall()
        return [self._from_row(r) for r in rows]

    def delete(self, download_id: int) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM segments WHERE download_id = ?", (download_id,))
            self._conn.execute("DELETE FROM downloads WHERE id = ?", (download_id,))

    def completed_bytes(self) -> int:
        with self._lock:
            row = self._conn.execute(
                "SELECT COALESCE(SUM(COALESCE(total_size, downloaded)), 0) AS s FROM downloads "
                "WHERE status = ?", (Status.COMPLETED.value,)).fetchone()
        return int(row["s"])

    # ----- segments --------------------------------------------------------
    def save_segments(self, download_id: int,
                      rows: Iterable[tuple[int, int, int | None, int]]) -> None:
        """Replace the stored segment table for one download (index, start, end, done)."""
        with self._lock:
            self._conn.execute("BEGIN")
            try:
                self._conn.execute("DELETE FROM segments WHERE download_id = ?", (download_id,))
                self._conn.executemany(
                    "INSERT INTO segments (download_id, idx, start, end, done) VALUES (?, ?, ?, ?, ?)",
                    [(download_id, *r) for r in rows])
                self._conn.execute("COMMIT")
            except Exception:
                self._conn.execute("ROLLBACK")
                raise

    def load_segments(self, download_id: int) -> list[tuple[int, int, int | None, int]]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT idx, start, end, done FROM segments WHERE download_id = ? ORDER BY idx",
                (download_id,)).fetchall()
        return [(r["idx"], r["start"], r["end"], r["done"]) for r in rows]

    def delete_segments(self, download_id: int) -> None:
        with self._lock:
            self._conn.execute("DELETE FROM segments WHERE download_id = ?", (download_id,))

    # ----- key/value -------------------------------------------------------
    def kv_get(self, key: str, default: Any = None) -> Any:
        with self._lock:
            row = self._conn.execute("SELECT value FROM kv WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        try:
            return json.loads(row["value"])
        except json.JSONDecodeError:
            return default

    def kv_set(self, key: str, value: Any) -> None:
        with self._lock:
            self._conn.execute("INSERT INTO kv (key, value) VALUES (?, ?) "
                               "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                               (key, json.dumps(value)))
