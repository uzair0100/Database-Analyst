"""Whisper hint list, built from whatever sources are registered.

Why: Whisper guesses unusual words better when it has seen them. The words come from
table names, column names and frequent values in the profiles, never typed by hand.
"""
import re
from itertools import zip_longest

from app.nlp.schema_picker import name_words
from app.sources.registry import SOURCES

MAX_TERMS = 40
MAX_CHARS = 600  # about 150 tokens
VALUES_PER_COLUMN = 3
# general English column words that usually hold names
NAME_HINTS = {"name", "title", "city", "country", "category", "genre", "type", "state", "brand"}

cache = {}


def is_name_like(values):
    """Mostly words, not codes or numbers."""
    if len(values) < 3:
        return False
    words = [v for v in values if re.fullmatch(r"[^\W\d]{2,}(?:[ _'&.\-]+[^\W\d]*)*", v)]
    return len(words) >= 0.8 * len(values) and sum(map(len, words)) >= 4 * len(words)


def schema_terms(profile):
    """Table names first, then column names (id columns say nothing aloud)."""
    terms = [" ".join(name_words(table)) for table in profile["tables"]]
    for info in profile["tables"].values():
        for column in info["columns"]:
            words = name_words(column["name"])
            if words and words[-1] != "id":
                terms.append(" ".join(words))
    return terms


def value_terms(profile):
    """The most frequent values of each name-like column, name-like names first."""
    columns = [
        (column, list(counts))  # stored most frequent first
        for column, counts in profile.get("counts", {}).items()
        if is_name_like(list(counts))
    ]
    columns.sort(key=lambda c: not NAME_HINTS & set(name_words(c[0].split(".")[-1])))
    tops = [values[:VALUES_PER_COLUMN] for _, values in columns]
    return [v.replace("_", " ") for group in zip_longest(*tops) for v in group if v]


def interleave(lists):
    """One from each list in turn, so every source gets a share."""
    return [term for group in zip_longest(*lists) for term in group if term]


def build_hints(profiles):
    """At most 40 different terms: values and schema words take turns."""
    values = interleave([value_terms(p) for p in profiles])
    names = interleave([schema_terms(p) for p in profiles])
    chosen, seen, length = [], set(), 0
    for term in interleave([values, names]):
        if term.lower() in seen or length + len(term) + 2 > MAX_CHARS:
            continue
        chosen.append(term)
        seen.add(term.lower())
        length += len(term) + 2
        if len(chosen) == MAX_TERMS:
            break
    return chosen


def hint_prompt():
    """The prompt string for the current sources; rebuilt when they change."""
    key = tuple((s.id, s.profile.get("fingerprint")) for s in SOURCES.values())
    if cache.get("key") != key:
        names = [f"in {s.name}" for s in SOURCES.values()]  # how a database is chosen
        terms = names + build_hints([s.profile for s in SOURCES.values()])
        cache.update(key=key, text=", ".join(terms[:MAX_TERMS]))
    return cache["text"]
