import threading
import time

import pytest

from app.agent.engine import TaskState
from app.config import Settings
from app.factory import build_services


def test_create_file_end_to_end(engine, workspace):
    result = engine.run('Create a file called shopping.txt saying milk, eggs, bread')
    assert result.state == TaskState.COMPLETED, result.final_text
    f = workspace / "shopping.txt"
    assert f.is_file()
    assert "milk" in f.read_text()


def test_create_folder(engine, workspace):
    result = engine.run('Create a folder called "Invoices 2026"')
    assert result.state == TaskState.COMPLETED
    assert (workspace / "Invoices 2026").is_dir()


def test_python_project_with_tests(engine, workspace):
    result = engine.run("Create a Python project called demo-app")
    assert result.state == TaskState.COMPLETED, result.final_text
    assert (workspace / "demo-app" / "main.py").is_file()
    assert "code.run_tests" in result.final_text or "✓" in result.final_text


def test_remember_and_memory_persisted(engine, services):
    result = engine.run("Remember that my bike is parked in the garage")
    assert result.state == TaskState.COMPLETED
    hits = services.memory.search("bike garage")
    assert hits


def test_task_recorded_in_history(engine, services):
    engine.run('Create a folder called HistoryCheck')
    tasks = services.db.list_tasks()
    assert any(t["instruction"].startswith("Create a folder") for t in tasks)


def test_conversation_offline(engine):
    result = engine.run("hello")
    assert result.state == TaskState.COMPLETED
    assert "BanBan" in result.final_text


def test_delete_denied_without_approval(tmp_path, workspace):
    settings = Settings(); settings.computer_dry_run = True
    svc = build_services(settings, confirm=lambda t, d: False,
                         db_path=tmp_path / "deny.db", workspace=workspace)
    (workspace / "keep.txt").write_text("precious")
    try:
        result = svc.engine.run("Delete the file keep.txt")
        assert result.state == TaskState.NEEDS_USER_INPUT
        assert (workspace / "keep.txt").exists()  # never silently deleted
    finally:
        svc.close()


def test_delete_allowed_with_approval(tmp_path, workspace):
    settings = Settings(); settings.computer_dry_run = True
    svc = build_services(settings, confirm=lambda t, d: True,
                         db_path=tmp_path / "allow.db", workspace=workspace)
    (workspace / "trash.txt").write_text("junk")
    try:
        result = svc.engine.run("Delete the file trash.txt")
        assert result.state == TaskState.COMPLETED, result.final_text
        assert not (workspace / "trash.txt").exists()
    finally:
        svc.close()


def test_emergency_stop_cancels(engine, services):
    services.stop.stop()  # pressed before start; engine resets at run() start...
    # simulate stop *during* a run: stop from another thread after plan event
    def stopper():
        time.sleep(0.05)
        services.stop.stop()
    t = threading.Thread(target=stopper); t.start()
    result = engine.run('Create a file called willmaybe.txt saying hi')
    t.join(timeout=2)
    # either completed before stop landed (fast local op) or cancelled — never half-active
    assert result.state in (TaskState.COMPLETED, TaskState.CANCELLED)


def test_pause_resume(engine):
    done = threading.Event()

    def pauser():
        time.sleep(0.03)
        engine.pause()
        time.sleep(0.05)
        engine.resume()
        done.set()

    t = threading.Thread(target=pauser); t.start()
    result = engine.run('Create a file called paused.txt saying hi')
    t.join(timeout=5)
    assert done.is_set()
    assert result.state in (TaskState.COMPLETED, TaskState.CANCELLED)


def test_terminal_via_instruction(engine):
    result = engine.run('Run the command "python --version"')
    assert result.state == TaskState.COMPLETED, result.final_text
    assert "Python" in result.final_text


def test_unknown_tool_plan_rejected_to_needs_input(engine, services):
    # force a bad plan through monkeypatched planner
    import app.agent.engine as eng_mod
    from app.planner.planner import Step
    orig = eng_mod.make_plan
    eng_mod.make_plan = lambda *a, **k: [Step(id="s1", tool="nope.nope", title="bad", args={})]
    try:
        result = engine.run("do something impossible")
        assert result.state == TaskState.NEEDS_USER_INPUT
    finally:
        eng_mod.make_plan = orig


def test_events_emitted(engine, services):
    seen = []
    services.bus.subscribe_all(lambda e: seen.append(e.type))
    engine.run('Create a folder called EventCheck')
    assert "plan.ready" in seen
    assert "step.completed" in seen
    assert "task.finished" in seen
