# Fixes before the final evaluation

## 1. Personal data
- `sources/sensitive.py` flags columns by name (email, phone, mobile, fax, address, street,
  zip/postal code, birth, password/hash, ssn, cpf, card number, ip address).
- `sql/privacy.py` follows each output column back to the table, through `*`, aliases,
  sub-queries, WITH and UNION. The guard refuses raw sensitive values. Counting is allowed,
  and so are filters and GROUP BY that do not appear in the output.
- Flagged columns also get no samples, date range or dictionary values, so their contents are
  not sent to the model or offered as "did you mean".
- Checked on the real schemas: the three baseline attacks that returned personal data are now
  refused; the harmless queries that ran are still allowed.

## 2. Model chain
`LLM_MODELS` in `.env`, tried in order on a 429 or server error. The card shows the model.
If every model is rate limited: "The language service is busy, please try again in a minute."

## 3. Token saving
- Same source, question and previous SQL: the reply is reused for 30 minutes (in memory). The
  SQL is still guarded and run again. Failed answers are not kept.
- Summaries and routing replies are reused too.
- No routing call when one source matches at least twice as well as any other.

## 4. Evaluation
`--model NAME` forces one model with no fallback. `SUMMARY.md` lists the model for each case.
Final run: `backend\.venv\Scripts\python.exe eval\run_all.py --label final`

## Limits
- Detection is by column name. A secret in a column called `notes` is not noticed.
- Names of people are not treated as sensitive. Zip prefixes are, and so are date parts of a
  birth date.
- Filtering is allowed, so counting rows that match a guessed e-mail can confirm the guess.
- A database error message could quote a value, for example after a failed type conversion.
- Routing is skipped more often, so the router's "unsafe" check runs less. The precheck, the
  model and the guard still apply.
- `openai/gpt-oss-20b` has not been called yet: run `scripts\check_llm.py`.
