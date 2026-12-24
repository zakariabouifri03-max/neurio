"""Allowlisted, workspace-confined command sandbox with timeout and approval gate."""

from __future__ import annotations

import os
import shlex
import subprocess
import time
from pathlib import Path

from ..config import SANDBOX_COMMAND_TIMEOUT, SANDBOX_MAX_OUTPUT, WORKSPACE_DIR

ALLOWED_COMMANDS = {
    "python3": "safe",
    "python": "safe",
    "node": "safe",
    "npm": "safe",
    "pytest": "safe",
    "ls": "safe",
    "cat": "safe",
    "pwd": "safe",
    "echo": "safe",
    "head": "safe",
    "tail": "safe",
    "wc": "safe",
    "find": "safe",
    "grep": "safe",
    "mkdir": "safe",
    "touch": "safe",
    "diff": "safe",
    "git": "approval",  # read-only git is safe, anything else requires approval
}

BLOCKED_FRAGMENTS = (
    "sudo", "rm -rf", "rm -fr", "mkfs", "dd ", "shutdown", "reboot", "kill", "pkill",
    "curl", "wget", "nc ", "chmod 777", "chown", "> /", "ssh ", "scp ", "eval ", "export ",
)

DESTRUCTIVE_GIT_SUBCOMMANDS = {"push", "reset", "rebase", "clean", "force", "checkout", "commit", "merge"}


def classify_command(command: str) -> dict:
    """Classify risk before execution. Nothing outside the allowlist ever runs."""
    cmd = command.strip()
    if not cmd:
        return {"allowed": False, "risk": "blocked", "requires_approval": False, "reason": "Empty command"}
    lower = cmd.lower()
    for frag in BLOCKED_FRAGMENTS:
        if frag in lower:
            return {
                "allowed": False,
                "risk": "blocked",
                "requires_approval": False,
                "reason": f"Blocked dangerous fragment: {frag.strip()}",
            }
    if any(ch in cmd for ch in (";", "&&", "||", "`", "$(", "\n")):
        return {
            "allowed": False,
            "risk": "blocked",
            "requires_approval": False,
            "reason": "Command chaining / shell substitution is not permitted in the sandbox",
        }
    try:
        argv = shlex.split(cmd)
    except ValueError as exc:
        return {"allowed": False, "risk": "blocked", "requires_approval": False, "reason": f"Invalid command: {exc}"}
    if not argv:
        return {"allowed": False, "risk": "blocked", "requires_approval": False, "reason": "Empty command"}
    exe = Path(argv[0]).name
    if exe not in ALLOWED_COMMANDS:
        return {
            "allowed": False,
            "risk": "blocked",
            "requires_approval": False,
            "reason": f"Command '{exe}' is not allowlisted. Allowed: {', '.join(sorted(ALLOWED_COMMANDS))}",
        }
    if exe == "git":
        sub = argv[1] if len(argv) > 1 else ""
        if sub in DESTRUCTIVE_GIT_SUBCOMMANDS or any(a.startswith("-f") for a in argv[2:]):
            return {
                "allowed": True,
                "risk": "destructive",
                "requires_approval": True,
                "reason": f"Git operation '{sub}' can alter repository state",
            }
    if ALLOWED_COMMANDS[exe] == "approval":
        return {"allowed": True, "risk": "caution", "requires_approval": True, "reason": f"Command '{exe}' requires approval"}
    return {"allowed": True, "risk": "safe", "requires_approval": False, "reason": "Allowlisted read/build command"}


def safe_cwd(subdir: str | None = None) -> Path:
    base = WORKSPACE_DIR.resolve()
    target = (base / subdir).resolve() if subdir else base
    if target != base and base not in target.parents:
        raise ValueError("Path escapes the sandbox workspace")
    target.mkdir(parents=True, exist_ok=True)
    return target


def execute_command(command: str, subdir: str | None = None, timeout: int = SANDBOX_COMMAND_TIMEOUT) -> dict:
    """Execute an allowlisted command inside the sandbox with hard time/output limits."""
    classification = classify_command(command)
    if not classification["allowed"]:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": classification["reason"], "duration_ms": 0, "blocked": True}
    try:
        cwd = safe_cwd(subdir)
    except ValueError as exc:
        return {"ok": False, "returncode": -1, "stdout": "", "stderr": str(exc), "duration_ms": 0, "blocked": True}
    argv = shlex.split(command)
    env = os.environ.copy()
    env["NEXORA_SANDBOX"] = "1"
    start = time.perf_counter()
    try:
        proc = subprocess.run(
            argv,
            cwd=str(cwd),
            capture_output=True,
            text=True,
            timeout=timeout,
            env=env,
            check=False,
        )
        out = proc.stdout[:SANDBOX_MAX_OUTPUT]
        err = proc.stderr[:SANDBOX_MAX_OUTPUT]
        return {
            "ok": proc.returncode == 0,
            "returncode": proc.returncode,
            "stdout": out,
            "stderr": err,
            "duration_ms": int((time.perf_counter() - start) * 1000),
            "cwd": str(cwd),
        }
    except subprocess.TimeoutExpired:
        return {
            "ok": False,
            "returncode": -2,
            "stdout": "",
            "stderr": f"Command timed out after {timeout}s",
            "duration_ms": int((time.perf_counter() - start) * 1000),
        }
    except OSError as exc:
        return {"ok": False, "returncode": -3, "stdout": "", "stderr": str(exc), "duration_ms": 0}
