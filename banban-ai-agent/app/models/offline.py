"""Fully offline, zero-key provider.

This is what makes BanBan useful out of the box on an 8 GB laptop with no
paid API: natural-language file/project/report tasks are handled by the
rule-based planner + real tools, and conversation is answered locally.
It is honest about its limits — no general knowledge, no vision.
"""
from __future__ import annotations

import json
import re
from typing import Iterator

from .base import ChatMessage, Provider, ProviderInfo

SYSTEM_HINT = (
    "You are BanBan, a Windows desktop AI agent. You act through verified "
    "tools: files, projects, browser, computer control and a controlled "
    "terminal. Never claim an action succeeded without verifying it."
)


class OfflineProvider(Provider):
    info = ProviderInfo(
        name="offline", display_name="Offline (built-in, no API key)",
        supports_streaming=True,
        notes="Works with no internet and no key. Limited general knowledge; "
              "task execution uses the rule-based planner + tools.",
    )

    def chat(self, messages: list[ChatMessage]) -> str:
        last_user = next((m.content for m in reversed(messages) if m.role == "user"), "")
        return self._answer(last_user, messages)

    def chat_stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        text = self.chat(messages)
        for word in re.findall(r"\S+\s*", text):
            yield word

    def _answer(self, text: str, messages: list[ChatMessage]) -> str:
        t = text.lower()
        if "hello" in t or "hi" == t.strip() or t.startswith("hi "):
            return ("Hello! I'm BanBan. I can create files and projects, research with the "
                    "browser, run controlled terminal commands, and operate your desktop. "
                    "Try: \"Create a report about electric cars and save it to my workspace.\" "
                    "(Right now I'm running with the offline provider — no API key needed. "
                    "Add a cloud or local model in Settings for open-ended questions.)")
        if "who are you" in t:
            return "I'm BanBan AI Agent, a Windows desktop agent. Autonomous tasks run through a verified plan: understand -> plan -> act -> observe -> verify."
        if re.search(r"\b(time|date|clock)\b", t):
            import datetime
            now = datetime.datetime.now()
            return f"Current local time is {now.strftime('%A, %d %B %Y, %H:%M:%S')}."
        if "thank" in t:
            return "You're welcome. Anything else you'd like me to do?"
        if any(k in t for k in ("http://", "https://", "www.")):
            return ("I can open and read that with the browser tool. Ask me to \"open <url> and "
                    "summarise it\" and I'll fetch the page content and report what I found "
                    "(browser automation needs Playwright installed — see scripts/install.py).")
        # Generic: explain what the offline provider can/cannot do, suggest concrete tasks.
        return (
            "I'm running on the built-in offline provider, so I can't answer open-ended "
            "questions from general knowledge. What I *can* do right now, for real:\n"
            "• Create/edit files and folders (\"create notes.txt saying hello\", \"make a folder called invoices\")\n"
            "• Generate projects (\"create a Python website project called shop\", \"create a React app\")\n"
            "• Research & write reports (\"research the best free video editors and save a report\") — needs Playwright browser\n"
            "• Run controlled terminal commands in the workspace (\"run python --version\")\n"
            "• Remember things (\"remember that my invoices folder is on the Desktop\")\n"
            "For open-ended chat and vision, add an API key (OpenAI-compatible) or a local "
            "Ollama model in Settings."
        )

    def test_connection(self) -> tuple[bool, str]:
        return (True, "Offline provider ready (no connection needed).")
