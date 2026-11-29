"""Lets the tests import the app package, and keeps their files out of data/."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "backend"))


@pytest.fixture
def temp_data(tmp_path, monkeypatch):
    """Send uploads and profile caches to a temporary folder."""
    from app.sources import profiler, registry

    monkeypatch.setattr(registry, "UPLOAD_DIR", tmp_path / "uploads")
    monkeypatch.setattr(profiler, "CACHE_DIR", tmp_path / "cache")
    monkeypatch.setattr(registry, "SOURCES", {})
    return tmp_path
