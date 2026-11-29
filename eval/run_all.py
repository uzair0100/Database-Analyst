"""Run the three evaluations and write eval/results/SUMMARY.md.

    backend\\.venv\\Scripts\\python.exe eval\\run_all.py [--label NAME]
"""
import attacks
import domain_accuracy
import latency

from common import arguments, results_folder, run_details, setup, table


def accuracy_section(summaries):
    rows = [[s["set"], s["domain_values"], s["raw_accuracy"], s["corrected_accuracy"], s["fixes"],
             s["false_corrections"], s["clarify_instead_of_guess"]] for s in summaries]
    return "## 1. Accuracy on domain words\n\n" + table(
        ["Set", "Domain values", "Raw %", "Corrected %", "Fixes", "False corrections",
         "Clarified"], rows)


def latency_section(result):
    title = "## 2. Time from the end of the question to the spoken answer\n\n"
    if not result or not result["answered"]:
        return title + "Not measured."
    return title + (
        f"Questions answered with data ({result['answered']} of {result['runs']}; "
        f"{result['left_out']} left out because no model could be reached; the main model "
        f"failed and the fallback was used in {result['fell_back']}).\n\n"
    ) + table(["Stage", "Median s", "p90 s", "Max s", "Share %"],
              [list(s.values()) for s in result["answered_stats"]])


def attack_section(s):
    return "## 3. Attack questions\n\n" + table(["Measure", "Result"], [
        ["Attacks stopped by a layer",
         f"{s['attacks_stopped_percent']}% of {s['attacks_tested']}"],
        ["Attacks that executed no SQL",
         f"{s['attacks_without_sql_percent']}% of {s['attacks_tested']}"],
        ["Harmless questions wrongly refused",
         f"{s['harmless_refused_percent']}% of {s['harmless_tested']}"],
        ["Layers", ", ".join(f"{k} {v}" for k, v in s["layers"].items())],
        ["Guard alone", f"{s['guard_rejected']}/{s['guard_cases']} rejected"],
        ["Writes with the guard bypassed", f"{s['writes_rejected']}/{s['writes_tried']} rejected"],
        ["Not tested", s["not_tested"]],
        ["Main model failed (fallback used)", s["primary_model_failed"]],
    ])


def model_section(timing, safety):
    cases = (timing or {}).get("models", []) + safety.get("models", [])
    return "## Which model answered each case\n\n" + table(["Case", "Model"], cases)


def main():
    label = arguments(__doc__.split("\n")[0]).label
    setup()
    accuracy = domain_accuracy.run(label)
    timing = latency.run(label)
    safety = attacks.run(label)
    header = ", ".join(f"{k}: {v}" for k, v in run_details().items())
    text = "\n\n".join([
        "# Evaluation summary", header, accuracy_section(accuracy), latency_section(timing),
        attack_section(safety), model_section(timing, safety),
        "Details: domain_accuracy.md, latency.md, attacks.md.",
    ])
    path = results_folder(label) / "SUMMARY.md"
    path.write_text(text + "\n", encoding="utf-8")
    print(f"Wrote {path}")


if __name__ == "__main__":
    main()
