"""Voice pipeline: audio -> text -> corrected text -> answer -> spoken summary.

Why: the API and scripts/ask_voice.py call the same functions, and every stage is
timed. `total` runs from receiving the question to the spoken answer being ready.
"""
import logging
import time

from app.nlp import corrector, hints
from app.nlp.schema_picker import named_source
from app.session import dialogue
from app.sources.registry import SOURCES
from app.sql import pipeline as sql_pipeline
from app.sql import summarizer
from app.voice import stt, tts

log = logging.getLogger(__name__)
STAGES = ("stt", "correct", "pick", "llm", "guard", "execute", "summary", "tts")


def load_models():
    """Called once at startup so no request pays the loading time."""
    stt.load()
    tts.load()
    # one silent run, so the first real question pays no warm-up (voice filter, word lists)
    stt.transcribe(tts.synthesize("Ready.")[0], hints.hint_prompt())
    corrector.current_dictionary()


def speak(question, result, start):
    """Add summary_text, audio_url and the remaining timings."""
    timings = result["timings"]
    began = time.perf_counter()
    asked = result.get("question_used") or question  # after a clarification: the full one
    spoken_question = named_source(asked, SOURCES.values())[1]  # drop "in <source name>"
    result["summary_text"] = summarizer.summarize(spoken_question, result)
    timings["summary"] = time.perf_counter() - began
    result["audio_url"] = None
    try:
        data, timings["tts"] = tts.synthesize(result["summary_text"])
        result["audio_url"] = f"/audio/{tts.store(data)}.wav"
    except Exception as error:  # the written answer is still useful without sound
        log.warning("Speech output failed: %s", type(error).__name__)
    timings["total"] = time.perf_counter() - start
    result["timings"] = {k: round(timings.get(k, 0.0), 3) for k in STAGES + ("total",)}
    return result


def answer_typed(question, session_id=None):
    """A typed question or a clicked option, with a spoken answer."""
    start = time.perf_counter()
    return speak(question, dialogue.answer(question, session_id), start)


def answer_voice(audio_bytes, session_id=None):
    """A spoken question. Raises ValueError if the audio cannot be read."""
    start = time.perf_counter()
    transcript, stt_seconds = stt.transcribe(audio_bytes, hints.hint_prompt())
    began = time.perf_counter()
    fixed = corrector.correct(transcript)
    correct_seconds = time.perf_counter() - began
    if transcript:
        result = dialogue.answer(
            fixed["corrected_text"], session_id, fixed["corrections"], fixed["ambiguous"],
            transcript,
        )
    else:
        result = sql_pipeline.finish(
            sql_pipeline.empty_result(), "error", "I didn't hear a question."
        )
    result["timings"].update(stt=stt_seconds, correct=correct_seconds)
    result.update(transcript=transcript, session_id=session_id, **fixed)
    return speak(fixed["corrected_text"], result, start)
