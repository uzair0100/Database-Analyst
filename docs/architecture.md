# Architecture

Green boxes run on this computer. Orange boxes run in the cloud (Groq). Only text is sent to
the cloud; audio never leaves the machine.

```mermaid
flowchart TD
    KEY1["Runs locally"]:::local ~~~ KEY2["Runs in the cloud (Groq)"]:::cloud

    subgraph once["One time, when a source is connected (local)"]
        DB[("Connection string or file")] --> PROF["Profiler: tables, keys, samples, date ranges,<br/>sensitive columns, value dictionary"]
    end

    UI["Browser: React page, mic, sources, text box"] -->|"audio or typed text"| API["FastAPI server"]
    API -->|"audio"| STT["faster-whisper speech-to-text"]
    STT --> CORR["Domain word corrector"]
    CORR --> SESS["Session: clarification answers and follow-ups"]
    API -->|"typed text"| SESS
    SESS --> PRE["Safety precheck"]
    PRE --> ROUTE["Source router and schema picker"]
    ROUTE --> LLM["Groq LLM: SQL, clarify or refuse"]
    ROUTE -.->|"only when no source clearly wins"| RLLM["Groq LLM: choose a source"]
    LLM --> GUARD["sqlglot guard: read only, known tables,<br/>no personal data in the output"]
    GUARD --> EXEC["Read-only executor, SQLAlchemy:<br/>PostgreSQL, SQLite, DuckDB"]
    EXEC -.->|"error or suspicious result,<br/>at most 3 attempts"| LLM
    EXEC --> FACTS["Chart type and summary facts, in Python"]
    FACTS -->|"several rows"| SUM["Groq LLM: word the summary"]
    SUM --> CHECK["Check the sentence, else use a template"]
    FACTS -->|"single value"| CHECK
    CHECK --> TTS["Piper text-to-speech"]
    TTS -->|"answer, chart, table, SQL, audio"| OUT["Browser: chat card, chart, playback"]

    PRE -->|"refuse"| TTS
    ROUTE -->|"which data? ranked by what?"| TTS
    LLM -->|"clarify or refuse"| TTS
    GUARD -->|"refuse"| TTS

    PROF -.->|"words to expect"| STT
    PROF -.->|"values"| CORR
    PROF -.->|"schema"| ROUTE
    PROF -.->|"allowed tables, sensitive columns"| GUARD

    classDef local fill:#dcfce7,stroke:#15803d,color:#052e16
    classDef cloud fill:#ffedd5,stroke:#c2410c,color:#431407
    class DB,PROF,UI,OUT,API,STT,CORR,SESS,PRE,ROUTE,GUARD,EXEC,FACTS,CHECK,TTS local
    class LLM,RLLM,SUM cloud
```

## Notes on the order
- The safety precheck reads text, so for speech it runs after speech-to-text and correction. It
  checks both what was heard and the corrected sentence, and it also runs on every answer to a
  clarification question.
- Identical questions are answered from a 30-minute in-memory cache instead of a new model call.
  A cached query is still checked by the guard and run again.
- Model chain: `openai/gpt-oss-120b`, then `qwen/qwen3.8-27b`, then `openai/gpt-oss-20b`, on a
  rate limit or server error.

![Architecture](architecture.png)
