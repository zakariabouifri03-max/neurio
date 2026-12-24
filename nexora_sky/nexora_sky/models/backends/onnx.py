"""ONNX / ONNXRuntime model backend (vision & text encoders).

Guarded import: only loads when ``onnxruntime`` is installed. Suitable for
local vision models and embedding models exported to ONNX.
"""
from __future__ import annotations

from typing import Any, List

import numpy as np
from .base import ModelBackend


class ONNXBackend(ModelBackend):
    name = "onnx"

    def __init__(self, model_path: str, providers: List[str] = None) -> None:
        self.model_path = model_path
        try:
            import onnxruntime as ort
        except Exception as exc:  # pragma: no cover
            raise RuntimeError(f"onnxruntime not installed: {exc}")
        self._sess = ort.InferenceSession(
            model_path, providers=providers or ["CPUExecutionProvider"]
        )

    def generate(self, prompt: str, max_tokens: int = 256, **kwargs: Any) -> str:
        # Generic text models exported to ONNX vary widely; we expose a
        # minimal passthrough that runs the session with string input.
        inp = self._sess.get_inputs()[0].name
        res = self._sess.run(None, {inp: np.array([prompt])})
        return str(res[0])

    def embed(self, text: str) -> List[float]:
        inp = self._sess.get_inputs()[0].name
        out = self._sess.run(None, {inp: np.array([text])})[0]
        vec = np.asarray(out).reshape(-1).astype(float)
        norm = float(np.linalg.norm(vec)) or 1.0
        return (vec / norm).tolist()
