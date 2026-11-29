"""Pipeline: question -> precheck -> pick schema -> write SQL -> guard -> run, with self-repair.

Why: one function the API and the command line both call. A failed query is sent back
to the model with the problem, at most 3 attempts. A safety violation is never repaired.
Every refusal records the layer that made it: precheck, router, llm or guard.
"""
import re
import time

import sqlglot
from sqlglot import exp

from app.nlp.corrector import current_dictionary
from app.nlp.entities import counted_entity, missing_noun, near_tables
from app.nlp.names import spelling_key, stored_spelling
from app.nlp.safety_precheck import check_question
from app.nlp.schema_picker import (describe, name_words, named_source, pick_in, pick_schema,
                                   singular, tokens)
from app.nlp.vague_check import check_vague
from app.session.followup import previous_tables
from app.sources.registry import SOURCES
from app.sql import cache, guard
from app.sql.chart_type import choose_chart
from app.sql.dates import spoken_period
from app.sql.executor import execute
from app.sql.generator import NO_QUESTIONS, generate
from app.sql.llm import LLMError, Reply
from app.sql.spoken import mentions_workings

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
        "options": [], "clarify_kind": None, "follow_up": False, "period": None,
        "question_used": None, "cached": False, "assumption": "",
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


def assume(result, sentence):
    """Remember an assumption, to be said with the answer."""
    if sentence and sentence not in result["assumption"]:
        result["assumption"] = f"{result['assumption']} {sentence}".strip()


def recount(result, question, source, sql):
    """The (table, column) that should have been counted once each, or None."""
    wanted = counted_entity(question, source.profile)
    if not wanted:
        return None
    if wanted[1].lower() in sql.lower():
        entity = singular(name_words(wanted[0])[-1])
        assume(result, f"I counted each {entity} once, by {' '.join(name_words(wanted[1]))}.")
        return None
    return wanted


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


def run_sql(result, source, sql, question):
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
    wanted = None if problem else recount(result, question, source, checked.safe_sql)
    if wanted and len(result["attempts"]) < MAX_ATTEMPTS - 1:
        problem = f"Count each real {wanted[0]} once: COUNT(DISTINCT {wanted[0]}.{wanted[1]})."
    if problem:
        return "retry", problem
    result.update(columns=columns, rows=rows, row_count=count, **choose_chart(columns, rows))
    return "ok", None


def cache_keys(question, pick, context):
    """(key with the previous SQL, key without it)."""
    source = (pick.source.id, pick.source.profile.get("fingerprint"), cache.normalise(question))
    return source + (context["sql"] if context else "",), source + ("",)


def remembered(question, pick, context, follow_up):
    """A cached reply. A standalone question does not depend on the previous query."""
    with_previous, alone = cache_keys(question, pick, context)
    found = cache.get(with_previous)
    if found is None and not follow_up:
        found = cache.get(alone)
    return found


def remember(question, pick, context, follow_up, reply):
    with_previous, alone = cache_keys(question, pick, context)
    depends = follow_up or (bool(context) and reply.data.get("edit_of_previous") is True)
    cache.put(with_previous if depends else alone, reply)


def attempt(result, question, pick, previous, context=None, follow_up=False):
    """One round. Return the finished result, or (sql, problem) to repair."""
    reply = None if previous else remembered(question, pick, context, follow_up)
    if reply:
        result["cached"] = True
        return handle(result, question, pick, context, reply)
    arguments = [question, pick.source.engine, pick.schema_text, previous]
    if context:
        arguments.append(context)
    try:
        reply = timed(result["timings"], "llm", generate, *arguments)
    except LLMError as error:
        result["attempts"].append({"sql": None, "error": str(error)})
        return finish(result, "error", str(error))
    outcome = handle(result, question, pick, context, reply)
    if isinstance(outcome, dict) and outcome["action"] in ("sql", "clarify", "refuse"):
        remember(question, pick, context, follow_up, Reply(reply.data, reply.model, 0.0))
    return outcome


