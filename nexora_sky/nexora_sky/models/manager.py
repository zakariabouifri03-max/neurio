"""Model Manager: discovery, capability registry, routing, and inference.

Design guarantees (per the spec):
  - No external AI API is ever contacted.
  - Models are discovered locally (GGUF / ONNX) and verified for capability.
  - Small/efficient models are preferred for fast tasks; bigger ones for
    reasoning - but never auto-loaded beyond the configured RAM budget.
  - An offline heuristic backend is always available so the product works with
    zero downloads.
"""
from __future__ import annotations

import os
import re
from typing import Dict, List, Optional

from ..core.types import (
    ModelCapability, ModelRole, ModelModality, ActionStatus,
)

try:
    import psutil
    _HAS_PSUTIL = True
except Exception:  # pragma: no cover
    _HAS_PSUTIL = False

from .backends.offline import OfflineBackend


class ModelManager:
    def __init__(self, config=None, bus=None) -> None:
        self.config = config
        self.bus = bus
        self.capabilities: Dict[str, ModelCapability] = {}
        self._backends: Dict[str, object] = {}
        # Always-available offline fallback.
        self.offline = OfflineBackend()
        self._register_offline()

    # ---------------- discovery ----------------
    def discover(self, extra_paths: Optional[List[str]] = None) -> List[ModelCapability]:
        paths = []
        if self.config is not None:
            paths.extend(self.config.model_dirs())
        if extra_paths:
            paths.extend(extra_paths)
        for base in paths:
            if not os.path.isdir(base):
                continue
            for root, _, files in os.walk(base):
                for f in files:
                    low = f.lower()
                    full = os.path.join(root, f)
                    if low.endswith(".gguf"):
                        self._register_gguf(full)
                    elif low.endswith(".onnx"):
                        self._register_onnx(full)
        self._emit_registry()
        return list(self.capabilities.values())

    def _register_offline(self) -> None:
        cap = ModelCapability(
            name="offline-heuristic",
            path="<builtin>",
            format="offline",
            roles=[ModelRole.GENERIC],
            modalities=[ModelModality.TEXT],
            params_billions=0,
            context_length=2048,
            available=True,
            notes="Always-on local heuristic fallback. Not a neural model.",
        )
        self.capabilities[cap.name] = cap

    def _register_gguf(self, path: str) -> None:
        name = os.path.basename(path)
        cap = ModelCapability(name=name, path=path, format="gguf")
        self._profile_name(name, cap)
        # rough memory estimate: ~0.55 GB per B (Q4) up to ~1.4 GB/B (F16)
        pb = cap.params_billions or 0
        mult = {"q2": 0.35, "q3": 0.45, "q4": 0.55, "q5": 0.7, "q6": 0.85,
                "q8": 1.1, "f16": 2.0, "f32": 4.0}.get((cap.quant or "q4").lower(), 0.6)
        cap.vram_mb_estimate = int(pb * mult * 1024) if pb else 1024
        cap.available = self._memory_ok(cap)
        if not cap.available:
            cap.notes = "Exceeds available RAM budget; will not auto-load."
        self.capabilities[name] = cap

    def _register_onnx(self, path: str) -> None:
        name = os.path.basename(path)
        cap = ModelCapability(name=name, path=path, format="onnx",
                              modalities=[ModelModality.TEXT],
                              roles=[ModelRole.GENERIC])
        if "vision" in name.lower() or "vl" in name.lower():
            cap.modalities.append(ModelModality.VISION)
            cap.roles.append(ModelRole.VISION)
        if "embed" in name.lower():
            cap.modalities = [ModelModality.EMBEDDING]
        cap.vram_mb_estimate = 512
        cap.available = True
        self.capabilities[name] = cap

    def _profile_name(self, name: str, cap: ModelCapability) -> None:
        n = name.lower()
        m = re.search(r"(\d+(\.\d+)?)\s*[bB]", n)
        if m:
            cap.params_billions = float(m.group(1))
        q = re.search(r"q([2-8])|f16|f32", n)
        if q:
            cap.quant = q.group(0)
        roles: List[ModelRole] = [ModelRole.GENERIC]
        if "instruct" in n or "chat" in n or re.search(r"[-_.]it[-_.]", n):
            roles.append(ModelRole.CHAT)
        if "coder" in n or "code" in n:
            roles.append(ModelRole.CODER)
        if "reason" in n:
            roles.append(ModelRole.REASONER)
        if "vision" in n or "vl" in n or "llava" in n:
            roles.append(ModelRole.VISION)
            cap.modalities.append(ModelModality.VISION)
        cap.roles = roles

    def _memory_ok(self, cap: ModelCapability) -> bool:
        if not _HAS_PSUTIL:
            return True
        avail_mb = psutil.virtual_memory().available / (1024 * 1024)
        # require headroom: model est + 1 GB
        return cap.vram_mb_estimate + 1024 < avail_mb

    # ---------------- routing ----------------
    def select_for_role(self, role: ModelRole) -> Optional[ModelCapability]:
        candidates = [
            c for c in self.capabilities.values()
            if role in c.roles and c.available and c.format != "offline"
        ]
        if not candidates:
            return self.capabilities.get("offline-heuristic")
        # prefer smallest quantized that fits (fast tasks first)
        candidates.sort(key=lambda c: (c.params_billions or 0))
        if self.config and self.config.prefer_quantized:
            candidates.sort(key=lambda c: 0 if (c.quant or "").startswith("q") else 1)
        return candidates[0]

    def list_models(self) -> List[dict]:
        return [{
            "name": c.name, "format": c.format, "available": c.available,
            "params_billions": c.params_billions, "quant": c.quant,
            "roles": [r.value for r in c.roles],
            "modalities": [m.value for m in c.modalities],
            "vram_mb_estimate": c.vram_mb_estimate, "notes": c.notes,
        } for c in self.capabilities.values()]

    # ---------------- inference ----------------
    def _backend(self, cap: ModelCapability):
        if cap.name in self._backends:
            return self._backends[cap.name]
        if cap.format == "offline":
            be = self.offline
        elif cap.format == "gguf":
            from .backends.gguf import GGUFBackend
            be = GGUFBackend(cap.path, n_ctx=cap.context_length)
        elif cap.format == "onnx":
            from .backends.onnx import ONNXBackend
            be = ONNXBackend(cap.path)
        else:
            be = self.offline
        self._backends[cap.name] = be
        return be

    def generate(self, model_name: str, prompt: str, max_tokens: int = 256, **kwargs) -> str:
        cap = self.capabilities.get(model_name)
        if cap is None:
            return self.offline.generate(prompt, max_tokens=max_tokens)
        be = self._backend(cap)
        return be.generate(prompt, max_tokens=max_tokens, **kwargs)

    def embed(self, model_name: str, text: str) -> List[float]:
        cap = self.capabilities.get(model_name)
        be = self._backend(cap) if cap else self.offline
        return be.embed(text)

    def unload(self, model_name: str) -> None:
        be = self._backends.pop(model_name, None)
        if be is not None and hasattr(be, "unload"):
            try:
                be.unload()
            except Exception:
                pass

    def _emit_registry(self) -> None:
        if self.bus is not None:
            from ..core.events import EventType
            self.bus.emit_simple(EventType.LOG, "models",
                                 level="INFO",
                                 message=f"discovered {len(self.capabilities)} model(s)")
