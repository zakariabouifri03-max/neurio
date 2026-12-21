"""Provider interface.

Every provider implements:
  chat(messages) -> str                    reasoning / conversation
  chat_stream(messages) -> Iterator[str]   streaming where supported
  complete_json(prompt) -> dict            structured output for planning
  describe_image(image_bytes, prompt)      vision (optional capability)
  test_connection() -> (ok, message)       honest connectivity check
  info() -> ProviderInfo                   capabilities/requirements

No provider hardcodes credentials; keys come from the OS credential store.
"""
from __future__ import annotations

import abc
import base64
import json
from dataclasses import dataclass, field
from typing import Iterator

from ..core.errors import ProviderError, ProviderNotConfigured


@dataclass
class ChatMessage:
    role: str            # system | user | assistant | tool
    content: str

    def to_dict(self) -> dict:
        return {"role": self.role, "content": self.content}


@dataclass
class ProviderInfo:
    name: str
    display_name: str
    requires_api_key: bool = False
    supports_vision: bool = False
    supports_streaming: bool = False
    notes: str = ""


def image_to_data_uri(image_bytes: bytes, mime: str = "image/png") -> str:
    return f"data:{mime};base64," + base64.b64encode(image_bytes).decode()


class Provider(abc.ABC):
    info: ProviderInfo

    @abc.abstractmethod
    def chat(self, messages: list[ChatMessage]) -> str: ...

    def chat_stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        yield self.chat(messages)

    def complete_json(self, prompt: str, system: str = "") -> dict:
        msgs = []
        if system:
            msgs.append(ChatMessage("system", system))
        msgs.append(ChatMessage("user", prompt))
        text = self.chat(msgs)
        return parse_json_object(text)

    def describe_image(self, image_bytes: bytes, prompt: str, mime: str = "image/png") -> str:
        raise ProviderError(f"Provider '{self.info.name}' does not support vision. "
                            "Configure a vision-capable model (e.g. a GPT-4o-class or "
                            "Claude-class model) in Settings to analyse screenshots.")

    def test_connection(self) -> tuple[bool, str]:
        try:
            reply = self.chat([ChatMessage("user", "Reply with exactly: OK")])
            return ("OK" in reply.upper(), f"Connected. Model replied: {reply.strip()[:80]!r}")
        except ProviderNotConfigured as exc:
            return (False, str(exc))
        except Exception as exc:
            return (False, f"{type(exc).__name__}: {exc}")


def parse_json_object(text: str) -> dict:
    """Extract the first JSON object from model output (models wrap JSON in fences)."""
    if not text:
        raise ProviderError("Empty response from provider.")
    start, end = text.find("{"), text.rfind("}")
    if start < 0 or end <= start:
        raise ProviderError(f"Provider response contained no JSON object: {text[:200]!r}")
    try:
        data = json.loads(text[start:end + 1])
    except ValueError as exc:
        raise ProviderError(f"Invalid JSON from provider: {exc}") from exc
    if not isinstance(data, dict):
        raise ProviderError("Provider JSON was not an object.")
    return data
