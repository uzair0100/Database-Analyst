"""Follow-ups: does this question continue the previous one, and on which source?

Why: "same for last year" names no table at all, so routing it like a new question
would lose the database. It stays where the previous question was answered, unless the
user names another one or its words only exist in another.
"""
import re

import sqlglot
from sqlglot import exp

from app.nlp.entities import owner
from app.nlp.schema_picker import LOW_SCORE, named_source, score_tables, total_score
from app.sql.guard import DIALECTS

MARKERS = re.compile(
    r"^(?:and|now|only|just|also|then|but|same|by|for|in|with|without|excluding|"
    r"what about|how about|break)\b|\b(?:instead|same|it|them|those)\b",
    re.IGNORECASE,
)


def is_follow_up(question):
    return bool(MARKERS.search(question.strip()))


def matches(question, source):
    scores, hits = score_tables(question, source.profile)
    return total_score(scores), hits


def stay_on(question, previous, sources):
    """The previous source if the follow-up belongs to it, else None (route as new)."""
    here = next((s for s in sources.values() if s.name == previous["source"]), None)
    if here is None:
        return None
    named, _ = named_source(question, sources.values())
    if named:
        return here if named is here else None
    owned = owner(question, sources.values())
    if owned is not None and owned is not here:
        return None
    total, hits = matches(question, here)
    if total > 0 or hits:
        return here
    for other in sources.values():
        if other is not here:
            total, hits = matches(question, other)
            if total >= LOW_SCORE or hits:
                return None
    return here


def previous_tables(previous, source):
    """The tables of the previous query: the follow-up needs them again."""
    try:
        tree = sqlglot.parse_one(previous["sql"], read=DIALECTS[source.engine])
    except sqlglot.errors.SqlglotError:
        return []
    known = {name.lower(): name for name in source.profile["tables"]}
    names = [known.get(table.name.lower()) for table in tree.find_all(exp.Table)]
    return list(dict.fromkeys(name for name in names if name))
