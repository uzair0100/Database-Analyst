# Milestone 5A notes: conversations and fixes

## New modules
- `session/store.py`: the last 10 turns of each conversation and the pending question (memory only).
- `session/clarify.py`: which option did the user mean (name, "the second one", close sound).
- `session/followup.py`: is it a follow-up, and does it stay on the same database.
- `session/dialogue.py`: the one entry point for typed, spoken and command line input.
- `sql/dates.py`: the exact bounds of "last year/quarter/month" for a date column.
- `sources/saved.py`: re-registers uploaded files after a restart.

## How a message is handled
1. If a clarification is pending: safety check, then match the options. No match and it looks
   like a new question: treat it as new. Otherwise ask once more, then give up.
2. Else if it reads like a follow-up ("now ...", "same ...", "instead"), keep the previous source.
3. The pipeline picks the source, then asks "ranked by what" for that source only.
4. The model gets the previous question and SQL when the source is the same.

## For the viva: rules alone were not enough
Two things the model was told in words and still got wrong, so Python now spells them out:
- **Per-entity counts.** With uniqueness figures and the rule, it still grouped by an id that is
  new on every row. `entity_notes` now detects the pattern and names the column to group by.
- **Relative dates.** It used a rolling 12 months and once described a window it had not queried.
  Python now gives literal bounds, and speaks a time span only if the SQL uses those bounds.

## CLI demo results (2026-11-29)
| Input | Result |
|---|---|
| show me the top customer | asks which data |
| olist | asks "Ranked by what: number of orders?" |
| number of orders | 8d50f5eadf50201ccdcedfb9e2ac8455 with 17 orders (checked in the database) |
| total revenue by month in olist | 25 months |
| now only for 2017 | follow-up, 12 months |
| same for sao paulo | follow-up, 2017 and `customer_city = 'sao paulo'` |
| how many orders were placed last year in olist | "In 2017, ..." 45,101 |
| and last quarter | "In Q3 2018, ..." 12,820 |

## Limits
- Model behaviour can vary between runs. "Total revenue" used payment values in most runs and
  item prices in one, which gives different totals.
- The model's multi-row sentences sometimes drop the word "percent" or say a month as "2017-11".
- A time span is spoken only for "last year/quarter/month". "Last 3 months" says only that it
  counts back from the latest date.
- Follow-ups are recognised by their wording (now, same, only, instead, it, ...).
- With only one possible measure, "Ranked by what" offers a single option.
- Sessions are lost when the server restarts. Connection strings are not saved.
- Groq's free limit can stop a quick series of questions; wait a minute.
- The new UI was built and linted but not yet checked by eye in the browser.
