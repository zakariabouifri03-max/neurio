import os
import socket
from nexora_sky.core.types import ModelRole
from nexora_sky.models.manager import ModelManager
from nexora_sky.memory.store import MemoryStore


def test_gguf_discovery_profiles_name_and_never_loads(tmp_path, ctx):
    d = tmp_path / "models"
    d.mkdir()
    (d / "nexora-coder-7b-instruct-q4_k_m.gguf").write_bytes(b"not-a-real-model")
    mm = ModelManager(ctx.config)
    mm.discover([str(d)])
    caps = {c.name: c for c in mm.capabilities.values()}
    cap = caps["nexora-coder-7b-instruct-q4_k_m.gguf"]
    assert cap.format == "gguf" and cap.params_billions == 7.0
    assert cap.quant == "q4_k_m" or cap.quant == "q4"
    assert ModelRole.CODER in cap.roles
    assert mm._backends == {}, "discovery must not load model weights"


def test_routing_falls_back_to_offline_when_no_model(ctx):
    cap = ctx.models.select_for_role(ModelRole.REASONER)
    assert cap is not None and cap.format == "offline"


def test_offline_inference_works_with_network_blocked(ctx, monkeypatch):
    def blocked(*a, **k):
        raise OSError("network disabled by test")
    monkeypatch.setattr(socket.socket, "connect", blocked)
    out = ctx.models.generate("offline-heuristic", "summarize this: hello world")
    assert isinstance(out, str) and out
    vec = ctx.models.embed("offline-heuristic", "open notepad")
    assert len(vec) == 32


def test_memory_store_workflows_preferences_errors(tmp_path):
    m = MemoryStore(str(tmp_path / "m.db"))
    m.store_workflow("website-build", "build a website project", ["create", "run"])
    m.store_workflow("folder", "create folder in Documents", ["create"])
    hits = m.recall("website project")
    assert hits and hits[0]["name"] == "website-build"
    m.store_preference("browser", "edge")
    assert m.get_preference("browser") == "edge"
    m.store_error("file not found: a.txt", "search with FIND_FILE")
    assert m.lookup_error("file not found: a.txt")[0]["solution"].startswith("search")
    m.record_task("goal", "completed", "ok")
    m.close()


def test_memory_persists_across_connections(tmp_path):
    p = str(tmp_path / "persist.db")
    m = MemoryStore(p)
    m.store_preference("theme", "dark")
    m.close()
    assert MemoryStore(p).get_preference("theme") == "dark"


def test_skill_matching(ctx):
    s = ctx.skills.match("create a python project and run the tests")
    assert s is not None and s.id == "SOFTWARE_DEVELOPMENT"
    assert len(ctx.skills.list()) >= 10
