"""Entity words: the things a question names, and which database has them.

Why: a stored value ("cassia", a town) must not outweigh a word that names a table
("tracks"), and a database without invoices must never be asked to count them.
Everything is read from table and column names, so it works on any database.
"""
import re

from app.nlp.schema_picker import (STOPWORDS, name_words, neighbours, repeating_ids, singular,
                                   tokens)

# words found in so many schemas that they name nothing
GENERIC = {"name", "id", "date", "type", "total", "value", "number", "count", "data", "info",
           "detail", "translation", "different", "unique", "distinct", "there"}
# the words that follow these name what is being counted or listed
TRIGGER = re.compile(r"\b(?:how many|number of|count of|count|list|top|total)\b((?: [a-z0-9]+){1,4})")
RELEVANT_HOPS = 2  # a track's artist is two joins away


def content(words):
    return [w for w in words if w not in GENERIC and w not in STOPWORDS and not w.isdigit()]


def table_words(profile):
    return {w for table in profile.get("tables", {}) for w in name_words(table)} - GENERIC


def all_words(profile):
    columns = {w for info in profile.get("tables", {}).values()
               for c in info.get("columns", []) for w in name_words(c["name"])}
    return table_words(profile) | (columns - GENERIC)


def owner(question, sources):
    """The one source whose table names the question uses, or None.

    Words must match exactly (plurals aside): a surname "Eller" is not a "seller".
    """
    sources, votes = list(sources), set()
    words = content([singular(w) for w in tokens(question)])
    for word in words:
        holders = [s.id for s in sources if word in table_words(s.profile)]
        if len(holders) == 1:
            votes.add(holders[0])
    if len(votes) != 1:
        return None
    return next(s for s in sources if s.id in votes)


def counted_words(question):
    """'How many invoices were billed...' -> ['invoice', 'billed']."""
    match = TRIGGER.search(" ".join(tokens(question)))
    return content([singular(w) for w in match.group(1).split()]) if match else []


def missing_noun(question, source, sources):
    """(word, sources that have it) if the thing asked about is in another database only."""
    words = counted_words(question)
    if not words or set(words) & all_words(source.profile):
        return None
    for word in words:
        holders = [s for s in sources if s is not source and word in all_words(s.profile)]
        if holders:
            return word, holders
    return None


def near_tables(words, profile):
    """Tables named by the words, and those within two joins. Empty if none is named."""
    tables = profile.get("tables", {})
    found = {t for t in tables if set(name_words(t)) & (set(words) - GENERIC)}
    for _ in range(RELEVANT_HOPS):
        found |= {n for t in found for group in neighbours(t, tables) for n in group}
    return found


def counted_entity(question, profile):
    """(table, column) if the question counts people or things that have a repeating id."""
    match = re.search(r"\b(?:how many|number of|count of)(?: different| unique| distinct)?"
                      r"((?: [a-z]+){1,2})", " ".join(tokens(question)))
    if not match:
        return None
    asked = {singular(w) for w in match.group(1).split()}
    tables = profile["tables"]
    for table, info in tables.items():
        if not set(name_words(table)) & asked:
            continue
        columns = repeating_ids(info)
        if columns and links_are_unique(table, tables):
            return table, columns[0]
    return None


def links_are_unique(parent, tables):
    """True if some table links to this one with a value that is new on every row."""
    for info in tables.values():
        columns = {c["name"]: c for c in info["columns"]}
        for key in info["foreign_keys"]:
            distinct, filled = columns[key["column"]].get("distinct", (0, 0))
            if key["table"] == parent and filled and distinct == filled:
                return True
    return False
