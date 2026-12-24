"""Conversation engine: persistence, context assembly, real streaming inference."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Callable, Iterator

from ..ai.manager import manager
from ..config import DEFAULT_MAX_TOKENS, DEFAULT_TEMPERATURE
from ..db import db, new_id, now, rows_to_dicts
from ..schemas import ChatRequest, ConversationCreate, ConversationUpdate
from .coding import EXT_TO_LANG, package_file_context
from .context import build_messages
from .retrieval import format_retrieval_context, retrieve
from pathlib import Path

logger = logging.getLogger("nexora.engine.chat")
EventSink = Callable[[str, dict[str, Any]], None]


def list_conversations() -> list[dict]:
    with db() as conn:
        rows = conn.execute("SELECT * FROM conversations ORDER BY updated_at DESC").fetchall()
    return rows_to_dicts(rows)


def create_conversation(payload: ConversationCreate) -> dict:
    cid = new_id("conv")
    ts = now()
    with db() as conn:
        conn.execute(
            "INSERT INTO conversations(id, title, mode, model_id, project_id, created_at, updated_at) "
            "VALUES(?, ?, ?, ?, ?, ?, ?)",
            (cid, payload.title, payload.mode, payload.model_id or manager.default_model_id(), payload.project_id, ts, ts),
        )
        row = conn.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
    return dict(row)


def get_conversation(cid: str) -> dict | None:
    with db() as conn:
        conv = conn.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
        if not conv:
            return None
        msgs = conn.execute(
            "SELECT * FROM messages WHERE conversation_id=? ORDER BY created_at ASC, rowid ASC", (cid,)
        ).fetchall()
    result = dict(conv)
    result["messages"] = rows_to_dicts(msgs)
    return result


def update_conversation(cid: str, payload: ConversationUpdate) -> dict | None:
    fields = {k: v for k, v in payload.model_dump().items() if v is not None}
    if not fields:
        return get_conversation(cid)
    with db() as conn:
        sets = ", ".join(f"{k}=?" for k in fields)
        conn.execute(
            f"UPDATE conversations SET {sets}, updated_at=? WHERE id=?",
            (*fields.values(), now(), cid),
        )
        row = conn.execute("SELECT * FROM conversations WHERE id=?", (cid,)).fetchone()
    return dict(row) if row else None


def delete_conversation(cid: str) -> bool:
    with db() as conn:
        cur = conn.execute("DELETE FROM conversations WHERE id=?", (cid,))
    return cur.rowcount > 0


def _auto_title(content: str) -> str:
    clean = " ".join(content.strip().split())
    title = clean[:52] + ("…" if len(clean) > 52 else "")
    return title or "New conversation"


def _load_attachments(ids: list[str]) -> str:
    if not ids:
        return ""
    from ..config import UPLOADS_DIR

    parts = []
    with db() as conn:
        for aid in ids:
            row = conn.execute("SELECT * FROM attachments WHERE id=?", (aid,)).fetchone()
            if not row:
                continue
            path = Path(row["path"])
            if not path.is_file():
                continue
            try:
                text = path.read_text(encoding="utf-8", errors="replace")[:6000]
            except OSError:
                continue
            lang = EXT_TO_LANG.get(path.suffix.lower(), "text")
            parts.append(f"### Attachment: {row['filename']}\n```{lang}\n{text}\n```")
    if not parts:
        return ""
    return "User-provided attachments:\n" + "\n\n".join(parts)


def _file_context(project_id: str | None, mode: str) -> str:
    if not project_id or mode == "chat":
        return ""
    with db() as conn:
        rows = conn.execute(
            "SELECT path, content FROM project_files WHERE project_id=? ORDER BY path LIMIT 8",
            (project_id,),
        ).fetchall()
    return package_file_context(rows_to_dicts(rows), max_chars=3500)


def _save_message(
    cid: str, role: str, content: str, model_id: str | None = None, tokens: int = 0, latency_ms: int = 0, meta: dict | None = None
) -> dict:
    mid = new_id("msg")
    ts = now()
    with db() as conn:
        conn.execute(
            "INSERT INTO messages(id, conversation_id, role, content, model_id, tokens, latency_ms, meta, created_at) "
            "VALUES(?, ?, ?, ?, ?, ?, ?, ?, ?)",
            (mid, cid, role, content, model_id, tokens, latency_ms, json.dumps(meta or {}), ts),
        )
        conn.execute("UPDATE conversations SET updated_at=? WHERE id=?", (ts, cid))
    return {"id": mid, "conversation_id": cid, "role": role, "content": content, "created_at": ts}


def _effective_model(request: ChatRequest) -> str | None:
    if request.model_id:
        return request.model_id
    with db() as conn:
        row = conn.execute("SELECT model_id FROM conversations WHERE id=?", (request.conversation_id or "",)).fetchone()
    return (row["model_id"] if row else None) or manager.default_model_id()


def run_chat(request: ChatRequest, on_event: EventSink | None = None) -> Iterator[dict[str, Any]]:
    """Stream a real model response for the user's message and persist both messages."""
    emit = on_event or (lambda t, d: None)
    cid = request.conversation_id
    if cid:
        with db() as conn:
            exists = conn.execute("SELECT id FROM conversations WHERE id=?", (cid,)).fetchone()
            if not exists:
                raise ValueError("Conversation not found")
    else:
        conv = create_conversation(
            ConversationCreate(title=_auto_title(request.content), mode=request.mode, project_id=request.project_id)
        )
        cid = conv["id"]

    model_id = _effective_model(request)

    retrieval_hits: list[dict] = []
    if request.use_retrieval:
        retrieval_hits = retrieve(request.content, project_id=request.project_id, top_k=4)
    context_parts = [
        format_retrieval_context(retrieval_hits),
        _file_context(request.project_id, request.mode),
        _load_attachments(request.attachment_ids),
    ]
    # Assemble from history BEFORE persisting the new user turn (avoids duplication).
    messages = build_messages(
        mode=request.mode,
        conversation_id=cid,
        user_content=request.content,
        use_memory=request.use_memory,
        retrieval_context="\n\n".join(p for p in context_parts if p),
    )
    user_msg = _save_message(cid, "user", request.content, meta={"mode": request.mode, "attachments": request.attachment_ids})

    meta_event = {"type": "meta", "data": {"conversation_id": cid, "user_message": user_msg, "model_id": model_id, "sources": retrieval_hits}}
    emit("meta", meta_event["data"])
    yield meta_event
    start = time.perf_counter()
    chunks: list[str] = []
    try:
        from ..ai.base import GenerationRequest

        gen = GenerationRequest(
            messages=messages,
            temperature=request.temperature if request.temperature is not None else DEFAULT_TEMPERATURE,
            max_tokens=request.max_tokens or DEFAULT_MAX_TOKENS,
        )
        for delta in manager.stream(gen, model_id=model_id):
            chunks.append(delta)
            token_event = {"type": "token", "data": {"text": delta}}
            emit("token", token_event["data"])
            yield token_event
    except Exception as exc:
        logger.exception("Inference failed")
        err_event = {"type": "error", "data": {"message": str(exc)}}
        emit("error", err_event["data"])
        yield err_event
        return

    text = "".join(chunks)
    latency_ms = int((time.perf_counter() - start) * 1000)
    # Approximate token count when provider does not report usage (word-based estimate)
    tokens = max(1, len(text.split()))
    assistant_msg = _save_message(cid, "assistant", text, model_id=model_id, tokens=tokens, latency_ms=latency_ms)
    done = {"conversation_id": cid, "message": assistant_msg, "latency_ms": latency_ms, "model_id": model_id}
    emit("done", done)
    yield {"type": "done", "data": done}
