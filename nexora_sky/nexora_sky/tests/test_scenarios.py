"""Scenario tests mapped to the spec's TEST A–K.

A, D, E need a real Windows desktop (Notepad, Chrome, VS Code); they are marked
skip on other platforms and are NOT counted as passing here.
"""
import os
import threading
import time

import pytest

from nexora_sky.core.types import TaskStatus, StepStatus, Agent
from nexora_sky.orchestrator.orchestrator import Orchestrator
from .conftest import make_step, make_task, requires_windows


def _run(ctx, goal):
    return Orchestrator(ctx).execute_goal(goal)


# TEST A — Notepad typing (Windows only)
@requires_windows
def test_A_notepad_type_sentence(ctx):
    t = _run(ctx, "open notepad and type hello from nexora")
    assert t.status == TaskStatus.COMPLETED


# TEST B — create a folder in Documents
def test_B_create_folder(ctx):
    t = _run(ctx, "create a folder called Demo in Documents")
    assert t.status == TaskStatus.COMPLETED
    folder = t.steps[-1].result["data"]["path"]
    assert os.path.isdir(folder)
    assert os.path.basename(folder) == "Demo"


# TEST C — find and open an existing file
def test_C_find_existing_file(ctx):
    created = ctx.computer.operate("CREATE_FOLDER", name="Docs")
    ctx.computer.operate("WRITE_FILE", path=os.path.join(created.data["path"], "budget-2026.txt"),
                         content="numbers")
    t = _run(ctx, "find file budget-2026.txt")
    assert t.status == TaskStatus.COMPLETED
    assert t.steps[-1].result["data"]["matches"]


# TEST D — browser (needs Windows + real browser)
@requires_windows
def test_D_open_chrome_navigate(ctx):
    t = _run(ctx, "open chrome and go to https://example.com")
    assert t.status == TaskStatus.COMPLETED


# TEST E — VS Code project (needs Windows + VS Code)
@requires_windows
def test_E_vscode_project(ctx):
    t = _run(ctx, "create a python project called demo_app in vs code")
    assert t.status == TaskStatus.COMPLETED


# TEST F — create and run a Python program
def test_F_run_python_program(ctx, python_exe):
    proj = ctx.computer.operate("CREATE_FOLDER", name="pyproj")
    path = os.path.join(proj.data["path"], "hello.py")
    script = "print('NEXORA-OK', 6*7)"
    steps = [
        make_step("w", "computer", "WRITE_FILE", {"path": path, "content": script}),
        make_step("r", "coder", "RUN_COMMAND",
                  {"command": f'"{python_exe}" "{path}"'}, depends_on=["w"]),
    ]
    t = make_task(steps, goal="run python")
    Orchestrator(ctx).run(t)
    assert t.status == TaskStatus.COMPLETED
    assert "NEXORA-OK 42" in t.steps[-1].result["data"]["stdout"]


# TEST G — multi-step workflow (folder -> file -> run -> memory record)
def test_G_multi_step_workflow(ctx, python_exe):
    base = ctx.computer.operate("CREATE_FOLDER", name="wf").data["path"]
    f = os.path.join(base, "out.py")
    done = os.path.join(base, "done.txt")
    steps = [
        make_step("s1", "computer", "WRITE_FILE",
                  {"path": f, "content": f"open({done!r},'w').write('ok')"}),
        make_step("s2", "coder", "RUN_COMMAND",
                  {"command": f'"{python_exe}" "{f}"'}, depends_on=["s1"]),
        make_step("s3", "computer", "READ_FILE",
                  {"path": os.path.join(base, "done.txt")}, depends_on=["s2"]),
    ]
    t = make_task(steps, goal="multi")
    Orchestrator(ctx).run(t)
    assert t.status == TaskStatus.COMPLETED
    assert t.steps[-1].result["data"]["text"] == "ok"


# TEST H — detect and recover from a failed action
def test_H_failed_action_detected_and_not_reported_success(ctx, python_exe):
    steps = [make_step("bad", "coder", "RUN_COMMAND",
                       {"command": f'"{python_exe}" -c "import sys; sys.exit(5)"'})]
    t = make_task(steps, goal="failing")
    events = []
    ctx.bus.subscribe_all(lambda e: events.append(e.type.value))
    Orchestrator(ctx).run(t)
    # Failure must be detected by the verifier; the task must NOT claim success.
    assert t.status != TaskStatus.COMPLETED
    assert "error" in events
    # Recovery was attempted (reasoner proposed diagnostic re-run steps).
    assert any(s.id.startswith("rec-") for s in t.steps), "no recovery steps proposed"


def test_H2_missing_file_recovery_searches_instead_of_fabricating(ctx):
    steps = [make_step("rd", "computer", "READ_FILE", {"path": "does-not-exist.txt"})]
    t = make_task(steps, goal="read missing")
    Orchestrator(ctx).run(t)
    assert t.status != TaskStatus.COMPLETED
    rec = [s for s in t.steps if s.tool == "FIND_FILE"]
    assert rec, "recovery should search for the file"
    # no empty file was fabricated
    assert not any(os.path.isfile(os.path.join(ctx.computer.root, p))
                   for p in ["does-not-exist.txt"])


# TEST I — pause and resume a running task
def test_I_pause_and_resume(ctx, python_exe):
    steps = []
    prev = []
    for i in range(3):
        steps.append(make_step(f"sl{i}", "coder", "RUN_COMMAND",
                               {"command": f'"{python_exe}" -c "import time; time.sleep(0.6)"'},
                               depends_on=prev))
        prev = [f"sl{i}"]
    t = make_task(steps, goal="slow")
    orch = Orchestrator(ctx)
    th = threading.Thread(target=orch.run, args=(t,), daemon=True)
    th.start()
    time.sleep(0.8)
    orch.pause()
    assert orch.fsm.status == TaskStatus.PAUSED
    time.sleep(1.0)
    done_while_paused = sum(1 for s in t.steps if s.status == StepStatus.DONE)
    time.sleep(1.0)
    assert sum(1 for s in t.steps if s.status == StepStatus.DONE) == done_while_paused, \
        "no progress may happen while paused"
    orch.resume()
    th.join(timeout=60)
    assert t.status == TaskStatus.COMPLETED


# TEST J — emergency STOP
def test_J_emergency_stop(ctx, python_exe):
    steps = []
    prev = []
    for i in range(6):
        steps.append(make_step(f"x{i}", "coder", "RUN_COMMAND",
                               {"command": f'"{python_exe}" -c "import time; time.sleep(0.5)"'},
                               depends_on=prev))
        prev = [f"x{i}"]
    t = make_task(steps, goal="stoppable")
    orch = Orchestrator(ctx)
    th = threading.Thread(target=orch.run, args=(t,), daemon=True)
    th.start()
    time.sleep(0.8)
    t0 = time.time()
    orch.cancel()
    th.join(timeout=30)
    assert not th.is_alive()
    assert t.status == TaskStatus.CANCELLED
    assert time.time() - t0 < 10
    assert sum(1 for s in t.steps if s.status == StepStatus.DONE) < len(steps)


# TEST K — local inference without internet
def test_K_local_inference_offline(ctx, monkeypatch):
    import socket
    def blocked(*a, **k):
        raise OSError("network disabled by test")
    monkeypatch.setattr(socket.create_connection, "__call__", blocked, raising=False)
    monkeypatch.setattr(socket.socket, "connect", blocked)
    t = _run(ctx, "create a folder called Offline in Documents")
    assert t.status == TaskStatus.COMPLETED
