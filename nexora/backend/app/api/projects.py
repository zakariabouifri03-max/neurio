"""Project and file management plus sandboxed command execution."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, HTTPException

from ..config import WORKSPACE_DIR
from ..db import db, new_id, now, rows_to_dicts
from ..engine.coding import detect_language
from ..sandbox.executor import classify_command, execute_command, safe_cwd
from ..schemas import FileWrite, ProjectCreate, ProjectUpdate, SandboxCommand

router = APIRouter(prefix="/api/projects", tags=["projects"])


def _safe_project_path(project_id: str, rel_path: str) -> Path:
    clean = rel_path.strip().lstrip("/")
    if not clean or ".." in Path(clean).parts or Path(clean).is_absolute():
        raise ValueError("Invalid relative file path")
    base = safe_cwd(project_id)
    target = (base / clean).resolve()
    if base not in target.parents and target != base:
        raise ValueError("Path escapes project sandbox")
    return target


def _mirror(project_id: str, rel_path: str, content: str | None) -> None:
    target = _safe_project_path(project_id, rel_path)
    if content is None:
        if target.is_file():
            target.unlink()
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(content, encoding="utf-8")


@router.get("")
def list_projects():
    with db() as conn:
        rows = conn.execute("SELECT * FROM projects ORDER BY updated_at DESC").fetchall()
        out = []
        for p in rows_to_dicts(rows):
            count = conn.execute("SELECT COUNT(*) AS c FROM project_files WHERE project_id=?", (p["id"],)).fetchone()["c"]
            p["file_count"] = count
            out.append(p)
    return {"projects": out}


@router.post("")
def create_project(payload: ProjectCreate):
    pid = new_id("proj")
    ts = now()
    with db() as conn:
        conn.execute(
            "INSERT INTO projects(id, name, description, language, created_at, updated_at) VALUES(?, ?, ?, ?, ?, ?)",
            (pid, payload.name, payload.description, payload.language, ts, ts),
        )
        row = conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
    safe_cwd(pid)
    return dict(row)


@router.get("/{pid}")
def get_project(pid: str):
    with db() as conn:
        proj = conn.execute("SELECT * FROM projects WHERE id=?", (pid,)).fetchone()
        if not proj:
            raise HTTPException(status_code=404, detail="Project not found")
        files = conn.execute(
            "SELECT id, path, content, updated_at FROM project_files WHERE project_id=? ORDER BY path", (pid,)
        ).fetchall()
    out = dict(proj)
    out["files"] = [
        {**dict(f), "language": detect_language(f["content"], f["path"])} for f in files
    ]
    return out


@router.patch("/{pid}")
def update_project(pid: str, payload: ProjectUpdate):
    fields = {k: v for k, v in payload.model_dump().items() if v is not None}
    if fields:
        with db() as conn:
            sets = ", ".join(f"{k}=?" for k in fields)
            cur = conn.execute(f"UPDATE projects SET {sets}, updated_at=? WHERE id=?", (*fields.values(), now(), pid))
            if not cur.rowcount:
                raise HTTPException(status_code=404, detail="Project not found")
    return get_project(pid)


@router.delete("/{pid}")
def delete_project(pid: str):
    with db() as conn:
        cur = conn.execute("DELETE FROM projects WHERE id=?", (pid,))
    if not cur.rowcount:
        raise HTTPException(status_code=404, detail="Project not found")
    return {"deleted": True, "id": pid}


@router.put("/{pid}/files")
def write_file(pid: str, payload: FileWrite):
    with db() as conn:
        if not conn.execute("SELECT id FROM projects WHERE id=?", (pid,)).fetchone():
            raise HTTPException(status_code=404, detail="Project not found")
    try:
        _mirror(pid, payload.path, payload.content)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    fid = new_id("file")
    ts = now()
    with db() as conn:
        conn.execute(
            "INSERT INTO project_files(id, project_id, path, content, updated_at) VALUES(?, ?, ?, ?, ?) "
            "ON CONFLICT(project_id, path) DO UPDATE SET content=excluded.content, updated_at=excluded.updated_at",
            (fid, pid, payload.path.strip().lstrip("/"), payload.content, ts),
        )
        conn.execute("UPDATE projects SET updated_at=? WHERE id=?", (ts, pid))
    return {"path": payload.path.strip().lstrip("/"), "language": detect_language(payload.content, payload.path), "updated_at": ts}


@router.delete("/{pid}/files")
def delete_file(pid: str, path: str):
    try:
        _mirror(pid, path, None)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    with db() as conn:
        conn.execute("DELETE FROM project_files WHERE project_id=? AND path=?", (pid, path.lstrip("/")))
    return {"deleted": True, "path": path}


@router.post("/{pid}/run")
def run_command(pid: str, payload: SandboxCommand):
    with db() as conn:
        if not conn.execute("SELECT id FROM projects WHERE id=?", (pid,)).fetchone():
            raise HTTPException(status_code=404, detail="Project not found")
    classification = classify_command(payload.command)
    if classification["requires_approval"]:
        return {"blocked": True, "requires_approval": True, **classification}
    return execute_command(payload.command, subdir=pid)
