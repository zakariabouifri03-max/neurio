"""Rotating file logging + optional console mirror."""
from __future__ import annotations

import logging
import logging.handlers
from pathlib import Path

from ..config import user_data_dir

_configured = False


def setup_logging(verbose: bool = False, log_dir: Path | None = None) -> logging.Logger:
    global _configured
    logger = logging.getLogger("banban")
    if _configured:
        return logger
    _configured = True
    logger.setLevel(logging.DEBUG if verbose else logging.INFO)
    fmt = logging.Formatter("%(asctime)s %(levelname)-7s %(name)s: %(message)s")
    log_dir = log_dir or (user_data_dir() / "logs")
    log_dir.mkdir(parents=True, exist_ok=True)
    fh = logging.handlers.RotatingFileHandler(
        log_dir / "banban.log", maxBytes=2_000_000, backupCount=5, encoding="utf-8"
    )
    fh.setFormatter(fmt)
    logger.addHandler(fh)
    ch = logging.StreamHandler()
    ch.setLevel(logging.DEBUG if verbose else logging.WARNING)
    ch.setFormatter(fmt)
    logger.addHandler(ch)
    logger.propagate = False
    return logger
