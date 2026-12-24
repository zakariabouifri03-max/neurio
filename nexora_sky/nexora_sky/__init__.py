"""NEXORA SKY - Local Autonomous Windows Computer Agent.

A modular multi-agent system that understands natural-language commands,
perceives the desktop, reasons about computer state, and executes authorized
workflows through real Windows applications. No external AI APIs are used;
intelligence comes from local models (discovered on the user's machine) or an
offline heuristic fallback.

This package is importable and testable on any OS. Windows-only backends
(pywinauto / UI Automation) are guarded so they degrade gracefully off-Windows.
"""

__version__ = "0.1.0"
__product__ = "NEXORA SKY"

from .core.config import load_config, Config  # noqa: F401
from .core.events import EventBus, Event  # noqa: F401


def version() -> str:
    return __version__
