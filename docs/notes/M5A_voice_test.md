# M5A: the 30 questions spoken in the browser (2026-11-29)

Reported by the user from the web page; answers checked afterwards against the databases.
The recordings were not saved. Questions were mostly spoken without "in olist / in chinook".

## Outcome per question
| Outcome | Count | Questions |
|---|---|---|
| Correct on the first spoken attempt (clicking an option allowed) | 18 | q01 q02 q09 q10 q11 q12 q13 q14 q15 q17 q18 q22 q23 q24 q25 q26 q29 q30 |
| Correct only after repeating or several clarifications | 9 | q03 q04 q05 q06 q08 q16 q19 q21 q28 |
| Never correct | 3 | q07 q20 q27 |

## Problems
1. The model's own clarifications can chain without limit (q03: four in a row, then rate limit).
2. Misheard Portuguese cities give "Did you mean" lists of unrelated places, and a short
   rephrase such as "No, I meant florianopolis" is rejected as not matching (q05, q07).
3. q27 was answered from the wrong database: 691 (olist) labelled "invoice count".
   Chinook has 7 invoices for that city. q16 first answered 1 (albums titled "Iron Maiden").
4. "Customers" is counted two ways: accounts (q01 15,540; q05 570) or people (q03 908 instead
   of 938 accounts; q09 SP 40,302 instead of 41,746).
5. q14 used item price plus freight (1,241,681.72). Item price alone is 1,036,988.68.
6. q20: told that "Os Paralamas Do Sucesso" does not exist, though it does. Probably the
   capital in "Do" with an exact comparison (SQL not captured).
7. q21: the Brazilian city "cassia" outweighed the word "tracks", so it went to olist and
   showed a red refusal.
8. Garbled summaries: "Albums does Iron Maiden have: 1."
9. "Not found" replies suggest unrelated sample values (AC/DC, Accept, Aerosmith).

## Timings seen
Spoken questions that were answered took mostly 3 to 4.5 s in total; speech-to-text, about
2 to 2.6 s, was the largest part. Two speech-to-text outliers: 7.8 s and 17.1 s.
Groq's rate limit stopped two requests.
