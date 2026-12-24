"""Model registry: discovery, hardware-aware catalog, lazy load/unload."""

from __future__ import annotations

import importlib.util
import logging
import re
import time
from pathlib import Path

from ..config import MODELS_DIR, UNLOAD_AFTER_SECONDS
from ..db import get_setting
from ..hardware import detect_hardware
from .base import GenerationRequest, ModelProvider, ModelSpec
from .gguf import GGUFProvider
from .native import NativeTorchProvider
from .ollama import OllamaProvider
from .openai_compat import OpenAICompatProvider

logger = logging.getLogger("nexora.ai.manager")


# Models suggested for users who want stronger reasoning/coding than the bundled 135M model.
# They are NOT bundled (weights are large); download a GGUF into nexora/data/models/
# or `ollama pull <tag>` and NEXORA discovers them automatically.
CURATED_CATALOG: list[dict] = [
    {
        "id": "qwen2.5-0.5b-q4_k_m",
        "name": "Qwen2.5 0.5B Instruct (Q4_K_M)",
        "quant": "Q4_K_M",
        "approx_ram_gb": 0.6,
        "description": "Stronger CPU-friendly instruct model for chat and basic code.",
        "capabilities": ["chat", "coding", "reasoning"],
        "download_hint": "Download qwen2.5-0.5b-instruct-q4_k_m.gguf into nexora/data/models/ or run: ollama pull qwen2.5:0.5b",
    },
    {
        "id": "qwen2.5-coder-1.5b-q4_k_m",
        "name": "Qwen2.5 Coder 1.5B Instruct (Q4_K_M)",
        "quant": "Q4_K_M",
        "approx_ram_gb": 1.4,
        "description": "Best low-RAM upgrade for code generation, debugging and explanation.",
        "capabilities": ["chat", "coding", "agent"],
        "download_hint": "Place qwen2.5-coder-1.5b-instruct-q4_k_m.gguf in nexora/data/models/ or run: ollama pull qwen2.5-coder:1.5b",
    },
    {
        "id": "qwen2.5-3b-q4_k_m",
        "name": "Qwen2.5 3B Instruct (Q4_K_M)",
        "quant": "Q4_K_M",
        "approx_ram_gb": 2.6,
        "description": "Balanced general assistant for conversation and multi-step tasks.",
        "capabilities": ["chat", "coding", "reasoning", "agent"],
        "download_hint": "Place qwen2.5-3b-instruct-q4_k_m.gguf in nexora/data/models/ or run: ollama pull qwen2.5:3b",
    },
    {
        "id": "qwen2.5-coder-7b-q4_k_m",
        "name": "Qwen2.5 Coder 7B Instruct (Q4_K_M)",
        "quant": "Q4_K_M",
        "approx_ram_gb": 5.2,
        "description": "Serious coding and agent performance; needs 8 GB+ RAM or GPU.",
        "capabilities": ["chat", "coding", "reasoning", "agent"],
        "download_hint": "Place qwen2.5-coder-7b-instruct-q4_k_m.gguf in nexora/data/models/ or run: ollama pull qwen2.5-coder:7b",
    },
    {
        "id": "llama-3.1-8b-q4_k_m",
        "name": "Llama 3.1 8B Instruct (Q4_K_M)",
        "quant": "Q4_K_M",
        "approx_ram_gb": 5.6,
        "description": "General-purpose open model; needs 10 GB+ RAM or GPU.",
        "capabilities": ["chat", "reasoning", "coding"],
        "download_hint": "Place Llama-3.1-8B-Instruct-Q4_K_M.gguf in nexora/data/models/ or run: ollama pull llama3.1:8b",
    },
]


def _slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")


def _find_bundled_model() -> Path | None:
    spec = importlib.util.find_spec("llm_smollm2")
    if spec and spec.submodule_search_locations:
        for location in spec.submodule_search_locations:
            for gguf in Path(location).glob("*.gguf"):
                if gguf.is_file():
                    return gguf
    return None