def merge_spellings(options, question, profile):
    """Offer each value once, spelled as the database has it."""
    near = near_tables([singular(w) for w in tokens(question)], profile)
    fits = lambda column: column.rsplit(".", 1)[0] in near  # noqa: E731
    merged = {}
    for option in options:
        key = spelling_key(option)
        if key not in merged:
            merged[key] = stored_spelling(option, profile.get("counts", {}), fits) or option
    return list(merged.values())


def handle(result, question, pick, context, reply):
    """Act on what the model proposed."""
    result["model"] = reply.model
    data = reply.data if isinstance(reply.data, dict) else {}
    action, sql = data.get("action"), data.get("sql")
    if action == "refuse":
        return refuse(result, "llm", str(data.get("reason", "I can't do that.")))
    if action == "clarify" and question.endswith(NO_QUESTIONS):
        options = data.get("options")
        first = f" Use: {options[0]}." if isinstance(options, list) and options else ""
        problem = f"You may not ask a question.{first} Write the SQL."
        result["attempts"].append({"sql": None, "error": problem})
        return None, problem
    if action == "clarify":
        options = data.get("options")
        options = [str(o) for o in options] if isinstance(options, list) else []
        merged = merge_spellings(options, question, pick.source.profile)
        if len(options) > 1 and len(merged) == 1:  # one value, however it was spelled
            problem = f"Do not ask: those are one value. Use '{merged[0]}' exactly."
            result["attempts"].append({"sql": None, "error": problem})
            return None, problem
        result["options"] = merged
        result["clarify_kind"] = "detail"
        return finish(result, "clarify", str(data.get("question", "Can you be more specific?")))
    if action != "sql" or not isinstance(sql, str):
        problem = "The reply did not follow the JSON format"
        result["attempts"].append({"sql": None, "error": problem})
        return None, problem
    status, problem = run_sql(result, pick.source, sql, question)
    result["attempts"].append({"sql": sql, "error": problem})
    if status == "ok":
        result["follow_up"] = bool(context) and data.get("edit_of_previous") is True
        result["period"] = spoken_period(question, result["sql"], pick.source.profile)
        assumed = data.get("assumption")
        if (isinstance(assumed, str) and re.fullmatch(r"I [\w ,'\-]{3,100}\.?", assumed)
                and not mentions_workings(assumed)):
            assume(result, assumed.rstrip(".") + ".")
        explanation = f"{data.get('explanation', '')} {result['assumption']}".strip()
        return finish(result, "sql", explanation)
    if status == "unsafe":
        message = problem if problem == guard.PERSONAL_DATA else f"I won't run that: {problem}."
        return refuse(result, "guard", message)
    return sql, problem


def clarify_words(result, ambiguous):
    """Ask which value was meant, without calling the model."""
    options = ambiguous[0]["options"]
    result.update(options=options, clarify_kind="value")
    listed = ", ".join(options[:-1]) + f" or {options[-1]}"
    return finish(result, "clarify", f"Did you mean {listed}?")


def clarify_source(result, choices):
    """Several databases fit: ask which one."""
    listed = [describe(source) for source in choices]
    result.update(options=[source.name for source in choices], clarify_kind="source")
    which = ", ".join(listed[:-1]) + f" or {listed[-1]}"
    return finish(result, "clarify", f"Which data do you mean: {which}?")


def clarify_metric(result, vague):
    """Ranked by what: ask, offering only what the chosen source has."""
    result.update(options=vague[1], clarify_kind="metric")
    return finish(result, "clarify", vague[0])


def choose(result, question, rest, corrections, source, previous, follow_up):
    """The source and tables: forced or named, otherwise routed."""
    if source is None:
        return timed(result["timings"], "pick", pick_schema, question, SOURCES.values(),
                     corrections)
    same = previous is not None and previous["source"] == source.name
    keep = previous_tables(previous, source) if same and follow_up else []
    return timed(result["timings"], "pick", pick_in, source, rest, corrections, keep)


