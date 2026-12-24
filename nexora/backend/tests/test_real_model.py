"""Integration test against the real bundled GGUF model (no mocks)."""

from __future__ import annotations

import time

from app.ai.base import GenerationRequest, Message
from app.ai.manager import manager


def test_bundled_model_generates_real_text():
    manager.refresh()
    default = manager.default_model_id()
    assert default, "A real local GGUF model must be available"
    start = time.perf_counter()
    output = manager.generate(
        GenerationRequest(
            messages=[
                Message(role="system", content="You are a concise assistant."),
                Message(role="user", content="Explain in one sentence why the sky is blue."),
            ],
            temperature=0.3,
            max_tokens=64,
        ),
        model_id=default,
    )
    elapsed = time.perf_counter() - start
    assert len(output.strip()) > 20, output
    assert "blue" in output.lower() or "scatter" in output.lower(), output
    assert elapsed < 30, f"Inference too slow: {elapsed:.1f}s"
