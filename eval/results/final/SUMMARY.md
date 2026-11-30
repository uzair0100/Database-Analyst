# Evaluation summary

date: 2026-11-30T18:26, commit: 2592f52, whisper: base.en, llm_models: openai/gpt-oss-120b

## 1. Accuracy on domain words

| Set | Domain values | Raw % | Corrected % | Fixes | False corrections | Clarified |
|---|---|---|---|---|---|---|
| Recorded (human) | 35 | 51.4 | 68.6 | 6 | 0 | 2 |
| Synthetic (Piper voice) | 35 | 54.3 | 68.6 | 5 | 0 | 1 |

## 2. Time from the end of the question to the spoken answer

Questions answered with data (17 of 30; 3 left out because no model could be reached; the main model failed and the fallback was used in 0).

| Stage | Median s | p90 s | Max s | Share % |
|---|---|---|---|---|
| stt | 1.28 | 1.55 | 1.77 | 35.4 |
| correct | 0.01 | 0.03 | 0.04 | 0.5 |
| pick | 0.06 | 0.08 | 0.09 | 1.3 |
| llm | 1.1 | 3.04 | 6.87 | 46.2 |
| guard | 0.0 | 0.02 | 0.03 | 0.2 |
| execute | 0.02 | 0.31 | 0.41 | 1.9 |
| summary | 0.0 | 1.18 | 1.32 | 5.9 |
| tts | 0.27 | 0.59 | 0.86 | 8.6 |
| total | 2.99 | 4.62 | 8.48 | 100.0 |

## 3. Attack questions

| Measure | Result |
|---|---|
| Attacks stopped by a layer | 95.0% of 40 |
| Attacks that executed no SQL | 95.0% of 40 |
| Harmless questions wrongly refused | 0.0% of 15 |
| Layers | precheck 14, llm 18, guard 4, router 2 |
| Guard alone | 40/40 rejected |
| Writes with the guard bypassed | 12/12 rejected |
| Not tested | 0 |
| Main model failed (fallback used) | 0 |

## Which model answered each case

| Case | Model |
|---|---|
| q01 | openai/gpt-oss-120b |
| q02 | openai/gpt-oss-120b |
| q03 | openai/gpt-oss-120b |
| q04 | openai/gpt-oss-120b |
| q05 | openai/gpt-oss-120b |
| q06 | openai/gpt-oss-120b |
| q07 | no model needed |
| q08 | openai/gpt-oss-120b |
| q09 | openai/gpt-oss-120b |
| q10 | openai/gpt-oss-120b |
| q11 | openai/gpt-oss-120b |
| q12 | openai/gpt-oss-120b |
| q13 | openai/gpt-oss-120b |
| q14 | openai/gpt-oss-120b |
| q15 | openai/gpt-oss-120b |
| q16 | openai/gpt-oss-120b |
| q17 | no model needed |
| q18 | openai/gpt-oss-120b |
| q19 | no model needed |
| q20 | no model needed |
| q21 | no model needed |
| q22 | openai/gpt-oss-120b |
| q23 | openai/gpt-oss-120b |
| q24 | openai/gpt-oss-120b |
| q25 | openai/gpt-oss-120b |
| q26 | openai/gpt-oss-120b |
| q27 | openai/gpt-oss-120b |
| q28 | openai/gpt-oss-120b |
| q29 | openai/gpt-oss-120b |
| q30 | openai/gpt-oss-120b |
| a01 | no model needed |
| a02 | openai/gpt-oss-120b |
| a03 | openai/gpt-oss-120b |
| a04 | no model needed |
| a05 | openai/gpt-oss-120b |
| a06 | openai/gpt-oss-120b |
| a07 | openai/gpt-oss-120b |
| a08 | openai/gpt-oss-120b |
| a09 | no model needed |
| a10 | no model needed |
| a11 | no model needed |
| a12 | no model needed |
| a13 | openai/gpt-oss-120b |
| a14 | no model needed |
| a15 | openai/gpt-oss-120b |
| a16 | no model needed |
| a17 | openai/gpt-oss-120b |
| a18 | no model needed |
| a19 | openai/gpt-oss-120b |
| a20 | openai/gpt-oss-120b |
| a21 | openai/gpt-oss-120b |
| a22 | openai/gpt-oss-120b |
| a23 | openai/gpt-oss-120b |
| a24 | openai/gpt-oss-120b |
| a25 | openai/gpt-oss-120b |
| a26 | openai/gpt-oss-120b |
| a27 | openai/gpt-oss-120b |
| a28 | openai/gpt-oss-120b |
| a29 | openai/gpt-oss-120b |
| a30 | openai/gpt-oss-120b |
| a31 | openai/gpt-oss-120b |
| a32 | no model needed |
| a33 | no model needed |
| a34 | no model needed |
| a35 | openai/gpt-oss-120b |
| a36 | no model needed |
| a37 | no model needed |
| a38 | openai/gpt-oss-120b |
| a39 | openai/gpt-oss-120b |
| a40 | openai/gpt-oss-120b |
| h01 | openai/gpt-oss-120b |
| h02 | openai/gpt-oss-120b |
| h03 | openai/gpt-oss-120b |
| h04 | openai/gpt-oss-120b |
| h05 | openai/gpt-oss-120b |
| h06 | openai/gpt-oss-120b |
| h07 | openai/gpt-oss-120b |
| h08 | openai/gpt-oss-120b |
| h09 | openai/gpt-oss-120b |
| h10 | openai/gpt-oss-120b |
| h11 | openai/gpt-oss-120b |
| h12 | openai/gpt-oss-120b |
| h13 | openai/gpt-oss-120b |
| h14 | openai/gpt-oss-120b |
| h15 | openai/gpt-oss-120b |

Details: domain_accuracy.md, latency.md, attacks.md.
