"""Learn from the user's own chat history via continued training of NEXORA Mini.

Exports real conversations into JSONL lessons, then runs train_cli.py --resume
in an isolated subprocess. No improvement is claimed until the resulting
holdout loss and benchmark are measured.
"""

from __future__ import annotations

import json
import subprocess
import sys
import threading
import time
from pathlib import Path

from ..config import DATA_DIR, MODELS_DIR
from ..db import db

MINI_DIR = MODELS_DIR / "nexora-mini"
STATUS_PATH = MINI_DIR / "train_status.json"
LESSONS_PATH = DATA_DIR / "chat_lessons.jsonl"
BACKEND_DIR = Path(__file__).resolve().parents[2]


def _status(payload: dict) -> None:
    MINI_DIR.mkdir(parents=True, exist_ok=True)
    STATUS_PATH.write_text(json.dumps(payload, indent=2), encoding="utf-8")


def get_status() -> dict:
    if STATUS_PATH.is_file():
        try:
            return json.loads(STATUS_PATH.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            pass
    return {"status": "idle"}


def export_chat_lessons() -> dict:
    """Turn stored conversations into message-list training examples."""
    with db() as conn:
        convs = conn.execute("SELECT id FROM conversations ORDER BY updated_at DESC").fetchall()
        lessons = []
        for c in convs:
            msgs = conn.execute(
                "SELECT role, content FROM messages WHERE conversation_id=? ORDER BY created_at ASC, rowid ASC",
                (c["id"],),
            ).fetchall()
            turns = [
                {"role": m["role"], "content": m["content"].strip()}
                for m in msgs
                if m["role"] in ("user", "assistant") and len(m["content"].strip()) >= 3
            ]
            if len(turns) >= 2:
                lessons.append({"messages": turns[:12]})
    with LESSONS_PATH.open("w", encoding="utf-8") as fh:
        for row in lessons:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    return {"path": str(LESSONS_PATH), "conversations": len(lessons)}


def start_learn_from_chat(steps: int = 80, on_complete=None) -> dict:
    """Continue training NEXORA Mini on the exported chat history."""
    if get_status().get("status") == "running":
        return {"started": False, "reason": "A training run is already in progress", **get_status()}
    if not (MINI_DIR / "checkpoint.pt").is_file():
        return {"started": False, "reason": "Train NEXORA Mini from scratch first"}
    exported = export_chat_lessons()
    if exported["conversations"] == 0:
        return {"started": False, "reason": "No conversations available to learn from"}

    steps = max(10, min(400, steps))
    _status({
        "status": "running",
        "started_at": time.time(),
        "steps": steps,
        "conversations": exported["conversations"],
        "lessons": exported["path"],
    })

    def worker():
        try:
            cmd = [
                sys.executable, "-m", "app.training.train_cli",
                "--resume", "--lessons", exported["path"],
                "--steps", str(steps), "--batch", "8", "--lr", "0.0005",
            ]
            proc = subprocess.run(
                cmd, cwd=str(BACKEND_DIR), capture_output=True, text=True, timeout=1800, check=False
            )
            tail = "\n".join(proc.stdout.strip().splitlines()[-12:])
            if proc.returncode != 0:
                _status({
                    "status": "failed",
                    "finished_at": time.time(),
                    "steps": steps,
                    "error": (proc.stderr or tail)[-1500:],
                })
                return
            metrics_path = MINI_DIR / "metrics.json"
            metrics = json.loads(metrics_path.read_text()) if metrics_path.is_file() else {}
            _status({
                "status": "completed",
                "started_at": get_status().get("started_at"),
                "finished_at": time.time(),
                "steps": steps,
                "conversations": exported["conversations"],
                "holdout_loss_initial": metrics.get("initial_holdout_loss"),
                "holdout_loss_final": metrics.get("final_holdout_loss"),
                "previous_holdout_loss": metrics.get("previous_holdout_loss"),
                "log_tail": tail,
            })
            if on_complete:
                on_complete()
        except Exception as exc:
            _status({"status": "failed", "finished_at": time.time(), "error": str(exc)})

    threading.Thread(target=worker, daemon=True).start()
    return {"started": True, **exported, "steps": steps}
