"""Optional local Ollama backend (http://127.0.0.1:11434)."""

from __future__ import annotations

import json
from typing import Iterator

import httpx

from ..config import OLLAMA_BASE_URL
from .base import GenerationRequest, ModelProvider, ModelSpec


class OllamaProvider(ModelProvider):
    def __init__(self, spec: ModelSpec, model_tag: str, base_url: str = OLLAMA_BASE_URL):
        super().__init__(spec)
        self.model_tag = model_tag
        self.base_url = base_url.rstrip("/")

    def is_available(self) -> bool:
        try:
            resp = httpx.get(f"{self.base_url}/api/tags", timeout=1.5)
            if resp.status_code != 200:
                return False
            names = {m.get("name", "") for m in resp.json().get("models", [])}
            return self.model_tag in names or self.model_tag.split(":")[0] in {
                n.split(":")[0] for n in names
            }
        except Exception:
            return False

    def stream(self, request: GenerationRequest) -> Iterator[str]:
        payload = {
            "model": self.model_tag,
            "messages": [{"role": m.role, "content": m.content} for m in request.messages],
            "stream": True,
            "options": {"temperature": request.temperature, "num_predict": request.max_tokens},
        }
        try:
            with httpx.stream("POST", f"{self.base_url}/api/chat", json=payload, timeout=120) as resp:
                resp.raise_for_status()
                for line in resp.iter_lines():
                    if not line.strip():
                        continue
                    data = json.loads(line)
                    if data.get("error"):
                        raise RuntimeError(f"Ollama error: {data['error']}")
                    content = (data.get("message") or {}).get("content")
                    if content:
                        yield content
                    if data.get("done"):
                        break
        except httpx.HTTPError as exc:
            raise RuntimeError(
                f"Cannot reach Ollama at {self.base_url}. Start Ollama and pull {self.model_tag}."
            ) from exc
