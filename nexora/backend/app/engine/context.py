"""Context management: system prompts, history windowing, memory & retrieval injection.

Conversation memory, knowledge retrieval and neural-network training are deliberately
separate systems; this module only assembles a prompt within a fixed character budget.
"""

from __future__ import annotations

from ..ai.base import Message
from ..config import MAX_CONTEXT_CHARS, MAX_CONTEXT_MESSAGES
from ..db import rows_to_dicts

SYSTEM_PROMPTS = {
    "chat": (
        "You are NEXORA AI, a thoughtful, precise and natural personal assistant. "
        "Be helpful, structured and honest about uncertainty. Explain difficult concepts clearly, "
        "solve logic and math problems step by step, and write polished content. "
        "Use Markdown for structure. Never claim you did something you did not do."
    ),
    "coding": (
        "You are NEXORA AI in Coding mode, a senior software engineer. "
        "Write complete, runnable code with correct syntax, handle errors, and explain key decisions. "
        "Always put code in fenced blocks tagged with the language (e.g. ```python). "
        "When given existing files, respect their conventions and show exact changes. "
        "Never invent test results or claim code was executed when it was not."
    ),
    "agent": (
        "You are NEXORA AI in Agent mode. Break objectives into concrete, verifiable steps. "
        "Be explicit about which steps require file edits or command execution and which are risky. "
        "Never claim completion without verification."
    ),
}


def system_prompt(mode: str, extra: str = "") -> str:
    base = SYSTEM_PROMPTS.get(mode, SYSTEM_PROMPTS["chat"])
    return f"{base}\n\n{extra.strip()}" if extra.strip() else base


def recent_messages(conversation_id: str, limit: int = MAX_CONTEXT_MESSAGES) -> list[dict]:
    from ..db import db

    with db() as conn:
        rows = conn.execute(
            "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY created_at DESC, rowid DESC LIMIT ?",
            (conversation_id, limit),
        ).fetchall()
    return list(reversed(rows_to_dicts(rows)))


def window_messages(
    messages: list[Message],
    max_messages: int = MAX_CONTEXT_MESSAGES,
    max_chars: int = MAX_CONTEXT_CHARS,
) -> list[Message]:
    """Keep the system prompt and the most recent turns inside a character budget."""
    system = [m for m in messages if m.role == "system"][:1]
    rest = [m for m in messages if m.role != "system"]
    kept: list[Message] = []
    budget = max_chars - sum(len(m.content) for m in system)
    for msg in reversed(rest[-max_messages:]):
        if len(msg.content) > budget and kept:
            break
        if len(msg.content) > budget:
            msg = Message(role=msg.role, content=msg.content[: max(200, budget)])
        kept.append(msg)
        budget -= len(msg.content)
    return system + list(reversed(kept))


def memory_block(use_memory: bool) -> str:
    if not use_memory:
        return ""
    from ..db import db

    with db() as conn:
        rows = conn.execute(
            "SELECT content FROM memories WHERE pinned=1 ORDER BY created_at DESC LIMIT 8"
        ).fetchall()
    if not rows:
        return ""
    lines = [f"- {r['content']}" for r in rows]
    return "User's pinned context (apply when relevant, do not contradict):\n" + "\n".join(lines)


def build_messages(
    mode: str,
    conversation_id: str | None,
    user_content: str,
    *,
    use_memory: bool = True,
    retrieval_context: str = "",
    file_context: str = "",
    extra_system: str = "",
) -> list[Message]:
    """Assemble the exact message list sent to the model provider."""
    extras = [p for p in (memory_block(use_memory), retrieval_context, file_context) if p]
    sys_msg = Message(role="system", content=system_prompt(mode, "\n\n".join(extras + [extra_system])))
    history = [Message(role=m["role"], content=m["content"]) for m in recent_messages(conversation_id)] if conversation_id else []
    history.append(Message(role="user", content=user_content))
    return window_messages([sys_msg] + history)
