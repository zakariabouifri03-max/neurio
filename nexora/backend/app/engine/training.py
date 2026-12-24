"""Progressive learning infrastructure: dataset collection & fine-tuning readiness.

Deliberately separate from conversation memory and BM25 retrieval. This module
never claims neural-network training or improvement without an executed
training run AND a measured evaluation delta.
"""

from __future__ import annotations

import importlib.util
import json
from pathlib import Path

from ..config import EVAL_DIR
from ..db import db
from ..hardware import detect_hardware


def prerequisites() -> dict:
    hw = detect_hardware()
    deps = {name: importlib.util.find_spec(name) is not None for name in ("torch", "peft", "trl", "datasets")}
    ready = all(deps.values()) and (hw.gpu_name is not None or hw.ram_total_gb >= 16)
    return {
        "ready_for_lora": ready,
        "dependencies": deps,
        "hardware_tier": hw.tier,
        "gpu": hw.gpu_name,
        "ram_gb": hw.ram_total_gb,
        "notes": (
            "Install torch, peft, trl and datasets to enable LoRA fine-tuning. "
            "16 GB+ RAM or a GPU is required for practical training. "
            "Conversation memory and retrieval do NOT train neural weights."
        ),
    }


def export_dataset(min_words: int = 8, limit: int = 500) -> dict:
    """Export user-assistant pairs into JSONL (ShareGPT format) for later fine-tuning."""
    with db() as conn:
        rows = conn.execute(
            "SELECT c.mode, m.conversation_id, m.role, m.content, m.created_at "
            "FROM messages m JOIN conversations c ON c.id=m.conversation_id "
            "WHERE m.role IN ('user','assistant') ORDER BY m.created_at ASC, m.rowid ASC"
        ).fetchall()
    pairs: list[dict] = []
    current: dict | None = None
    for row in rows:
        if row["role"] == "user":
            current = {"conversations": [], "mode": row["mode"]}
        elif current is not None:
            if len(row["content"].split()) >= min_words:
                current["conversations"] = [
                    {"from": "human", "value": current.get("_prompt", "")},
                    {"from": "gpt", "value": row["content"]},
                ]
                pairs.append({"mode": current["mode"], "conversations": current["conversations"]})
            current = None
        if row["role"] == "user" and current is not None:
            current["_prompt"] = row["content"]
    pairs = pairs[:limit]
    out = EVAL_DIR / "fine_tune_dataset.jsonl"
    with out.open("w", encoding="utf-8") as fh:
        for pair in pairs:
            fh.write(json.dumps(pair, ensure_ascii=False) + "\n")
    return {"path": str(out), "examples": len(pairs), "format": "sharegpt-jsonl"}


def training_status() -> dict:
    return {
        "phase": "Phase 5/6 infrastructure — no neural training performed yet",
        "trained_models": [],
        "prerequisites": prerequisites(),
        "policy": "Improvement is only reported when evaluation score increases on a fixed benchmark suite.",
    }
