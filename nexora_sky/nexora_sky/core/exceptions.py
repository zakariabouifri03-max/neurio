"""NEXORA SKY exception hierarchy."""
from __future__ import annotations


class NexoraError(Exception):
    """Base class for all NEXORA SKY errors."""


class AgentError(NexoraError):
    """Raised when an agent fails unrecoverably."""


class PlanningError(NexoraError):
    """Raised when a command cannot be turned into a plan."""


class PerceptionError(NexoraError):
    """Raised when the screen cannot be perceived."""


class ComputerControlError(NexoraError):
    """Raised when a computer-control operation fails."""


class OperationUnsupported(NexoraError):
    """Raised when an operation is not available on the current platform."""


class VerificationError(NexoraError):
    """Raised when a verifier cannot confirm the intended effect."""


class PermissionDenied(NexoraError):
    """Raised when the security layer blocks an action."""


class ModelUnavailable(NexoraError):
    """Raised when no suitable local model is available for a role."""


class MemoryError(NexoraError):  # noqa: A001 - intentional domain name
    """Raised when the memory store fails."""
