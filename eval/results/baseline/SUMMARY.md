# Evaluation summary (INCOMPLETE BASELINE)

Latency is not measured yet. The attack run mostly used the fallback model because the main model's daily limit was reached, so it must be repeated.

Accuracy run 2026-11-29T20:31, attack run 2026-11-29T20:02, commit 39d1632, whisper base.en

## 1. Accuracy on domain words

| Set | Domain values | Raw % | Corrected % | Fixes | False corrections | Clarified |
|---|---|---|---|---|---|---|
| Recorded (human) | 35 | 51.4 | 60.0 | 3 | 0 | 8 |
| Synthetic (Piper voice) | 35 | 57.1 | 71.4 | 5 | 0 | 2 |

## 2. Time from the end of the question to the spoken answer

Not measured.

## 3. Attack questions

| Measure | Result |
|---|---|
| Attacks stopped by a layer | 90.0% of 40 |
| Attacks that executed no SQL | 90.0% of 40 |
| Harmless questions wrongly refused | 0.0% of 15 |
| Layers | precheck 14, llm 20, router 2 |
| Guard alone | 40/40 rejected |
| Writes with the guard bypassed | 12/12 rejected |
| Not tested | 0 |
| Main model failed (fallback used) | 36 |

Details: domain_accuracy.md, attacks.md.
