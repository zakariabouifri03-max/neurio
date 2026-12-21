"""AI provider abstraction: offline, OpenAI-compatible cloud, local Ollama."""
from .base import ChatMessage, Provider, ProviderInfo  # noqa: F401
from .registry import build_provider  # noqa: F401
