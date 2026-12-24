"""Offline heuristic model backend.

This is the always-available fallback. It needs no weights and performs simple,
deterministic text operations (keyword summarization, structured completion
stubs). It exists so the product works end-to-end with zero downloads and zero
external calls - never to pretend it is a frontier LLM.
"""
from __future__ import annotations

import re
import hashlib
from typing import Any, Dict, List

from .base import ModelBackend


class OfflineBackend(ModelBackend):
    name = "offline"

    def generate(self, prompt: str, max_tokens: int = 256, **kwargs: Any) -> str:
        p = (prompt or "").strip()
        # If the prompt asks for a plan (JSON), return a minimal valid shell.
        if "json" in p.lower() and ("step" in p.lower() or "decompose" in p.lower()):
            return "[]"
        # Summarization: return the first sentence-ish chunk.
        if "summar" in p.lower():
            return p.split("\n")[0][:max_tokens]
        # Default: echo a deterministic, clearly-labeled offline response.
        digest = hashlib.sha1(p.encode("utf-8")).hexdigest()[:8]
        return f"[offline] received prompt ({len(p)} chars, id={digest}). No local model loaded."

    def embed(self, text: str) -> List[float]:
        # Tiny deterministic bag-of-char hashing embedding (for memory ranking).
        vec = [0.0] * 32
        for ch in text.lower():
            vec[ord(ch) % 32] += 1.0
        norm = sum(v * v for v in vec) ** 0.5 or 1.0
        return [v / norm for v in vec]
