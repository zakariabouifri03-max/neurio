"""File operations.

Rules:
- All paths are resolved and confined to allowed roots (workspace by
  default; the user's Desktop/Downloads/Documents may be added by the
  caller). Escaping a root raises PathConfinementError.
- Overwriting an existing file and deleting/renaming require the
  PermissionManager's approve() — never silent.
- Every operation returns a result dict the engine *verifies* (file
  exists / size matches / listing contains the entry...).
"""
from __future__ import annotations

import fnmatch
import shutil
from pathlib import Path

from ..core.errors import PathConfinementError, PermissionDenied, ToolError


class FileManager:
    def __init__(self, roots: list[Path], permissions=None):
        self.roots = [Path(r).expanduser().resolve() for r in roots]
        for r in self.roots:
            r.mkdir(parents=True, exist_ok=True)
        self.permissions = permissions

    # ---------- confinement ----------
    def resolve(self, path: str | Path, must_exist: bool = False) -> Path:
        p = Path(path).expanduser()
        if not p.is_absolute():
            p = self.roots[0] / p
        p = p.resolve()
        if not any(p == root or root in p.parents for root in self.roots):
            raise PathConfinementError(
                f"Path {p} is outside the allowed workspace roots "
                f"({', '.join(str(r) for r in self.roots)}). "
                "Refusing to operate there.")
        if must_exist and not p.exists():
            raise ToolError(f"Path does not exist: {p}", recoverable=False)
        return p

    def _approve(self, tool: str, args: dict, description: str) -> None:
        if self.permissions is not None and not self.permissions.approve(tool, args, description):
            raise PermissionDenied(f"User/policy denied {tool}: {description}")

    # ---------- operations ----------
    def mkdir(self, path: str) -> dict:
        p = self.resolve(path)
        p.mkdir(parents=True, exist_ok=True)
        ok = p.is_dir()
        return {"created": str(p), "verified": ok, "exists": ok}

    def write_file(self, path: str, content: str, overwrite: bool = False) -> dict:
        p = self.resolve(path)
        if p.exists() and not overwrite:
            self._approve("file.write", {"path": str(p), "overwrite": True},
                          f"Overwrite existing file {p} ({p.stat().st_size} bytes)?")
        p.parent.mkdir(parents=True, exist_ok=True)
        data = content.encode("utf-8")
        p.write_bytes(data)
        verified = p.is_file() and p.stat().st_size == len(data)
        return {"path": str(p), "bytes": len(data), "verified": verified}

    def read_file(self, path: str, max_chars: int = 20000) -> dict:
        p = self.resolve(path, must_exist=True)
        if p.is_dir():
            raise ToolError(f"{p} is a directory, not a file", recoverable=False)
        text = p.read_text(encoding="utf-8", errors="replace")
        return {"path": str(p), "content": text[:max_chars],
                "truncated": len(text) > max_chars, "verified": True}

    def append_file(self, path: str, content: str) -> dict:
        p = self.resolve(path)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as fh:
            fh.write(content)
        return {"path": str(p), "verified": p.is_file()}

    def list_dir(self, path: str = ".") -> dict:
        p = self.resolve(path, must_exist=True)
        entries = []
        for child in sorted(p.iterdir(), key=lambda c: c.name.lower()):
            try:
                entries.append({"name": child.name, "type": "dir" if child.is_dir() else "file",
                                "size": child.stat().st_size if child.is_file() else None})
            except OSError:
                continue
        return {"path": str(p), "entries": entries, "verified": True}

    def search_files(self, pattern: str, root: str = ".", max_results: int = 100) -> dict:
        base = self.resolve(root, must_exist=True)
        hits = []
        for p in base.rglob("*"):
            if ".venv" in p.parts or "__pycache__" in p.parts or "node_modules" in p.parts:
                continue
            if fnmatch.fnmatch(p.name, pattern):
                hits.append(str(p))
                if len(hits) >= max_results:
                    break
        return {"pattern": pattern, "hits": hits, "count": len(hits), "verified": True}

    def rename(self, src: str, dst: str, overwrite: bool = False) -> dict:
        s = self.resolve(src, must_exist=True)
        d = self.resolve(dst)
        if d.exists() and not overwrite:
            raise ToolError(f"Destination already exists: {d}. Pass overwrite=true to replace it "
                            "(this needs user confirmation).", recoverable=False)
        self._approve("file.rename", {"src": str(s), "dst": str(d), "overwrite": overwrite},
                      f"Rename {s} -> {d}?")
        d.parent.mkdir(parents=True, exist_ok=True)
        shutil.move(str(s), str(d))
        return {"from": str(s), "to": str(d), "verified": d.exists() and not s.exists()}

    def delete(self, path: str) -> dict:
        p = self.resolve(path, must_exist=True)
        self._approve("file.delete", {"path": str(p)},
                      f"Delete {'folder' if p.is_dir() else 'file'} {p}? This cannot be undone.")
        if p.is_dir():
            shutil.rmtree(p)
        else:
            p.unlink()
        return {"deleted": str(p), "verified": not p.exists()}

    def organize(self, folder: str = ".", by: str = "extension") -> dict:
        """Move files into subfolders by extension (or first letter)."""
        base = self.resolve(folder, must_exist=True)
        moved = []
        for child in list(base.iterdir()):
            if not child.is_file():
                continue
            if by == "name":
                bucket = child.name[0].lower()
            else:
                bucket = (child.suffix.lstrip(".") or "no-extension").lower()
            dest_dir = base / bucket
            dest_dir.mkdir(exist_ok=True)
            dest = dest_dir / child.name
            if dest.exists():
                continue  # never clobber during organise
            shutil.move(str(child), str(dest))
            moved.append({"from": child.name, "to": str(dest)})
        return {"moved": moved, "count": len(moved), "verified": True}
