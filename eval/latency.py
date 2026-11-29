"""Time from the end of the question to the spoken answer being ready, stage by stage.

    backend\\.venv\\Scripts\\python.exe eval\\latency.py [--label NAME]

Runs the full voice pipeline on your recordings, each in a new conversation. Waits
between questions for Groq's limits; the waiting is not part of any time.
"""
import math
import statistics

# common first: it puts backend/ on the path, so the app can be imported after it
from common import (AUDIO, Pacer, answered_by, arguments, paced, percent, questions, setup,
                    table, unavailable, write_results)

from app.voice import pipeline as voice

STAGES = voice.STAGES + ("total",)


def p90(values):
    """The value that 90% of the runs are at or below (nearest rank)."""
    return sorted(values)[math.ceil(0.9 * len(values)) - 1]


def stage_stats(runs):
    """median, p90, max and share of the total time, per stage."""
    whole = sum(r["timings"]["total"] for r in runs)
    stats = []
    for stage in STAGES:
        values = [r["timings"][stage] for r in runs]
        stats.append({
            "stage": stage, "median": round(statistics.median(values), 2),
            "p90": round(p90(values), 2), "max": round(max(values), 2),
            "share_percent": percent(sum(values), whole),
        })
    return stats


def stats_table(runs):
    if not runs:
        return "No runs."
    return table(["Stage", "Median s", "p90 s", "Max s", "Share of total %"],
                 [list(s.values()) for s in stage_stats(runs)])


def one_run(pacer, row, audio):
    session = f"latency-{row['id']}"  # no memory shared between questions
    result, failures = paced(pacer, lambda: voice.answer_voice(audio, session))
    return {
        "id": row["id"], "action": result["action"], "source": result["source"],
        "expected_source": row["source"], "model": answered_by(pacer),
        "heard": result["transcript"], "spoken": result["summary_text"],
        "rows": result["row_count"], "model_failures": failures,
        "usable": not unavailable(result), "timings": result["timings"],
    }


def run(label=""):
    setup()
    rows = [(r, AUDIO / f"{r['id']}.wav") for r in questions()]
    rows = [(r, path) for r, path in rows if path.exists()]
    if not rows:
        write_results(label, "latency", "Latency",
                      "**Not measured: no recordings. Run eval/record_set.py.**", {"runs": []})
        return None
    print("Loading the speech models...")
    voice.load_models()
    pacer = Pacer()
    runs = []
    for row, path in rows:
        runs.append(one_run(pacer, row, path.read_bytes()))
        print(f"  {row['id']}: {runs[-1]['action']:8} {runs[-1]['timings']['total']:.2f} s")

    usable = [r for r in runs if r["usable"]]
    answered = [r for r in usable if r["action"] == "sql"]
    fell_back = sum(bool(r["model_failures"]) for r in usable)
    body = (
        "Total = from the audio being received to the answer audio being ready.\n\n"
        f"{len(runs)} recordings; {len(answered)} answered with data; {len(usable) - len(answered)} "
        f"ended in a question, refusal or error; {len(runs) - len(usable)} left out because no "
        f"model could be reached. In {fell_back} runs a model call failed and the fallback was "
        "used, which adds to the llm or summary time.\n\n"
        f"## Questions answered with data ({len(answered)})\n\n{stats_table(answered)}\n\n"
        f"## All runs ({len(usable)})\n\n{stats_table(usable)}\n\n## Each question\n\n"
        + table(["id", "Action", "Source (expected)", "Model", *STAGES, "Spoken answer"],
                [[r["id"], r["action"], f"{r['source']} ({r['expected_source']})", r["model"],
                  *[f"{r['timings'][s]:.2f}" for s in STAGES], r["spoken"]] for r in runs])
    )
    stats = {"answered_stats": stage_stats(answered) if answered else [],
             "all_stats": stage_stats(usable) if usable else []}
    write_results(label, "latency", "Latency", body, {"stats": stats, "runs": runs})
    return {"answered": len(answered), "runs": len(runs), "left_out": len(runs) - len(usable),
            "models": [(r["id"], r["model"]) for r in runs],
            "fell_back": fell_back,
            **stats}


if __name__ == "__main__":
    run(arguments(__doc__.split("\n")[0]).label)
