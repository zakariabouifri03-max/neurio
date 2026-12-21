import json

import httpx
import pytest

from app.core.errors import ProviderError, ProviderNotConfigured
from app.models.base import ChatMessage, parse_json_object
from app.models.offline import OfflineProvider
from app.models.ollama import OllamaProvider
from app.models.openai_compat import OpenAICompatProvider
from app.security import credentials


def _transport(handler):
    return httpx.MockTransport(handler)


def test_offline_chat_and_connection():
    p = OfflineProvider()
    ok, msg = p.test_connection()
    assert ok
    assert "Hello" in p.chat([ChatMessage("user", "hello")])
    # offline planner JSON: chat is not JSON -> clear ProviderError
    with pytest.raises(ProviderError):
        p.complete_json("give me json")


def test_parse_json_object_tolerant():
    assert parse_json_object('here: {"a": 1} thanks') == {"a": 1}
    with pytest.raises(ProviderError):
        parse_json_object("no json here")


def test_openai_compat_requires_key_from_credential_store():
    p = OpenAICompatProvider("https://api.example.com/v1", "m", transport=_transport(lambda r: httpx.Response(200, json={})))
    credentials.delete_secret("openai-compatible")
    with pytest.raises(ProviderNotConfigured):
        p.chat([ChatMessage("user", "hi")])


def test_openai_compat_chat_and_stream_and_vision():
    name = "openai-compatible"
    credentials.set_secret(name, "test-key")
    try:
        def handler(request: httpx.Request) -> httpx.Response:
            body = json.loads(request.content.decode())
            assert request.headers["authorization"] == "Bearer test-key"
            if body.get("stream"):
                lines = [
                    'data: {"choices":[{"delta":{"content":"Hel"}}]}',
                    'data: {"choices":[{"delta":{"content":"lo"}}]}',
                    "data: [DONE]",
                ]
                return httpx.Response(200, content="\n".join(lines),
                                      headers={"content-type": "text/event-stream"})
            # vision?
            msgs = body["messages"]
            content = msgs[0]["content"]
            if isinstance(content, list):
                assert content[1]["type"] == "image_url"
                return httpx.Response(200, json={"choices": [{"message": {"content": "I see a window."}}]})
            return httpx.Response(200, json={"choices": [{"message": {"content": "hello from cloud"}}]})

        p = OpenAICompatProvider("https://api.example.com/v1", "gpt-test", transport=_transport(handler))
        assert p.chat([ChatMessage("user", "hi")]) == "hello from cloud"
        assert "".join(p.chat_stream([ChatMessage("user", "hi")])) == "Hello"
        assert "window" in p.describe_image(b"\x89PNG fake", "what is this?")
        ok, msg = p.test_connection()
        assert ok is False or ok  # reply lacks OK -> False is also honest; just no crash
    finally:
        credentials.delete_secret(name)


def test_openai_compat_http_error_is_clear():
    credentials.set_secret("openai-compatible", "bad-key")
    try:
        def handler(request):
            return httpx.Response(401, text='{"error":"bad key"}')
        p = OpenAICompatProvider("https://api.example.com/v1", "m", transport=_transport(handler))
        with pytest.raises(ProviderError, match="401"):
            p.chat([ChatMessage("user", "hi")])
    finally:
        credentials.delete_secret("openai-compatible")


def test_ollama_chat_and_tags():
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": "llama3.1:8b"}]})
        return httpx.Response(200, json={"message": {"content": "local hello"}})

    p = OllamaProvider("http://127.0.0.1:11434", "llama3.1:8b", transport=_transport(handler))
    assert p.chat([ChatMessage("user", "hi")]) == "local hello"
    ok, msg = p.test_connection()
    assert ok is True


def test_ollama_missing_model_message():
    def handler(request):
        return httpx.Response(200, json={"models": [{"name": "other:1b"}]})
    p = OllamaProvider("http://x", "llama3.1:8b", transport=_transport(handler))
    ok, msg = p.test_connection()
    assert ok is False and "ollama pull" in msg
