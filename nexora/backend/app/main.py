"""NEXORA AI FastAPI application entry point."""

from __future__ import annotations

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from . import __version__
from .ai.manager import manager
from .api import agent, conversations, evaluation, memory, projects, system
from .config import FRONTEND_DIST


@asynccontextmanager
async def lifespan(_app: FastAPI):
    manager.refresh()
    yield
    # Release model memory cleanly on shutdown
    for provider in manager._providers.values():
        provider.unload()


app = FastAPI(
    title="NEXORA AI",
    description="Your Intelligence. Your Creation. Your AI. — Local-first AI platform",
    version=__version__,
    lifespan=lifespan,
)

# Preview hosts and local dev servers are both permitted.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

for router in (system.router, conversations.router, projects.router, agent.router, memory.router, evaluation.router):
    app.include_router(router)


@app.get("/api")
def api_root():
    return {
        "name": "NEXORA AI",
        "tagline": "Your Intelligence. Your Creation. Your AI.",
        "version": __version__,
        "docs": "/docs",
        "health": "/api/system/health",
    }


if (FRONTEND_DIST / "assets").is_dir():
    app.mount("/assets", StaticFiles(directory=str(FRONTEND_DIST / "assets")), name="assets")


@app.get("/{full_path:path}")
def spa_fallback(full_path: str):
    index = FRONTEND_DIST / "index.html"
    if full_path.startswith("api/") or full_path == "api":
        return {"detail": "Not found"}
    if index.is_file():
        return FileResponse(str(index))
    return {
        "name": "NEXORA AI",
        "message": "Backend is running. Build the frontend with `cd frontend && npm install && npm run build`.",
        "docs": "/docs",
    }
