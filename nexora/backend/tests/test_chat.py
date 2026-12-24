"""Conversation engine tests (deterministic fake provider)."""

from __future__ import annotations

from app.engine.chat import (
    create_conversation,
    delete_conversation,
    get_conversation,
    list_conversations,
    run_chat,
    update_conversation,
)
from app.engine.context import build_messages, window_messages
from app.ai.base import Message
from app.schemas import ChatRequest, ConversationCreate, ConversationUpdate


def test_conversation_crud(fake_provider):
    conv = create_conversation(ConversationCreate(title="Hello"))
    assert conv["title"] == "Hello"
    assert get_conversation(conv["id"])["messages"] == []
    update_conversation(conv["id"], ConversationUpdate(title="Renamed"))
    assert get_conversation(conv["id"])["title"] == "Renamed"
    assert len(list_conversations()) == 1
    assert delete_conversation(conv["id"]) is True
    assert get_conversation(conv["id"]) is None


def test_stream_chat_persists_and_avoids_duplicate_user_turn(fake_provider):
    captured = []
    list(run_chat(ChatRequest(content="Explain gravity"), on_event=lambda t, d: captured.append({"type": t, "data": d})))
    assert captured[0]["type"] == "meta"
    assert any(e["type"] == "token" for e in captured)
    events = [e for e in captured if e["type"] == "done"]
    assert events[-1]["type"] == "done"
    cid = events[0]["data"]["conversation_id"]
    conv = get_conversation(cid)
    assert [m["role"] for m in conv["messages"]] == ["user", "assistant"]
    assert conv["messages"][1]["content"].startswith("NEXORA test response")
    # First model call must contain exactly one user message
    assert sum(1 for m in fake_provider.calls[0].messages if m.role == "user") == 1


def test_context_windowing_and_memory(fake_provider):
    msgs = [Message(role="system", content="SYS"), Message(role="user", content="A" * 300)] * 5
    windowed = window_messages(msgs, max_messages=4, max_chars=400)
    assert len(windowed) <= 5
    assert sum(len(m.content) for m in windowed) <= 400 + len("SYS")
    built = build_messages("chat", None, "Hi", use_memory=False)
    assert built[-1].content == "Hi"
