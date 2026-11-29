"""Made-up databases and a scripted model shared by the conversation tests."""
import sqlite3

from app.nlp import corrector, schema_picker
from app.session import store
from app.sources import registry
from app.sql import pipeline
from app.sql.llm import Reply

# purchases.buyer_ref is new on every row; buyers.person_id repeats for a returning person
MARKET = """
CREATE TABLE buyers (buyer_ref TEXT PRIMARY KEY, person_id TEXT, town TEXT);
CREATE TABLE purchases (purchase_id INTEGER PRIMARY KEY,
    buyer_ref TEXT REFERENCES buyers(buyer_ref), price REAL, bought_on DATE, due_date DATE);
INSERT INTO buyers VALUES ('r1','ann','Lisbon'), ('r2','ann','Lisbon'), ('r3','ann','Lisbon'),
    ('r4','bob','Porto');
INSERT INTO purchases VALUES (1,'r1',5.0,'2022-03-01','2024-01-01'),
    (2,'r2',6.0,'2023-05-01','2023-06-01'), (3,'r3',7.0,'2023-07-01','2023-08-01'),
    (4,'r4',8.0,'2024-02-10','2025-04-09');
"""
# another database with buyers too, so "top buyer" does not say which one is meant
CLUB = """
CREATE TABLE buyers (buyer_id INTEGER PRIMARY KEY, nickname TEXT, town TEXT);
CREATE TABLE visits (visit_id INTEGER PRIMARY KEY,
    buyer_id INTEGER REFERENCES buyers(buyer_id), amount REAL);
INSERT INTO buyers VALUES (1, 'Cy', 'Lisbon');
INSERT INTO visits VALUES (1, 1, 3.0);
"""


def build(folder, monkeypatch, **scripts):
    """Create and register one SQLite source per keyword; no routing calls allowed."""
    for name, script in scripts.items():
        connection = sqlite3.connect(folder / f"{name}.db")
        connection.executescript(script)
        connection.close()
        registry.add_source(str(folder / f"{name}.db"))
    monkeypatch.setattr(pipeline, "SOURCES", registry.SOURCES)
    monkeypatch.setattr(corrector, "SOURCES", registry.SOURCES)
    corrector.cache.clear()
    monkeypatch.setattr(store, "SESSIONS", type(store.SESSIONS)())

    def no_router(*args):
        raise AssertionError("the routing call should not be needed")

    monkeypatch.setattr(schema_picker, "ask_json", no_router)
    return registry.SOURCES


def fake_model(monkeypatch, *replies):
    """Return the replies in turn (the last one repeats) and record what was sent."""
    calls = []

    def generate(question, dialect, schema, previous=None, context=None):
        calls.append({"question": question, "schema": schema, "context": context})
        data = replies[min(len(calls), len(replies)) - 1]
        if isinstance(data, str):
            data = {"action": "sql", "sql": data}
        return Reply(data, "fake-model", 0.0)

    monkeypatch.setattr(pipeline, "generate", generate)
    return calls
