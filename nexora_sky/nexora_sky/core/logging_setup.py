"""Centralized logging for NEXORA SKY.

Logs go to stdout and to <profile>/logs/nexora_sky.log. A log record is also
emitted on the EventBus so the UI can render a live timeline.
"""
from __future__ import annotations

import logging
import os
import sys
from typing import Optional

from .events import EventBus, EventType

_BUS: Optional[EventBus] = None
_LOGGER: Optional[logging.Logger] = None


class BusHandler(logging.Handler):
    def emit(self, record: logging.LogRecord) -> None:
        if _BUS is None:
            return
        msg = self.format(record)
        _BUS.emit_simple(
            EventType.LOG,
            source=getattr(record, "agent", "system"),
            level=record.levelname,
            message=msg,
        )


def init_logging(cfg_profile_dir: str, bus: EventBus, level: int = logging.INFO) -> logging.Logger:
    global _BUS, _LOGGER
    _BUS = bus
    log_dir = os.path.join(cfg_profile_dir, "logs")
    os.makedirs(log_dir, exist_ok=True)
    log_file = os.path.join(log_dir, "nexora_sky.log")

    logger = logging.getLogger("nexora_sky")
    logger.setLevel(level)
    logger.handlers.clear()

    fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(fmt)
    logger.addHandler(sh)

    try:
        fh = logging.FileHandler(log_file, encoding="utf-8")
        fh.setFormatter(fmt)
        logger.addHandler(fh)
    except Exception:
        pass

    bh = BusHandler()
    bh.setFormatter(fmt)
    logger.addHandler(bh)

    _LOGGER = logger
    return logger


def get_logger() -> logging.Logger:
    if _LOGGER is None:
        return logging.getLogger("nexora_sky")
    return _LOGGER
