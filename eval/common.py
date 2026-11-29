"""Shared by the evaluation scripts: set-up, files, scoring text, results and pacing.

Why: every script reads the same questions, writes results the same way and respects
the same Groq limits. The app's own functions do the work; nothing is re-implemented.
"""
import argparse
import csv
import datetime
import json
import logging
import os
import re
import subprocess
import sys
import time
from collections import deque
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVAL = ROOT / "eval"
AUDIO = EVAL / "audio"
sys.path.insert(0, str(ROOT / "backend"))

from app.config import setting  # noqa: E402
from app.nlp.schema_picker import tokens  # noqa: E402
from app.sources import registry  # noqa: E402
from app.sql.llm import BUSY, UNREACHABLE, models  # noqa: E402

TOKENS_PER_MINUTE = 7000  # Groq allows 8,000; leave room for estimation errors
REQUESTS_PER_MINUTE = 25  # Groq allows 30
REPLY_TOKENS = 350  # rough size of one reply, which also counts


def force_model(model):
    """Use only this model, with no fallback."""
    if model:
        os.environ["LLM_MODELS"] = model


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    parser.add_argument("--label", default="", help="write to eval/results/<label>/")
    parser.add_argument("--model", help="force one Groq model, with no fallback")
    args = parser.parse_args()
    force_model(args.model)
    return args


def setup():
    """UTF-8 output, quiet logs and the sources from .env (uploads are left out)."""
    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.WARNING, format="%(message)s")
    if not registry.SOURCES:
        registry.register_defaults()
    if not registry.SOURCES:
        raise SystemExit("No data source could be registered. Check backend/.env.")


def read_csv(name):
    with open(EVAL / name, encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def questions():
    """questions.csv with expected_values as a list."""
    rows = read_csv("questions.csv")
    for row in rows:
        row["values"] = row["expected_values"].split("|")
    return rows


def norm(text):
    """For scoring: no capitals, accents or punctuation; "S.P." is "sp".

    A spoken "slash" counts as punctuation ("hip hop slash rap" is "Hip Hop/Rap").
    """
    joined, letters = [], ""
    for word in tokens(text.replace("_", " ")):
        if len(word) == 1 and word.isalpha():
            letters += word
            continue
        joined += [letters] if letters else []
        letters = ""
        if word != "slash":
            joined.append(word)
    return " ".join(joined + ([letters] if letters else []))


def contains(text, value):
    """True if the value appears in the text as whole words."""
    return f" {norm(value)} " in f" {norm(text)} "


def percent(part, whole):
    return round(100 * part / whole, 1) if whole else 0.0


def table(headers, rows):
    """A Markdown table."""
    def cell(value):
        return " ".join(str(value).split()).replace("|", "\\|") if value is not None else ""

    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(cell(v) for v in row) + " |" for row in rows]
    return "\n".join(lines)


def results_folder(label):
    folder = EVAL / "results" / re.sub(r"[^\w\-]", "_", label) if label else EVAL / "results"
    folder.mkdir(parents=True, exist_ok=True)
    return folder


def run_details():
    """What was measured, so two runs can be compared honestly."""
    def git(*args):
        done = subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True)
        return done.stdout.strip()

    changed = git("status", "--porcelain", "backend/app")
    return {
        "date": datetime.datetime.now().isoformat(timespec="minutes"),
        "commit": git("rev-parse", "--short", "HEAD") + (" + changes" if changed else ""),
        "whisper": setting("WHISPER_MODEL", "base.en"),
        "llm_models": " > ".join(models()),
    }


def write_results(label, name, title, body, data):
    """eval/results/<name>.md and .json."""
    folder = results_folder(label)
    details = run_details()
    header = ", ".join(f"{key}: {value}" for key, value in details.items())
    (folder / f"{name}.md").write_text(f"# {title}\n\n{header}\n\n{body}\n", encoding="utf-8")
    (folder / f"{name}.json").write_text(
        json.dumps({"run": details, **data}, indent=2, ensure_ascii=False, default=str),
        encoding="utf-8",
    )
    print(f"Wrote {folder / name}.md and .json")


class ModelWatch(logging.Handler):
    """Listens to the app's model client: prompt sizes and failed calls."""

    def __init__(self):
        super().__init__()
        self.calls, self.failures, self.answered = [], [], []
        client_log = logging.getLogger("app.sql.llm")
        client_log.setLevel(logging.INFO)
        client_log.propagate = False
        client_log.addHandler(self)

    def emit(self, record):
        if record.msg.startswith("Prompt is about"):
            self.calls.append(record.args[0])
        elif record.msg.startswith("Answered by"):
            self.answered.append(record.args[0])
        elif "failed" in record.msg:
            self.failures.append(f"{record.args[0]}: {record.args[1]}")


class Pacer:
    """Waits between questions so the free Groq limits are not hit. Never timed."""

    def __init__(self):
        self.watch = ModelWatch()
        self.recent = deque()  # (time, tokens, requests)

    def wait(self, expected_tokens=3000, expected_requests=2):
        while True:
            now = time.monotonic()
            while self.recent and now - self.recent[0][0] > 61:
                self.recent.popleft()
            used = sum(item[1] for item in self.recent)
            asked = sum(item[2] for item in self.recent)
            if not self.recent or (used + expected_tokens <= TOKENS_PER_MINUTE
                                   and asked + expected_requests <= REQUESTS_PER_MINUTE):
                self.watch.calls.clear()
                self.watch.failures.clear()
                self.watch.answered.clear()
                return
            time.sleep(2)

    def done(self):
        """Call after each question. Returns the failed model calls it caused."""
        used = sum(size + REPLY_TOKENS for size in self.watch.calls)
        self.recent.append((time.monotonic(), used, len(self.watch.calls)))
        return list(self.watch.failures)


def unavailable(result):
    """True if no model could be reached, so the run says nothing about the app."""
    return str(result.get("message", "")) in (BUSY, UNREACHABLE)


def answered_by(pacer):
    """The models that replied during the last question (SQL, routing, summary)."""
    return ", ".join(dict.fromkeys(pacer.watch.answered)) or "no model needed"


def paced(pacer, ask, tries=3):
    """Run ask() within the limits. Waits a minute and retries if every model is busy."""
    for attempt in range(tries):
        pacer.wait()
        result = ask()
        failures = pacer.done()
        if not unavailable(result) or attempt == tries - 1:
            return result, failures
        print("  all models busy, waiting 65 s")
        time.sleep(65)
