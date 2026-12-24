"""Unit tests for hardware, db, sandbox, coding and retrieval."""

from __future__ import annotations

import pytest

from app.db import db, get_setting, set_setting
from app.engine.coding import detect_language, extract_code_blocks, package_file_context, syntax_check
from app.engine.retrieval import BM25Index, Doc, retrieve
from app.hardware import detect_hardware
from app.sandbox.executor import classify_command, execute_command


def test_hardware_profile():
    hw = detect_hardware()
    assert hw.cpu_count >= 1
    assert hw.ram_total_gb > 0
    assert hw.tier in {"minimal", "entry", "balanced", "high"}
    assert len(hw.recommended_models) >= 2


def test_settings_roundtrip():
    set_setting("temperature", "0.42")
    assert get_setting("temperature") == "0.42"
    assert get_setting("missing", "fallback") == "fallback"


@pytest.mark.parametrize(
    "cmd,allowed,approval",
    [
        ("python3 -V", True, False),
        ("ls -la", True, False),
        ("rm -rf /", False, False),
        ("sudo apt install x", False, False),
        ("python3 -c 'print(1)' && rm file", False, False),
        ("curl https://evil.example", False, False),
        ("git push origin main", True, True),
    ],
)
def test_command_classification(cmd, allowed, approval):
    cls = classify_command(cmd)
    assert cls["allowed"] is allowed
    assert cls["requires_approval"] is approval


def test_sandbox_executes_and_confines():
    result = execute_command("python3 -c 'print(6 * 7)'")
    assert result["ok"] is True
    assert "42" in result["stdout"]
    bad = execute_command("python3 -c 'print(1)'", subdir="../outside")
    assert bad["blocked"] is True


def test_coding_helpers():
    assert detect_language("", "main.py") == "python"
    assert detect_language("", "App.tsx") == "typescript"
    assert detect_language("SELECT * FROM users;") == "sql"
    blocks = extract_code_blocks("Hi\n```python\ndef f():\n    return 1\n```\nDone")
    assert len(blocks) == 1 and blocks[0]["language"] == "python"
    assert syntax_check("def f():\n    return 1", "python")["ok"]
    assert not syntax_check("def f(:", "python")["ok"]
    ctx = package_file_context([{"path": "a.py", "content": "x = 1"}])
    assert "a.py" in ctx and "python" in ctx


def test_bm25_and_retrieval():
    docs = [
        Doc("1", "project_file", "a.py", "def fibonacci(n): return n if n < 2 else fibonacci(n-1)", {}),
        Doc("2", "project_file", "b.py", "def connect_database(url): return url", {}),
    ]
    idx = BM25Index(docs)
    hits = idx.search("fibonacci recursion")
    assert hits[0][0].doc_id == "1"
    with db() as conn:
        conn.execute("INSERT INTO projects(id, name, created_at, updated_at) VALUES('p1','Test',1,1)")
        conn.execute(
            "INSERT INTO project_files(id, project_id, path, content, updated_at) VALUES('f1','p1','utils.py',?,1)",
            ("def quicksort(arr):\n    return sorted(arr)",),
        )
        conn.execute(
            "INSERT INTO memories(id, content, source, tags, pinned, created_at) VALUES('m1','Prefers TypeScript','user','[]',0,1)"
        )
    results = retrieve("quicksort implementation", project_id="p1")
    assert results and "utils.py" in results[0]["title"]
