"""Optional OpenAI-compatible endpoint backend (local servers or user-supplied key).

Used only when explicitly configured via NEXORA_OPENAI_COMPAT_URL. NEXORA never
requires a paid API key to operate.
"""

from __future__ import annotations

import json
from typing import Iterator

import httpx

from ..config import OPENAI_COMPAT_API_KEY, OPENAI_COMPAT_BASE_URL
from .base import GenerationRequest, ModelProvider, ModelSpec


class OpenAICompatProvider(ModelProvider):
    def __init__(
        self,
        spec: ModelSpec,
        model_name: str,
        base_url: str = OPENAI_COMPAT_BASE_URL,
        api_key: str = OPENAI_COMPAT_API_KEY,
    ):
        super().__init__(spec)
        self.model_name = model_name
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key

    def is_available(self) -> bool:
        return bool(self.base_url)

    def stream(self, request: GenerationRequest) -> Iterator[str]:
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        payload = {
            "model": self.model_name,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "temperature": request.temperature,
            "max_tokens": request.max_tokens,
            "stream": True,
        }
        try:
            with httpx.stream(
                "POST", f"{self.base_url}/chat/completions", json=payload, headers=headers, timeout=180
            ) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if raw == "[DONE]":
                        break
                    delta = (json.loads(raw).get("choices") or [{}])[0].get("delta") or {}
                    text = delta.get("content")
                    if text:
                        yield text
        except httpx.HTTPError as exc:
            raise RuntimeError(f"OpenAI-compatible endpoint error: {exc}") from exc
