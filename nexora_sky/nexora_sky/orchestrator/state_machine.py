"""Task state machine with validated transitions.

Enforces the lifecycle: PENDING -> PLANNING -> RUNNING <-> PAUSED,
RUNNING -> RECOVERING -> RUNNING, RUNNING -> COMPLETED/FAILED/CANCELLED.
"""
from __future__ import annotations

from typing import Dict, Set

from ..core.types import TaskStatus


class TransitionError(Exception):
    pass


_ALLOWED: Dict[TaskStatus, Set[TaskStatus]] = {
    TaskStatus.PENDING: {TaskStatus.PLANNING, TaskStatus.CANCELLED},
    TaskStatus.PLANNING: {TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED},
    TaskStatus.RUNNING: {
        TaskStatus.PAUSED, TaskStatus.RECOVERING, TaskStatus.COMPLETED,
        TaskStatus.FAILED, TaskStatus.CANCELLED,
    },
    TaskStatus.PAUSED: {TaskStatus.RUNNING, TaskStatus.CANCELLED},
    TaskStatus.RECOVERING: {TaskStatus.RUNNING, TaskStatus.FAILED, TaskStatus.CANCELLED},
    TaskStatus.COMPLETED: set(),
    TaskStatus.FAILED: {TaskStatus.PLANNING, TaskStatus.RUNNING},
    TaskStatus.CANCELLED: set(),
}


class TaskStateMachine:
    def __init__(self, status: TaskStatus = TaskStatus.PENDING) -> None:
        self.status = status

    def can(self, target: TaskStatus) -> bool:
        return target in _ALLOWED.get(self.status, set())

    def transition(self, target: TaskStatus) -> TaskStatus:
        if target == self.status:
            return self.status
        if not self.can(target):
            raise TransitionError(
                f"Illegal transition {self.status.value} -> {target.value}"
            )
        self.status = target
        return self.status

    def is_terminal(self) -> bool:
        return self.status in (TaskStatus.COMPLETED, TaskStatus.FAILED,
                               TaskStatus.CANCELLED)
