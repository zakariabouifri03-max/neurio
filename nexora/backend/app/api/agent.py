"""Autonomous agent API: plans, execution, approval decisions."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..engine import agent as engine
from ..schemas import AgentObjective, ApprovalDecision

router = APIRouter(prefix="/api/agent", tags=["agent"])


@router.get("/runs")
def list_runs():
    return {"runs": engine.list_runs()}


@router.get("/runs/{run_id}")
def get_run(run_id: str):
    run = engine._get_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.post("/runs")
def create_run(payload: AgentObjective):
    return engine.create_run(payload)


@router.post("/runs/{run_id}/execute")
def execute_run(run_id: str):
    run = engine.execute_run(run_id)
    if not run:
        raise HTTPException(status_code=404, detail="Agent run not found")
    return run


@router.post("/runs/{run_id}/steps/{step_id}/decision")
def decide(run_id: str, step_id: str, payload: ApprovalDecision):
    run = engine.decide_approval(run_id, step_id, payload.decision)
    if not run:
        raise HTTPException(status_code=404, detail="Step not found")
    return run
