"""Assemble the full NEXORA SKY runtime (RuntimeContext) from configuration.

This is the single place that wires agents, models, memory, perception,
computer control, security, skills, and monitoring together. Kept free of any
UI dependency so it is fully testable headlessly.
"""
from __future__ import annotations

import os
from typing import Optional

from .config import load_config, ensure_profile, Config
from .events import EventBus
from .logging_setup import init_logging
from .context import RuntimeContext

from ..models.manager import ModelManager
from ..memory.store import MemoryStore
from ..automation.computer_control import ComputerControl
from ..perception import Perception
from ..permissions.policy import SecurityPolicy
from ..skills.loader import SkillRegistry
from ..monitoring.resources import ResourceMonitor


def build_runtime(profile_dir: Optional[str] = None,
                  auto_approve: bool = False,
                  discover_models: bool = True,
                  bus: Optional[EventBus] = None) -> RuntimeContext:
    cfg = load_config(profile_dir)
    ensure_profile(cfg)
    bus = bus or EventBus()
    logger = init_logging(cfg.profile_dir, bus)

    # Models
    models = ModelManager(cfg, bus=bus)
    if discover_models:
        models.discover()

    # Memory (SQLite)
    db_path = os.path.join(cfg.profile_dir, "data", "memory.db")
    memory = MemoryStore(db_path)

    # Computer control (headless on Linux, Windows backend on Windows)
    sandbox = os.path.join(cfg.profile_dir, "sandbox")
    computer = ComputerControl(cfg, bus=bus, root=sandbox)

    # Perception
    perception = Perception(computer=computer, bus=bus,
                            save_dir=os.path.join(cfg.profile_dir, "sandbox", "shots"))

    # Security
    security = SecurityPolicy(cfg)
    if auto_approve:
        security.set_auto_approve(True)

    # Skills
    skills = SkillRegistry()
    skills.load_from_dir(os.path.join(cfg.profile_dir, "skills"))

    # Monitoring
    monitor = ResourceMonitor(bus=bus)

    workdir = os.path.join(cfg.profile_dir, "tasks")
    os.makedirs(workdir, exist_ok=True)

    ctx = RuntimeContext(
        config=cfg, bus=bus, logger=logger, models=models, memory=memory,
        computer=computer, perception=perception, security=security,
        skills=skills, monitor=monitor, workdir=workdir,
    )
    return ctx
