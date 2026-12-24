"""Evaluation benchmark endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from ..engine.evaluation import list_eval_runs, run_evaluation
from ..schemas import EvalRequest

router = APIRouter(prefix="/api/evaluation", tags=["evaluation"])


@router.get("/runs")
def history(limit: int = 30):
    return {"runs": list_eval_runs(limit=min(100, max(1, limit)))}


@router.post("/run")
def execute(payload: EvalRequest):
    try:
        return run_evaluation(model_id=payload.model_id, suite=payload.suite, max_tokens=payload.max_tokens)
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
