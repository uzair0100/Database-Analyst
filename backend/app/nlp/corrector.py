"""Corrector: fixes misheard database words before any SQL is written.

Why: speech recognition often misspells names it does not know. Each unusual phrase is
compared with the profiled values by spelling and by sound. A clear winner replaces
it; two close candidates become a question to the user. Nothing is specific to a
database.
"""
import re

import jellyfish
from rapidfuzz import fuzz, process

from app.config import setting
from app.nlp.common_words import COMMON_WORDS
from app.nlp.schema_picker import long_tail_values, name_words, normalize, singular
from app.sources.registry import SOURCES

MAX_PHRASE = 3
MIN_LENGTH = 4  # shorter phrases match too many things by chance
RARE = 50  # a rival this many times rarer than another is taken for a typo in the data
SOURCE_SCORE = 64  # a database name is expected there, so a looser match is enough
# "... in <up to 3 words>" at the very end of the question
SOURCE_TAIL = re.compile(
    r"\b(?:in|from)\s+(?:the\s+)?((?:[^\W_]+[ \-]){0,2}[^\W_]+)(?:\s+(?:data|database))?[\s.?!]*$",
    re.IGNORECASE,
)
WORD = re.compile(r"[^\W_]+(?:'[^\W_]+)?")

cache = {}


def thresholds():
    """AUTO, ASK and MARGIN from .env."""
    return tuple(
        float(setting(name, default))
        for name, default in (("AUTO", 88), ("ASK", 75), ("MARGIN", 6))
    )


def clean(text):
    """Lowercase, no accents, no punctuation."""
    return " ".join(re.findall(r"[a-z0-9]+", normalize(text)))


def sound(phrase):
    """Metaphone code of each word, joined."""
    return "".join(jellyfish.metaphone(word) for word in phrase.split())


class Dictionary:
    """The values of all sources, normalised once, plus schema words to leave alone."""

    def __init__(self, profiles):
        self.entries = {}  # normalised value -> (value as stored, "table.column")
        self.schema_words = set()
        self.counts = {}  # normalised value -> how many rows hold it
        long_tail, ordinary = set(), set()
        for profile in profiles:
            for value, columns in profile.get("values", {}).items():
                key = clean(value)
                if key and not key.replace(" ", "").isdigit():
                    self.entries.setdefault(key, (value, columns[0]))
            rare_columns = long_tail_values(profile)
            for value in profile.get("values", {}):
                (long_tail if value in rare_columns else ordinary).add(clean(value))
            for counts in profile.get("counts", {}).values():
                for value, number in counts.items():
                    key = clean(value)
                    self.counts[key] = self.counts.get(key, 0) + number
            for table, info in profile.get("tables", {}).items():
                for name in [table] + [c["name"] for c in info["columns"]]:
                    self.schema_words.update(name_words(name))
        for name in SOURCES:  # "in <source name>" must not be "corrected"
            self.schema_words.update(name_words(name))
        self.strict = long_tail - ordinary  # only in very large columns
        self.keys = list(self.entries)
        self.sounds = [sound(key) for key in self.keys]

    def is_common(self, word):
        known = COMMON_WORDS | self.schema_words
        return word.isdigit() or word in known or singular(word) in known


def current_dictionary():
    """Rebuilt only when the sources change."""
    key = tuple((s.id, s.profile.get("fingerprint")) for s in SOURCES.values())
    if cache.get("key") != key:
        cache.update(key=key, value=Dictionary([s.profile for s in SOURCES.values()]))
    return cache["value"]


def score_phrase(phrase, dictionary, ask):
    """[(score, key)] best first. final = half spelling + half sound."""
    # a final score of `ask` needs at least this spelling score even with perfect sound
    cutoff = max(0, 2 * ask - 100)
    matches = process.extract(
        phrase, dictionary.keys, scorer=fuzz.ratio, score_cutoff=cutoff, limit=100
    )
    code = sound(phrase)
    scored = [
        (0.5 * spelling + 0.5 * fuzz.ratio(code, dictionary.sounds[index]), key)
        for key, spelling, index in matches
    ]
    return sorted(scored, key=lambda item: (-item[0], item[1]))


def drop_rare(scored, dictionary, margin):
    """Among close candidates, forget those far rarer than the most common one."""
    close = [key for score, key in scored if scored[0][0] - score < margin]
    most = max(dictionary.counts.get(key, 1) for key in close)
    rare = {key for key in close if dictionary.counts.get(key, 1) * RARE <= most}
    return [item for item in scored if item[1] not in rare]


def exact_spans(words, dictionary):
    """Word positions already spelled exactly like a value: leave them alone."""
    taken = set()
    for size in range(len(words), 0, -1):
        for start in range(len(words) - size + 1):
            if " ".join(words[start:start + size]) in dictionary.entries:
                taken.update(range(start, start + size))
    return taken


def candidates(words, dictionary):
    """Phrases of 1-3 words worth checking, as (start, end, phrase)."""
    taken = exact_spans(words, dictionary)
    for size in range(1, MAX_PHRASE + 1):
        for start in range(len(words) - size + 1):
            span = range(start, start + size)
            part = words[start:start + size]
            if taken & set(span) or "" in part or all(dictionary.is_common(w) for w in part):
                continue
            phrase = " ".join(part)
            if len(phrase) >= MIN_LENGTH:
                yield start, start + size, phrase


