"""Record the evaluation questions: eval/audio/<id>.wav, 16 kHz mono.

    backend\\.venv\\Scripts\\python.exe eval\\record_set.py            records what is missing
    backend\\.venv\\Scripts\\python.exe eval\\record_set.py q07 q20    records these again
    backend\\.venv\\Scripts\\python.exe eval\\record_set.py --all      records everything again

Why: every later run uses the same recordings, so results can be compared.
"""
import argparse
import sys

import numpy as np
import sounddevice as sd
import soundfile as sf

from common import AUDIO, questions

RATE = 16_000
QUIET = 500  # peak below this (of 32767) means the microphone heard little


def record():
    """Press Enter to start and Enter again to stop. Returns the samples."""
    input("  Press Enter to start...")
    chunks = []
    with sd.InputStream(samplerate=RATE, channels=1, dtype="int16",
                        callback=lambda data, *_: chunks.append(data.copy())):
        input("  Recording. Press Enter to stop...")
    return np.concatenate(chunks) if chunks else np.zeros((0, 1), dtype="int16")


def problem_with(samples):
    if len(samples) < RATE:
        return "shorter than 1 second"
    if np.abs(samples).max() < QUIET:
        return "very quiet: check the microphone"
    return None


def record_one(row, number, total):
    """Record until the user keeps it. Returns False to stop the whole session."""
    path = AUDIO / f"{row['id']}.wav"
    print(f"\n[{number}/{total}] {row['id']}\n  Say:  {row['question']}")
    while True:
        samples = record()
        warning = problem_with(samples)
        print(f"  {len(samples) / RATE:.1f} s" + (f"  WARNING: {warning}" if warning else ""))
        while True:
            choice = input("  Enter = keep, r = record again, p = play, q = quit: ").strip().lower()
            if choice != "p":
                break
            sd.play(samples, RATE)
            sd.wait()
        if choice == "q":
            return False
        if choice != "r":
            sf.write(path, samples, RATE, subtype="PCM_16")
            return True


def main():
    parser = argparse.ArgumentParser(description="Record the evaluation questions.")
    parser.add_argument("ids", nargs="*", help="question ids to record again")
    parser.add_argument("--all", action="store_true", help="record every question again")
    args = parser.parse_args()
    sys.stdout.reconfigure(encoding="utf-8")
    AUDIO.mkdir(parents=True, exist_ok=True)
    rows = questions()
    unknown = set(args.ids) - {row["id"] for row in rows}
    if unknown:
        raise SystemExit(f"Unknown ids: {', '.join(sorted(unknown))}")
    if args.ids:
        todo = [row for row in rows if row["id"] in args.ids]
    else:
        todo = [row for row in rows if args.all or not (AUDIO / f"{row['id']}.wav").exists()]
    print(f"{len(todo)} to record. Read the whole sentence, including 'in ...' at the end.")
    for number, row in enumerate(todo, 1):
        if not record_one(row, number, len(todo)):
            break
    done = sum((AUDIO / f"{row['id']}.wav").exists() for row in rows)
    print(f"\n{done} of {len(rows)} recordings are in {AUDIO}")


if __name__ == "__main__":
    main()
