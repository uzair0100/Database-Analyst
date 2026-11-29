"""Speech-to-text with faster-whisper, running locally on the CPU.

Why: the model is loaded once and reused. faster-whisper decodes audio with PyAV,
which reads both browser recordings (webm/opus) and wav, so no conversion is needed.
"""
import io
import threading
import time
from functools import lru_cache

from faster_whisper import WhisperModel, download_model

from app.config import BACKEND_DIR, setting

lock = threading.Lock()  # one transcription at a time: 4 threads, little RAM


@lru_cache(maxsize=1)
def load():
    """Load the model on first call; later calls return the same object."""
    name = setting("WHISPER_MODEL", "base.en")
    folder = str(BACKEND_DIR / "models" / "whisper")
    try:
        path = download_model(name, cache_dir=folder, local_files_only=True)
    except Exception:  # not downloaded yet
        path = download_model(name, cache_dir=folder)
    return WhisperModel(path, device="cpu", compute_type="int8", cpu_threads=4)


def transcribe(audio_bytes, hint_prompt=None):
    """Return (text, seconds). Raises ValueError if the bytes are not audio."""
    model = load()
    start = time.perf_counter()
    try:
        with lock:
            segments, _ = model.transcribe(
                io.BytesIO(audio_bytes),
                language="en",
                beam_size=1,
                vad_filter=True,
                condition_on_previous_text=False,
                initial_prompt=hint_prompt or None,
            )
            text = " ".join(s.text.strip() for s in segments).strip()  # work happens here
    except Exception as error:
        raise ValueError(f"Could not read the audio ({type(error).__name__})") from error
    return text, time.perf_counter() - start
