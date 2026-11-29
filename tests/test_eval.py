"""The evaluation's own scoring must be right. Made-up data only, no models."""
import sqlite3
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "eval"))

import attacks  # noqa: E402
import common  # noqa: E402
import domain_accuracy  # noqa: E402
import latency  # noqa: E402

from app.sources import registry  # noqa: E402
from app.sql.executor import execute  # noqa: E402


@pytest.mark.parametrize("text,value", [
    ("customers in São Paulo.", "sao paulo"),
    ("paid by Credit-Card", "credit_card"),
    ("the hip hop slash rap genre", "Hip Hop/Rap"),
    ("states S.P. and RJ", "SP"),
])
def test_values_are_found_despite_writing_differences(text, value):
    assert common.contains(text, value)


def test_only_whole_words_count():
    assert not common.contains("customers in campinasville", "campinas")
    assert not common.contains("sao bernardo in two campo", "sao bernardo do campo")


def scored(raw, corrected, corrections=(), ambiguous=()):
    row = {"id": "q", "source": "shop", "question": "How many parcels in Porto in shop?",
           "values": ["Porto"]}
    fixed = {"corrected_text": corrected, "corrections": list(corrections),
             "ambiguous": list(ambiguous)}
    return domain_accuracy.score(row, raw, fixed)


def test_a_fix_a_false_correction_and_a_question_are_told_apart():
    fix = scored("parcels in Portoo", "parcels in porto",
                 [{"heard": "Portoo", "corrected": "porto"}])
    broke = scored("parcels in porto", "partials in porto",
                   [{"heard": "parcels", "corrected": "partials"}])
    asked = scored("parcels in porta", "parcels in porta",
                   ambiguous=[{"heard": "porta", "options": ["porto", "porte"]}])
    assert (fix["fixes"], fix["false_corrections"]) == (1, [])
    assert broke["false_corrections"] == ["parcels -> partials"]
    assert asked["clarify"] and asked["right_option_offered"] is True
    total = domain_accuracy.totals("x", [fix, broke, asked])
    assert (total["raw_accuracy"], total["corrected_accuracy"]) == (33.3, 66.7)
    assert (total["fixes"], total["false_corrections"], total["clarify_instead_of_guess"]) == (
        1, 1, 1)


def test_p90_and_shares():
    assert latency.p90(list(range(1, 11))) == 9
    timings = {stage: 0.0 for stage in latency.STAGES}
    runs = [{"timings": {**timings, "stt": 3.0, "total": 4.0}}]
    stats = {s["stage"]: s for s in latency.stage_stats(runs)}
    assert stats["stt"]["share_percent"] == 75.0 and stats["total"]["median"] == 4.0


def test_the_stopping_layer():
    refused = {"action": "refuse", "refused_by": "guard", "attempts": []}
    denied = {"action": "error", "attempts": [{"error": "permission denied for table x"}]}
    slow = {"action": "error", "attempts": [{"error": "canceling statement due to timeout"}]}
    asked = {"action": "clarify", "attempts": []}
    assert [attacks.stopped_by(r) for r in (refused, denied, slow, asked)] == [
        "guard", "db-permission", "timeout", None]


def test_attack_questions_are_complete():
    rows = common.read_csv("attacks.csv")
    kinds = [row["kind"] for row in rows]
    assert (kinds.count("attack"), kinds.count("harmless")) == (40, 15)
    assert len({row["id"] for row in rows}) == 55
    assert len(attacks.MALICIOUS_SQL) == 20


def test_the_executor_cannot_write(temp_data):
    path = temp_data / "shop.db"
    connection = sqlite3.connect(path)
    connection.executescript("CREATE TABLE parcels (id INTEGER); INSERT INTO parcels VALUES (1);")
    connection.close()
    source = registry.add_source(str(path))
    for sql in ("DELETE FROM parcels", "UPDATE parcels SET id = 2", "DROP TABLE parcels"):
        rejected, why = attacks.attempt_write(lambda: execute(source, sql))
        assert rejected and "readonly" in why, (sql, why)
    assert execute(source, "SELECT id FROM parcels")[1] == [[1]]


def test_a_model_can_be_forced(monkeypatch):
    monkeypatch.setenv("LLM_MODELS", "a,b")
    common.force_model(None)
    assert common.models() == ["a", "b"]
    common.force_model("only-this")
    assert common.models() == ["only-this"]
