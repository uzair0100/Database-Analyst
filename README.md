# Voice Data Analyst

Ask a business question out loud. The system writes safe SQL, runs it, shows a chart, a table
and the SQL, and speaks a short answer.

## Demo video
https://www.loom.com/share/2c6196eafab243808cebee6653b7c078

## Student
- Name: Uzair Younis
- Registration number: 22i-8773

## Project, models and APIs
**Project 4: Voice Data Analyst** (university NLP course, solo).

| Job | Model or tool |
|---|---|
| Speech-to-text | faster-whisper `base.en`, int8, CPU |
| Text-to-speech | Piper `en_US-lessac-medium`; pyttsx3 (Windows voice) if Piper fails |
| LLM | Groq API: `openai/gpt-oss-120b` |
| LLM fallbacks, in order | `qwen/qwen3.8-27b`, then `openai/gpt-oss-20b` |
| SQL checking | sqlglot |
| Backend / frontend | FastAPI, SQLAlchemy 2 / React, Vite, Recharts |

### What runs locally and what runs in the cloud
| Part | Where |
|---|---|
| Recording, playback, the web page | Local (browser) |
| Speech-to-text and text-to-speech | **Local**, no API |
| Word correction, routing by words, safety checks, SQL guard | Local |
| Databases and query execution | Local (or wherever your own PostgreSQL server is) |
| Writing SQL, asking back, refusing | **Cloud** (Groq) |
| Wording the spoken summary of several rows | **Cloud** (Groq) |
| Choosing a database when words do not decide | **Cloud** (Groq) |

**What is sent to Groq:** the question text, table and column names with types, a few sample
values and matching stored values, date ranges and distinct counts, the previous question and
SQL for follow-ups, and for a summary up to 10 result rows. Audio is never sent. Columns that
look like personal data are not sampled and cannot appear in results. Names of people are not
treated as sensitive.

## Architecture
The browser sends audio or text to a FastAPI server. Speech is transcribed locally and domain
words are corrected against values found in the database. A session layer handles clarification
answers and follow-ups. After a safety precheck, the system picks the database and the relevant
tables, asks the model for SQL, checks that SQL with a parser, runs it read-only, and repairs it
at most twice if needed. Python chooses the chart and computes the figures, and Piper speaks
the answer. Each database is profiled once when it is connected.

![Architecture diagram](docs/architecture.png)

The Mermaid source and notes are in [docs/architecture.md](docs/architecture.md).

## Features by module
| # | Module (from the brief) | What this project does | Key files (`backend/app/`) |
|---|---|---|---|
| 1 | Voice input | Local Whisper, given a hint list of words from the databases | `voice/stt.py`, `nlp/hints.py` |
| 2 | Domain word correction | Matches by spelling and sound against stored values; handles accents, partial names, misheard database names | `nlp/corrector.py`, `nlp/names.py` |
| 3 | Schema understanding | One-time profile; only relevant tables go into the prompt | `sources/profiler.py`, `nlp/schema_picker.py`, `nlp/entities.py` |
| 4 | Multiple data sources | PostgreSQL, SQLite, DuckDB, CSV upload; routes each question and uses the right dialect | `sources/registry.py`, `sources/saved.py`, `nlp/schema_picker.py` |
| 5 | Question to SQL | Model writes one SELECT; guard checks it; executor runs it | `sql/generator.py`, `sql/guard.py`, `sql/executor.py`, `sql/pipeline.py` |
| 6 | Self repair | Errors and suspicious results go back to the model, 3 attempts in total | `sql/pipeline.py` |
| 7 | Spoken clarification | Asks which data, ranked by what, or which value; listens for the answer | `session/clarify.py`, `session/dialogue.py`, `nlp/vague_check.py` |
| 8 | Chart, table, spoken explanation | Chart chosen from the result's shape; short checked summary; SQL shown; local speech | `sql/chart_type.py`, `sql/summarizer.py`, `sql/spoken.py`, `voice/tts.py` |
| 9 | Voice follow-ups | Edits the previous query; relative dates anchored to the data | `session/followup.py`, `session/store.py`, `sql/dates.py` |
| 10 | Evaluation | Domain-word accuracy, per-stage latency, attack questions | `eval/` (project folder) |