def settle_words(question, ambiguous, result):
    """No more questions allowed: take the closest value and say so."""
    for item in ambiguous:
        key = item["options"][0]
        entry = current_dictionary().entries.get(key)
        value = entry[0] if entry else key
        question = re.sub(rf"(?<!\w){re.escape(item['heard'])}(?!\w)", lambda _: value,
                          question, flags=re.IGNORECASE)
        assume(result, f"I read {item['heard']} as {value.replace('_', ' ')}.")
    return question


def without_noun(result, question, pick, named):
    """The chosen database lacks the thing asked about: move, ask or say so.

    Return (pick, None) to carry on, or (None, finished result).
    """
    missing = missing_noun(question, pick.source, list(SOURCES.values()))
    if not missing:
        return pick, None
    word, holders = missing
    if named:
        have = " and ".join(s.name for s in holders)
        message = f"{pick.source.name} has no data about {word}s. {have} does."
        result["source"] = pick.source.name
        return None, finish(result, "error", message)
    if len(holders) > 1:
        return None, clarify_source(result, holders)
    return pick_in(holders[0], question), None


def answer_text(question, corrections=(), ambiguous=(), heard=None, source=None,
                previous=None, follow_up=False, limited=False, assumed=()):
    """Answer a question. Always returns a result dict.

    For speech: corrections and ambiguous come from the corrector, and heard is the
    transcript before correction. For conversations: source is already decided,
    previous is the last turn that ran a query, follow_up says we are continuing it,
    limited says the user has already been asked once, and assumed are the choices
    made for them.
    """
    result = empty_result()
    result["question_used"] = question
    for sentence in assumed:
        assume(result, sentence)
    if not question.strip():
        return finish(result, "error", "The question is empty.")
    tables = [name for s in SOURCES.values() for name in s.profile["tables"]]
    blocked = check_question(heard or question, tables) or check_question(question, tables)
    if blocked:
        return refuse(result, "precheck", *blocked)
    if ambiguous and not limited:
        return clarify_words(result, ambiguous)
    if ambiguous:
        question = settle_words(question, ambiguous, result)
        result["question_used"] = question
    if not SOURCES:
        return finish(result, "error", "No data source is connected.")
    named, rest = named_source(question, SOURCES.values())
    pick = choose(result, question, rest, corrections, source or named, previous, follow_up)
    result["timings"]["pick"] -= pick.llm_seconds  # count the routing call as llm time
    result["timings"]["llm"] += pick.llm_seconds
    result["model"] = pick.model
    if pick.unsafe:
        return refuse(result, "router", "I can't help with that request.")
    if pick.choices:
        return clarify_source(result, pick.choices)
    if pick.source is None:
        return finish(result, "error", "None of the connected sources seems to hold that.")
    pick, finished = without_noun(result, rest, pick, named)
    if finished:
        return finished
    result.update(source=pick.source.name, question_used=rest)  # "in <name>" is not a filter
    context = previous if previous and previous["source"] == pick.source.name else None
    vague = None if follow_up and context else check_vague(rest, [pick.source])
    if vague and not limited:
        return clarify_metric(result, vague)
    asked = rest
    if vague:
        asked = f"{rest.rstrip(' ?.!')} by {vague[1][0]}"
        result["question_used"] = asked
        assume(result, f"I ranked by {vague[1][0]}.")
    if limited:
        asked += NO_QUESTIONS
    repair = None
    for _ in range(MAX_ATTEMPTS):
        outcome = attempt(result, asked, pick, repair, context, follow_up)
        if isinstance(outcome, dict):
            return outcome
        repair = outcome
    result.update(sql=None)
    return finish(result, "error", GIVE_UP)
