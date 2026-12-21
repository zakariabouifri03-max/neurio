"""Application configuration and well-known paths.

Settings are stored as JSON in a per-user data directory:
  Windows : %APPDATA%\\BanBanAI\\settings.json
  Linux   : ~/.config/BanBanAI/settings.json (dev/testing only)

API keys are NEVER written here. They go to the OS credential store
(see app/security/credentials.py).
"""
from __future__ import annotations

import json
import os
import sys
from dataclasses import asdict, dataclass, field
from pathlib import Path


def user_data_dir() -> Path:
    override = os.environ.get("BANBAN_DATA_DIR")
    if override:
        return Path(override).expanduser()
    if sys.platform.startswith("win"):
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / "BanBanAI"
    if sys.platform == "darwin":
        return Path.home() / "Library" / "Application Support" / "BanBanAI"
    return Path.home() / ".config" / "BanBanAI"


def workspace_dir() -> Path:
    """Where agent-created projects/files live by default."""
    override = os.environ.get("BANBAN_WORKSPACE")
    if override:
        return Path(override).expanduser()
    return user_data_dir() / "workspace"


@dataclass
class Settings:
    # --- AI provider ---
    provider: str = "offline"          # offline | openai-compatible | ollama
    provider_base_url: str = "https://api.openai.com/v1"
    provider_model: str = "gpt-4o-mini"
    provider_vision_model: str = ""    # empty -> reuse provider_model
    ollama_base_url: str = "http://127.0.0.1:11434"
    ollama_model: str = "llama3.1:8b"
    temperature: float = 0.2
    request_timeout_s: float = 120.0
    # --- behaviour ---
    computer_control_enabled: bool = True
    computer_dry_run: bool = False     # simulate mouse/keyboard, record only
    browser_enabled: bool = True
    browser_headless: bool = False
    require_confirmation_for_sensitive: bool = True
    allow_terminal: bool = True
    terminal_timeout_s: int = 120
    max_steps_per_task: int = 40
    step_retries: int = 2
    screenshot_max_width: int = 1280
    # --- ui ---
    theme: str = "dark"
    ui_scale: float = 1.0

    @classmethod
    def load(cls, path: Path | None = None) -> "Settings":
        path = path or default_settings_path()
        if path.is_file():
            try:
                data = json.loads(path.read_text(encoding="utf-8"))
                known = {f for f in cls.__dataclass_fields__}
                return cls(**{k: v for k, v in data.items() if k in known})
            except (ValueError, OSError):
                pass  # corrupt settings -> safe defaults (file kept for inspection)
        return cls()

    def save(self, path: Path | None = None) -> Path:
        path = path or default_settings_path()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".tmp")
        tmp.write_text(json.dumps(asdict(self), indent=2), encoding="utf-8")
        tmp.replace(path)
        return path

    def to_dict(self) -> dict:
        return asdict(self)


def default_settings_path() -> Path:
    return user_data_dir() / "settings.json"


def default_db_path() -> Path:
    return user_data_dir() / "banban.db"
