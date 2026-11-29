"""Lets the tests import the app package, and keeps their files out of data/."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


@pytest.fixture(autouse=True)
def offline(monkeypatch):
    """No test may call Groq, and none sees another test's cached answers."""
    from app.sql import cache, llm

    def no_groq(key):
        raise AssertionError("a test tried to call Groq")

    monkeypatch.setattr(llm, "get_client", no_groq)
    cache.clear()


@pytest.fixture
def temp_data(tmp_path, monkeypatch):
    """Send uploads and profile caches to a temporary folder."""
    from app.sources import profiler, registry

    monkeypatch.setattr(registry, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(profiler, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(registry, "SOURCES", {})
    return tmp_path
