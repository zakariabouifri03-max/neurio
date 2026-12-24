"""Execution graph over task steps (dependency-aware scheduling)."""
from __future__ import annotations

from typing import Dict, List, Set

from ..core.types import Task, TaskStep, StepStatus


class ExecutionGraph:
    def __init__(self, task: Task) -> None:
        self.task = task
        self._by_id: Dict[str, TaskStep] = {s.id: s for s in task.steps}

    def ready(self) -> List[TaskStep]:
        """Steps whose dependencies are all DONE and which are not finished."""
        ready: List[TaskStep] = []
        for s in self.task.steps:
            if s.status in (StepStatus.DONE, StepStatus.SKIPPED, StepStatus.FAILED):
                continue
            deps = [self._by_id[d] for d in s.depends_on if d in self._by_id]
            if all(d.status == StepStatus.DONE for d in deps):
                ready.append(s)
        return ready

    def is_complete(self) -> bool:
        return all(
            s.status in (StepStatus.DONE, StepStatus.SKIPPED)
            for s in self.task.steps
        )

    def has_failed(self) -> bool:
        return any(s.status == StepStatus.FAILED for s in self.task.steps)

    def remaining(self) -> int:
        return sum(
            1 for s in self.task.steps
            if s.status not in (StepStatus.DONE, StepStatus.SKIPPED)
        )


def topological_ids(task: Task) -> List[str]:
    """Return step ids in a valid order (for planning display)."""
    by_id = {s.id: s for s in task.steps}
    visited: Set[str] = set()
    order: List[str] = []

    def visit(sid: str, stack: Set[str]) -> None:
        if sid in visited:
            return
        if sid in stack:
            return  # cycle guard
        step = by_id.get(sid)
        if step is None:
            return
        stack.add(sid)
        for dep in step.depends_on:
            visit(dep, stack)
        stack.discard(sid)
        visited.add(sid)
        order.append(sid)

    for s in task.steps:
        visit(s.id, set())
    return order
