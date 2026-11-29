"""Clarification answers: which option did the user mean?

Why: the answer may be clicked, typed or spoken ("the second one", a name heard a
little wrong), so it is matched loosely, but never guessed between two close options.
"""
import re

from rapidfuzz import fuzz

from app.nlp.corrector import SOURCE_SCORE, sound
from app.nlp.schema_picker import singular, tokens

FILLERS = {
    "the", "a", "an", "of", "one", "please", "i", "mean", "meant", "want", "choose", "pick",
    "use", "option", "in", "from", "by", "data", "database", "that", "it", "is", "yes",
    "ok", "okay", "um", "uh", "said",
}
ORDINALS = {"first": 0, "1st": 0, "second": 1, "2nd": 1, "third": 2, "3rd": 2,
            "fourth": 3, "4th": 3, "last": -1}
CARDINALS = {"one": 0, "1": 0, "two": 1, "2": 1, "three": 2, "3": 2, "four": 3, "4": 3}
QUESTION_WORDS = {"what", "which", "how", "show", "list", "who", "where", "when", "give",
                  "tell", "find", "count"}
NEW_QUESTION_LENGTH = 5
CLOSE_SCORE, MARGIN = 75, 6


def content(text):
    """The words that carry meaning, singular."""
    return [singular(w) for w in tokens(text) if w not in FILLERS]


def by_position(answer, options):
    """'the first one', 'second', 'number two', 'the last one'."""
    words = tokens(answer)
    core = [w for w in words if w not in FILLERS | {"number"}]
    index = None
    if len(core) == 1 and core[0] in ORDINALS:
        index = ORDINALS[core[0]]
    numbered = re.search(r"\b(?:option|number) (one|two|three|four|[1-4])$", " ".join(words))
    if numbered:
        index = CARDINALS[numbered.group(1)]
    if index is None or index >= len(options):
        return None
    return options[index]


def by_words(answer, options):
    """The option's words are in the answer, or the answer names part of one option only."""
    said = set(content(answer))
    if not said:
        return None
    named = [
        option for option in options
        if set(content(option)) <= said and len(said - set(content(option))) <= 1
    ]
    if named:
        return max(named, key=lambda option: len(content(option)))
    partial = [option for option in options if said <= set(content(option))]
    return partial[0] if len(partial) == 1 else None


def by_likeness(answer, options, threshold):
    """Spelled or sounding almost like one option."""
    heard = "".join(content(answer))
    if not heard:
        return None
    scored = []
    for option in options:
        wanted = "".join(content(option))
        score = 0.5 * fuzz.ratio(heard, wanted) + 0.5 * fuzz.ratio(sound(heard), sound(wanted))
        scored.append((score, option))
    scored.sort(key=lambda item: item[0], reverse=True)
    best = scored[0]
    clear = len(scored) == 1 or best[0] - scored[1][0] >= MARGIN
    return best[1] if best[0] >= threshold and clear else None


def match_option(answers, options, kind):
    """The option meant by any of the versions of the answer (heard, corrected), or None."""
    threshold = SOURCE_SCORE if kind == "source" else CLOSE_SCORE
    for answer in answers:
        exact = [o for o in options if tokens(o) == tokens(answer)]
        found = (
            (exact[0] if exact else None) or by_position(answer, options)
            or by_words(answer, options) or by_likeness(answer, options, threshold)
        )
        if found:
            return found
    return None


def looks_like_new_question(text):
    words = tokens(text)
    return len(words) >= NEW_QUESTION_LENGTH or bool(words) and words[0] in QUESTION_WORDS


def replace_word(question, heard, value):
    """Put the chosen value where the unsure word was."""
    return re.sub(rf"(?<!\w){re.escape(heard)}(?!\w)", lambda _: value, question,
                  flags=re.IGNORECASE)
