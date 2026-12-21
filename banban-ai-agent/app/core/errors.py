"""Typed errors used across BanBan."""
from __future__ import annotations


class BanBanError(Exception):
    """Base class."""


class ProviderError(BanBanError):
    """AI provider unreachable / rejected the request / bad response."""


class ProviderNotConfigured(ProviderError):
    """Provider needs credentials/config that are absent."""


class ToolError(BanBanError):
    """A tool/action failed in an expected, recoverable way."""

    def __init__(self, message: str, recoverable: bool = True):
        super().__init__(message)
        self.recoverable = recoverable


class PermissionDenied(BanBanError):
    """User (or policy) refused a sensitive operation."""


class VerificationError(BanBanError):
    """Action ran but its expected result could not be confirmed."""


class PathConfinementError(ToolError):
    """Attempted to operate outside allowed roots."""
