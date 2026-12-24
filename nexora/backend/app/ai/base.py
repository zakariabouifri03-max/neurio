"""Provider-independent interfaces for local and external model backends."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Iterator


@dataclass
class Message:
    role: str  # system | user | assistant | tool
    content: str


@dataclass
class GenerationRequest:
    messages: list[Message]
    temperature: float = 0.7
    max_tokens: int = 512
    stop: list[str] = field(default_factory=list)
    top_p: float = 0.95


@dataclass
class ModelSpec:
    id: str
    name: str
    provider: str
    quant: str = ""
    approx_ram_gb: float = 0.0
    available: bool = False
    is_default: bool = False
    recommended: bool = False
    description: str = ""
    path: str | None = None
    capabilities: list[str] = field(default_factory=list)
    reason: str | None = None
    download_hint: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "provider": self.provider,
            "quant": self.quant,
            "approx_ram_gb": self.approx_ram_gb,
            "available": self.available,
            "is_default": self.is_default,
            "recommended": self.recommended,
            "description": self.description,
            "path": self.path,
            "capabilities": self.capabilities,
            "reason": self.reason,
            "download_hint": self.download_hint,
        }


class ModelProvider(ABC):
    """A real inference backend. Never fabricates responses."""

    def __init__(self, spec: ModelSpec):
        self.spec = spec

    @abstractmethod
    def is_available(self) -> bool:
        """Return True when the model/backend can actually run."""

    def load(self) -> None:
        """Optional eager load. Default is lazy per request."""

    def unload(self) -> None:
        """Optional unload to release RAM."""

    @abstractmethod
    def stream(self, request: GenerationRequest) -> Iterator[str]:
        """Yield text deltas from real model inference."""

    def generate(self, request: GenerationRequest) -> str:
        return "".join(self.stream(request))
