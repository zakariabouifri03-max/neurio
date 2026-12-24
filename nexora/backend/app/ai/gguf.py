"""Local GGUF inference via llama-cpp-python (quantized, CPU-first)."""

from __future__ import annotations

import gc
import logging
import threading
from pathlib import Path
from typing import Iterator

from ..config import DEFAULT_CTX, INFERENCE_THREADS
from ..hardware import detect_hardware
from .base import GenerationRequest, ModelProvider, ModelSpec

logger = logging.getLogger("nexora.ai.gguf")


class GGUFProvider(ModelProvider):
    """Runs a real quantized GGUF transformer locally with lazy load/unload."""

    def __init__(self, spec: ModelSpec, path: str | Path, n_ctx: int = DEFAULT_CTX):
        super().__init__(spec)
        self.path = Path(path)
        self.n_ctx = n_ctx
        self._model = None
        self._lock = threading.Lock()
        self._last_used = 0.0

    def is_available(self) -> bool:
        return self.path.is_file() and self.path.stat().st_size > 10_000

    @property
    def loaded(self) -> bool:
        return self._model is not None

    @property
    def last_used(self) -> float:
        return self._last_used

    def _get_model(self):
        import time

        with self._lock:
            if self._model is None:
                try:
                    from llama_cpp import Llama
                except ImportError as exc:
                    raise RuntimeError(
                        "llama-cpp-python is not installed. Run: pip install -r requirements.txt"
                    ) from exc
                hw = detect_hardware()
                threads = INFERENCE_THREADS or max(1, min(hw.cpu_count, 4))
                n_gpu = -1 if hw.gpu_name else 0
                logger.info(
                    "Loading GGUF %s (ctx=%d, threads=%d, gpu_layers=%d)",
                    self.path.name,
                    self.n_ctx,
                    threads,
                    n_gpu,
                )
                self._model = Llama(
                    model_path=str(self.path),
                    n_ctx=self.n_ctx,
                    n_threads=threads,
                    n_gpu_layers=n_gpu,
                    verbose=False,
                )
            self._last_used = time.time()
            return self._model

    def load(self) -> None:
        self._get_model()

    def unload(self) -> None:
        with self._lock:
            self._model = None
            gc.collect()

    def stream(self, request: GenerationRequest) -> Iterator[str]:
        import time

        model = self._get_model()
        messages = [{"role": m.role, "content": m.content} for m in request.messages]
        kwargs = {
            "messages": messages,
            "max_tokens": request.max_tokens,
            "temperature": request.temperature,
            "top_p": request.top_p,
            "stream": True,
        }
        if request.stop:
            kwargs["stop"] = request.stop
        try:
            for chunk in model.create_chat_completion(**kwargs):
                choices = chunk.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta") or {}
                text = delta.get("content")
                if text:
                    yield text
        finally:
            self._last_used = time.time()
