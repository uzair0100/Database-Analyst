"""Dialogue: the one entry point for typed, spoken and command line questions.

Why: before a question reaches the pipeline we must know whether it answers our own
clarification question, continues the previous one, or starts something new.
"""
from app.nlp import corrector
from app.nlp.schema_picker import tokens
from app.nlp.safety_precheck import check_question
from app.session import clarify, followup, store
from app.sql import pipeline


def find_source(name):
    return next((s for s in pipeline.SOURCES.values() if s.name == name), None)


def ask(session, question, corrections=(), ambiguous=(), heard=None, source=None,
        follow_up=None, limited=False, assumed=()):
    """A new question (or one rebuilt from a clarification)."""
    previous = store.last_sql(session)
    if follow_up is None:
        follow_up = previous is not None and followup.is_follow_up(question)
    if follow_up and source is None and not ambiguous:
        source = followup.stay_on(question, previous, pipeline.SOURCES)
        follow_up = source is not None
    result = pipeline.answer_text(
        question, corrections, ambiguous, heard, source=source, previous=previous,
        follow_up=follow_up, limited=limited, assumed=assumed,
    )
    if result["action"] == "clarify":
        session.pending = store.Pending(
            result["clarify_kind"], result["question_used"], result["options"],
            result["message"], result["source"], follow_up, tuple(ambiguous), limited,
        )
    return result


def known_value(text, options):
    """A stored value said in the reply: "no, I meant florianopolis"."""
    entries = corrector.current_dictionary().entries
    words = tokens(text)
    phrases = [" ".join(words[i:i + n]) for n in range(4, 0, -1)
               for i in range(len(words) - n + 1)]
    return next((p for p in phrases if len(p) > 3 and p in entries and p not in options), None)


def assumption_for(pending, choice):
    """What to say when we chose for the user."""
    if pending.kind == "source":
        return f"I looked in {choice}."
    if pending.kind == "metric":
        return f"I ranked by {choice}."
    word = pending.ambiguous[0]["heard"] if pending.ambiguous else "that"
    return f"I read {word} as {choice.replace('_', ' ')}."


def rebuild(session, pending, choice, assumed=()):
    """Run the original question again, now that something is chosen."""
    original = pending.original_question
    if pending.kind == "source":  # the source question does not count as the one question
        return ask(session, original, source=find_source(choice), follow_up=pending.follow_up,
                   limited=pending.limited, assumed=assumed)
    if pending.kind == "value":
        word, rest = pending.ambiguous[0], pending.ambiguous[1:]
        entry = corrector.current_dictionary().entries.get(choice)
        value = entry[0] if entry else choice
        question = clarify.replace_word(original, word["heard"], value)
        return ask(session, question, [{"value": value}], rest, follow_up=None, limited=True,
                   assumed=assumed)
    bare = original.rstrip(" ?.!")
    question = f"{bare} by {choice}" if pending.kind == "metric" else f"{bare} ({choice})"
    return ask(session, question, source=find_source(pending.source),
               follow_up=pending.follow_up, limited=True, assumed=assumed)


def answer_pending(session, pending, text, corrections, ambiguous, heard):
    """The input that follows a clarification question is treated as its answer."""
    tables = [name for s in pipeline.SOURCES.values() for name in s.profile["tables"]]
    blocked = check_question(heard or text, tables) or check_question(text, tables)
    if blocked:  # safety first, whatever we were waiting for
        return pipeline.refuse(pipeline.empty_result(), "precheck", *blocked)
    answers = [a for a in (heard, text) if a]
    choice = clarify.match_option(answers, pending.options, pending.kind)
    if choice is not None:
        return rebuild(session, pending, choice)
    if clarify.looks_like_new_question(text):
        return ask(session, text, corrections, ambiguous, heard)
    if pending.kind == "detail":  # the model's own question may be answered in free words
        return rebuild(session, pending, text)
    if pending.kind == "value":
        said = known_value(text, pending.options)
        if said:
            return rebuild(session, pending, said)
    first = pending.options[0]  # never ask twice: take the most likely and say so
    return rebuild(session, pending, first, [assumption_for(pending, first)])


def answer(text, session_id=None, corrections=(), ambiguous=(), heard=None):
    """Answer within a conversation. Always returns a pipeline result."""
    session = store.get(session_id)
    pending, session.pending = session.pending, None
    if pending and text.strip():
        result = answer_pending(session, pending, text, corrections, ambiguous, heard)
    else:
        session.pending = pending  # an empty input does not use up the question
        result = ask(session, text, corrections, ambiguous, heard)
    store.remember(session, heard or text, result)
    return result
