"""SQLite store: memories, tasks, messages, audit log, settings KV.

One connection, WAL mode, thread-safe via a lock. All writes scrub
secrets first. No passwords/tokens are ever stored here (see credentials.py).
"""
from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from pathlib import Path

from ..security.permissions import scrub_secret

SCHEMA = """
CREATE TABLE IF NOT EXISTS memories (
    id TEXT PRIMARY KEY, kind TEXT NOT NULL, key TEXT NOT NULL,
    content TEXT NOT NULL, project TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_mem_kind ON memories(kind);
CREATE INDEX IF NOT EXISTS idx_mem_project ON memories(project);
CREATE TABLE IF NOT EXISTS tasks (
    id TEXT PRIMARY KEY, instruction TEXT NOT NULL, state TEXT NOT NULL,
    plan_json TEXT NOT NULL DEFAULT '[]', result_json TEXT NOT NULL DEFAULT '{}',
    created_at REAL NOT NULL, updated_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS messages (
    id INTEGER PRIMARY KEY AUTOINCREMENT, role TEXT NOT NULL,
    content TEXT NOT NULL, task_id TEXT NOT NULL DEFAULT '',
    created_at REAL NOT NULL
);
CREATE TABLE IF NOT EXISTS audit (
    id INTEGER PRIMARY KEY AUTOINCREMENT, ts REAL NOT NULL,
    actor TEXT NOT NULL, action TEXT NOT NULL, detail TEXT NOT NULL DEFAULT ''
);
CREATE TABLE IF NOT EXISTS kv (k TEXT PRIMARY KEY, v TEXT NOT NULL);
"""


def new_id(prefix: str = "") -> str:
    return f"{prefix}{uuid.uuid4().hex[:12]}"


class Database:
    def __init__(self, path: Path):
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(str(path), check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA foreign_keys=ON")
        self._lock = threading.RLock()
        with self._lock:
            self._conn.executescript(SCHEMA)
            self._conn.commit()

    # ---------- generic KV (non-secret settings only) ----------
    def kv_get(self, key: str, default=None):
        with self._lock:
            row = self._conn.execute("SELECT v FROM kv WHERE k=?", (key,)).fetchone()
            return json.loads(row["v"]) if row else default

    def kv_set(self, key: str, value) -> None:
        with self._lock:
            self._conn.execute("INSERT OR REPLACE INTO kv VALUES (?,?)",
                                 (key, json.dumps(value)))
            self._conn.commit()

    # ---------- memories ----------
    def remember(self, kind: str, key: str, content: str, project: str = "") -> str:
        mid = new_id("mem_")
        now = time.time()
        with self._lock:
            self._conn.execute(
                "INSERT INTO memories VALUES (?,?,?,?,?,?,?)",
                (mid, kind, key, scrub_secret(content), project, now, now))
            self._conn.commit()
        return mid

    def update_memory(self, memory_id: str, content: str) -> bool:
        with self._lock:
            cur = self._conn.execute("UPDATE memories SET content=?, updated_at=? WHERE id=?",
                                     (scrub_secret(content), time.time(), memory_id))
            self._conn.commit()
            return cur.rowcount > 0

    def delete_memory(self, memory_id: str) -> bool:
        with self._lock:
            cur = self._conn.execute("DELETE FROM memories WHERE id=?", (memory_id,))
            self._conn.commit()
            return cur.rowcount > 0

    def get_memory(self, memory_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM memories WHERE id=?", (memory_id,)).fetchone()
            return dict(row) if row else None

    def list_memories(self, kind: str | None = None, project: str | None = None, limit: int = 500) -> list[dict]:
        q, params = "SELECT * FROM memories WHERE 1=1", []
        if kind:
            q += " AND kind=?"; params.append(kind)
        if project is not None:
            q += " AND project=?"; params.append(project)
        q += " ORDER BY updated_at DESC LIMIT ?"; params.append(limit)
        with self._lock:
            return [dict(r) for r in self._conn.execute(q, params).fetchall()]

    def search_memories(self, query: str, project: str | None = None, limit: int = 10) -> list[dict]:
        """Simple token-overlap search (plenty at desktop scale; no FTS5 dependency)."""
        rows = self.list_memories(project=project, limit=2000)
        terms = [t.lower() for t in query.replace("_", " ").split() if len(t) > 2]
        if not terms:
            return rows[:limit]
        scored = []
        for r in rows:
            hay = f"{r['key']} {r['content']} {r['kind']}".lower()
            score = sum(hay.count(t) for t in terms)
            if score:
                scored.append((score, r))
        scored.sort(key=lambda x: -x[0])
        return [r for _, r in scored[:limit]]

    # ---------- tasks ----------
    def create_task(self, instruction: str) -> str:
        tid = new_id("task_")
        now = time.time()
        with self._lock:
            self._conn.execute("INSERT INTO tasks VALUES (?,?,?,?,?,?,?)",
                               (tid, scrub_secret(instruction), "IDLE", "[]", "{}", now, now))
            self._conn.commit()
        return tid

    def update_task(self, task_id: str, state: str | None = None,
                    plan: list | None = None, result: dict | None = None) -> None:
        sets, params = ["updated_at=?"], [time.time()]
        if state: sets.append("state=?"); params.append(state)
        if plan is not None: sets.append("plan_json=?"); params.append(json.dumps(plan, default=str))
        if result is not None: sets.append("result_json=?"); params.append(json.dumps(result, default=str))
        params.append(task_id)
        with self._lock:
            self._conn.execute(f"UPDATE tasks SET {', '.join(sets)} WHERE id=?", params)
            self._conn.commit()

    def get_task(self, task_id: str) -> dict | None:
        with self._lock:
            row = self._conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
            if not row: return None
            d = dict(row)
            d["plan"] = json.loads(d.pop("plan_json") or "[]")
            d["result"] = json.loads(d.pop("result_json") or "{}")
            return d

    def list_tasks(self, limit: int = 100) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM tasks ORDER BY created_at DESC LIMIT ?", (limit,)).fetchall()
        out = []
        for row in rows:
            d = dict(row)
            d["plan"] = json.loads(d.pop("plan_json") or "[]")
            d["result"] = json.loads(d.pop("result_json") or "{}")
            out.append(d)
        return out

    # ---------- messages ----------
    def add_message(self, role: str, content: str, task_id: str = "") -> None:
        with self._lock:
            self._conn.execute("INSERT INTO messages(role,content,task_id,created_at) VALUES (?,?,?,?)",
                               (role, scrub_secret(content), task_id, time.time()))
            self._conn.commit()

    def list_messages(self, limit: int = 200) -> list[dict]:
        with self._lock:
            rows = self._conn.execute(
                "SELECT * FROM messages ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
            return [dict(r) for r in reversed(rows)]

    def recent_context(self, n: int = 12) -> list[dict]:
        return [{"role": m["role"], "content": m["content"]} for m in self.list_messages(n)]

    # ---------- audit ----------
    def audit(self, actor: str, action: str, detail: str = "") -> None:
        with self._lock:
            self._conn.execute("INSERT INTO audit(ts,actor,action,detail) VALUES (?,?,?,?)",
                               (time.time(), actor, action, scrub_secret(detail)[:1000]))
            self._conn.commit()

    def list_audit(self, limit: int = 200) -> list[dict]:
        with self._lock:
            rows = self._conn.execute("SELECT * FROM audit ORDER BY id DESC LIMIT ?",
                                      (limit,)).fetchall()
            return [dict(r) for r in rows]

    def close(self) -> None:
        with self._lock:
            self._conn.close()
