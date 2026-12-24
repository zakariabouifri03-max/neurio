"""Model backend interface."""
from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List, Optional


class ModelBackend(ABC):
    name: str = "backend"

    @abstractmethod
    def generate(self, prompt: str, max_tokens: int = 256, **kwargs: Any) -> str:
        ...

    @abstractmethod
    def embed(self, text: str) -> List[float]:
        ...

    def unload(self) -> None:
        pass
