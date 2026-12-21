"""OpenAI-compatible chat completions provider.

Works with OpenAI and any compatible endpoint (OpenRouter, Groq, Together,
LM Studio, local gateways...). Uses httpx; supports streaming and vision
(image_url content parts) when the configured model supports it.
The API key is read from the OS credential store, never from settings.
"""
from __future__ import annotations

import json
from typing import Iterator

import httpx

from ..core.errors import ProviderError, ProviderNotConfigured
from ..security import credentials
from .base import ChatMessage, Provider, ProviderInfo, image_to_data_uri, parse_json_object

API_KEY_NAME = "openai-compatible"


class OpenAICompatProvider(Provider):
    info = ProviderInfo(
        name="openai-compatible", display_name="Cloud API (OpenAI-compatible)",
        requires_api_key=True, supports_vision=True, supports_streaming=True,
        notes="OpenAI, OpenRouter, Groq, Together, LM Studio, etc. Key stored in "
              "Windows Credential Manager.",
    )

    def __init__(self, base_url: str, model: str, vision_model: str = "",
                 timeout: float = 120.0, temperature: float = 0.2,
                 transport: httpx.BaseTransport | None = None):
        self.base_url = (base_url or "https://api.openai.com/v1").rstrip("/")
        self.model = model or "gpt-4o-mini"
        self.vision_model = vision_model or self.model
        self.timeout = timeout
        self.temperature = temperature
        self._transport = transport

    def _api_key(self) -> str:
        key = credentials.get_secret(API_KEY_NAME)
        if not key:
            raise ProviderNotConfigured(
                "No API key configured. Open Settings -> AI Provider, paste your key "
                "(it is stored in Windows Credential Manager, not in a plaintext file), "
                "then click 'Test connection'.")
        return key

    def _client(self) -> httpx.Client:
        return httpx.Client(timeout=self.timeout, transport=self._transport,
                            headers={"Authorization": f"Bearer {self._api_key()}",
                                     "Content-Type": "application/json"})

    def _url(self) -> str:
        return f"{self.base_url}/chat/completions"

    def _payload(self, messages: list[ChatMessage], model: str, stream: bool = False) -> dict:
        return {"model": model, "messages": [m.to_dict() for m in messages],
                "temperature": self.temperature, "stream": stream}

    def chat(self, messages: list[ChatMessage]) -> str:
        try:
            with self._client() as client:
                r = client.post(self._url(), json=self._payload(messages, self.model))
                r.raise_for_status()
                data = r.json()
        except ProviderNotConfigured:
            raise
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Provider HTTP {exc.response.status_code}: {exc.response.text[:300]}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Provider unreachable at {self.base_url}: {exc}") from exc
        try:
            return data["choices"][0]["message"]["content"] or ""
        except (KeyError, IndexError, TypeError) as exc:
            raise ProviderError(f"Unexpected provider response shape: {str(data)[:200]}") from exc

    def chat_stream(self, messages: list[ChatMessage]) -> Iterator[str]:
        try:
            with self._client() as client:
                with client.stream("POST", self._url(),
                                   json=self._payload(messages, self.model, stream=True)) as r:
                    r.raise_for_status()
                    for line in r.iter_lines():
                        if not line.startswith("data:"):
                            continue
                        chunk = line[5:].strip()
                        if chunk == "[DONE]":
                            break
                        try:
                            delta = json.loads(chunk)["choices"][0]["delta"].get("content") or ""
                        except Exception:
                            continue
                        if delta:
                            yield delta
        except ProviderNotConfigured:
            raise
        except httpx.HTTPStatusError as exc:
            raise ProviderError(f"Provider HTTP {exc.response.status_code}: {exc.response.text[:300]}") from exc
        except httpx.HTTPError as exc:
            raise ProviderError(f"Provider unreachable at {self.base_url}: {exc}") from exc

    def describe_image(self, image_bytes: bytes, prompt: str, mime: str = "image/png") -> str:
        messages = [ChatMessage("user", "")]
        # Build vision payload manually (content parts, not plain string).
        payload = {
            "model": self.vision_model,
            "messages": [{"role": "user", "content": [
                {"type": "text", "text": prompt},
                {"type": "image_url",
                 "image_url": {"url": image_to_data_uri(image_bytes, mime)}},
            ]}],
            "temperature": self.temperature,
        }
        try:
            with self._client() as client:
                r = client.post(self._url(), json=payload)
                r.raise_for_status()
                return r.json()["choices"][0]["message"]["content"] or ""
        except ProviderNotConfigured:
            raise
        except Exception as exc:
            raise ProviderError(f"Vision request failed (model '{self.vision_model}' "
                                f"may not support images): {exc}") from exc
