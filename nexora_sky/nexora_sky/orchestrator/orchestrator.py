"""NEXORA SKY closed-loop execution engine (the heart of the product).

Loop (per the spec):

    UNDERSTAND -> PLAN -> SELECT AGENTS -> OBSERVE -> REASON ->
    EXECUTE -> OBSERVE AGAIN -> VERIFY -> RECOVER IF NEEDED -> COMPLETE

Supports: task state machine, execution graph, action history, timeouts,
retry limits, failure classification, recovery planning, cancellation,
pause/resume, progress events, and a verifier gate.
"""
from __future__ import annotations

import threading
import time
from typing import Callable, List, Optional

from ..core.context import RuntimeContext
from ..core.events import EventType
from ..core.types import (
    Task, TaskStep, TaskStatus, StepStatus, StepResult,
    ActionStatus, Agent,
)
from .state_machine import TaskStateMachine
from .execution_graph import ExecutionGraph
from ..agents.base import AgentRegistry, make_default_registry


class Orchestrator:
    def __init__(self, ctx: RuntimeContext, registry: Optional[AgentRegistry] = None) -> None:
        self.ctx = ctx
        self.registry = registry or make_default_registry()
        self.fsm = TaskStateMachine()
        self._pause = threading.Event()
        self._cancel = threading.Event()
        self.running = False
        self.current_step: Optional[TaskStep] = None
        self.history: List[dict] = []
        self._on_progress: List[Callable[[Task], None]] = []

    # ----- control -----
    def on_progress(self, cb: Callable[[Task], None]) -> None:
        self._on_progress.append(cb)

    def pause(self) -> None:
        if self.running:
            self._pause.clear()
            self.fsm.transition(TaskStatus.PAUSED)

    def resume(self) -> None:
        if self.fsm.status == TaskStatus.PAUSED:
            self.fsm.transition(TaskStatus.RUNNING)
            self._pause.set()

    def cancel(self) -> None:
        self._cancel.set()

    def _check_control(self) -> None:
        if self._cancel.is_set():
            raise InterruptedError("cancelled")
        if not self._pause.is_set():
            # paused: block until resumed or cancelled
            while not self._pause.is_set():
                if self._cancel.is_set():
                    raise InterruptedError("cancelled")
                time.sleep(0.1)

    # ----- planning -----
    def plan(self, goal: str) -> Task:
        from ..core.types import now_ts
        planner = self.registry.get(Agent.PLANNER.value)
        task = planner.plan(goal, self.ctx)
        task.created_at = now_ts()
        task.updated_at = now_ts()
        self.fsm.transition(TaskStatus.PLANNING)
        self.ctx.bus.emit_simple(EventType.TASK_CREATED, "orchestrator",
                                 task_id=task.id, goal=goal, steps=len(task.steps))
        return task

    # ----- main run -----
    def run(self, task: Task, goal: Optional[str] = None) -> Task:
        if not task.steps and goal:
            task = self.plan(goal)
        self.running = True
        self._pause.set()
        self._cancel.clear()
        if self.fsm.status == TaskStatus.PENDING:
            self.fsm.transition(TaskStatus.PLANNING)  # a pre-built task still goes through PLANNING
        self.fsm.transition(TaskStatus.RUNNING)
        graph = ExecutionGraph(task)
        step_timeout = self.ctx.config.step_timeout_s

        try:
            while not graph.is_complete() and not self._cancel.is_set():
                self._check_control()
                ready = graph.ready()
                if not ready:
                    # no ready step but not complete => all remaining blocked
                    if graph.has_failed():
                        break
                    # could be a deadlock; break to avoid infinite loop
                    break
                # execute the first ready step (simple FIFO; could be prioritized)
                step = ready[0]
                self._run_step(step, task, step_timeout)
                self._notify(task)
                self._maybe_complete(task, graph)

            task.status = self.fsm.status
            if graph.is_complete() and not graph.has_failed():
                self.fsm.transition(TaskStatus.COMPLETED)
                task.status = TaskStatus.COMPLETED
                self.ctx.bus.emit_simple(EventType.COMPLETE, "orchestrator",
                                         task_id=task.id, success=True)
            elif self._cancel.is_set():
                self.fsm.transition(TaskStatus.CANCELLED)
                task.status = TaskStatus.CANCELLED
            else:
                self.fsm.transition(TaskStatus.FAILED)
                task.status = TaskStatus.FAILED
                self.ctx.bus.emit_simple(EventType.COMPLETE, "orchestrator",
                                         task_id=task.id, success=False)
        except InterruptedError:
            self.fsm.transition(TaskStatus.CANCELLED)
            task.status = TaskStatus.CANCELLED
        finally:
            self.running = False
        return task

    def execute_goal(self, goal: str) -> Task:
        task = self.plan(goal)
        return self.run(task, goal)

    # ----- single step -----
    def _run_step(self, step: TaskStep, task: Task, timeout: int) -> None:
        agent = self.registry.select_for(step)
        step.attempts += 1
        step.status = StepStatus.RUNNING
        self.current_step = step
        self.ctx.bus.emit_simple(EventType.STEP_START, "orchestrator",
                                 task_id=task.id, step_id=step.id,
                                 agent=step.agent, tool=step.tool)

        if agent is None:
            step.status = StepStatus.FAILED
            step.notes = f"No agent can handle step (agent={step.agent}, tool={step.tool})"
            self._record(step, None, "no-agent")
            self.ctx.bus.emit_simple(EventType.ERROR, "orchestrator",
                                     step_id=step.id, error=step.notes)
            return

        # security gate
        if self.ctx.security is not None:
            decision = self.ctx.security.check_step(step, self.ctx)
            if not decision.allowed:
                step.status = StepStatus.FAILED
                step.notes = f"BLOCKED by security: {decision.reason}"
                self._record(step, None, "blocked", decision.reason)
                return

        try:
            result = self._execute_with_timeout(agent, step, timeout)
        except Exception as exc:  # timeout or agent crash
            result = StepResult(ok=False, status=ActionStatus.FAILED,
                                detail=f"Exception: {exc}", agent=agent.name)

        step.result = result.to_dict() if hasattr(result, "to_dict") else dict(result)
        self.ctx.bus.emit_simple(EventType.ACTION_EXECUTED, agent.name,
                                 step_id=step.id, status=result.status.value,
                                 detail=result.detail)

        # verify (closed loop): only mark DONE after verification passes
        verified = self._verify(step, result, task)
        if verified:
            step.status = StepStatus.DONE
            self.ctx.bus.emit_simple(EventType.ACTION_VERIFIED, "verifier",
                                     step_id=step.id, ok=True)
        else:
            self._handle_failure(step, result, task)

    def _execute_with_timeout(self, agent, step, timeout: int) -> StepResult:
        import concurrent.futures
        # No `with` block: a `with` would block on a hung worker and defeat the timeout.
        ex = concurrent.futures.ThreadPoolExecutor(max_workers=1)
        fut = ex.submit(agent.execute, step, self.ctx)
        try:
            return fut.result(timeout=timeout)
        except concurrent.futures.TimeoutError:
            fut.cancel()
            return StepResult(ok=False, status=ActionStatus.FAILED,
                              detail=f"Step timed out after {timeout}s",
                              agent=agent.name)
        finally:
            ex.shutdown(wait=False)

    def _verify(self, step: TaskStep, result: StepResult, task: Task) -> bool:
        verifier = self.registry.get(Agent.VERIFIER.value)
        try:
            return verifier.verify(step, result, self.ctx)
        except Exception:
            # If verification cannot run, fall back to agent's own ok flag,
            # but never silently claim success for unverified side effects.
            return bool(result.ok) and result.status in (
                ActionStatus.EXECUTED, ActionStatus.VERIFIED)

    def _handle_failure(self, step: TaskStep, result: StepResult, task: Task) -> None:
        used = task.context.get("recoveries", 0)
        budget = max(1, int(self.ctx.config.max_retries))
        if step.attempts < step.max_attempts and used < budget:
            # ask the reasoner for a recovery plan
            reasoner = self.registry.get(Agent.REASONER.value)
            try:
                recovery = reasoner.diagnose(step, result, self.ctx)
            except Exception:
                recovery = None
            if recovery and recovery.get("steps"):
                task.context["recoveries"] = used + 1  # bounded: no unbounded recovery chains
                self.fsm.transition(TaskStatus.RECOVERING)
                self._apply_recovery(task, recovery)
                self.fsm.transition(TaskStatus.RUNNING)
                step.notes = f"Recovered (attempt {step.attempts}): {recovery.get('summary','')}"
                step.status = StepStatus.WAITING  # re-queued; runs only after its recovery steps
                self.ctx.bus.emit_simple(EventType.ACTION_VERIFIED, "reasoner",
                                         step_id=step.id, ok=False,
                                         recovery=recovery.get("summary", ""))
                return
            # no recovery: retry by resetting status
            step.status = StepStatus.PENDING
            step.notes = f"Retry pending (attempt {step.attempts})"
            return
        step.status = StepStatus.FAILED
        step.notes = f"Failed after {step.attempts} attempts: {result.detail}"
        self.ctx.bus.emit_simple(EventType.ERROR, "orchestrator",
                                 step_id=step.id, error=step.notes)

    def _apply_recovery(self, task: Task, recovery: dict) -> None:
        """Insert recovery steps and make the failed step wait for them.

        Recovery steps must NOT depend on the failed step (it is re-queued as
        WAITING, so such a dependency would never be satisfied). Instead the
        failed step is made to depend on the recovery steps, so it is retried
        only after recovery has run.
        """
        failed = self.current_step
        new_ids = []
        for i, sdef in enumerate(recovery.get("steps", [])):
            rid = f"{sdef.get('id', 'rec')}-{failed.id}-{len(task.steps)}-{i}"
            ns = TaskStep(
                id=rid,
                description=sdef.get("description", "recovery"),
                agent=sdef.get("agent", Agent.COMPUTER.value),
                tool=sdef.get("tool", ""),
                args=sdef.get("args", {}),
                depends_on=[],
            )
            task.steps.append(ns)
            new_ids.append(rid)
        if failed is not None:
            failed.depends_on = list(failed.depends_on) + new_ids

    def _maybe_complete(self, task: Task, graph: ExecutionGraph) -> None:
        if graph.is_complete() and not graph.has_failed():
            for s in task.steps:
                if s.status != StepStatus.DONE:
                    return

    def _record(self, step: TaskStep, result, kind: str, reason: str = "") -> None:
        self.history.append({
            "step_id": step.id, "agent": step.agent, "tool": step.tool,
            "kind": kind, "reason": reason,
            "result": step.result,
        })

    def _notify(self, task: Task) -> None:
        for cb in self._on_progress:
            try:
                cb(task)
            except Exception:
                pass
