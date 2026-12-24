import pytest
from nexora_sky.core.types import ActionStatus, StepResult, TaskStatus
from nexora_sky.orchestrator.state_machine import TaskStateMachine, TransitionError
from nexora_sky.orchestrator.execution_graph import ExecutionGraph
from nexora_sky.core.config import Config
from nexora_sky.core.events import EventBus, EventType
from .conftest import make_step, make_task


def test_step_result_to_dict_is_serializable():
    r = StepResult(ok=True, status=ActionStatus.VERIFIED, detail="x", agent="a")
    d = r.to_dict()
    assert d["status"] == "verified" and d["ok"] is True and d["agent"] == "a"


def test_state_machine_legal_path():
    fsm = TaskStateMachine()
    for s in [TaskStatus.PLANNING, TaskStatus.RUNNING, TaskStatus.PAUSED,
              TaskStatus.RUNNING, TaskStatus.COMPLETED]:
        fsm.transition(s)
    assert fsm.status == TaskStatus.COMPLETED


def test_state_machine_rejects_illegal_transition():
    fsm = TaskStateMachine()
    with pytest.raises(TransitionError):
        fsm.transition(TaskStatus.COMPLETED)  # PENDING -> COMPLETED is illegal


def test_execution_graph_respects_dependencies():
    t = make_task([make_step("a", "computer", "CREATE_FOLDER"),
                   make_step("b", "computer", "WRITE_FILE", depends_on=["a"])])
    g = ExecutionGraph(t)
    assert [s.id for s in g.ready()] == ["a"]
    t.steps[0].status = t.steps[0].status.__class__.DONE
    assert [s.id for s in g.ready()] == ["b"]


def test_config_defaults_and_model_dirs():
    cfg = Config()
    assert cfg.auto_load_max_billions == 8.0
    assert cfg.offline_fallback is True
    assert cfg.model_dirs()


def test_event_bus_delivers_events():
    bus = EventBus()
    seen = []
    bus.subscribe(EventType.LOG, lambda e: seen.append(e.payload["message"]))
    bus.emit_simple(EventType.LOG, "t", message="hello")
    assert seen == ["hello"]