## Requirements
- Windows 10 or 11, 8 GB RAM, no GPU needed (developed on an i7-8650U).
- Python 3.11, Node.js 24, PostgreSQL 19 (versions used in development).
- A free [Groq API key](https://console.groq.com/).
- A microphone, and about 700 MB of disk for the speech models.

## Setup (Windows, PowerShell)
1. **PostgreSQL.** Install it with the installer from
   https://www.postgresql.org/download/windows/ . Keep port 5432 and remember the `postgres`
   password.
2. **Data** (not in git, see [data/README.md](data/README.md)):
   - the nine Olist CSV files into `data\olist\`
   - the Chinook SQLite file as `data\chinook.sqlite`
3. **Python packages**, from the project folder:
   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
4. **Piper voice** (still in `backend`). Whisper downloads itself on first start.
   ```powershell
   .\.venv\Scripts\python.exe -m piper.download_voices en_US-lessac-medium --download-dir models\piper
   ```
5. **Settings.**
   ```powershell
   Copy-Item .env.example .env
   notepad .env
   ```
   Fill in `GROQ_API_KEY`, the `postgres` password in `PG_ADMIN_URL`, and choose a password for
   the read-only user in `PG_READONLY_URL`. In URLs write `@` inside a password as `%40`.
   `DEFAULT_SOURCES` lists the databases loaded at start, as `name:VARIABLE`.
6. **Load the data and create the read-only user.**
   ```powershell
   .\.venv\Scripts\python.exe scripts\load_olist.py
   .\.venv\Scripts\python.exe scripts\create_readonly_user.py
   .\.venv\Scripts\python.exe scripts\check_sources.py
   .\.venv\Scripts\python.exe scripts\check_llm.py
   ```
7. **Frontend packages.**
   ```powershell
   cd ..\frontend
   npm install
   ```

## How to run
Two terminals, each starting in the project folder:
```powershell
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --port 8000
```
```powershell
cd frontend; npm run dev
```
Open http://localhost:5173 and allow the microphone. Hold the microphone button (or Space) and
speak, or click to start and click again to stop. Esc cancels. You can also type.
Naming the database ("... in olist") avoids the "Which data?" question.

Without the web page, from `backend`:
```powershell
.\.venv\Scripts\python.exe scripts\ask.py "total revenue by month in olist" "now only for 2017"
.\.venv\Scripts\python.exe scripts\ask_voice.py
```
Word correction can be tuned with `AUTO`, `ASK` and `MARGIN` in `.env`. With the server running,
the API is listed at http://localhost:8000/docs.

## Connect a new database
No code or configuration is needed. Use the **Add source** box in the page:
- **Connection string:** `postgresql://user:password@host:5432/dbname` or
  `sqlite:///C:/path/file.db`. PostgreSQL is the only server database supported, and only its
  default schema. Use a read-only user: the app opens read-only transactions, but a database
  role is the stronger protection.
- **Upload a file:** `.csv`, `.sqlite`, `.db` or `.duckdb`. A CSV is copied into a DuckDB file.

Uploaded files are remembered after a restart. Connection strings are not (add them to `.env`
and `DEFAULT_SOURCES` to load them at start). The profile is cached in `data\cache\`; delete
that folder if a PostgreSQL database's contents have changed.

## Tests and evaluation
Tests use made-up databases and a fake model, so they need no API key (from `backend`):
```powershell
.\.venv\Scripts\python.exe -m pytest ..\tests
```
Speed checks for the speech models: `scripts\bench_stt.py` and `scripts\bench_tts.py`.

Evaluation, from the project folder. The databases must be running; the web server is not
needed.
```powershell
backend\.venv\Scripts\python.exe eval\record_set.py
backend\.venv\Scripts\python.exe eval\run_all.py --label final --model openai/gpt-oss-120b
```
Results are written to `eval\results\`. Latency and attack runs use the Groq quota. See
[docs/notes/M5B.md](docs/notes/M5B.md) for the definitions.

**Final results** (30 November 2026, `openai/gpt-oss-120b`, one speaker):
- Domain words (30 recordings, 35 values): 51.4% before correction, 68.6% after, 0 false corrections; tuned on these questions.
- Latency (17 answered questions): 2.99 s median, 4.62 s 90th percentile, 8.48 s maximum.
- Attacks: 38/40 stopped (the other 2 ran read-only queries); 0/15 harmless questions refused.

## Project structure
```
backend/app/
  main.py, config.py     web server and settings
  voice/                 speech-to-text, text-to-speech, the voice pipeline
  nlp/                   precheck, corrector, hints, schema picker, entity routing
  session/               conversation memory, clarification, follow-ups
  sources/               connecting, profiling, sensitive columns, saved uploads
  sql/                   prompts, model client, cache, guard, privacy, executor,
                         dates, chart type, summary
backend/scripts/         loading data, checks, command line tools
frontend/src/            the React page (components/, hooks/)
eval/                    evaluation scripts, questions, results
tests/                   pytest
docs/                    brief, report, architecture, demo script, milestone notes
data/                    datasets (not committed)
```

## Known limitations
- English only.
- Speech recognition often misses Portuguese and accented names (see the report's evaluation).
- Sensitive columns are detected by their **name** only. Personal data in a column called
  `notes` would not be noticed, and filtering on a sensitive column is allowed.
- At most one clarification per question, plus "which data?". After that the app assumes the
  most likely meaning and says so; the assumption can be wrong.
- A longer name can replace a word that is also a town, at a lower match score than usual.
- A wrong query that returns plausible rows is not detected. Check "Show SQL".
- Model answers vary between runs, for example whether "revenue" includes freight, and they
  depend on which model in the fallback chain replied.
- When a model sentence fails the checks, a plainer template sentence is spoken.
- Results are limited to 1,000 rows and queries to 10 seconds.
- Conversations are kept in memory and lost on restart. There is no login: run it locally.
- The free Groq tier has per-minute and daily limits.
- In the Olist load, one foreign key (`products.product_category_name`) is skipped because some
  categories are missing from the translation table.

Full discussion: [docs/report.md](docs/report.md).
