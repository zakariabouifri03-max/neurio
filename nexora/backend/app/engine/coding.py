"""Programming intelligence helpers: language detection, code blocks, file packaging."""

from __future__ import annotations

import re
from pathlib import Path

EXT_TO_LANG = {
    ".py": "python",
    ".js": "javascript",
    ".jsx": "javascript",
    ".mjs": "javascript",
    ".ts": "typescript",
    ".tsx": "typescript",
    ".html": "html",
    ".htm": "html",
    ".css": "css",
    ".scss": "scss",
    ".cpp": "cpp",
    ".cc": "cpp",
    ".hpp": "cpp",
    ".h": "cpp",
    ".c": "c",
    ".java": "java",
    ".cs": "csharp",
    ".php": "php",
    ".sql": "sql",
    ".go": "go",
    ".rs": "rust",
    ".rb": "ruby",
    ".sh": "bash",
    ".json": "json",
    ".yaml": "yaml",
    ".yml": "yaml",
    ".md": "markdown",
    ".swift": "swift",
    ".kt": "kotlin",
    ".r": "r",
}

SUPPORTED_LANGUAGES = sorted(set(EXT_TO_LANG.values()))

FENCE_RE = re.compile(r"```([a-zA-Z0-9_+-]*)\n(.*?)```", re.DOTALL)


def detect_language(path_or_code: str, filename: str = "") -> str:
    ext = Path(filename or path_or_code).suffix.lower()
    if ext in EXT_TO_LANG:
        return EXT_TO_LANG[ext]
    lower = path_or_code.lower()
    hints = [
        ("python", ("def ", "import ", "class ", "elif ", "print(")),
        ("sql", ("select ", "insert into", "create table", "from ")),
        ("typescript", ("interface ", ": string", ": number", "export type ")),
        ("javascript", ("const ", "function ", "=>", "console.log")),
        ("html", ("<!doctype html", "<div", "<html")),
        ("css", ("{", "color:", "display:")),
        ("cpp", ("#include <", "std::", "int main(")),
        ("java", ("public class ", "public static void main")),
        ("csharp", ("using System;", "namespace ", "public class ")),
        ("php", ("<?php", "$_GET", "echo ")),
    ]
    for lang, needles in hints:
        if any(n in lower for n in needles):
            return lang
    return "text"


def extract_code_blocks(markdown: str) -> list[dict[str, str]]:
    blocks = []
    for match in FENCE_RE.finditer(markdown):
        lang = match.group(1).strip().lower() or detect_language(match.group(2))
        blocks.append({"language": lang, "code": match.group(2).rstrip("\n")})
    return blocks


def package_file_context(files: list[dict], max_chars: int = 4500) -> str:
    """Package selected project files into a bounded prompt section."""
    parts: list[str] = []
    budget = max_chars
    for f in files:
        path = f.get("path", "untitled")
        content = f.get("content", "")
        lang = EXT_TO_LANG.get(Path(path).suffix.lower(), detect_language(content, path))
        chunk = f"### File: {path}\n```{lang}\n{content}\n```"
        if len(chunk) > budget:
            chunk = chunk[: max(0, budget)] + "\n...[truncated]"
        if budget <= 0:
            break
        parts.append(chunk)
        budget -= len(chunk)
    if not parts:
        return ""
    return "Existing project files (use as context, do not assume unshown files):\n" + "\n\n".join(parts)


def syntax_check(code: str, language: str) -> dict:
    """Basic static syntax verification for generated code (Python + JSON)."""
    if language == "python":
        try:
            compile(code, "<generated>", "exec")
            return {"ok": True, "detail": "Python syntax valid"}
        except SyntaxError as exc:
            return {"ok": False, "detail": f"SyntaxError line {exc.lineno}: {exc.msg}"}
    if language == "json":
        import json

        try:
            json.loads(code)
            return {"ok": True, "detail": "JSON valid"}
        except json.JSONDecodeError as exc:
            return {"ok": False, "detail": f"JSONDecodeError: {exc.msg}"}
    return {"ok": True, "detail": f"No static checker configured for {language}"}
