"""User-controlled memory and knowledge retrieval endpoints."""

from __future__ import annotations

import json

from fastapi import APIRouter, HTTPException

from ..db import db, new_id, now, rows_to_dicts
from ..engine.retrieval import retrieve
from ..schemas import MemoryCreate, MemoryUpdate

router = APIRouter(prefix="/api", tags=["memory"])


@router.get("/memories")
def list_memories():
    with db() as conn:
        rows = conn.execute("SELECT * FROM memories ORDER BY pinned DESC, created_at DESC").fetchall()
    return {"memories": rows_to_dicts(rows)}


@router.post("/memories")
def create_memory(payload: MemoryCreate):
    mid = new_id("mem")
    ts = now()
    with db() as conn:
        conn.execute(
            "INSERT INTO memories(id, content, source, tags, pinned, created_at) VALUES(?, ?, 'user', ?, ?, ?)",
            (mid, payload.content.strip(), json.dumps(payload.tags), int(payload.pinned), ts),
        )
        row = conn.execute("SELECT * FROM memories WHERE id=?", (mid,)).fetchone()
    return rows_to_dicts([row])[0]


@router.patch("/memories/{mid}")
def update_memory(mid: str, payload: MemoryUpdate):
    fields = {}
    if payload.content is not None:
        fields["content"] = payload.content.strip()
    if payload.tags is not None:
        fields["tags"] = json.dumps(payload.tags)
    if payload.pinned is not None:
        fields["pinned"] = int(payload.pinned)
    if fields:
        with db() as conn:
            sets = ", ".join(f"{k}=?" for k in fields)
            cur = conn.execute(f"UPDATE memories SET {sets} WHERE id=?", (*fields.values(), mid))
            if not cur.rowcount:
                raise HTTPException(status_code=404, detail="Memory not found")
    return get_memory(mid)


@router.delete("/memories/{mid}")
def delete_memory(mid: str):
    with db() as conn:
        cur = conn.execute("DELETE FROM memories WHERE id=?", (mid,))
    if not cur.rowcount:
        raise HTTPException(status_code=404, detail="Memory not found")
    return {"deleted": True, "id": mid}


def get_memory(mid: str) -> dict:
    with db() as conn:
        row = conn.execute("SELECT * FROM memories WHERE id=?", (mid,)).fetchone()
        if not row:
            raise HTTPException(status_code=404, detail="Memory not found")
    return rows_to_dicts([row])[0]


@router.get("/retrieval/search")
def search_knowledge(q: str, project_id: str | None = None, top_k: int = 6):
    return {"query": q, "results": retrieve(q, project_id=project_id, top_k=min(10, max(1, top_k)))}
