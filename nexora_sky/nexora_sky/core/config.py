"""Configuration management for NEXORA SKY.

Configuration is stored locally as YAML (no cloud, no external calls).
Defaults are safe for a low-RAM machine and the offline fallback is always on.
"""
from __future__ import annotations

import os
import platform
from dataclasses import dataclass, field
from typing import Dict, List, Optional

import yaml

APP_NAME = "NEXORA SKY"
DEFAULT_PROFILE_DIR = os.path.join(
    os.path.expanduser("~"), "AppData", "Local", "NexoraSky"
    if platform.system() == "Windows" else ".nexora_sky"
)
DEFAULT_MODELS_DIR = os.path.join(DEFAULT_PROFILE_DIR, "models")


@dataclass
class Config:
    profile_dir: str = DEFAULT_PROFILE_DIR
    models_dir: str = DEFAULT_MODELS_DIR
    extra_model_paths: List[str] = field(default_factory=list)
    # Safety
    require_confirmation: Dict[str, bool] = field(default_factory=lambda: {
        "destructive_file": True,
        "purchase": True,
        "send_message": True,
        "publish": True,
        "admin_change": True,
    })
    protected_folders: List[str] = field(default_factory=lambda: [
        os.path.expanduser("~"),  # conservative default; refined on Windows
    ])
    # Model policy
    auto_load_max_billions: float = 8.0   # never auto-load bigger than this
    prefer_quantized: bool = True
    offline_fallback: bool = True
    # Perception
    ocr_engine: str = "auto"              # auto | tesseract | easyocr | none
    # Execution
    default_max_steps: int = 50
    step_timeout_s: int = 120
    max_retries: int = 3
    # Telemetry
    record_screenshots: bool = True

    def model_dirs(self) -> List[str]:
        dirs = [self.models_dir] + list(self.extra_model_paths)
        return [d for d in dirs if d]


def _default_config(profile_dir: Optional[str] = None) -> Config:
    base = profile_dir or DEFAULT_PROFILE_DIR
    cfg = Config(profile_dir=base, models_dir=os.path.join(base, "models"))
    if platform.system() == "Windows":
        home = os.path.expanduser("~")
        cfg.protected_folders = [
            os.path.join(home, "Documents"),
            os.path.join(home, "Pictures"),
            os.path.join(home, "Desktop"),
            os.path.join(home, "AppData"),
        ]
    return cfg


def config_path(profile_dir: Optional[str] = None) -> str:
    base = profile_dir or DEFAULT_PROFILE_DIR
    return os.path.join(base, "config.yaml")


def load_config(profile_dir: Optional[str] = None) -> Config:
    path = config_path(profile_dir)
    if os.path.exists(path):
        try:
            with open(path, "r", encoding="utf-8") as fh:
                data = yaml.safe_load(fh) or {}
            cfg = _default_config(profile_dir)
            for k, v in data.items():
                if hasattr(cfg, k):
                    setattr(cfg, k, v)
            return cfg
        except Exception:
            return _default_config(profile_dir)
    return _default_config(profile_dir)


def save_config(cfg: Config, profile_dir: Optional[str] = None) -> str:
    path = config_path(profile_dir)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        yaml.safe_dump(cfg.__dict__, fh, sort_keys=False)
    return path


def ensure_profile(cfg: Config) -> None:
    os.makedirs(cfg.profile_dir, exist_ok=True)
    os.makedirs(cfg.models_dir, exist_ok=True)
    # data / logs / assets directories
    for sub in ("data", "logs", "assets"):
        os.makedirs(os.path.join(cfg.profile_dir, sub), exist_ok=True)
