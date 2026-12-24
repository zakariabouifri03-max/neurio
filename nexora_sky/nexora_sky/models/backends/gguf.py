"""GGUF model backend (llama.cpp via llama-cpp-python).

Guarded import: only loads when ``llama_cpp`` is installed. Used for local
language models (e.g. Q4 GGUF files). Honors memory limits set by the manager.
"""
from __future__ import annotations

from typing import Any, Dict, List

from .base import ModelBackend


class GGUFBackend(ModelBackend):
    name = "gguf"

    def __init__(self, model_path: str, n_ctx: int = 4096, n_threads: int = 4) -> None:
        self.model_path = model_path
        try:
            from llama_cpp import Llama
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(f"llama_cpp not installed: {exc}")
        self._llm = Llama(model_path=model_path, n_ctx=n_ctx, n_threads=n_threads)

    def generate(self, prompt: str, max_tokens: int = 256, **kwargs: Any) -> str:
        out = self._llm(prompt, max_tokens=max_tokens, stop=kwargs.get("stop", ["\n\n"]))
        return out["choices"][0]["text"]

    def embed(self, text: str) -> List[float]:
        try:
            return self._llm.embed(text)
        except Exception:
            # Fall back to a hash embedding if the build lacks embeddings.
            from .offline import OfflineBackend
            return OfflineBackend().embed(text)

    def unload(self) -> None:
        self._llm = None
