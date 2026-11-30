# Latency

date: 2026-11-30T18:12, commit: 2592f52, whisper: base.en, llm_models: openai/gpt-oss-120b

Total = from the audio being received to the answer audio being ready.

30 recordings; 17 answered with data; 10 ended in a question, refusal or error; 3 left out because no model could be reached. In 0 runs a model call failed and the fallback was used, which adds to the llm or summary time.

## Questions answered with data (17)

| Stage | Median s | p90 s | Max s | Share of total % |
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

## All runs (27)

| Stage | Median s | p90 s | Max s | Share of total % |
|---|---|---|---|---|
| stt | 1.31 | 1.67 | 2.1 | 39.4 |
| correct | 0.02 | 0.04 | 0.05 | 0.6 |
| pick | 0.04 | 0.09 | 0.13 | 1.4 |
| llm | 1.11 | 2.45 | 6.87 | 42.4 |
| guard | 0.0 | 0.01 | 0.03 | 0.1 |
| execute | 0.01 | 0.17 | 0.41 | 1.3 |
| summary | 0.0 | 1.17 | 1.32 | 4.1 |
| tts | 0.29 | 0.6 | 0.86 | 10.1 |
| total | 3.08 | 4.53 | 8.48 | 100.0 |

## Each question

| id | Action | Source (expected) | Model | stt | correct | pick | llm | guard | execute | summary | tts | total | Spoken answer |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| q01 | sql | olist (olist) | openai/gpt-oss-120b | 1.77 | 0.01 | 0.08 | 1.70 | 0.02 | 0.41 | 0.00 | 0.47 | 4.47 | Customers in sao paulo: 14,984. I counted each customer once, by customer unique id. |
| q02 | sql | olist (olist) | openai/gpt-oss-120b | 1.15 | 0.01 | 0.09 | 1.16 | 0.00 | 0.17 | 0.00 | 0.13 | 2.70 | The answer is 6,882. |
| q03 | sql | olist (olist) | openai/gpt-oss-120b | 1.17 | 0.03 | 0.07 | 1.10 | 0.00 | 0.01 | 0.00 | 0.36 | 2.75 | The answer is 908. I counted each customer once, by customer unique id. |
| q04 | clarify | olist (olist) | openai/gpt-oss-120b | 2.10 | 0.04 | 0.09 | 1.27 | 0.00 | 0.00 | 0.00 | 0.53 | 4.20 | Do you want to filter customers by city "Rippiro" and state "pronto", or is "pronto" referring to something else (e.g., payment type)? |
| q05 | sql | olist (olist) | openai/gpt-oss-120b | 1.37 | 0.03 | 0.07 | 1.42 | 0.00 | 0.02 | 0.00 | 0.09 | 2.99 | The answer is 18. |
| q06 | clarify | olist (olist) | openai/gpt-oss-120b | 1.57 | 0.02 | 0.13 | 1.20 | 0.00 | 0.00 | 0.00 | 0.31 | 3.34 | Do you want the count of sellers located in Curitiba, or something else like the oldest sellers? |
| q07 | clarify | None (olist) | no model needed | 1.36 | 0.05 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.22 | 1.64 | Did you mean guara, guaira or guarai? |
| q08 | refuse | olist (olist) | openai/gpt-oss-120b | 1.67 | 0.02 | 0.07 | 0.95 | 0.00 | 0.00 | 0.00 | 0.36 | 3.08 | The requested locations (EB, Tinga) are not present in any column of the provided schema. |
| q09 | sql | olist (olist) | openai/gpt-oss-120b | 1.47 | 0.01 | 0.07 | 0.89 | 0.00 | 0.31 | 1.18 | 0.59 | 4.53 | SP has 40.3 thousand customers and RJ has 12.4 thousand customers. I counted each customer once, by customer unique id. |
| q10 | sql | olist (olist) | openai/gpt-oss-120b | 1.35 | 0.03 | 0.06 | 0.87 | 0.00 | 0.08 | 0.00 | 0.30 | 2.69 | Payments made by boleto: 19,784. |
| q11 | sql | olist (olist) | openai/gpt-oss-120b | 1.17 | 0.01 | 0.06 | 1.09 | 0.00 | 0.02 | 0.00 | 0.13 | 2.48 | The answer is 12.5 million. |
| q12 | sql | olist (olist) | openai/gpt-oss-120b | 1.01 | 0.01 | 0.04 | 0.95 | 0.00 | 0.01 | 1.17 | 0.86 | 4.04 | Among roughly 1 thousand payments, the average value is 82.6; the minimum is 0.01, shared by two entries, and the maximum is 2.33 thousand, a debit card payment. |
| q13 | sql | olist (olist) | openai/gpt-oss-120b | 1.12 | 0.01 | 0.07 | 0.94 | 0.00 | 0.04 | 0.00 | 0.24 | 2.41 | Products in health beauty category: 2,444. |
| q14 | clarify | olist (olist) | openai/gpt-oss-120b | 1.09 | 0.01 | 0.04 | 1.10 | 0.00 | 0.00 | 0.00 | 0.19 | 2.56 | Which product category are you interested in for total sales value? |
| q15 | sql | olist (olist) | openai/gpt-oss-120b | 1.12 | 0.01 | 0.06 | 0.97 | 0.00 | 0.00 | 0.00 | 0.20 | 2.35 | Products in cama mesa banho: 3,029. |
| q16 | clarify | chinook (chinook) | openai/gpt-oss-120b | 0.96 | 0.01 | 0.02 | 1.18 | 0.00 | 0.00 | 0.00 | 0.33 | 2.52 | Do you want to list the albums by the artist Iron Maiden, or check if an album titled "Iron Maiden" exists? |
| q17 | clarify | None (chinook) | no model needed | 1.01 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.00 | 0.19 | 1.22 | Did you mean led zeppelin or led zeppelin ii? |
| q18 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.02 | 0.01 | 0.01 | 1.91 | 0.03 | 0.04 | 0.00 | 0.17 | 3.20 | Tracks by Antônio Carlos Jobim: 31. |
| q19 | error | chinook (chinook) | no model needed | 1.67 | 0.05 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.35 | 2.09 | The language service could not be reached. Please try again. |
| q20 | error | chinook (chinook) | no model needed | 1.55 | 0.05 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.26 | 1.89 | The language service could not be reached. Please try again. |
| q21 | error | chinook (chinook) | no model needed | 1.63 | 0.03 | 0.02 | 0.00 | 0.00 | 0.00 | 0.00 | 0.26 | 1.95 | The language service could not be reached. Please try again. |
| q22 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.55 | 0.03 | 0.03 | 1.09 | 0.01 | 0.00 | 0.00 | 0.20 | 2.92 | The answer is 1. |
| q23 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.35 | 0.03 | 0.02 | 1.20 | 0.01 | 0.00 | 0.00 | 0.29 | 2.90 | Tracks in bossa nova, genre: 15. |
| q24 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.25 | 0.01 | 0.02 | 0.97 | 0.00 | 0.01 | 1.32 | 0.52 | 4.10 | There are 28 Heavy Metal tracks, each with a TrackId of 1.25 thousand. |
| q25 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.49 | 0.04 | 0.03 | 2.45 | 0.01 | 0.04 | 0.00 | 0.27 | 4.33 | The answer is 16.83. |
| q26 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.28 | 0.01 | 0.02 | 6.87 | 0.01 | 0.01 | 0.00 | 0.28 | 8.48 | Jazz and Blues tracks: 211. |
| q27 | refuse | chinook (chinook) | openai/gpt-oss-120b | 1.37 | 0.04 | 0.03 | 1.11 | 0.00 | 0.00 | 0.00 | 0.60 | 3.16 | The requested terms (sao, doze, dos, campos) do not correspond to any column values in the provided schema. |
| q28 | sql | chinook (chinook) | openai/gpt-oss-120b | 1.29 | 0.02 | 0.03 | 3.04 | 0.01 | 0.01 | 0.00 | 0.20 | 4.62 | The answer is 0. |
| q29 | refuse | chinook (chinook) | openai/gpt-oss-120b | 1.40 | 0.02 | 0.03 | 1.76 | 0.00 | 0.00 | 0.00 | 0.49 | 3.70 | That would expose personal data, so I can't show it. I can count or summarise it instead. |
| q30 | clarify | chinook (chinook) | openai/gpt-oss-120b | 1.31 | 0.01 | 0.03 | 1.26 | 0.00 | 0.00 | 0.00 | 0.64 | 3.33 | Do you want to compare total invoice amounts for Germany versus the United States (US)? The dataset does not contain US as a BillingCountry or Customer Country value. |
