"""Ask by voice from the command line: record, or --file x.wav, then hear the answer.

Why: tests the whole voice path without the web server or a browser.
"""
import argparse
import io
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import sounddevice as sd  # noqa: E402
import soundfile as sf  # noqa: E402
from ask import print_result  # noqa: E402

from app.sources import registry  # noqa: E402
from app.voice import pipeline, tts  # noqa: E402

RATE = 16_000


def record():
    """Press Enter to start and Enter again to stop. Returns wav bytes."""
    input("Press Enter to start recording...")
    chunks = []
    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16",
                        callback=lambda data, *_: chunks.append(data.copy())):
        input("Recording. Press Enter to stop...")
    if not chunks:
        raise SystemExit("Nothing was recorded.")
    import numpy as np

    buffer = io.BytesIO()
    sf.write(buffer, np.concatenate(chunks), RATE, format="WAV")
    return buffer.getvalue()


def play(result):
    if not result["audio_url"]:
        return
    audio_id = result["audio_url"].rsplit("/", 1)[1].removesuffix(".wav")
    data, rate = sf.read(io.BytesIO(tts.AUDIO[audio_id]))
    sd.play(data, rate)
    sd.wait()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="use this audio file instead of the microphone")
    parser.add_argument("--add", help="also register this file or connection string")
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("faster_whisper").setLevel(logging.WARNING)
    registry.register_defaults()
    if args.add:
        registry.add_source(str(Path(args.add).resolve()) if "://" not in args.add else args.add)
    pipeline.load_models()  # before recording, so loading is not part of the timings
    audio = Path(args.file).read_bytes() if args.file else record()
    result = pipeline.answer_voice(audio)

    print(f"\nheard      : {result['transcript']}")
    print(f"corrected  : {result['corrected_text']}")
    for item in result["corrections"]:
        print(f"  fixed '{item['heard']}' -> '{item['corrected']}' "
              f"({item['table_column']}, {item['score']})")
    for item in result["ambiguous"]:
        print(f"  unsure '{item['heard']}': {', '.join(item['options'])}")
    print_result(result)
    print(f"\nspoken     : {result['summary_text']}")
    play(result)


if __name__ == "__main__":
    main()
