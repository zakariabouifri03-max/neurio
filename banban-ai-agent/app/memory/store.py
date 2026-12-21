"""High-level memory API used by the agent, tools and UI."""
from __future__ import annotations

from ..database.db import Database


class MemoryStore:
    def __init__(self, db: Database):
        self.db = db

    # preferences / projects / generic
    def remember(self, kind: str, key: str, content: str, project: str = "") -> str:
        return self.db.remember(kind, key, content, project)

    def set_preference(self, key: str, value: str) -> str:
        return self.db.remember("preference", key, value)

    def get_preference(self, key: str, default: str = "") -> str:
        rows = self.db.list_memories(kind="preference")
        for r in rows:
            if r["key"] == key:
                return r["content"]
        return default

    def search(self, query: str, project: str | None = None, limit: int = 10) -> list[dict]:
        return self.db.search_memories(query, project=project, limit=limit)

    def list(self, kind: str | None = None, project: str | None = None) -> list[dict]:
        return self.db.list_memories(kind=kind, project=project)

    def update(self, memory_id: str, content: str) -> bool:
        return self.db.update_memory(memory_id, content)

    def delete(self, memory_id: str) -> bool:
        return self.db.delete_memory(memory_id)

    def remember_task_summary(self, task_id: str, instruction: str, outcome: str) -> str:
        return self.db.remember("task_summary", task_id,
                                f"Task: {instruction}\nOutcome: {outcome}")

    def context_for(self, query: str, project: str = "", limit: int = 5) -> str:
        """Render relevant memories as a prompt-ready block."""
        hits = self.search(query, project=project or None, limit=limit)
        if not hits:
            return ""
        lines = ["Relevant remembered context:"]
        for h in hits:
            lines.append(f"- [{h['kind']}] {h['key']}: {h['content'][:300]}")
        return "\n".join(lines)
