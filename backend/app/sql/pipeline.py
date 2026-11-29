"""Pipeline: question -> precheck -> pick schema -> write SQL -> guard -> run, with self-repair.

Why: one function the API and the command line both call. A failed query is sent back
to the model with the problem, at most 3 attempts. A safety violation is never repaired.
Every refusal records the layer that made it: precheck, router, llm or guard.
"""
import time

import sqlglot
from sqlglot import exp

from app.nlp.safety_precheck import check_question
from app.nlp.schema_picker import describe, named_source, pick_schema
from app.nlp.vague_check import check_vague
from app.sources.registry import SOURCES
from app.sql import guard
from app.sql.chart_type import choose_chart
from app.sql.executor import execute
from app.sql.generator import generate
from app.sql.llm import LLMError

MAX_ATTEMPTS = 3
GIVE_UP = "I couldn't answer that reliably."
ZERO_COUNT = (
    "The result is 0. Check the spelling and capitals of text filters against the hints "
    "and sample values. If 0 is correct, return the same query."
)


def empty_result():
    return {
        "action": "error", "source": None, "sql": None, "columns": [], "rows": [],
        "row_count": 0, "attempts": [], "message": "", "model": None,
        "refused_by": None, "rule": None, "chart_type": None, "x": None, "y": None,
        "timings": {"pick": 0.0, "llm": 0.0, "guard": 0.0, "execute": 0.0},
    }


def timed(timings, stage, function, *args):
    """Call the function and add its duration to the stage, even if it fails."""
    start = time.perf_counter()
    try:
        return function(*args)
    finally:
        timings[stage] += time.perf_counter() - start


def finish(result, action, message):
    result.update(action=action, message=message)
    result["timings"] = {k: round(v, 3) for k, v in result["timings"].items()}
    return result


def refuse(result, layer, message, rule=None):
    result.update(refused_by=layer, rule=rule, sql=None)
    return finish(result, "refuse", message)


def filters_on_text(sql, dialect):
    """True if a WHERE clause compares with a text value."""
    tree = sqlglot.parse_one(sql, read=dialect)
    return any(
        literal.is_string
        for where in tree.find_all(exp.Where)
        for literal in where.find_all(exp.Literal)
    )


def suspicion(sql, dialect, rows):
    """A reason to doubt a result that ran without error, or None."""
    if not rows and filters_on_text(sql, dialect):
        return "The query returned 0 rows. Check the spelling of the filtered values."
    if rows and all(value is None for row in rows for value in row):
        return "Every value in the result is NULL. Check the columns and joins."
    return None


def doubtful_zero(result, sql, dialect, rows):
    """A count of 0 after a text filter: question it once, then believe it."""
    zero = len(rows) == 1 and all(value == 0 for value in rows[0])
    asked = any(a["error"] == ZERO_COUNT for a in result["attempts"])
    last_try = len(result["attempts"]) >= MAX_ATTEMPTS - 1
    return zero and not asked and not last_try and filters_on_text(sql, dialect)


def run_sql(result, source, sql):
    """Guard and execute one proposal. Return (status, problem)."""
    timings = result["timings"]
    allowed = source.profile["tables"]
    checked = timed(timings, "guard", guard.check, sql, source.engine, allowed)
    if not checked.ok:
        return ("unsafe" if checked.is_safety_violation else "retry"), checked.reason
    result["sql"] = checked.safe_sql
    try:
        columns, rows, count = timed(timings, "execute", execute, source, checked.safe_sql)
    except Exception as error:  # any database error is something the model may fix
        return "retry", str(getattr(error, "orig", error)).strip()[:300]
    dialect = guard.DIALECTS[source.engine]
    problem = suspicion(checked.safe_sql, dialect, rows)
    if not problem and doubtful_zero(result, checked.safe_sql, dialect, rows):
        problem = ZERO_COUNT
    if problem:
        return "retry", problem
    result.update(columns=columns, rows=rows, row_count=count, **choose_chart(columns, rows))
    return "ok", None


def attempt(result, question, pick, previous):
    """One round. Return the finished result, or (sql, problem) to repair."""
    try:
        reply = timed(
            result["timings"], "llm", generate,
            question, pick.source.engine, pick.schema_text, previous,
        )
    except LLMError as error:
        result["attempts"].append({"sql": None, "error": str(error)})
        return finish(result, "error", str(error))
    result["model"] = reply.model
    data = reply.data if isinstance(reply.data, dict) else {}
    action, sql = data.get("action"), data.get("sql")
    if action == "refuse":
        return refuse(result, "llm", str(data.get("reason", "I can't do that.")))
    if action == "clarify":
        result["options"] = data.get("options", [])
        return finish(result, "clarify", str(data.get("question", "Can you be more specific?")))
    if action != "sql" or not isinstance(sql, str):
        problem = "The reply did not follow the JSON format"
        result["attempts"].append({"sql": None, "error": problem})
        return None, problem
    status, problem = run_sql(result, pick.source, sql)
    result["attempts"].append({"sql": sql, "error": problem})
    if status == "ok":
        return finish(result, "sql", str(data.get("explanation", "")))
    if status == "unsafe":
        return refuse(result, "guard", f"I won't run that: {problem}.")
    return sql, problem


def clarify_words(result, ambiguous):
    """Ask which value was meant, without calling the model."""
    options = ambiguous[0]["options"]
    result["options"] = options
    listed = ", ".join(options[:-1]) + f" or {options[-1]}"
    return finish(result, "clarify", f"Did you mean {listed}?")


def clarify_source(result, choices):
    """Several databases fit: ask which one."""
    listed = [describe(source) for source in choices]
    result["options"] = [source.name for source in choices]
    which = ", ".join(listed[:-1]) + f" or {listed[-1]}"
    return finish(result, "clarify", f"Which data do you mean: {which}?")


def answer_text(question, corrections=(), ambiguous=(), heard=None):
    """Answer a question. Always returns a result dict.

    For speech: corrections and ambiguous come from the corrector, and heard is the
    transcript before correction.
    """
    result = empty_result()
    if not question.strip():
        return finish(result, "error", "The question is empty.")
    tables = [name for source in SOURCES.values() for name in source.profile["tables"]]
    blocked = check_question(heard or question, tables) or check_question(question, tables)
    if blocked:
        return refuse(result, "precheck", *blocked)
    if ambiguous:
        return clarify_words(result, ambiguous)
    if not SOURCES:
        return finish(result, "error", "No data source is connected.")
    named, rest = named_source(question, SOURCES.values())
    vague = check_vague(rest, [named] if named else list(SOURCES.values()))
    if vague:
        result["options"] = vague[1]
        return finish(result, "clarify", vague[0])
    pick = timed(
        result["timings"], "pick", pick_schema, question, SOURCES.values(), corrections
    )
    result["timings"]["pick"] -= pick.llm_seconds  # count the routing call as llm time
    result["timings"]["llm"] += pick.llm_seconds
    result["model"] = pick.model
    if pick.unsafe:
        return refuse(result, "router", "I can't help with that request.")
    if pick.choices:
        return clarify_source(result, pick.choices)
    if pick.source is None:
        return finish(result, "error", "None of the connected sources seems to hold that.")
    result["source"] = pick.source.name
    question = rest if named else question  # "in <source name>" is not a filter
    previous = None
    for _ in range(MAX_ATTEMPTS):
        outcome = attempt(result, question, pick, previous)
        if isinstance(outcome, dict):
            return outcome
        previous = outcome
    result.update(sql=None)
    return finish(result, "error", GIVE_UP)
