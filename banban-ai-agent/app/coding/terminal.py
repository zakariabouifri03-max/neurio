"""Controlled terminal execution.

Boundaries:
- cwd is confined to the workspace (verified with resolve()).
- timeout enforced; output truncated.
- arbitrary commands require the PermissionManager approval (shell.run
  is classified sensitive); a small read-only allowlist runs without.
- no shell=True: commands are executed as argv arrays, so shell tricks
  (``; rm -rf``) cannot smuggle extra commands.
"""
from __future__ import annotations

import os
import re
import subprocess
import sys
from pathlib import Path

from ..core.errors import PermissionDenied, ToolError

# Read-only probes that never need approval.
SAFE_COMMANDS = {
    ("python", "--version"), ("python3", "--version"), (sys.executable, "--version"),
    ("pip", "--version"), ("node", "--version"), ("npm", "--version"),
    ("git", "--version"), ("git", "status"), ("git", "log"),
    ("dir",), ("ls",), ("pwd",), ("whoami",), ("hostname",),
}
BLOCKED = {"sudo", "su", "shutdown", "reboot", "format", "del", "rmdir", "reg", "powershell", "cmd"}


def _normalise(argv: list[str]) -> list[str]:
    out = []
    for a in argv:
        if a in ("python", "python3"):
            out.append(sys.executable)
        else:
            out.append(a)
    return out


class TerminalRunner:
    def __init__(self, workspace: Path, permissions=None, timeout_s: int = 120):
        self.workspace = Path(workspace).resolve()
        self.workspace.mkdir(parents=True, exist_ok=True)
        self.permissions = permissions
        self.timeout_s = timeout_s

    def _check_cwd(self, cwd: str | None) -> Path:
        p = (self.workspace / cwd) if cwd and not Path(cwd).is_absolute() else Path(cwd or self.workspace)
        p = p.resolve()
        if p != self.workspace and self.workspace not in p.parents:
            raise ToolError(f"Terminal cwd {p} escapes the workspace {self.workspace}", recoverable=False)
        if not p.is_dir():
            raise ToolError(f"Terminal cwd does not exist: {p}", recoverable=False)
        return p

    def run(self, command: str, cwd: str | None = None, timeout: int | None = None) -> dict:
        argv = _split_command(command)
        if not argv:
            raise ToolError("Empty command.", recoverable=False)
        if argv[0].lower() in BLOCKED and argv[0].lower() not in ("ls", "dir"):
            raise ToolError(f"Command '{argv[0]}' is blocked by BanBan policy (safety).", recoverable=False)
        argv = _normalise(argv)
        workdir = self._check_cwd(cwd)
        is_safe = tuple(argv[:2]) in {tuple(_normalise(list(c))) for c in SAFE_COMMANDS} or tuple(argv[:1]) in {tuple(_normalise(list(c))) for c in SAFE_COMMANDS}
        if not is_safe and self.permissions is not None:
            if not self.permissions.approve("shell.run", {"command": command, "cwd": str(workdir)},
                                            f"Run terminal command:\n  {command}\n  in {workdir}"):
                raise PermissionDenied(f"User denied terminal command: {command}")
        env = {k: v for k, v in os.environ.items()
               if k.upper() not in ("BANBAN_API_KEY",) and not k.upper().endswith("_API_KEY")}
        env["PYTHONUNBUFFERED"] = "1"
        try:
            proc = subprocess.run(argv, cwd=str(workdir), capture_output=True, text=True,
                                  timeout=timeout or self.timeout_s, env=env, shell=False)
        except FileNotFoundError as exc:
            raise ToolError(f"Executable not found: {argv[0]} ({exc}). "
                            "Install it or check PATH.") from exc
        except subprocess.TimeoutExpired as exc:
            return {"command": command, "cwd": str(workdir), "returncode": None,
                    "timed_out": True, "stdout": _clip(exc.stdout or ""), "stderr": _clip(exc.stderr or ""),
                    "verified": False, "error": f"Timed out after {timeout or self.timeout_s}s"}
        return {"command": command, "cwd": str(workdir), "returncode": proc.returncode,
                "timed_out": False, "stdout": _clip(proc.stdout), "stderr": _clip(proc.stderr),
                "verified": proc.returncode == 0,
                "error": "" if proc.returncode == 0 else f"Exit code {proc.returncode}"}


def _split_command(command: str) -> list[str]:
    import shlex
    # Reject shell metacharacters outright: we never use a shell.
    if re.search(r"[;|&`$><\n]", command):
        raise ToolError("Shell metacharacters (; | & ` $ > <) are not allowed. "
                        "Run one plain command, e.g. 'python -m pytest'.", recoverable=False)
    try:
        return shlex.split(command)
    except ValueError as exc:
        raise ToolError(f"Could not parse command: {exc}", recoverable=False) from exc


def _clip(text: str, limit: int = 8000) -> str:
    text = text or ""
    return text if len(text) <= limit else text[:limit] + f"\n...[truncated {len(text)-limit} chars]"
