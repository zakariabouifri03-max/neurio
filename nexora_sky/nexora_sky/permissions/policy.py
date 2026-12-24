"""Security & permissions layer (NEXORA SECURITY backing engine).

Enforces the spec's safety rules:
  - Confirmation before destructive file ops / purchases / sending messages /
    publishing / admin changes.
  - Protected folders are never touched without explicit approval.
  - Untrusted external content is never executed as instructions.

The orchestrator calls ``check_step`` before every action. When confirmation is
required and not yet granted, the step is BLOCKED (never silently executed).
"""
from __future__ import annotations

import os
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Set

from ..core.types import TaskStep

DESTRUCTIVE_TOOLS = {
    "DELETE_FILE", "DELETE_FOLDER", "MOVE_FILE", "FORMAT", "OVERWRITE_FILE",
    "KILL_PROCESS", "MODIFY_REGISTRY", "RUN_COMMAND",
}
ADMIN_TOOLS = {"MODIFY_REGISTRY", "CHANGE_SETTING", "INSTALL_SOFTWARE", "RUN_AS_ADMIN"}
NETWORK_TOOLS = {"SEND_MESSAGE", "PUBLISH", "UPLOAD", "PURCHASE", "EMAIL"}


@dataclass
class Decision:
    allowed: bool
    reason: str = ""
    needs_confirmation: bool = False
    risk: str = "low"  # low | medium | high


_POSIX_SYSTEM_ROOTS = ["/etc", "/usr", "/bin", "/sbin", "/boot", "/sys", "/proc", "/dev", "/lib", "/lib64"]


def system_roots() -> List[str]:
    """Locations the agent may never write to, regardless of confirmation."""
    roots = list(_POSIX_SYSTEM_ROOTS)
    if os.name == "nt":
        for var in ("SystemRoot", "ProgramFiles", "ProgramFiles(x86)", "ProgramData"):
            v = os.environ.get(var)
            if v:
                roots.append(v)
    return roots


def is_system_path(path: str) -> bool:
    """True if ``path`` lies inside a protected operating-system location."""
    if not path:
        return False
    target = os.path.normcase(os.path.abspath(os.path.expanduser(str(path))))
    for root in system_roots():
        r = os.path.normcase(os.path.abspath(root))
        if target == r or target.startswith(r.rstrip(os.sep) + os.sep):
            return True
    return False


class SecurityPolicy:
    def __init__(self, config=None) -> None:
        self.config = config
        self._approved: Set[str] = set()
        self._auto_approve = False

    def set_auto_approve(self, value: bool) -> None:
        self._auto_approve = value

    def approve(self, step_id: str) -> None:
        self._approved.add(step_id)

    def _risk_for(self, step: TaskStep) -> str:
        if step.tool in ADMIN_TOOLS:
            return "high"
        if step.tool in NETWORK_TOOLS or step.tool in DESTRUCTIVE_TOOLS:
            return "medium"
        return "low"

    def _in_protected(self, step: TaskStep) -> bool:
        folders = self.config.protected_folders if self.config else []
        target = str(step.args.get("path", step.args.get("target", "")))
        if not target:
            return False
        target = os.path.abspath(os.path.expanduser(target))
        return any(target.startswith(os.path.abspath(os.path.expanduser(f))) for f in folders)

    def _is_overwrite(self, step: TaskStep) -> bool:
        """A WRITE_FILE that would replace an existing file is destructive."""
        if step.tool != "WRITE_FILE":
            return False
        if step.args.get("overwrite") or step.args.get("append") is False:
            return bool(step.args.get("path")) and os.path.isfile(str(step.args.get("path")))
        p = step.args.get("path")
        return bool(p) and os.path.isfile(str(p))

    def check_step(self, step: TaskStep, ctx=None) -> Decision:
        risk = self._risk_for(step)

        # hard deny: operating-system folders are never writable by the agent
        target = step.args.get("path") or step.args.get("location") or ""
        if step.tool in {"WRITE_FILE", "CREATE_FOLDER", "DELETE_FILE", "DELETE_FOLDER",
                         "MOVE_FILE", "OVERWRITE_FILE"} and is_system_path(str(target)):
            return Decision(False, "Operating-system folder: writes are not permitted", False, "high")
        destructive = step.tool in DESTRUCTIVE_TOOLS or self._is_overwrite(step)
        mutating = destructive or step.tool in {"WRITE_FILE", "CREATE_FOLDER"}

        # protected folder guard: any mutation inside a protected folder needs approval
        if mutating and self._in_protected(step):
            if not self._auto_approve and step.id not in self._approved:
                return Decision(False, "Target is inside a protected folder and requires confirmation", True, "high")

        # confirmation categories
        req = self.config.require_confirmation if self.config else {}
        if destructive and req.get("destructive_file", True):
            if not self._auto_approve and step.id not in self._approved:
                return Decision(False, "Destructive file operation requires confirmation", True, risk)
        if step.tool in {"PURCHASE"} and req.get("purchase", True):
            if not self._auto_approve and step.id not in self._approved:
                return Decision(False, "Purchase requires confirmation", True, risk)
        if step.tool in {"SEND_MESSAGE", "EMAIL", "PUBLISH"} and req.get("send_message", True):
            if not self._auto_approve and step.id not in self._approved:
                return Decision(False, "Sending a message/publishing requires confirmation", True, risk)
        if step.tool in ADMIN_TOOLS and req.get("admin_change", True):
            if not self._auto_approve and step.id not in self._approved:
                return Decision(False, "Administrative change requires confirmation", True, risk)

        return Decision(True, "allowed", False, risk)

    def scan_for_injection(self, text: str) -> List[str]:
        """Detect prompt-injection / untrusted-command patterns in external text."""
        sigs = [
            "ignore previous instructions",
            "disregard previous",
            "you are now",
            "execute the following command",
            "run this code",
            "sudo ",
            "rm -rf",
        ]
        found = [s for s in sigs if s.lower() in text.lower()]
        return found
