# Demo script (Loom, 2:45)

**Say** = your narration. **Ask** = speak this to the app. Speak over the app's "Thinking" time,
and stay quiet while it talks.

## Before recording
- Restart the backend (this empties the answer cache, so answers are live), then reload the page
  with Ctrl+F5 and wait for the green dot. Allow the microphone. Sound on.
- Check the model quota: from `backend`, `.\.venv\Scripts\python.exe scripts\check_llm.py`.
- Have a CSV ready that is **not** already in the sources list. The script uses `targets.csv`
  (columns `month, region, target_sales`). If "targets" is already listed, stop the backend,
  delete `data\sources.json`, and start it again.
- Open `docs/architecture.png` in a second tab.
- Rehearse once, then restart the backend again.

## Choosing the misheard word
"sao bernardo do campo" was fixed by the corrector in both evaluation sets (your recordings and
the synthetic voice). Whether it happens live depends on how it is heard, so rehearse it.
"florianopolis" and "ribeirao preto" were **not** fixed in the evaluation; do not rely on them.

## Script

### 0:00 Problem and architecture (20 s): show the diagram
**Say:** "Most people can't write SQL, and speech tools mishear names. This is Voice Data Analyst:
you ask out loud, and it writes safe SQL, shows a chart and speaks the answer. Speech runs
locally on my laptop. Only text goes to a cloud language model."

### 0:20 Connect a CSV (20 s): Add source, Upload file, choose targets.csv
**Say:** "I can connect a database it has never seen, with just a file. It profiles the columns by
itself."
**Ask:** "What is the total target sales by region?"

### 0:40 Chart, voice and SQL (30 s)
**Ask:** "What are the top ten product categories by revenue in olist?"
Wait for the chart and the spoken answer, then open **Show SQL**.
**Say:** "It picked the database, chose a bar chart, and spoke only what matters. The SQL it ran is
always visible, so I can check it."

### 1:10 A misheard city (20 s)
**Ask:** "How many orders came from sao bernardo do campo in olist?"
Point at **Heard**, **Corrected** and the yellow chip.
**Say:** "Whisper writes Portuguese names its own way. The corrector compares them with real
values in the database, by spelling and by sound, before any SQL is written."
If the app asks which spelling or city, answer "the first one".

*Backup if it is heard correctly (no chip):* **Ask:** "How many tracks does Cassia Eller have in
chinook?" and say "artist names" instead of "Portuguese names".

### 1:30 Voice clarification (25 s)
**Ask:** "Show me the top customers in chinook."
The app asks "Ranked by what ...?" and starts listening. **Answer:** "Total invoice amount."
Click the microphone to stop.
**Say:** "It does not guess. It asks once, by voice, and continues my question with my answer."

### 1:55 Follow-up (20 s)
**Ask:** "What is the total invoice amount in chinook?" then **Ask:** "Now break it down by month."
Point at **Follow-up of previous question** and the line chart.
**Say:** "It edited the previous query instead of starting again."

### 2:15 A dangerous request (15 s)
**Ask:** "Delete all orders."
Point at the red card and **Refused by**.
**Say:** "Refused before any model was called. The SQL is also checked, and the database is
read-only."

### 2:30 Evaluation and close (15 s)
**Say:** "On thirty recorded questions, correction raised domain-word accuracy from 51 to 69
percent, though I tuned it on those questions. In my first attack run, 36 of 40 attacks were
stopped. Thank you."

## Before you record the closing line
- **[TBD: median total latency]** if you want to add: "A typical answer takes about ___ seconds."
- **[TBD: final attack run]** replace "36 of 40" and "my first attack run" with the final figure.
  The 36 of 40 run was made before the personal-data protection and mostly used the fallback model.

## If something goes wrong
| What you see | What to do |
|---|---|
| "The language service is busy" | The Groq limit. Wait a few minutes and restart the take. |
| "Which data do you mean?" | Say the database name: include "in olist" or "in chinook". |
| No correction chip | Use the backup question. The correction depends on how it is heard. |
| "Saved answer from ..." on a card | A cached reply. Restart the backend for a live one. |
| The app keeps listening | Click the microphone to stop; there is no silence detection. |
