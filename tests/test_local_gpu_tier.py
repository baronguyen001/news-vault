from unittest.mock import Mock

import pytest
import requests

from newsvault import ai_hub


@pytest.fixture
def routes(monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_URL", "http://192.168.0.145:11434/")
    monkeypatch.setenv("OLLAMA_API_KEY", "test-key")
    events = []

    def fail(name):
        def run(*args, **kwargs):
            events.append(name)
            raise RuntimeError(name + " failed")
        return run

    monkeypatch.setattr(ai_hub, "_hub_chat_json", fail("hub"))
    monkeypatch.setattr(ai_hub, "_ollama_chat_json", fail("cloud"))
    tiers = [(name, lambda *a, n=name, **k: events.append(n), lambda: "failed")
             for name in ("codex", "agy", "haiku")]
    monkeypatch.setattr(ai_hub, "_cli_tiers", lambda: tiers)
    response = Mock()
    response.json.return_value = {"message": {"content": 'prose {"ok": true} trailing'}}
    post = Mock(return_value=response)
    monkeypatch.setattr(ai_hub.requests, "post", post)
    return events, post


@pytest.mark.parametrize("tier", ["hub", "cloud", "cli"])
def test_prior_success_skips_local(routes, monkeypatch, tier):
    target = {"hub": "_hub_chat_json", "cloud": "_ollama_chat_json",
              "cli": "_cli_chain_json"}[tier]
    monkeypatch.setattr(ai_hub, target, lambda *a, **k: {"early": True})
    assert ai_hub.chat_json("hello") == {"early": True}
    routes[1].assert_not_called()


def test_local_is_last_and_logs_model(routes, caplog):
    events, post = routes
    assert ai_hub.chat_json("hello") == {"ok": True}
    assert events == ["hub", "cloud", "codex", "agy", "haiku"]
    assert post.call_args.args == ("http://192.168.0.145:11434/api/chat",)
    assert "qwen3:4b-instruct-2507-q4_K_M" in caplog.text


def test_empty_url_preserves_error(routes, monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_URL", "")
    with pytest.raises(RuntimeError, match="haiku"):
        ai_hub.chat_json("hello")
    routes[1].assert_not_called()


def test_native_body_and_prompt_limit(routes, monkeypatch):
    monkeypatch.setenv("LOCAL_LLM_MAX_PROMPT_CHARS", "80")
    monkeypatch.setenv("LOCAL_LLM_NUM_CTX", "4096")
    monkeypatch.setenv("LOCAL_LLM_TIMEOUT", "42")
    monkeypatch.setenv("LOCAL_LLM_MODEL", "test-model")
    prompt = "Instructions first\n\nData: " + "x" * 500
    ai_hub.chat_json(prompt, temperature=0.2)
    kwargs = routes[1].call_args.kwargs
    body = kwargs["json"]
    assert body["options"] == {"num_ctx": 4096, "temperature": 0.2}
    assert body["stream"] is False and body["format"] == "json"
    assert body["model"] == "test-model" and kwargs["timeout"] == 42
    assert body["messages"][0]["content"] == prompt[:80]
    assert "headers" not in kwargs


def test_local_available_alone(routes, monkeypatch):
    monkeypatch.setattr(ai_hub, "_hub_configured", lambda: False)
    monkeypatch.delenv("OLLAMA_API_KEY")
    assert ai_hub.is_available()


def test_local_failure_keeps_prior_errors(routes):
    routes[1].side_effect = requests.Timeout("timeout")
    with pytest.raises(RuntimeError, match="haiku.*local"):
        ai_hub.chat_json("hello")
