"""Permission policy + secret scrubbing.

Sensitive operations (delete, overwrite, send/publish, purchase-like,
elevated commands, external sharing) must go through `confirm()` which
the UI wires to an approval dialog. In headless/CLI mode the confirm
callback decides (default: deny sensitive ops, allow the rest).
"""
from __future__ import annotations

import re
import threading
from dataclasses import dataclass
from typing import Callable

# Callbacks receive (title, description) and return True to allow.
ConfirmFn = Callable[[str, str], bool]

SENSITIVE_TOOLS = {
    "file.delete", "file.rename",  # rename can clobber; treated sensitive
    "computer.type", "computer.hotkey",
    "browser.fill", "browser.upload",
    "shell.run",
    "app.launch",
}


@dataclass
class PermissionManager:
    confirm: ConfirmFn | None = None          # None -> deny sensitive, allow normal
    require_confirmation: bool = True
    _granted_tools: set[str] = None  # type: ignore[assignment]

    def __post_init__(self):
        if self._granted_tools is None:
            self._granted_tools = set()

    def is_sensitive(self, tool: str, args: dict) -> bool:
        if not self.require_confirmation:
            return False
        if args.get("overwrite") or args.get("elevated"):
            return True
        return tool in SENSITIVE_TOOLS

    def approve(self, tool: str, args: dict, description: str = "") -> bool:
        """Return True when the operation may proceed."""
        if tool in self._granted_tools:
            return True
        if not self.is_sensitive(tool, args):
            return True
        if self.confirm is None:
            return False  # headless default: deny sensitive ops
        ok = bool(self.confirm(f"Permission required: {tool}", description or _describe(tool, args)))
        return ok

    def grant(self, tool: str) -> None:
        self._granted_tools.add(tool)

    def revoke_all(self) -> None:
        self._granted_tools.clear()


def _describe(tool: str, args: dict) -> str:
    bits = [f"{k}={v!r}" for k, v in args.items() if k != "confirm"]
    return f"BanBan wants to run {tool} with: " + ", ".join(bits)[:400]


_SECRET_PATTERNS = [
    re.compile(r"\bsk-[A-Za-z0-9_\-]{8,}\b"),                      # OpenAI-style
    re.compile(r"\bsk-ant-[A-Za-z0-9_\-]{8,}\b"),                  # Anthropic-style
    re.compile(r"\bAIza[A-Za-z0-9_\-]{10,}\b"),                    # Google API keys
    re.compile(r"\bghp_[A-Za-z0-9]{10,}\b"),                       # GitHub tokens
    re.compile(r"(?i)\b(api[_-]?key|password|passwd|secret|token)\s*[:=]\s*\S+"),
    re.compile(r"\bBearer\s+\S+", re.I),
]


def scrub_secret(text: str) -> str:
    """Redact anything that looks like a credential before it reaches
    conversation memory / logs / task history."""
    if not text:
        return text
    out = text
    for pat in _SECRET_PATTERNS:
        out = pat.sub(lambda m: m.group(0).split("=")[0].split(":")[0] + "=[REDACTED]"
                      if ("=" in m.group(0) or ":" in m.group(0)) else "[REDACTED]", out)
    return out


class EmergencyStop:
    """Cooperative stop flag. The engine checks it between every action;
    the UI Stop button and CLI Ctrl-C set it. Computer drivers also check
    it before each low-level input event."""

    def __init__(self) -> None:
        self._event = threading.Event()

    def stop(self) -> None:
        self._event.set()

    def reset(self) -> None:
        self._event.clear()

    @property
    def is_stopped(self) -> bool:
        return self._event.is_set()

    def check(self) -> bool:
        return self._event.is_set()
