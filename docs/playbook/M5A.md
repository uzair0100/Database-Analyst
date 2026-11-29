# Milestone 5A plan: conversation features and fixes from M4 testing

Every rule stays database-agnostic: no database names, values or synonyms in backend/app.

## Build
1. Session memory (`session/store.py`): last 10 turns per session_id and the pending question.
2. Clarification loop: the next input answers it (source, metric or value); options may be
   picked by name or position; one retry, then give up politely. Source is asked before metric.
3. Follow-ups modify the previous SQL on the same source. Relative dates are anchored to the data.
4. Per-entity counts: key uniqueness in the schema text and a prompt rule.
5. Single values: "The answer is N." when no clean topic; exact under 100,000.
6. Safety precheck allows filler words before the dangerous verb.
7. UI: no one-bar chart, short labels, month/year axes, 2 decimals, 10 rows, no inner scrollbar.
8. Uploads survive a restart (`data/sources.json`, paths only).

## Decisions agreed before building
- "Today" is the latest date of the column the query filters on, not of the whole source.
- Safety runs on every input; follow-ups stay on the same source and get no metric question.
- Decimals under 100,000 are spoken with up to 2 places; the converted CSV path is saved.
- A reply that matches no option and looks like a new question (5+ words or a question word)
  replaces the pending clarification.

## Demos
`python scripts/ask.py "show me the top customer" "olist" "number of orders"`
`python scripts/ask.py "total revenue by month in olist" "now only for 2017" "same for sao paulo"`
