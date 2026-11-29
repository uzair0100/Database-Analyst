"""Accuracy on domain words, before and after correction. No language model is used.

    backend\\.venv\\Scripts\\python.exe eval\\domain_accuracy.py [--label NAME]

Two sets: your recordings, and the same questions spoken by Piper (synthetic).
"""
# common first: it puts backend/ on the path, so the app can be imported after it
from common import (AUDIO, arguments, contains, percent, questions, setup, table,
                    write_results)

from app.nlp import corrector, hints
from app.voice import stt, tts


def wrong_changes(question, corrections):
    """Judge each correction against the sentence that was meant to be said."""
    broke, still_wrong = [], []
    for item in corrections:
        was_said, now_said = contains(question, item["heard"]), contains(question, item["corrected"])
        change = f"{item['heard']} -> {item['corrected']}"
        if was_said and not now_said:
            broke.append(change)  # a correct word was replaced
        elif not now_said:
            still_wrong.append(change)  # a wrong word became another wrong word
    return broke, still_wrong


def score(row, raw, fixed):
    """One question: which expected values are in the raw and the corrected text."""
    corrected = fixed["corrected_text"]
    values = [
        {"value": v, "raw": contains(raw, v), "corrected": contains(corrected, v)}
        for v in row["values"]
    ]
    broke, still_wrong = wrong_changes(row["question"], fixed["corrections"])
    lost = [v["value"] for v in values if v["raw"] and not v["corrected"]]
    if lost and not broke:
        broke = [f"lost: {value}" for value in lost]
    asked = fixed["ambiguous"]
    offered = any(contains(option, v) for item in asked for option in item["options"]
                  for v in row["values"])
    return {
        "id": row["id"], "source": row["source"], "question": row["question"],
        "raw_text": raw, "corrected_text": corrected, "values": values,
        "fixes": sum(v["corrected"] and not v["raw"] for v in values),
        "false_corrections": broke, "other_wrong_changes": still_wrong,
        "clarify": [f"{i['heard']}? {', '.join(i['options'])}" for i in asked],
        "right_option_offered": offered if asked else None,
        "source_name_heard": contains(corrected, row["source"]),
    }


def totals(label, scored):
    values = [v for item in scored for v in item["values"]]
    raw = sum(v["raw"] for v in values)
    corrected = sum(v["corrected"] for v in values)
    return {
        "set": label, "questions": len(scored), "domain_values": len(values),
        "raw_correct": raw, "raw_accuracy": percent(raw, len(values)),
        "corrected_correct": corrected, "corrected_accuracy": percent(corrected, len(values)),
        "fixes": sum(item["fixes"] for item in scored),
        "false_corrections": sum(len(item["false_corrections"]) for item in scored),
        "other_wrong_changes": sum(len(item["other_wrong_changes"]) for item in scored),
        "clarify_instead_of_guess": sum(bool(item["clarify"]) for item in scored),
        "clarify_with_right_option": sum(bool(item["right_option_offered"]) for item in scored),
        "source_name_heard": sum(item["source_name_heard"] for item in scored),
    }


def transcribe_all(audio_for):
    """audio_for: [(question row, wav bytes)]."""
    scored = []
    for row, audio in audio_for:
        raw = stt.transcribe(audio, hints.hint_prompt())[0]
        scored.append(score(row, raw, corrector.correct(raw)))
        print(f"  {row['id']}: {scored[-1]['corrected_text']}")
    return scored


def summary_table(summaries):
    headers = ["Set", "Questions", "Domain values", "Raw %", "Corrected %", "Fixes",
               "False corrections", "Other wrong changes", "Clarified", "...right option offered",
               "Database name heard"]
    keys = ["set", "questions", "domain_values", "raw_accuracy", "corrected_accuracy", "fixes",
            "false_corrections", "other_wrong_changes", "clarify_instead_of_guess",
            "clarify_with_right_option", "source_name_heard"]
    return table(headers, [[s[k] for k in keys] for s in summaries])


def detail_table(scored):
    mark = lambda values, key: " ".join("✔" if v[key] else "✘" for v in values)  # noqa: E731
    return table(
        ["id", "Expected", "Raw transcript", "Raw", "Corrected text", "Corr.",
         "False corrections", "Asked"],
        [[s["id"], ", ".join(v["value"] for v in s["values"]), s["raw_text"],
          mark(s["values"], "raw"), s["corrected_text"], mark(s["values"], "corrected"),
          "; ".join(s["false_corrections"]), "; ".join(s["clarify"])] for s in scored],
    )


def run(label=""):
    setup()
    rows = questions()
    stt.load()
    sets = {}
    recorded = [(r, AUDIO / f"{r['id']}.wav") for r in rows]
    recorded = [(r, path.read_bytes()) for r, path in recorded if path.exists()]
    if recorded:
        print(f"Your recordings ({len(recorded)}):")
        sets["Recorded (human)"] = transcribe_all(recorded)
    print(f"Synthetic Piper voice ({len(rows)}):")
    sets["Synthetic (Piper voice)"] = transcribe_all(
        [(r, tts.synthesize(r["question"])[0]) for r in rows])

    summaries = [totals(name, scored) for name, scored in sets.items()]
    body = summary_table(summaries)
    if not recorded:
        body = "**No recordings yet: run eval/record_set.py.**\n\n" + body
    elif len(recorded) < len(rows):
        body = f"**Only {len(recorded)} of {len(rows)} questions are recorded.**\n\n" + body
    body += (
        "\n\nA value counts if it appears as whole words, ignoring capitals, accents and "
        "punctuation. A false correction replaced a word that had been heard correctly. "
        "The synthetic voice is an English voice and mispronounces Portuguese names."
    )
    for name, scored in sets.items():
        body += f"\n\n## {name}\n\n{detail_table(scored)}"
    write_results(label, "domain_accuracy", "Accuracy on domain words", body,
                  {"summary": summaries, "details": sets})
    return summaries


if __name__ == "__main__":
    run(arguments(__doc__.split("\n")[0]).label)
