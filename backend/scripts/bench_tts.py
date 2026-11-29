# Speed test for local text-to-speech with Piper; pyttsx3 is the announced fallback.
import subprocess
import sys
import tempfile
import time
import wave
from pathlib import Path

import sounddevice as sd
import soundfile as sf

from settings import MODELS_DIR

VOICE = "en_US-lessac-medium"
SENTENCE = "Sales peaked in March, about twenty percent above average."
OUTPUT = Path(tempfile.gettempdir()) / "bench_tts.wav"


def synthesize_piper():
    from piper import PiperVoice

    folder = MODELS_DIR / "piper"
    model = folder / f"{VOICE}.onnx"
    if not model.exists():
        folder.mkdir(parents=True, exist_ok=True)
        subprocess.run(
            [sys.executable, "-m", "piper.download_voices", VOICE,
             "--download-dir", str(folder)],
            check=True,
        )
    start = time.perf_counter()
    voice = PiperVoice.load(model)
    print(f"Voice load time: {time.perf_counter() - start:.2f} s")

    start = time.perf_counter()
    with wave.open(str(OUTPUT), "wb") as wav_file:
        voice.synthesize_wav(SENTENCE, wav_file)
    return time.perf_counter() - start


def synthesize_pyttsx3():
    import pyttsx3

    engine = pyttsx3.init()
    start = time.perf_counter()
    engine.save_to_file(SENTENCE, str(OUTPUT))
    engine.runAndWait()
    return time.perf_counter() - start


def main():
    try:
        seconds, engine = synthesize_piper(), "Piper"
    except Exception as error:
        print(f"Piper FAILED: {type(error).__name__}: {error}")
        print("*** USING THE FALLBACK: pyttsx3 (Windows system voice) ***")
        seconds, engine = synthesize_pyttsx3(), "pyttsx3 fallback"

    audio, rate = sf.read(OUTPUT)
    print(f"Engine: {engine}")
    print(f"Synthesis time: {seconds:.2f} s for {len(audio) / rate:.2f} s of audio")
    print(f"Saved: {OUTPUT}")
    sd.play(audio, rate)
    sd.wait()


if __name__ == "__main__":
    main()
