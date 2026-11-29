"""Spoken sentences: written forms of values, and a check before a sentence is used.

Why: a model's sentence sometimes repeats the question, reads out "2017-11" or a long
id, or goes on too long. Such a sentence is replaced by the plain template.
"""
import re

from app.nlp.schema_picker import tokens

MAX_WORDS = 40
COPIED_WORDS = 6  # this many words in the question's order means it is being repeated
MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
          "September", "October", "November", "December"]
PERIOD = re.compile(r"^(\d{4})-(\d{2})(?:-(\d{2}))?(?:[T ].*)?$")
# a raw date, a long unbroken number or a machine id
STRAY = re.compile(r"\d{4}-\d{2}|(?<![\d.,])\d{7,}|\b(?=[a-f]*\d)[0-9a-f]{16,}\b")
# words about how the answer was made, which a listener should never hear
WORKINGS = re.compile(
    r"\b(?:prompts?|prompted|corrections?|corrected|system|sql|the model|language model)\b",
    re.IGNORECASE,
)
OPENERS = ("how ", "what ", "which ", "who ", "show me ", "list the ", "compare ", "give me ")


def written_period(text):
    """'2017-11' or '2017-11-01' -> 'November 2017'; a day stays a day."""
    match = PERIOD.match(text)
    if not match or not 1 <= int(match.group(2)) <= 12:
        return text
    year, month, day = match.group(1), MONTHS[int(match.group(2)) - 1], match.group(3)
    if day and day != "01":
        return f"{int(day)} {month} {year}"
    return f"{month} {year}"


def copies_question(sentence, question):
    said, asked = tokens(sentence), " ".join(tokens(question))
    return any(
        f" {' '.join(said[i:i + COPIED_WORDS])} " in f" {asked} "
        for i in range(len(said) - COPIED_WORDS + 1)
    )


def mentions_workings(sentence):
    return bool(WORKINGS.search(sentence))


def acceptable(sentence, question):
    """False if too long, repeating the question, or showing machine text or workings."""
    if len(sentence.split()) > MAX_WORDS or "?" in sentence or mentions_workings(sentence):
        return False
    if sentence.lower().startswith(OPENERS) or STRAY.search(sentence):
        return False
    return not copies_question(sentence, question)
