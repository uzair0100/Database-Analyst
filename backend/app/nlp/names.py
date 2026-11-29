"""Partial names: "Paralamas do Sucesso" means "Os Paralamas Do Sucesso".

Why: people leave out leading articles and say part of a long name, but databases
compare text exactly, so the full stored value has to be found.
"""
import re
import unicodedata

from app.nlp.common_words import COMMON_WORDS

ARTICLES = {"os", "the", "a", "o", "as", "los", "la", "le"}
# a phrase that starts or ends on one of these was cut in the wrong place
JOINERS = ARTICLES | {"de", "do", "da", "dos", "das", "of", "and", "in", "on", "for", "to", "e"}
MIN_SINGLE_WORD = 8  # a shorter single word is too often just a word
MIN_ALIAS = 4
MAX_MATCHES = 3


def without_article(key):
    """'os paralamas do sucesso' -> 'paralamas do sucesso', or None."""
    first, _, rest = key.partition(" ")
    if first in ARTICLES and len(rest) >= MIN_ALIAS and not set(rest.split()) <= COMMON_WORDS:
        return rest
    return None


def spelling_key(text):
    """No accents, capitals, punctuation or trailing "(note)": what makes two spellings one."""
    text = re.sub(r"\s*\([^)]*\)\s*$", "", str(text))
    plain = unicodedata.normalize("NFKD", text.lower())
    plain = "".join(c for c in plain if not unicodedata.combining(c))
    return " ".join(re.findall(r"[a-z0-9]+", plain))


def stored_spelling(text, counts, fits=lambda column: True):
    """The stored form with the most rows in one column, preferring columns that fit.

    counts is the profile's {"table.column": {value: rows}}. Returns None if not stored.
    """
    wanted = spelling_key(text)
    found = [
        (fits(column), rows, value)
        for column, values in counts.items()
        for value, rows in values.items() if spelling_key(value) == wanted
    ]
    return max(found)[2] if found else None


def worth_searching(phrase):
    """Several words, or one long unusual word."""
    words = phrase.split()
    if words[0] in JOINERS or words[-1] in JOINERS:
        return False
    if all(w in COMMON_WORDS or w.isdigit() for w in words):
        return False
    return len(words) > 1 or len(phrase) >= MIN_SINGLE_WORD


def containing(phrase, keys):
    """Values that start with or contain the phrase as whole words. Starts come first."""
    if not worth_searching(phrase):
        return []
    pattern = re.compile(rf"(?<![a-z0-9]){re.escape(phrase)}(?![a-z0-9])")
    found = [key for key in keys if phrase in key and key != phrase and pattern.search(key)]
    starts = [k for k in found if k.startswith(phrase) or without_article(k) == phrase]
    return starts or found
