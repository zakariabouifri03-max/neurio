"""API-key storage via the OS credential store (Windows Credential Manager
on Windows, through the `keyring` library).

Policy: keys are NEVER written to settings.json or plaintext files.
If no OS keyring is available we keep the key in memory only for this
process and say so plainly — we do not silently fall back to plaintext.
"""
from __future__ import annotations

import logging

log = logging.getLogger("banban.security.credentials")

SERVICE = "BanBanAI"
_memory_fallback: dict[str, str] = {}


def _keyring():
    try:
        import keyring  # optional dependency, guarded
        return keyring
    except Exception:
        return None


def keyring_available() -> bool:
    kr = _keyring()
    if kr is None:
        return False
    try:
        kr.get_keyring()
        return True
    except Exception:
        return False


def set_secret(name: str, value: str) -> bool:
    """Store a secret. Returns True if persisted in the OS store."""
    kr = _keyring()
    if kr is not None:
        try:
            kr.set_password(SERVICE, name, value)
            _memory_fallback.pop(name, None)
            return True
        except Exception as exc:  # locked keyring etc.
            log.warning("OS keyring unavailable (%s); key kept in memory only", exc)
    _memory_fallback[name] = value
    return False


def get_secret(name: str) -> str | None:
    if name in _memory_fallback:
        return _memory_fallback[name]
    kr = _keyring()
    if kr is not None:
        try:
            return kr.get_password(SERVICE, name)
        except Exception:
            return None
    return None


def delete_secret(name: str) -> None:
    _memory_fallback.pop(name, None)
    kr = _keyring()
    if kr is not None:
        try:
            kr.delete_password(SERVICE, name)
        except Exception:
            pass


def has_secret(name: str) -> bool:
    return bool(get_secret(name))
