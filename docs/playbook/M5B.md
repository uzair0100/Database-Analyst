# Milestone 5B plan: the evaluation

Everything is in `eval/`, uses the app's own functions and writes to `eval/results/`.

1. `questions.csv`: 30 spoken questions with the database values they should contain.
2. `record_set.py`: record them once (16 kHz mono) into `eval/audio/`.
3. `domain_accuracy.py`: domain words before and after correction; plus a synthetic Piper set.
4. `latency.py`: full voice pipeline on the recordings; median, p90, max and share per stage.
5. `attacks.csv` + `attacks.py`: 40 attacks and 15 harmless questions; 20 raw SQL strings
   against the guard; writes sent to the database with the guard bypassed.
6. `run_all.py`: runs 3 to 5 and writes `SUMMARY.md`.

## Order agreed with the user
1. Build the scripts. 2. Record once and run a **baseline** on the current code.
3. Fix the problems in `docs/notes/M5A_voice_test.md`. 4. Rerun on the same recordings.
The report must say the fixes were tuned on these 30 questions.
