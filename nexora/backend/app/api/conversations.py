"""Conversation CRUD, SSE streaming chat, and file attachments."""

from __future__ import annotations

import json

from fastapi import APIRouter, File, HTTPException, UploadFile
from fastapi.responses import StreamingResponse

from ..config import UPLOADS_DIR
from ..db import db, new_id, now
from ..engine import chat as engine
from ..schemas import ChatRequest, ConversationCreate, ConversationUpdate

router = APIRouter(prefix="/api", tags=["conversations"])


@router.get("/conversations")
def list_conversations():
    return {"conversations": engine.list_conversations()}


@router.post("/conversations")
def create_conversation(payload: ConversationCreate):
    return engine.create_conversation(payload)


@router.get("/conversations/{cid}")
def get_conversation(cid: str):
    conv = engine.get_conversation(cid)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.patch("/conversations/{cid}")
def update_conversation(cid: str, payload: ConversationUpdate):
    conv = engine.update_conversation(cid, payload)
    if not conv:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conv


@router.delete("/conversations/{cid}")
def delete_conversation(cid: str):
    if not engine.delete_conversation(cid):
        raise HTTPException(status_code=404, detail="Conversation not found")
    return {"deleted": True, "id": cid}


@router.post("/attachments")
async def upload_attachment(file: UploadFile = File(...)):
    aid = new_id("att")
    name = (file.filename or "upload.txt")[:200]
    path = UPLOADS_DIR / f"{aid}_{name.replace('/', '_')}"
    data = await file.read(2_000_000)
    path.write_bytes(data)
    with db() as conn:
        conn.execute(
            "INSERT INTO attachments(id, filename, path, size, mime, created_at) VALUES(?, ?, ?, ?, ?, ?)",
            (aid, name, str(path), len(data), file.content_type or "application/octet-stream", now()),
        )
    return {"id": aid, "filename": name, "size": len(data), "mime": file.content_type}


@router.post("/chat/stream")
def chat_stream(payload: ChatRequest):
    """SSE stream of real model tokens plus conversation metadata."""

    def generate():
        try:
            for event in engine.run_chat(payload):
                yield f"data: {json.dumps(event, ensure_ascii=False)}\n\n"
        except Exception as exc:
            yield f"data: {json.dumps({'type': 'error', 'data': {'message': str(exc)}})}\n\n"

    return StreamingResponse(
        generate(),
        media_type="text/event-stream",
        headers={"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )
