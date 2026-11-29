"""Dialogue: the one entry point for typed, spoken and command line questions.

Why: before a question reaches the pipeline we must know whether it answers our own
clarification question, continues the previous one, or starts something new.
"""
from app.nlp import corrector
from app.nlp.safety_precheck import check_question
from app.session import clarify, followup, store
from app.sql import pipeline


def find_source(name):
    return next((s for s in pipeline.SOURCES.values() if s.name == name), None)


def ask(session, question, corrections=(), ambiguous=(), heard=None, source=None,
        follow_up=None):
    """A new question (or one rebuilt from a clarification)."""
    previous = store.last_sql(session)
    if follow_up is None:
        follow_up = previous is not None and followup.is_follow_up(question)
    if follow_up and source is None and not ambiguous:
        source = followup.stay_on(question, previous, pipeline.SOURCES)
        follow_up = source is not None
    result = pipeline.answer_text(
        question, corrections, ambiguous, heard,
        source=source, previous=previous, follow_up=follow_up,
    )
    if result["action"] == "clarify":
        session.pending = store.Pending(
            result["clarify_kind"], result["question_used"], result["options"],
            result["message"], result["source"], follow_up, tuple(ambiguous),
        )
    return result


def ask_again(session, pending):
    """The answer matched nothing: once more, then give up politely."""
    result = pipeline.empty_result()
    result["question_used"] = pending.original_question
    if pending.tries:
        return pipeline.finish(
            result, "error",
            "Sorry, I still couldn't match that, so I've dropped the question. "
            "Please ask it again in full.",
        )
    pending.tries += 1
    session.pending = pending
    result.update(options=pending.options, clarify_kind=pending.kind)
    return pipeline.finish(result, "clarify", f"Sorry, I didn't catch that. {pending.message}")


def rebuild(session, pending, choice):
    """Run the original question again, now that the user has chosen."""
    source = find_source(pending.source)
    original = pending.original_question
    if pending.kind == "source":
        return ask(session, original, source=find_source(choice), follow_up=pending.follow_up)
    if pending.kind == "value":
        word, rest = pending.ambiguous[0], pending.ambiguous[1:]
        entry = corrector.current_dictionary().entries.get(choice)
        value = entry[0] if entry else choice
        question = clarify.replace_word(original, word["heard"], value)
        return ask(session, question, [{"value": value}], rest, follow_up=None)
    bare = original.rstrip(" ?.!")
    question = f"{bare} by {choice}" if pending.kind == "metric" else f"{bare} ({choice})"
    return ask(session, question, source=source, follow_up=pending.follow_up)


def answer_pending(session, pending, text, corrections, ambiguous, heard):
    """The input that follows a clarification question is treated as its answer."""
    tables = [name for s in pipeline.SOURCES.values() for name in s.profile["tables"]]
    blocked = check_question(heard or text, tables) or check_question(text, tables)
    if blocked:  # safety first, whatever we were waiting for
        return pipeline.refuse(pipeline.empty_result(), "precheck", *blocked)
    answers = [a for a in (heard, text) if a]
    choice = clarify.match_option(answers, pending.options, pending.kind)
    if choice is None:
        if clarify.looks_like_new_question(text):
            return ask(session, text, corrections, ambiguous, heard)
        if pending.kind != "detail":
            return ask_again(session, pending)
        choice = text  # the model's own question may be answered in free words
    return rebuild(session, pending, choice)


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
