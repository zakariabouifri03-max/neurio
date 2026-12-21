import sys

import pytest

from app.core.errors import PathConfinementError, PermissionDenied, ToolError
from app.files.manager import FileManager
from app.security.permissions import PermissionManager
from app.coding.terminal import TerminalRunner
from app.coding.templates import create_project


@pytest.fixture()
def fm(tmp_path):
    ws = tmp_path / "ws"; ws.mkdir()
    return FileManager([ws], permissions=PermissionManager(confirm=lambda t, d: True)), ws


def test_write_read_verify(fm):
    manager, ws = fm
    r = manager.write_file("notes/hello.txt", "hello banban\n")
    assert r["verified"] is True
    assert manager.read_file("notes/hello.txt")["content"] == "hello banban\n"
    assert manager.list_dir("notes")["entries"][0]["name"] == "hello.txt"


def test_overwrite_requires_approval(tmp_path):
    ws = tmp_path / "ws"; ws.mkdir()
    manager = FileManager([ws], permissions=PermissionManager(confirm=lambda t, d: False))
    manager.write_file("a.txt", "v1")
    with pytest.raises(PermissionDenied):
        manager.write_file("a.txt", "v2-longer-content")
    assert (ws / "a.txt").read_text() == "v1"  # untouched


def test_delete_requires_approval(tmp_path):
    ws = tmp_path / "ws"; ws.mkdir()
    manager = FileManager([ws], permissions=PermissionManager(confirm=lambda t, d: False))
    manager.write_file("a.txt", "v1")
    with pytest.raises(PermissionDenied):
        manager.delete("a.txt")
    assert (ws / "a.txt").exists()


def test_path_confinement(fm):
    manager, ws = fm
    with pytest.raises(PathConfinementError):
        manager.write_file("../outside.txt", "nope")
    with pytest.raises(PathConfinementError):
        manager.read_file("/etc/passwd")


def test_rename_and_organize(fm):
    manager, ws = fm
    manager.write_file("a.txt", "1"); manager.write_file("b.md", "2")
    manager.rename("a.txt", "renamed.txt")
    assert (ws / "renamed.txt").exists()
    res = manager.organize(".")
    assert res["verified"]
    assert (ws / "txt" / "renamed.txt").exists()
    assert (ws / "md" / "b.md").exists()


def test_terminal_safe_and_blocked(workspace):
    term = TerminalRunner(workspace, permissions=PermissionManager(confirm=lambda t, d: True))
    r = term.run("python --version")
    assert r["returncode"] == 0 and "Python" in r["stdout"]
    with pytest.raises(ToolError):
        term.run("python --version; echo hacked")   # metacharacters rejected


def test_terminal_denied_without_approval(workspace):
    term = TerminalRunner(workspace, permissions=PermissionManager(confirm=lambda t, d: False))
    r = term.run(f"{sys.executable} -c \"print(1)\"") if False else None
    with pytest.raises(PermissionDenied):
        term.run("python -c print(1)")


def test_terminal_cwd_confinement(workspace):
    term = TerminalRunner(workspace, permissions=PermissionManager(confirm=lambda t, d: True))
    with pytest.raises(ToolError):
        term.run("python --version", cwd="/tmp")


@pytest.mark.parametrize("kind", ["python", "website", "react", "nodejs", "android"])
def test_project_templates(workspace, kind):
    res = create_project(kind, "My Test App", workspace)
    assert res["verified"] is True
    assert (workspace / "my-test-app").is_dir()


def test_python_template_tests_pass(workspace):
    res = create_project("python", "demo", workspace)
    term = TerminalRunner(workspace, permissions=PermissionManager(confirm=lambda t, d: True))
    r = term.run("python -m pytest -q", cwd="demo")
    assert r["returncode"] == 0, r["stdout"] + r["stderr"]
