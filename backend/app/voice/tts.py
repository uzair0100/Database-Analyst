"""Text-to-speech with Piper (local), pyttsx3 as the fallback, and recent audio in memory.

Why: the voice takes seconds to load, so it is loaded once. The last 20 clips are kept
so the browser can fetch them from /audio/{id}.wav without writing files to disk.
"""
import io
import logging
import tempfile
import threading
import time
import uuid
import wave
from collections import OrderedDict
from functools import lru_cache
from pathlib import Path

from app.config import BACKEND_DIR

log = logging.getLogger(__name__)
VOICE = BACKEND_DIR / "models" / "piper" / "en_US-lessac-medium.onnx"
KEEP = 20
AUDIO = OrderedDict()  # id -> wav bytes
lock = threading.Lock()


@lru_cache(maxsize=1)
def load():
    """The Piper voice, or None if it cannot be loaded."""
    try:
        from piper import PiperVoice

        return PiperVoice.load(VOICE)
    except Exception as error:
        log.warning("Piper failed to load (%s); using pyttsx3", type(error).__name__)
        return None


def speak_piper(voice, text):
    buffer = io.BytesIO()
    with wave.open(buffer, "wb") as wav_file:
        voice.synthesize_wav(text, wav_file)
    return buffer.getvalue()


def speak_pyttsx3(text):
    """Windows system voice, which can only write to a file."""
    import pyttsx3

    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "speech.wav"
        engine = pyttsx3.init()
        engine.save_to_file(text, str(path))
        engine.runAndWait()
        return path.read_bytes()


def synthesize(text):
    """Return (wav bytes, seconds)."""
    voice = load()
    start = time.perf_counter()
    with lock:
        if voice is not None:
            try:
                data = speak_piper(voice, text)
                log.info("Spoken with Piper")
                return data, time.perf_counter() - start
            except Exception as error:
                log.warning("Piper failed (%s); using pyttsx3", type(error).__name__)
        data = speak_pyttsx3(text)
        log.info("Spoken with pyttsx3")
    return data, time.perf_counter() - start


def store(data):
    """Keep the clip and return its id. The oldest is dropped after 20."""
    audio_id = uuid.uuid4().hex
    AUDIO[audio_id] = data
    while len(AUDIO) > KEEP:
        AUDIO.popitem(last=False)
    return audio_id
