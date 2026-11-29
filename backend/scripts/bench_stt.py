# Speed test for local speech-to-text: compares base.en and small.en on the same audio.
# Each model runs in its own process, so its RAM number is not mixed with the other's.
import argparse
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import psutil
import sounddevice as sd
import soundfile as sf
from faster_whisper import WhisperModel, download_model

from settings import MODELS_DIR

MODELS = ["base.en", "small.en"]
SECONDS = 5
RATE = 16_000
HINT = "Sao Paulo, Rio de Janeiro, credit card, boleto, beleza saude"


def record():
    """Record from the default microphone and return the saved wav path."""
    print(f"Speak now ({SECONDS} seconds)", flush=True)
    audio = sd.rec(SECONDS * RATE, samplerate=RATE, channels=1, dtype="int16")
    sd.wait()
    path = Path(tempfile.gettempdir()) / "bench_stt.wav"
    sf.write(path, audio, RATE)
    print(f"Saved recording: {path}")
    return str(path)


def run_model(name, wav_path):
    # download first, so load time does not include the internet
    folder = download_model(name, cache_dir=str(MODELS_DIR / "whisper"))

    start = time.perf_counter()
    model = WhisperModel(folder, device="cpu", compute_type="int8")
    load_time = time.perf_counter() - start

    start = time.perf_counter()
    segments, info = model.transcribe(
        wav_path, beam_size=1, language="en", initial_prompt=HINT
    )
    text = " ".join(s.text.strip() for s in segments)  # the work happens here
    run_time = time.perf_counter() - start

    ram_mb = psutil.Process().memory_info().rss / 1024**2
    print(f"\n{name}")
    print(f"  load time        {load_time:.2f} s")
    print(f"  transcribe time  {run_time:.2f} s")
    print(f"  audio length     {info.duration:.2f} s")
    print(f"  real-time factor {run_time / info.duration:.2f}  (below 1 = faster than speech)")
    print(f"  process RAM      {ram_mb:.0f} MB")
    print(f"  text             {text}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--file", help="reuse a wav file instead of recording")
    parser.add_argument("--model", choices=MODELS, help="test only this model")
    args = parser.parse_args()

    if args.file and not Path(args.file).exists():
        raise SystemExit(f"File not found: {args.file}")
    wav_path = args.file or record()

    if args.model:
        run_model(args.model, wav_path)
        return
    for name in MODELS:
        subprocess.run(
            [sys.executable, __file__, "--file", wav_path, "--model", name], check=True
        )


if __name__ == "__main__":
    main()
