"""Build the configured provider from Settings."""
from __future__ import annotations

from ..config import Settings
from .base import Provider
from .offline import OfflineProvider
from .ollama import OllamaProvider
from .openai_compat import OpenAICompatProvider


def build_provider(settings: Settings) -> Provider:
    name = (settings.provider or "offline").lower()
    if name == "ollama":
        return OllamaProvider(settings.ollama_base_url, settings.ollama_model,
                              timeout=max(settings.request_timeout_s, 300.0),
                              temperature=settings.temperature)
    if name == "openai-compatible":
        return OpenAICompatProvider(settings.provider_base_url, settings.provider_model,
                                    settings.provider_vision_model,
                                    timeout=settings.request_timeout_s,
                                    temperature=settings.temperature)
    return OfflineProvider()


def provider_catalog() -> list[dict]:
    """For the Settings UI dropdown."""
    from .base import ProviderInfo
    infos: list[ProviderInfo] = [
        OfflineProvider.info, OpenAICompatProvider.info, OllamaProvider.info]
    return [{"name": i.name, "display_name": i.display_name,
             "requires_api_key": i.requires_api_key, "supports_vision": i.supports_vision,
             "supports_streaming": i.supports_streaming, "notes": i.notes} for i in infos]
