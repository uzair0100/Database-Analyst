"""The app must work on any database: no names from the sample data inside backend/app."""
import re
from pathlib import Path

from app.sources import registry

APP = Path(__file__).resolve().parents[1] / "backend" / "app"
SPECIFIC = re.compile(r"olist|chinook|s[aã]o[ _-]?paulo|curitiba|iron[ _-]?maiden|lenght|invoiceline", re.IGNORECASE)


def test_app_code_has_no_database_specific_names():
    hits = [
        f"{path.relative_to(APP)}:{number}: {line.strip()}"
        for path in APP.rglob("*.py")
        for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1)
        if SPECIFIC.search(line)
    ]
    assert hits == []


def test_default_sources_come_from_settings(temp_data, monkeypatch):
    settings = {"DEFAULT_SOURCES": "alpha:A_URL, beta:B_URL,gamma:UNSET", "A_URL": "a", "B_URL": "b"}
    added = []
    monkeypatch.setattr(registry, "setting", lambda name, default=None: settings.get(name, default))
    monkeypatch.setattr(registry, "add_source", lambda target, name: added.append((name, target)))
    registry.register_defaults()
    assert added == [("alpha", "a"), ("beta", "b")]
