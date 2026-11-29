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


def acceptable(sentence, question):
    """False if the sentence is too long, repeats the question or reads out machine text."""
    if len(sentence.split()) > MAX_WORDS or "?" in sentence:
        return False
    if sentence.lower().startswith(OPENERS) or STRAY.search(sentence):
        return False
    return not copies_question(sentence, question)
