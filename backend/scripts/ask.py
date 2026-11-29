"""Command-line helper for manual tests: python scripts/ask.py "question" ["answer" ...].

Why: try the pipeline without the web server. Several inputs are one conversation, so
clarification answers and follow-ups can be tried. --add loads one more file first.
"""
import argparse
import logging
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.nlp.schema_picker import named_source  # noqa: E402
from app.session import dialogue  # noqa: E402
from app.sources import registry, saved  # noqa: E402
from app.sql.summarizer import summarize  # noqa: E402

SHOW_ROWS = 15


def print_result(result):
    print(f"\naction : {result['action']}")
    print(f"source : {result['source']}")
    print(f"model  : {result['model']}")
    print(f"message: {result['message']}")
    if result["follow_up"]:
        print("follow-up of the previous question")
    if result["refused_by"]:
        print(f"refused by: {result['refused_by']} {result['rule'] or ''}")
    for option in result.get("options", []):
        print(f"  - {option}")
    for number, attempt in enumerate(result["attempts"], 1):
        print(f"attempt {number}: {attempt['error'] or 'ok'}")
        if attempt["error"]:
            print(f"  {attempt['sql']}")
    if result["sql"]:
        print(f"\nSQL:\n{result['sql']}")
    if result["columns"]:
        print("\n" + " | ".join(result["columns"]))
        for row in result["rows"][:SHOW_ROWS]:
            print(" | ".join(str(value) for value in row))
        print(f"({result['row_count']} rows)")
    print("timings (s): " + "  ".join(f"{k}={v:.2f}" for k, v in result["timings"].items()))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("questions", nargs="+", help="inputs of one conversation, in order")
    parser.add_argument("--add", help="also register this file or connection string")
    args = parser.parse_args()

    sys.stdout.reconfigure(encoding="utf-8")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    registry.register_defaults()
    saved.register_saved()
    if args.add:
        registry.add_source(str(Path(args.add).resolve()) if "://" not in args.add else args.add)
    session = uuid.uuid4().hex
    for question in args.questions:
        print(f"\n=== you: {question}")
        result = dialogue.answer(question, session)
        print_result(result)
        asked = named_source(result["question_used"] or question, registry.SOURCES.values())[1]
        print(f"spoken : {summarize(asked, result)}")


if __name__ == "__main__":
    main()
