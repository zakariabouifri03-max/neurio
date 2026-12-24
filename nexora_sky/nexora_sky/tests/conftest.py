import os
import sys
import platform
import pytest

ON_WINDOWS = platform.system() == "Windows"
requires_windows = pytest.mark.skipif(
    not ON_WINDOWS, reason="requires Windows desktop (UI Automation / real apps)")


@pytest.fixture
def ctx(tmp_path):
    from nexora_sky.core.build_runtime import build_runtime
    c = build_runtime(profile_dir=str(tmp_path / "profile"), auto_approve=True)
    yield c
    try:
        c.memory.close()
    except Exception:
        pass


@pytest.fixture
def strict_ctx(tmp_path):
    """Context WITHOUT auto-approval, for confirmation-gate tests."""
    from nexora_sky.core.build_runtime import build_runtime
    c = build_runtime(profile_dir=str(tmp_path / "profile"), auto_approve=False)
    yield c
    c.memory.close()


@pytest.fixture
def python_exe():
    return sys.executable


def make_step(sid, agent, tool, args=None, desc="", depends_on=None):
    from nexora_sky.core.types import TaskStep
    return TaskStep(id=sid, description=desc or f"{tool}", agent=agent, tool=tool,
                    args=args or {}, depends_on=depends_on or [])


def make_task(steps, goal="test"):
    from nexora_sky.core.types import Task
    return Task(id="t-test", goal=goal, steps=steps)
