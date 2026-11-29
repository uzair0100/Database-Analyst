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
from app.nlp.entities import near_tables
from app.nlp.names import containing, without_article
from app.nlp.schema_picker import long_tail_values, name_words, normalize, singular
from app.sources.registry import SOURCES

MAX_PHRASE = 3
MAX_NAME = 4  # words of a partial name
MIN_LENGTH = 4  # shorter phrases match too many things by chance
RARE = 50  # a rival this many times rarer than another is taken for a typo in the data
SOURCE_SCORE = 64  # a database name is expected there, so a looser match is enough
# a longer name that repeats an exact word may score lower, if it clearly leads
ANCHORED_SCORE, ANCHORED_LEAD = 68, 10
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
        self.places = {}  # normalised value -> {(profile number, table)}
        self.aliases = set()  # keys that are a value without its leading article
        self.profiles = list(profiles)
        long_tail, ordinary = set(), set()
        for number, profile in enumerate(self.profiles):
            for value, columns in profile.get("values", {}).items():
                key = clean(value)
                if key and not key.replace(" ", "").isdigit():
                    self.entries.setdefault(key, (value, columns[0]))
                    self.places.setdefault(key, set()).update(
                        (number, column.rsplit(".", 1)[0]) for column in columns
                    )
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
        for key in list(self.entries):
            alias = without_article(key)
            if alias and alias not in self.entries:
                self.entries[alias] = self.entries[key]
                self.places[alias] = self.places[key]
                self.aliases.add(alias)
        self.keys = list(self.entries)
        self.sounds = [sound(key) for key in self.keys]

    def relevant_to(self, words):
        """Keys stored near a table the words name, or None if they name none."""
        near = [near_tables(words, profile) for profile in self.profiles]
        if not any(near):
            return None
        return {key for key, places in self.places.items()
                if any(table in near[number] for number, table in places)}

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


def find_matches(words, dictionary, ask, auto, margin, relevant=None):
    """Every phrase whose best value reaches ASK, among values that fit the question."""
    found = []
    for start, end, phrase in candidates(words, dictionary):
        scored = [
            (score, key) for score, key in score_phrase(phrase, dictionary, ask)
            if (score >= auto or key not in dictionary.strict)
            and (relevant is None or key in relevant)
        ]
        if scored and scored[0][0] >= ask:
            scored = drop_rare(scored, dictionary, margin)
            found.append({"start": start, "end": end, "scored": scored})
    return found


def close_options(scored, auto, margin):
    """Values near enough to offer: as for a correction, less a small margin."""
    best = scored[0][0]
    return [key for score, key in scored if best - score < margin and score >= auto - margin][:3]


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
    if best - second < margin and len(close_options(scored, auto, margin)) > 1:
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
            alias = " ".join(part) in dictionary.aliases
            if heard != value and (alias or normalize(heard) == normalize(value)):
                edits.append((begin, stop, value))
    return edits


def partial_names(words, dictionary, relevant, used):
    """Spans that are part of exactly one stored value: [(start, end, key)]."""
    found = []
    for size in range(MAX_NAME, 0, -1):
        for start in range(len(words) - size + 1):
            span = set(range(start, start + size))
            part = words[start:start + size]
            phrase = " ".join(part)
            if span & used or "" in part or phrase in dictionary.entries:
                continue
            if all(dictionary.is_common(w) for w in part):
                continue
            keys = [k for k in containing(phrase, dictionary.keys)
                    if relevant is None or k in relevant]
            if len({dictionary.entries[k][0] for k in keys}) == 1:
                used |= span
                found.append((start, start + size, keys[0]))
    return found


def unfitting_words(part, dictionary, relevant):
    """Words of the phrase that are exact values, but of columns unfit for the question."""
    return [w for w in part
            if w in dictionary.entries and w not in relevant and not dictionary.is_common(w)]


