"""Test fixtures: isolated data dir + deterministic fake model for fast unit tests."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

BACKEND_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_ROOT))

# Must be set before importing app.config
os.environ["NEXORA_DATA_DIR"] = str(Path(__file__).resolve().parent / "_testdata")
os.environ["NEXORA_OLLAMA_URL"] = "http://127.0.0.1:1"  # force offline

import app.config as config  # noqa: E402

config.DATA_DIR.mkdir(parents=True, exist_ok=True)
for d in (config.MODELS_DIR, config.WORKSPACE_DIR, config.UPLOADS_DIR, config.EVAL_DIR):
    d.mkdir(parents=True, exist_ok=True)

from app.ai.base import GenerationRequest, ModelProvider, ModelSpec  # noqa: E402
from app.ai.manager import manager  # noqa: E402
from app.db import db  # noqa: E402


class FakeProvider(ModelProvider):
    """Deterministic provider for unit tests — never used in production."""

    def __init__(self, handler=None):
        super().__init__(ModelSpec(id="fake-test", name="Fake Test Model", provider="test", available=True))
        self.handler = handler
        self.calls: list[GenerationRequest] = []

    def is_available(self) -> bool:
        return True

    def stream(self, request: GenerationRequest):
        self.calls.append(request)
        text = self.handler(request) if self.handler else "NEXORA test response."
        for word in text.split(" "):
            yield word + " "

    def unload(self) -> None:
        pass


@pytest.fixture(autouse=True)
def clean_db():
    with db() as conn:
        for table in (
            "messages", "conversations", "project_files", "projects",
            "memories", "agent_steps", "agent_runs", "eval_runs", "settings", "attachments",
        ):
            conn.execute(f"DELETE FROM {table}")
    yield


@pytest.fixture
def fake_provider(monkeypatch):
    provider = FakeProvider()
    monkeypatch.setattr(manager, "_providers", {"fake-test": provider})
    monkeypatch.setattr(manager, "_active", None)
    monkeypatch.setattr(manager, "get_provider", lambda mid=None: provider)
    monkeypatch.setattr(manager, "default_model_id", lambda: "fake-test")
    return provider
