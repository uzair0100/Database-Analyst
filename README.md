# Voice Data Analyst

Speak a business question; the system writes safe SQL, shows a chart, a table and the SQL,
and speaks a short summary. **Status: Milestone 5** (spoken or typed question to safe SQL, chart, table and spoken summary;
clarification questions, follow-ups and relative dates within a conversation).

## Student
- Name: Uzair Younis
- Registration number: 22i-8773
## Project chosen
Voice Data Analyst

## Models and APIs
| Job | Model | Where |
|---|---|---|
| Speech-to-text | faster-whisper `base.en` / `small.en` | local, CPU |
| Text-to-speech | Piper `en_US-lessac-medium` | local, CPU |
| LLM (primary) | Groq `openai/gpt-oss-120b` | cloud |
| LLM (fallbacks) | Groq `qwen/qwen3.8-27b`, then `openai/gpt-oss-20b` | cloud |

## What runs locally
Speech-to-text, text-to-speech, PostgreSQL, SQLite, the backend and the frontend.
Only the LLM calls leave the machine.

## Setup (Windows 11, PowerShell)
Needs Python 3.11, Node 24 and PostgreSQL 19.

1. Put the datasets in `data/` (see `data/README.md`).
2. Python packages:
   ```powershell
   cd backend
   py -3.11 -m venv .venv
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```
3. Settings: `Copy-Item .env.example .env`, then fill in `.env`
   (`GROQ_API_KEY`, the two database passwords, `LLM_MODELS`).
   The server registers the sources listed in `DEFAULT_SOURCES` (`name:VARIABLE`, comma separated).
   In database URLs write `@` inside a password as `%40`.
4. Load data and create the read-only user:
   ```powershell
   .\.venv\Scripts\python.exe scripts\load_olist.py
   .\.venv\Scripts\python.exe scripts\create_readonly_user.py
   ```
5. Frontend packages:
   ```powershell
   cd ..\frontend
   npm install
   ```

## How to run
Two terminals, starting each from the project folder:
```powershell
cd backend; .\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```
```powershell
cd frontend; npm run dev
```
Open http://localhost:5173. Hold the microphone button (or Space) and speak, or click once to
start and again to stop. Esc cancels. You can also type.

## Ask a question (from `backend/`)
```powershell
.\.venv\Scripts\python.exe scripts\ask.py "Which 5 artists have the most albums?"
.\.venv\Scripts\python.exe scripts\ask.py "Total target sales per region?" --add ..\data\targets.csv
```
With the server running, the same is available at http://localhost:8000/docs
(`/ask_text`, `/sources`, `/sources/upload`).

Several inputs form one conversation, to answer a clarification or follow up:
```powershell
.\.venv\Scripts\python.exe scripts\ask.py "total revenue by month in olist" "now only for 2017"
```

## Ask by voice (from `backend/`)
```powershell
.\.venv\Scripts\python.exe scripts\ask_voice.py            # microphone: Enter to start and stop
.\.venv\Scripts\python.exe scripts\ask_voice.py --file question.wav
```
Word correction can be tuned with `AUTO`, `ASK` and `MARGIN` in `.env`.
The server also offers `/ask_voice` and `/audio/{id}.wav`.

## Tests (from `backend/`)
```powershell
.\.venv\Scripts\python.exe -m pytest ..\tests
```

## Safety
Questions are checked before any model call, SQL is parsed and checked before it runs, and the
database is opened read-only. Columns that look like personal data or secrets are never shown;
they can only be counted or used as filters.

## Evaluation (from the project folder)
```powershell
backend\.venv\Scripts\python.exe eval\record_set.py
backend\.venv\Scripts\python.exe eval\run_all.py --label final
```
See `docs/notes/M5B.md`. Results are in `eval/results/`.

## Checks (from `backend/`)
```powershell
.\.venv\Scripts\python.exe scripts\check_sources.py
.\.venv\Scripts\python.exe scripts\check_llm.py
.\.venv\Scripts\python.exe scripts\bench_tts.py
.\.venv\Scripts\python.exe scripts\bench_stt.py
```

## Known issues
- Limits of the text pipeline are listed in `docs/notes/M2.md`, `docs/notes/M3.md` and `docs/notes/M5A.md`.
- One foreign key (`products.product_category_name`) is skipped because some categories
  are missing from the translation table.
- `orders.order_approved_at` is stored as text: only column names containing `date` or
  `timestamp` are converted.
