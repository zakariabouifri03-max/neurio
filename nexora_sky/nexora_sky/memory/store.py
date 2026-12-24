"""Persistent local memory store (SQLite).

Stores successful workflows, user preferences, application knowledge, error
solutions, and task history. Retrieval ranks by recency + keyword overlap.
Learning is explicitly separated from model weights - we only record
experiences, never modify neural parameters.
"""
from __future__ import annotations

import os
import sqlite3
import time
import json
from typing import Any, Dict, List, Optional


class MemoryStore:
    def __init__(self, db_path: str) -> None:
        self.db_path = db_path
        os.makedirs(os.path.dirname(db_path) or ".", exist_ok=True)
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init()

    def _init(self) -> None:
        cur = self.conn.cursor()
        cur.execute("""
        CREATE TABLE IF NOT EXISTS workflows (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT, goal TEXT, steps TEXT, outcome TEXT,
            created_at REAL
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS preferences (
            key TEXT PRIMARY KEY, value TEXT, updated_at REAL
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS errors (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            error TEXT, solution TEXT, created_at REAL
        )""")
        cur.execute("""
        CREATE TABLE IF NOT EXISTS history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            goal TEXT, status TEXT, summary TEXT, created_at REAL
        )""")
        self.conn.commit()

    # ---- workflows ----
    def store_workflow(self, name: str, goal: str, steps: List[Any],
                       outcome: str = "success") -> int:
        cur = self.conn.cursor()
        cur.execute(
            "INSERT INTO workflows(name, goal, steps, outcome, created_at) "
            "VALUES (?,?,?,?,?)",
            (name, goal, json.dumps(steps), outcome, time.time()),
        )
        self.conn.commit()
        return cur.lastrowid

    def recall(self, query: str, limit: int = 10) -> List[Dict[str, Any]]:
        cur = self.conn.cursor()
        cur.execute("SELECT * FROM workflows ORDER BY created_at DESC")
        rows = [dict(r) for r in cur.fetchall()]
        q = (query or "").lower().strip()
        qterms = set(q.split())
        if not qterms:
            return rows[:limit]
        scored = []
        for r in rows:
            text = f"{r['name']} {r['goal']}".lower()
            score = sum(1 for t in qterms if t in text)
            if score > 0:
                scored.append((score, r))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [s for _, s in scored[:limit]]

    # ---- preferences ----
    def store_preference(self, key: str, value: str) -> None:
        self.conn.execute(
            "INSERT OR REPLACE INTO preferences(key, value, updated_at) VALUES (?,?,?)",
            (key, value, time.time()),
        )
        self.conn.commit()

    def get_preference(self, key: str, default: Optional[str] = None) -> Optional[str]:
        cur = self.conn.execute("SELECT value FROM preferences WHERE key=?", (key,))
        row = cur.fetchone()
        return row["value"] if row else default

    # ---- errors ----
    def store_error(self, error: str, solution: str) -> None:
        self.conn.execute(
            "INSERT INTO errors(error, solution, created_at) VALUES (?,?,?)",
            (error, solution, time.time()),
        )
        self.conn.commit()

    def lookup_error(self, error: str, limit: int = 3) -> List[Dict[str, Any]]:
        cur = self.conn.execute(
            "SELECT * FROM errors ORDER BY created_at DESC")
        rows = [dict(r) for r in cur.fetchall()]
        e = error.lower()
        return [r for r in rows if e[:20] in r["error"].lower()][:limit] or rows[:limit]

    # ---- history ----
    def record_task(self, goal: str, status: str, summary: str = "") -> None:
        self.conn.execute(
            "INSERT INTO history(goal, status, summary, created_at) VALUES (?,?,?,?)",
            (goal, status, summary, time.time()),
        )
        self.conn.commit()

    def close(self) -> None:
        try:
            self.conn.close()
        except Exception:
            pass
