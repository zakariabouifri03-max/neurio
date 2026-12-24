"""System, hardware, model catalog, settings and learning-infrastructure endpoints."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from .. import __version__
from ..ai.manager import manager
from ..db import db, set_setting
from ..engine.training import export_dataset, training_status
from ..hardware import detect_hardware
from pydantic import BaseModel, Field

from ..schemas import SettingUpdate


class LearnRequest(BaseModel):
    steps: int = Field(default=80, ge=10, le=400)
from ..training.learn import export_chat_lessons, get_status as learn_status, start_learn_from_chat

router = APIRouter(prefix="/api/system", tags=["system"])


@router.get("/health")
def health():
    return {"status": "ok", "name": "NEXORA AI", "version": __version__, "models": manager.status()}


@router.get("/hardware")
def hardware():
    return detect_hardware().to_dict()


@router.get("/models")
def models():
    hw = detect_hardware()
    return {
        "models": manager.catalog(),
        "default_model": manager.default_model_id(),
        "status": manager.status(),
        "hardware_tier": hw.tier,
        "recommended": hw.recommended_models,
    }


@router.post("/models/refresh")
def refresh_models():
    manager.refresh()
    return {"models": manager.catalog(), "status": manager.status()}


@router.post("/models/{model_id}/load")
def load_model(model_id: str):
    try:
        provider = manager.get_provider(model_id)
        provider.load()
    except Exception as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    return {"loaded": True, "model_id": model_id, "status": manager.status()}


@router.post("/models/{model_id}/unload")
def unload_model(model_id: str):
    provider = manager._providers.get(model_id)
    if provider:
        provider.unload()
        if manager._active is provider:
            manager._active = None
    return {"loaded": False, "model_id": model_id, "status": manager.status()}


@router.get("/settings")
def settings():
    defaults = {
        "default_model": manager.default_model_id() or "",
        "use_memory": "true",
        "use_retrieval": "true",
        "temperature": "0.7",
        "max_tokens": "512",
        "username": "",
    }
    stored = {}
    with db() as conn:
        for row in conn.execute("SELECT key, value FROM settings"):
            stored[row["key"]] = row["value"]
    return {**defaults, **stored}


@router.put("/settings/{key}")
def update_setting(key: str, payload: SettingUpdate):
    allowed = {"default_model", "use_memory", "use_retrieval", "temperature", "max_tokens", "username"}
    if key not in allowed:
        raise HTTPException(status_code=400, detail=f"Unknown setting: {key}")
    if key == "default_model" and payload.value not in manager.specs:
        raise HTTPException(status_code=400, detail="Unknown model id")
    set_setting(key, payload.value)
    if key == "default_model":
        manager.refresh()
    return {"key": key, "value": payload.value}


@router.get("/training")
def learning_status():
    return training_status()


@router.post("/training/export")
def learning_export():
    return export_dataset()


@router.get("/training/mini")
def mini_training_metrics():
    """Measured loss/perplexity of the from-scratch NEXORA Mini checkpoint, if trained."""
    import json

    from ..config import MODELS_DIR

    path = MODELS_DIR / "nexora-mini" / "metrics.json"
    if not path.is_file():
        return {"trained": False, "message": "NEXORA Mini has not been trained yet."}
    data = json.loads(path.read_text(encoding="utf-8"))
    return {"trained": True, **data}


@router.get("/training/learn-status")
def learning_status_live():
    return learn_status()


@router.post("/training/learn-from-chat")
def learn_from_chat(payload: LearnRequest = LearnRequest()):
    def reload_provider():
        provider = manager._providers.get("nexora-mini")
        if provider is not None:
            provider.unload()
        manager.refresh()

    return start_learn_from_chat(steps=payload.steps, on_complete=reload_provider)


@router.post("/training/export-lessons")
def lessons_export():
    return export_chat_lessons()
