"""The web server and the voice path pass the session on. No models are loaded."""
import pytest
from fastapi.testclient import TestClient

from app import main
from app.voice import pipeline as voice
from made_up import CLUB, MARKET, build, fake_model


@pytest.fixture
def quiet(temp_data, monkeypatch):
    build(temp_data, monkeypatch, market=MARKET, club=CLUB)
    monkeypatch.setattr(voice, "SOURCES", __import__("app").sources.registry.SOURCES)
    monkeypatch.setattr(voice.tts, "synthesize", lambda text: (b"wav", 0.0))
    return fake_model(monkeypatch, "SELECT count(*) FROM purchases")


def test_typed_answers_use_the_session(quiet):
    client = TestClient(main.app)  # not used as a context manager: no model loading
    ask = lambda text: client.post(  # noqa: E731
        "/ask_text", json={"question": text, "session_id": "web"}).json()
    assert ask("show me the top buyer")["clarify_kind"] == "source"
    assert ask("market")["clarify_kind"] == "metric"
    final = ask("number of purchases")
    assert final["action"] == "sql"
    assert final["question_used"] == "show me the top buyer by number of purchases"
    assert final["summary_text"] == "Top buyer by number of purchases: 4."


def test_a_spoken_answer_is_matched(quiet, monkeypatch):
    heard = iter(["show me the top buyer", "the markets one", "number of purchases"])
    monkeypatch.setattr(voice.stt, "transcribe", lambda audio, hints: (next(heard), 0.0))
    monkeypatch.setattr(voice.hints, "hint_prompt", lambda: "")
    assert voice.answer_voice(b"a", "talk")["clarify_kind"] == "source"
    assert voice.answer_voice(b"a", "talk")["source"] == "market"
    assert voice.answer_voice(b"a", "talk")["action"] == "sql"
