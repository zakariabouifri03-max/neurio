"""Local models via Ollama (http://127.0.0.1:11434).

No API key, no cloud. Runs e.g. llama3.1, qwen2.5, llava (vision) on modest
hardware. Streaming supported via NDJSON lines.
"""
from __future__ import annotations

import json
import base64
from typing import Iterator

import httpx

from ..core.errors import ProviderError
from .base import ChatMessage, Provider, ProviderInfo


class OllamaProvider(Provider):
    info = ProviderInfo(
        name="ollama", display_name="Local model (Ollama)",
        supports_vision=False, supports_streaming=True,
        notes="Free & private. Install Ollama, pull a model ('ollama pull llama3.1:8b' "
              "or 'llava' for vision), then set the model name in Settings.",
    )

    def __init__(self, base_url: str = "http://127.0.0.1:11434", model: str = "llama3.1:8b",
                 timeout: float = 300.0, temperature: float = 0.2,
                 transport: httpx.BaseTransport | None = None):
        self.base_url = (base_url or "http://127.0.0.1:11434").rstrip("/")
        self.model = model or "llama3.1:8b"
        self.timeout = timeout
        self.temperature = temperature
        self._transport = transport

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout, transport=self._transport)

    def _payload(self, messages: list[ChatMessage], stream: bool) -> dict:
        return {"model": self.model, "stream": stream, "options": {"temperature": self.temperature},
                "messages": [m.to_dict() for m in messages]}

    def chat(self, messages: list[ChatMessage]) -> str:
        try:
            with self._client() as c:
                r = c.post(f"{self.base_url}/api/chat", json=self._payload(messages, stream=False))
                r.raise_for_status()
                return r.json()["message"]["content"]
        except httpx.HTTPError as exc:
            raise ProviderError(
                f"Ollama unreachable at {self.base_url}. Is Ollama running? "
                f"Start it and pull a model first: ollama pull {self.model} ({exc})") from exc

    def chat_stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        try:
            with self._client() as c:
                with c.stream("POST", f"{self.base_url}/api/chat",
                              json=self._payload(messages, stream=True)) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        if not line:
                            continue
                        try:
                            part = json.loads(line)
                        except ValueError:
                            continue
                        content = (part.get("message") or {}).get("content") or ""
                        if content:
                            yield content
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama unreachable at {self.base_url}: {exc}") from exc

    def describe_image(self, image_bytes: bytes, prompt: str, mime: str = "image/png") -> str:
        payload = {"model": self.model, "stream": False,
                   "messages": [{"role": "user", "content": prompt,
                                 "images": [base64.b64encode(image_bytes).decode()]}]}
        try:
            with self._client() as c:
                r = c.post(f"{self.base_url}/api/chat", json=payload)
                r.raise_for_status()
                return r.json()["message"]["content"]
        except httpx.HTTPError as exc:
            raise ProviderError(f"Ollama vision request failed (use a vision model like llava): {exc}") from exc

    def test_connection(self) -> tuple[bool, str]:
        try:
            with self._client() as c:
                r = c.get(f"{self.base_url}/api/tags", timeout=10)
                r.raise_for_status()
                models = [m.get("name") for m in r.json().get("models", [])]
        except Exception as exc:
            return (False, f"Ollama not reachable at {self.base_url}: {exc}. "
                           "Install Ollama from ollama.com and run it, then retry.")
        if self.model not in models:
            return (False, f"Ollama is running but model '{self.model}' is not pulled. "
                           f"Installed: {', '.join(models) or '(none)'}. Run: ollama pull {self.model}")
        return (True, f"Ollama OK, model '{self.model}' available.")
