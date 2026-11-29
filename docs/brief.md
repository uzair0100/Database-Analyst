# Course brief: Project 4, Voice Data Analyst

The text below is the brief's modules, rules and submission requirements as given by the
student, kept here so the work can be checked against it.

## The 10 core modules
1. Voice input: local speech recognition turns the spoken English question into text.
2. Domain word correction: compares the transcript with the real values in the database (names,
   categories, places) and fixes misheard words before any SQL is written.
3. Schema understanding: automatically profiles a new database (tables, columns, sample values,
   relationships) and picks only the parts that matter for each question, because a large schema
   will not fit in a prompt.
4. Multiple data sources: the user can connect at least two different database engines (e.g.
   SQLite and PostgreSQL) and upload CSV files. The system works out which source holds the
   answer and writes SQL for the right dialect.
5. Question to SQL: turns the question into a correct query and runs it.
6. Self repair: when a query fails or returns something suspicious, the system reads the error
   and fixes the query, with a retry limit.
7. Spoken clarification: for vague questions such as "show me the top customers", the system
   asks a short question by voice and listens for the answer.
8. Chart, table, and spoken explanation: shows the result as a suitable chart and a table,
   explains it by voice in a short way that suits listening (what matters, not reading the table
   aloud), shows the SQL it ran; text to speech is local.
9. Voice follow-ups: "now break it down by month" or "same for last year" edits the previous
   query instead of starting over.
10. Evaluation: accuracy on domain words before and after correction, time from the end of the
    question to the start of the spoken answer (per stage), and how the system handled a set of
    attack questions.

## Rules
- English only.
- Speech recognition and TTS must be local.
- LLM APIs are allowed.
- Connect to a new database using only a connection string or a file, no manual setup.

## README must contain
1. Names and registration numbers.
2. Which project, models and APIs, and which parts run locally.
3. A short architecture description with a diagram.

## Report
Core modules, setup and technical details, plus a Critical Analysis section with: Problem
Statement, Complexity Drivers, Design Justification (at least two alternatives and why each was
rejected), Trade-off Analysis, and Societal and Ethical Impact.
