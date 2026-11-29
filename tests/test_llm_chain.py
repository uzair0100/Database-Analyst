"""The chain of models, with a fake Groq client."""
import logging
from types import SimpleNamespace

import groq
import httpx
import pytest

from app.sql import llm

CHAIN = ["openai/first", "qwen/second", "openai/third"]


def error(kind, status):
    request = httpx.Request("POST", "http://fake.test")
    return kind("x", response=httpx.Response(status, request=request), body=None)


LIMITED = lambda: error(groq.RateLimitError, 429)  # noqa: E731
BROKEN = lambda: error(groq.InternalServerError, 500)  # noqa: E731


def fake_client(monkeypatch, *outcomes):
    """Each call takes the next outcome: an exception factory or reply text."""
    calls = []

    def create(**request):
        calls.append(request)
        outcome = outcomes[len(calls) - 1]
        if callable(outcome):
            raise outcome()
        message = SimpleNamespace(content=outcome)
        return SimpleNamespace(choices=[SimpleNamespace(message=message)])

    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))
    monkeypatch.setattr(llm, "get_client", lambda key: client)
    settings = {"GROQ_API_KEY": "fake", "LLM_MODELS": ", ".join(CHAIN)}
    monkeypatch.setattr(llm, "setting", lambda name, default=None: settings.get(name, default))
    return calls


def test_the_next_model_is_tried_on_429_and_server_errors(monkeypatch, caplog):
    calls = fake_client(monkeypatch, LIMITED, BROKEN, '{"action": "sql"}')
    with caplog.at_level(logging.INFO, logger="app.sql.llm"):
        reply = llm.ask_json("s", "u")
    assert reply.model == "openai/third" and [c["model"] for c in calls] == CHAIN
    assert "Answered by openai/third" in caplog.text
    assert calls[1]["max_completion_tokens"] == 900  # only this family has the small limit
    assert "max_completion_tokens" not in calls[2]


def test_all_rate_limited_says_busy(monkeypatch):
    fake_client(monkeypatch, LIMITED, LIMITED, LIMITED)
    with pytest.raises(llm.LLMError) as raised:
        llm.ask_json("s", "u")
    assert str(raised.value) == "The language service is busy, please try again in a minute."


def test_all_servers_down_says_unreachable(monkeypatch):
    fake_client(monkeypatch, BROKEN, BROKEN, BROKEN)
    with pytest.raises(llm.LLMError, match="could not be reached"):
        llm.ask_json("s", "u")


def test_the_default_chain_has_three_models(monkeypatch):
    monkeypatch.setattr(llm, "setting", lambda name, default=None: default)
    assert llm.models() == ["openai/gpt-oss-120b", "qwen/qwen3.8-27b", "openai/gpt-oss-20b"]
