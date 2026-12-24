"""Evaluation harness and API smoke tests."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.ai.base import GenerationRequest
from app.engine.evaluation import run_evaluation
from app.main import app

client = TestClient(app)


def _eval_handler(req: GenerationRequest):
    prompt = req.messages[-1].content
    if "READY" in prompt:
        return "READY"
    if "17 * 23" in prompt:
        return "391"
    if "hash table" in prompt:
        return "A hash table maps keys to values using a hash function to compute an array index for fast lookup."
    if "codename" in prompt:
        return "Aurora-7"
    if "is_even" in prompt:
        return "```python\ndef is_even(n):\n    return n % 2 == 0\n```"
    if "Fix this Python bug" in prompt:
        return "```python\ndef add(a, b):\n    return a + b\n```"
    return "ok"


def test_evaluation_core_and_coding(fake_provider):
    fake_provider.handler = _eval_handler
    result = run_evaluation(suite="all")
    assert result["metrics"]["passed"] == result["metrics"]["total"]
    assert result["metrics"]["score"] == 1.0
    assert result["metrics"]["avg_latency_ms"] >= 0


def test_api_endpoints(fake_provider):
    assert client.get("/api/system/health").json()["status"] == "ok"
    hw = client.get("/api/system/hardware").json()
    assert hw["cpu_count"] >= 1
    catalog = client.get("/api/system/models").json()
    assert isinstance(catalog["models"], list)
    settings = client.get("/api/system/settings").json()
    assert "default_model" in settings

    conv = client.post("/api/conversations", json={"title": "API test"}).json()
    assert client.get(f"/api/conversations/{conv['id']}").status_code == 200
    assert client.patch(f"/api/conversations/{conv['id']}", json={"title": "Updated"}).json()["title"] == "Updated"
    assert client.delete(f"/api/conversations/{conv['id']}").status_code == 200

    proj = client.post("/api/projects", json={"name": "Demo", "language": "python"}).json()
    assert client.put(f"/api/projects/{proj['id']}/files", json={"path": "app.py", "content": "x=1"}).status_code == 200
    assert "app.py" in [f["path"] for f in client.get(f"/api/projects/{proj['id']}").json()["files"]]
    run = client.post(f"/api/projects/{proj['id']}/run", json={"command": "python3 -c 'print(123)'"}).json()
    assert run["ok"] and "123" in run["stdout"]

    mem = client.post("/api/memories", json={"content": "UseBlackTheme", "pinned": True}).json()
    assert client.get("/api/memories").json()["memories"][0]["content"] == "UseBlackTheme"
    assert client.delete(f"/api/memories/{mem['id']}").status_code == 200

    sse = client.post("/api/chat/stream", json={"content": "Hello NEXORA"})
    assert sse.status_code == 200
    assert "data:" in sse.text
    assert '"type": "done"' in sse.text

    assert client.get("/api/system/training").json()["trained_models"] == []