def find_matches(words, dictionary, ask, auto, margin):
    """Every phrase whose best value reaches ASK."""
    found = []
    for start, end, phrase in candidates(words, dictionary):
        scored = [
            (score, key) for score, key in score_phrase(phrase, dictionary, ask)
            if score >= auto or key not in dictionary.strict
        ]
        if scored and scored[0][0] >= ask:
            scored = drop_rare(scored, dictionary, margin)
            found.append({"start": start, "end": end, "scored": scored})
    return found


def adds_nothing(match, others):
    """True if a shorter phrase inside this one matches the same value at least as well."""
    score, key = match["scored"][0]
    return any(
        match["start"] <= o["start"] and o["end"] <= match["end"]
        and o["end"] - o["start"] < match["end"] - match["start"]
        and o["scored"][0][1] == key and o["scored"][0][0] >= score
        for o in others
    )


def decide(match, auto, margin):
    """'replace', 'ambiguous' or None (leave it)."""
    scored = match["scored"]
    best = scored[0][0]
    second = scored[1][0] if len(scored) > 1 else 0
    if best - second < margin:
        return "ambiguous"
    return "replace" if best >= auto else None


def choose(matches, auto, margin):
    """Longest phrases first; two chosen phrases never share a word."""
    useful = [m for m in matches if not adds_nothing(m, matches)]
    useful.sort(key=lambda m: (-(m["end"] - m["start"]), -m["scored"][0][0], m["start"]))
    used, chosen = set(), []
    for match in useful:
        span = set(range(match["start"], match["end"]))
        action = decide(match, auto, margin)
        if action and not span & used:
            used |= span
            chosen.append((match, action))
    return sorted(chosen, key=lambda item: item[0]["start"])


def stored_spellings(transcript, spans, words, dictionary):
    """Edits where a value was heard right but written with other capitals or accents.

    Databases usually compare text exactly, and Whisper capitalises names. These are
    not listed as corrections: the words are the same.
    """
    used, edits = set(), []
    for size in range(len(words), 0, -1):
        for start in range(len(words) - size + 1):
            span = set(range(start, start + size))
            part = words[start:start + size]
            entry = dictionary.entries.get(" ".join(part))
            if not entry or span & used or all(dictionary.is_common(w) for w in part):
                continue
            used |= span
            begin, stop = spans[start].start(), spans[start + size - 1].end()
            heard, value = transcript[begin:stop], entry[0]
            if heard != value and normalize(heard) == normalize(value):
                edits.append((begin, stop, value))
    return edits


def source_name_edit(transcript, dictionary, names):
    """Whisper may not know a source's name: a near miss after "in" is replaced by it.

    Returns (begin, end, name, heard, score) or None. A single ordinary word ("in the
    last") or a stored value ("in Lisbon") is never taken for a database name.
    """
    match = SOURCE_TAIL.search(transcript)
    if not match:
        return None
    heard = match.group(1)
    words = clean(heard).split()
    joined = "".join(words)
    if not words or " ".join(words) in dictionary.entries:
        return None
    if len(words) == 1 and dictionary.is_common(words[0]):
        return None
    best = max(
        (
            (0.5 * fuzz.ratio(joined, clean(name).replace(" ", ""))
             + 0.5 * fuzz.ratio(sound(joined), sound(clean(name).replace(" ", ""))), name)
            for name in names
        ),
        default=(0, None),
    )
    if best[0] < SOURCE_SCORE or normalize(heard) == normalize(best[1]):  # already right
        return None
    return match.start(1), match.end(1), best[1], heard, round(best[0], 1)


def correct(transcript, dictionary=None, source_names=None):
    """Return {corrected_text, corrections, ambiguous}."""
    dictionary = dictionary or current_dictionary()
    names = list(SOURCES) if source_names is None else source_names
    auto, ask, margin = thresholds()
    spans = list(WORD.finditer(transcript))
    words = [clean(m.group()).replace(" ", "") for m in spans]
    corrections, ambiguous, edits = [], [], []
    named = source_name_edit(transcript, dictionary, names)
    if named:
        begin, stop, name, heard, score = named
        corrections.append({
            "heard": heard, "corrected": name, "value": name,
            "table_column": "database name", "score": score,
        })
        edits.append((begin, stop, name))
        # the name's words are settled: nothing else may correct them
        words = [w if span.end() <= begin else "" for w, span in zip(words, spans)]
    for match, action in choose(find_matches(words, dictionary, ask, auto, margin), auto, margin):
        begin, stop = spans[match["start"]].start(), spans[match["end"] - 1].end()
        heard = transcript[begin:stop]
        best, key = match["scored"][0]
        if action == "ambiguous":
            close = [k for score, k in match["scored"] if best - score < margin][:3]
            if len(close) > 1:
                ambiguous.append({"heard": heard, "options": close})
            continue
        value, column = dictionary.entries[key]
        corrections.append({
            "heard": heard, "corrected": key, "value": value,
            "table_column": column, "score": round(best, 1),
        })
        edits.append((begin, stop, key))
    edits += stored_spellings(transcript, spans, words, dictionary)
    text = transcript
    for begin, stop, replacement in sorted(edits, reverse=True):
        text = text[:begin] + replacement + text[stop:]
    return {"corrected_text": text, "corrections": corrections, "ambiguous": ambiguous}
