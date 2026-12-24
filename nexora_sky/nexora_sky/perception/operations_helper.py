"""Tiny result helper to avoid a circular import with automation.operations."""
from __future__ import annotations

from ..core.types import ActionStatus, OperationResult


def result(action, status, ok, detail="", data=None, evidence=None,
           error=None, agent="perception", timestamp=0.0) -> OperationResult:
    return OperationResult(action=action, status=status, ok=ok, detail=detail,
                          data=data or {}, evidence=evidence or {},
                          error=error, agent=agent, timestamp=timestamp)