def anchored_names(words, dictionary, relevant):
    """A town called "cassia" must not stop "cassia alla" being read as a singer.

    Returns [(start, end, key, score)]: longer values from fitting columns that contain
    the exact word and are clearly the closest. The best scoring phrase wins, so a
    neighbouring word such as "does" is not swallowed.
    """
    if relevant is None:
        return []
    options = []
    for size in range(2, MAX_PHRASE + 1):
        for start in range(len(words) - size + 1):
            part = words[start:start + size]
            phrase = " ".join(part)
            if "" in part or phrase in dictionary.entries:
                continue
            anchors = unfitting_words(part, dictionary, relevant)
            if not anchors:
                continue
            fitting = [
                (score, key) for score, key in
                score_phrase(phrase, dictionary, ANCHORED_SCORE - ANCHORED_LEAD)
                if key in relevant
            ]
            if not fitting:
                continue
            score, key = fitting[0]
            lead = score - fitting[1][0] if len(fitting) > 1 else 100
            if (score >= ANCHORED_SCORE and lead >= ANCHORED_LEAD
                    and " " in key and set(anchors) & set(key.split())):
                options.append((start, start + size, key, score))
    chosen, used = [], set()
    for start, end, key, score in sorted(options, key=lambda o: (-o[3], o[1] - o[0])):
        if not used & set(range(start, end)):
            used.update(range(start, end))
            chosen.append((start, end, key, score))
    return chosen


def widen_over_repeats(transcript, spans, edit):
    """"OS paralamas" -> "Os Paralamas ...": take in the words the value already starts with."""
    begin, stop, replacement = edit
    before = [i for i, span in enumerate(spans) if span.end() <= begin]
    wanted = clean(replacement).split()
    for count in range(min(len(wanted) - 1, len(before)), 0, -1):
        said = [clean(spans[i].group()) for i in before[-count:]]
        if said == wanted[:count]:
            return spans[before[-count]].start(), stop, replacement
    return edit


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
    relevant = dictionary.relevant_to([singular(w) for w in words])
    used = exact_spans(words, dictionary)
    for start, end, key, score in anchored_names(words, dictionary, relevant):
        begin, stop = spans[start].start(), spans[end - 1].end()
        value, column = dictionary.entries[key]
        corrections.append({
            "heard": transcript[begin:stop], "corrected": key, "value": value,
            "table_column": column, "score": round(score, 1),
        })
        edits.append((begin, stop, key))
        used.update(range(start, end))
        words = ["" if start <= i < end else w for i, w in enumerate(words)]
    matches = find_matches(words, dictionary, ask, auto, margin, relevant)
    for match, action in choose(matches, auto, margin):
        begin, stop = spans[match["start"]].start(), spans[match["end"] - 1].end()
        heard = transcript[begin:stop]
        best, key = match["scored"][0]
        used.update(range(match["start"], match["end"]))
        if action == "ambiguous":
            ambiguous.append({"heard": heard,
                              "options": close_options(match["scored"], auto, margin)})
            continue
        value, column = dictionary.entries[key]
        written = value if key in dictionary.aliases else key
        corrections.append({
            "heard": heard, "corrected": written, "value": value,
            "table_column": column, "score": round(best, 1),
        })
        edits.append((begin, stop, written))
    # what is left may be part of a longer name
    for start, end, key in partial_names(words, dictionary, relevant, used):
        begin, stop = spans[start].start(), spans[end - 1].end()
        value, column = dictionary.entries[key]
        corrections.append({
            "heard": transcript[begin:stop], "corrected": value, "value": value,
            "table_column": column, "score": 100.0,
        })
        edits.append((begin, stop, value))
        words = ["" if start <= i < end else w for i, w in enumerate(words)]
    edits += stored_spellings(transcript, spans, words, dictionary)
    text = transcript
    edits = [widen_over_repeats(transcript, spans, edit) for edit in edits]
    for begin, stop, replacement in sorted(edits, reverse=True):
        text = text[:begin] + replacement + text[stop:]
    return {"corrected_text": text, "corrections": corrections, "ambiguous": ambiguous}
