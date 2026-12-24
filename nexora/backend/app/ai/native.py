"""Inference provider for NEXORA Mini — weights trained from scratch on this machine."""

from __future__ import annotations

import gc
import threading
from pathlib import Path
from typing import Iterator

from ..training.corpus import ASSISTANT, END, USER
from .base import GenerationRequest, ModelProvider, ModelSpec


class NativeTorchProvider(ModelProvider):
    """Runs a locally trained MiniGPT checkpoint + its from-scratch SentencePiece tokenizer."""

    def __init__(self, spec: ModelSpec, out_dir: str | Path):
        super().__init__(spec)
        self.out_dir = Path(out_dir)
        self._model = None
        self._sp = None
        self._stop_ids: set[int] = set()
        self._lock = threading.Lock()

    def is_available(self) -> bool:
        return (self.out_dir / "checkpoint.pt").is_file() and (self.out_dir / "tokenizer.model").is_file()

    @property
    def loaded(self) -> bool:
        return self._model is not None

    def _load(self):
        import sentencepiece as spm
        import torch

        from ..training.model import MiniConfig, MiniGPT

        with self._lock:
            if self._model is None:
                ckpt = torch.load(self.out_dir / "checkpoint.pt", map_location="cpu", weights_only=True)
                cfg = MiniConfig(**ckpt["config"])
                model = MiniGPT(cfg)
                model.load_state_dict(ckpt["state"])
                model.eval()
                sp = spm.SentencePieceProcessor(model_file=str(self.out_dir / "tokenizer.model"))
                self._model, self._sp = model, sp
                self._stop_ids = {
                    sp.piece_to_id(END),
                    sp.piece_to_id(USER),
                    sp.eos_id(),
                } - {0, -1}
            return self._model, self._sp

    def load(self) -> None:
        self._load()

    def unload(self) -> None:
        with self._lock:
            self._model = None
            self._sp = None
            gc.collect()

    @staticmethod
    def _format_prompt(request: GenerationRequest) -> str:
        turns = [m for m in request.messages if m.role in ("user", "assistant")][-4:]
        lines = []
        for m in turns:
            tag = USER if m.role == "user" else ASSISTANT
            lines.append(f"{tag}\n{m.content.strip()}\n")
        lines.append(f"{ASSISTANT}\n")
        return "".join(lines)

    def stream(self, request: GenerationRequest) -> Iterator[str]:
        import torch

        model, sp = self._load()
        ids: list[int] = sp.encode(self._format_prompt(request), out_type=int)
        if not ids:
            ids = [sp.bos_id()]
        prompt_len = len(ids)
        max_new = min(request.max_tokens, model.cfg.block_size - len(ids))
        if max_new <= 0:
            return
        emitted = 0
        last_text = ""
        with torch.no_grad():
            for _ in range(max_new):
                x = torch.tensor([ids[-model.cfg.block_size :]], dtype=torch.long)
                logits, _ = model(x)
                next_logits = logits[0, -1, :]
                if request.temperature <= 0:
                    nxt = int(torch.argmax(next_logits).item())
                else:
                    scaled = next_logits / request.temperature
                    v, _ = torch.topk(scaled, min(20, scaled.size(-1)))
                    scaled[scaled < v[-1]] = -float("inf")
                    probs = torch.softmax(scaled, dim=-1)
                    nxt = int(torch.multinomial(probs, 1).item())
                if nxt in self._stop_ids:
                    break
                ids.append(nxt)
                emitted += 1
                # Decode ONLY generated tokens, never the prompt itself.
                text = sp.decode(ids[prompt_len:]).replace(END, "").replace(USER, "").replace(ASSISTANT, "")
                if len(text) > len(last_text):
                    yield text[len(last_text) :]
                    last_text = text
                if emitted >= request.max_tokens:
                    break
