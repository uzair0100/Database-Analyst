"""Vague ranking check: "top customers" without saying by what must always be asked.

Why: the model sometimes guesses a measure and sometimes asks. This rule makes the
behaviour the same every time. The options come from the profiled columns.
"""
import re

from rapidfuzz import fuzz

from app.nlp.schema_picker import name_words, neighbours, singular, tokens

RANKING = ("top", "best", "biggest", "most important", "leading")
METRIC_WORDS = {
    "revenue", "sale", "order", "count", "amount", "price", "spent", "quantity", "rating",
    "total", "value", "money", "spend", "spending", "selling", "sold", "number",
}
NOT_ENTITIES = {"name", "translation", "type", "info", "data", "detail"}
NOT_MEASURES = {"id", "code", "zip", "prefix", "lat", "lng", "latitude", "longitude", "length",
                "sequential", "phone", "postal"}
TYPO_SCORE = 80  # column names are often misspelled by a letter or two
MONEY = {"price", "total", "amount", "value", "revenue", "sale", "payment", "cost"}
NUMBER_TYPES = ("INT", "NUM", "DEC", "REAL", "DOUBLE", "FLOAT")
MAX_OPTIONS = 4


def entity_after_ranking(question):
    """The 1-2 words after a ranking word, e.g. 'top 5 customers' -> {'customer'}."""
    text = " ".join(tokens(question))
    match = re.search(rf"\b(?:{'|'.join(RANKING)})\b(?: \d+)?((?: [a-z]+){{1,2}})", text)
    return {singular(word) for word in match.group(1).split()} if match else set()


def has_metric(question):
    """A measure word, or 'by something', says what to rank by."""
    words = [singular(w) for w in tokens(question)]
    return bool(METRIC_WORDS & set(words)) or "by" in words


def is_not_a_measure(word):
    """In the list, or a slightly misspelled form of a longer word in it."""
    return word in NOT_MEASURES or any(
        len(known) >= 6 and fuzz.ratio(word, known) >= TYPO_SCORE for known in NOT_MEASURES
    )


def measure_columns(info):
    """Numeric columns that can be added up or compared."""
    keys = set(info["primary_key"]) | {k["column"] for k in info["foreign_keys"]}
    return [
        c["name"] for c in info["columns"]
        if c["name"] not in keys
        and any(t in c["type"].upper() for t in NUMBER_TYPES)
        and not any(is_not_a_measure(word) for word in name_words(c["name"]))
    ]


def options_for(table, tables):
    """Money columns first, then counts of linked rows, then other numbers."""
    children = sorted(neighbours(table, tables)[1])
    money, other = [], []
    for name in [table] + children:
        for column in measure_columns(tables[name]):
            words = name_words(column)
            label = " ".join(words)
            if words == ["total"]:  # "total" alone says nothing aloud
                money.append(f"total {' '.join(name_words(name))} amount")
            elif MONEY & set(words):
                money.append(label if words[0] == "total" else f"total {label}")
            elif name == table:
                other.append(label)
    counts = [f"number of {' '.join(name_words(child))}s" for child in children]
    return money + counts + other


def matching_table(entity, tables):
    """The table named after the entity, preferring the shortest exact name."""
    matches = [t for t in tables if entity & (set(name_words(t)) - NOT_ENTITIES)]
    matches.sort(key=lambda t: (not set(name_words(t)) <= entity, len(name_words(t)), t))
    return matches[0] if matches else None


def check_vague(question, sources):
    """Return (question to ask, options), or None if the question is clear enough."""
    entity = entity_after_ranking(question)
    if not entity or has_metric(question):
        return None
    options = []
    for source in sources:
        tables = source.profile["tables"]
        table = matching_table(entity, tables)
        if table:
            options += [o for o in options_for(table, tables) if o not in options]
    if not options:
        return None
    options = options[:MAX_OPTIONS]
    listed = ", ".join(options[:-1]) + f" or {options[-1]}" if len(options) > 1 else options[0]
    return f"Ranked by what: {listed}?", options
