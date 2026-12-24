"""Tests for from-scratch training pipeline and native inference provider."""

from __future__ import annotations

import random
from pathlib import Path

import pytest
import torch

from app.ai.base import GenerationRequest, Message
from app.ai.native import NativeTorchProvider
from app.config import PROJECT_ROOT
from app.training.corpus import ASSISTANT, END, USER, build_pairs, corpus_text, format_example
from app.training.model import MiniConfig, MiniGPT


def test_corpus_is_deterministic_and_formatted():
    a = build_pairs(120, seed=7)
    b = build_pairs(120, seed=7)
    assert a == b
    assert len(a) == 120
    assert "messages" in a[0] and len(a[0]["messages"]) >= 2
    text = format_example("Hello", "Hi there")
    assert text.startswith(USER) and ASSISTANT in text and END in text
    assert "python" in corpus_text(build_pairs(400)).lower()


def test_masked_labels_supervise_only_assistant_tokens():
    import sentencepiece as spm

    from app.training.train_cli import encode_masked, train_tokenizer

    pairs = build_pairs(40, seed=3)
    out_dir = PROJECT_ROOT / "backend" / "tests" / "_testdata" / "tokcheck"
    out_dir.mkdir(parents=True, exist_ok=True)
    sp = train_tokenizer(corpus_text(pairs), out_dir, vocab_size=128)
    tokens, labels = encode_masked(sp, pairs)
    assert len(tokens) == len(labels)
    assert any(x == -100 for x in labels) and any(x != -100 for x in labels)


def test_mini_gpt_training_reduces_loss():
    torch.manual_seed(0)
    cfg = MiniConfig(vocab_size=64, block_size=32, n_embd=24, n_head=2, n_layer=1)
    model = MiniGPT(cfg)
    assert sum(p.numel() for p in model.parameters()) > 1000
    rng = random.Random(1)
    data = [rng.randint(4, 60) for _ in range(400)]
    x = torch.tensor([data[i : i + 32] for i in range(16)])
    y = torch.tensor([data[i + 1 : i + 33] for i in range(16)])
    opt = torch.optim.AdamW(model.parameters(), lr=5e-3)
    _, initial = model(x, y)
    for _ in range(25):
        opt.zero_grad()
        _, loss = model(x, y)
        loss.backward()
        opt.step()
    assert loss.item() < initial.item(), (initial.item(), loss.item())


def test_chat_lessons_export():
    import json

    from app.db import db
    from app.training.learn import export_chat_lessons

    with db() as conn:
        conn.execute("INSERT INTO conversations(id, title, created_at, updated_at) VALUES('c_lesson','T',1,2)")
        conn.execute("INSERT INTO messages(id, conversation_id, role, content, created_at) VALUES('m1','c_lesson','user','Hello',1.1)")
        conn.execute("INSERT INTO messages(id, conversation_id, role, content, created_at) VALUES('m2','c_lesson','assistant','Hi there',1.2)")
    result = export_chat_lessons()
    assert result["conversations"] >= 1
    last = json.loads(Path(result["path"]).read_text(encoding="utf-8").splitlines()[-1])
    assert last["messages"][0]["content"] == "Hello"
    assert last["messages"][1]["content"] == "Hi there"


def test_native_prompt_formatting():
    req = GenerationRequest(messages=[
        Message(role="system", content="ignored system prompt"),
        Message(role="user", content="Hello"),
        Message(role="assistant", content="Hi!"),
        Message(role="user", content="Compute 2 + 2"),
    ])
    prompt = NativeTorchProvider._format_prompt(req)
    assert USER in prompt and ASSISTANT in prompt
    assert "ignored system prompt" not in prompt
    assert prompt.endswith(f"{ASSISTANT}\n")


REAL_MINI_DIR = PROJECT_ROOT / "data" / "models" / "nexora-mini"


@pytest.mark.skipif(
    not (REAL_MINI_DIR / "checkpoint.pt").is_file(),
    reason="Requires trained NEXORA Mini checkpoint",
)
def test_native_provider_real_generation():
    from app.ai.base import ModelSpec

    out_dir = REAL_MINI_DIR
    provider = NativeTorchProvider(
        ModelSpec(id="nexora-mini", name="Mini", provider="native-torch", available=True),
        out_dir,
    )
    assert provider.is_available()
    out = provider.generate(GenerationRequest(
        messages=[Message(role="user", content="In two short sentences, explain what a hash table is.")],
        temperature=0.0,
        max_tokens=60,
    ))
    assert len(out.strip()) > 10
    assert "hash table" in out.lower() or "key" in out.lower(), out