class ModelManager:
    """Single active-model policy to protect limited RAM."""

    def __init__(self):
        self._providers: dict[str, ModelProvider] = {}
        self._active: ModelProvider | None = None
        self.refresh()

    def refresh(self) -> None:
        """Rediscover installed models and rebuild the catalog."""
        hw = detect_hardware()
        specs: dict[str, ModelSpec] = {}

        bundled = _find_bundled_model()
        if bundled:
            specs["smollm2-135m-q4_1"] = ModelSpec(
                id="smollm2-135m-q4_1",
                name="SmolLM2 135M Instruct (Q4_1) · Bundled",
                provider="gguf",
                quant="Q4_1",
                approx_ram_gb=round(bundled.stat().st_size / (1024**3) * 1.3, 2),
                available=True,
                description=(
                    "Real on-device instruction-tuned quantized transformer bundled with NEXORA. "
                    "Fast on 2 CPU cores; small capacity means answers are concise and simple. "
                    "Install a larger GGUF for advanced reasoning and coding."
                ),
                path=str(bundled),
                capabilities=["chat", "coding", "reasoning"],
                download_hint=None,
            )

        # From-scratch locally trained model (NEXORA Mini)
        mini_dir = MODELS_DIR / "nexora-mini"
        mini_ckpt = mini_dir / "checkpoint.pt"
        if mini_ckpt.is_file() and (mini_dir / "tokenizer.model").is_file():
            import json

            metrics_path = mini_dir / "metrics.json"
            metrics = json.loads(metrics_path.read_text()) if metrics_path.is_file() else {}
            specs["nexora-mini"] = ModelSpec(
                id="nexora-mini",
                name="NEXORA Mini · Trained from scratch",
                provider="native-torch",
                quant="FP32",
                approx_ram_gb=0.05,
                available=True,
                description=(
                    f"Your own transformer ({metrics.get('params', 0):,} params) trained from random "
                    f"initialization on {metrics.get('examples', 0)} self-authored examples. "
                    "Small capacity — compare its measured score in Evaluations."
                ),
                path=str(mini_dir),
                capabilities=["chat", "coding"],
            )

        for gguf in sorted(MODELS_DIR.glob("*.gguf")):
            slug = _slug(gguf.stem)
            specs[slug] = ModelSpec(
                id=slug,
                name=gguf.stem,
                provider="gguf",
                quant="GGUF",
                approx_ram_gb=round(gguf.stat().st_size / (1024**3) * 1.4, 2),
                available=True,
                description="Local GGUF model discovered in nexora/data/models/.",
                path=str(gguf),
                capabilities=["chat", "coding", "reasoning", "agent"],
            )

        # Optional Ollama discovery
        try:
            import httpx
            from ..config import OLLAMA_BASE_URL

            resp = httpx.get(f"{OLLAMA_BASE_URL.rstrip('/')}/api/tags", timeout=1.0)
            if resp.status_code == 200:
                for model in resp.json().get("models", []):
                    tag = model.get("name")
                    if not tag:
                        continue
                    spec = ModelSpec(
                        id=f"ollama:{tag}",
                        name=f"Ollama · {tag}",
                        provider="ollama",
                        quant=model.get("details", {}).get("quantization_level", ""),
                        approx_ram_gb=round(model.get("size", 0) / (1024**3), 2),
                        available=True,
                        description="Model served by local Ollama daemon.",
                        capabilities=["chat", "coding", "reasoning", "agent"],
                    )
                    specs[spec.id] = spec
                    self._providers[spec.id] = OllamaProvider(spec, tag)
        except Exception:
            pass  # Ollama is optional

        # Optional OpenAI-compatible endpoint
        from ..config import OPENAI_COMPAT_BASE_URL

        if OPENAI_COMPAT_BASE_URL:
            spec = ModelSpec(
                id="compat:default",
                name="OpenAI-compatible endpoint",
                provider="openai_compat",
                approx_ram_gb=0.0,
                available=True,
                description=f"User-configured endpoint at {OPENAI_COMPAT_BASE_URL}",
                capabilities=["chat", "coding", "reasoning", "agent"],
            )
            specs[spec.id] = spec
            self._providers[spec.id] = OpenAICompatProvider(spec, "default")

        # Curated uninstalled models
        if "nexora-mini" not in specs:
            specs["nexora-mini"] = ModelSpec(
                id="nexora-mini",
                name="NEXORA Mini · Train from scratch",
                provider="native-torch",
                quant="FP32",
                approx_ram_gb=0.05,
                available=False,
                description="A transformer initialized from random weights and trained locally on your own generated corpus.",
                capabilities=["chat", "coding"],
                reason="Not trained yet.",
                download_hint="Train it: nexora/.venv/bin/python nexora/backend/app/training/train_cli.py --steps 400",
            )
        for entry in CURATED_CATALOG:
            if entry["id"] not in specs:
                specs[entry["id"]] = ModelSpec(
                    **entry,
                    provider="gguf / ollama",
                    available=False,
                    reason=f"Not installed. Recommended for '{hw.tier}' hardware tier.",
                )

        # Hardware recommendations + preference
        preferred = get_setting("default_model")
        for mid, spec in specs.items():
            spec.recommended = mid in hw.recommended_models
            if preferred == mid:
                spec.is_default = True
        if not any(s.is_default for s in specs.values()):
            for rid in hw.recommended_models:
                if rid in specs and specs[rid].available:
                    specs[rid].is_default = True
                    break
        if not any(s.is_default for s in specs.values()):
            for spec in specs.values():
                if spec.available:
                    spec.is_default = True
                    break

        self._specs = specs
        for mid, spec in specs.items():
            if spec.provider == "gguf" and spec.path and mid not in self._providers:
                self._providers[mid] = GGUFProvider(spec, spec.path)
            elif spec.provider == "native-torch" and spec.path and mid not in self._providers:
                self._providers[mid] = NativeTorchProvider(spec, spec.path)

    @property
    def specs(self) -> dict[str, ModelSpec]:
        return self._specs

    def catalog(self) -> list[dict]:
        return [s.to_dict() for s in self._specs.values()]

    def default_model_id(self) -> str | None:
        for spec in self._specs.values():
            if spec.is_default and spec.available:
                return spec.id
        for spec in self._specs.values():
            if spec.available:
                return spec.id
        return None

    def auto_unload_idle(self) -> None:
        if (
            isinstance(self._active, GGUFProvider)
            and self._active.loaded
            and (time.time() - self._active.last_used) > UNLOAD_AFTER_SECONDS
        ):
            logger.info("Unloading idle model %s", self._active.spec.id)
            self._active.unload()
            self._active = None

    def get_provider(self, model_id: str | None = None) -> ModelProvider:
        self.auto_unload_idle()
        mid = model_id or self.default_model_id()
        if not mid:
            raise RuntimeError(
                "No AI model is installed. See nexora/README.md for installing a local GGUF model."
            )
        provider = self._providers.get(mid)
        if provider is None or not provider.is_available():
            spec = self._specs.get(mid)
            if spec and not spec.available:
                raise RuntimeError(
                    f"Model '{mid}' is not installed. {spec.download_hint or ''}"
                )
            raise RuntimeError(f"Unknown or unavailable model: {mid}")
        if provider is not self._active:
            if isinstance(self._active, GGUFProvider) and isinstance(provider, GGUFProvider):
                # Only one GGUF resident at a time to protect RAM.
                self._active.unload()
            elif self._active is not None:
                self._active.unload()
            self._active = provider
        return provider

    def generate(self, request: GenerationRequest, model_id: str | None = None) -> str:
        return self.get_provider(model_id).generate(request)

    def stream(self, request: GenerationRequest, model_id: str | None = None):
        yield from self.get_provider(model_id).stream(request)

    def status(self) -> dict:
        self.auto_unload_idle()
        active_id = self._active.spec.id if self._active else None
        loaded = isinstance(self._active, GGUFProvider) and self._active.loaded
        return {
            "active_model": active_id,
            "loaded": bool(loaded),
            "default_model": self.default_model_id(),
            "available_count": sum(1 for s in self._specs.values() if s.available),
        }


manager = ModelManager()
