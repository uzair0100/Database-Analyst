# Fixes after the voice test

## What changed
1. **One question, then assume.** After one clarification (plus "which data" if needed) the
   system takes the most likely reading and says it. It no longer asks again after an
   unmatched reply.
2. **"Did you mean" only when plausible.** Options must score close to the auto-correct
   threshold and come from a column near a table the question names. The same column rule now
   applies to automatic corrections.
3. **Route by the thing named.** A table word that only one database has decides the database.
   A database lacking the thing asked about is never asked to count it if another has it.
4. **Real entities counted once.** "How many customers" counts the repeating id, is checked
   in the SQL, and the answer says which id was counted.
5. **Partial names.** Leading articles and part of a long name find the stored value.
6. **"Cassia".** Cause: a town value outweighed the table word "tracks". Fixed by 3.
7. **Spoken sentences** that are over 40 words, repeat the question or read out machine text
   are replaced by the template.

## Trade-offs (for the report)
- Fewer questions, more guesses: a wrong first option now gives a wrong answer, announced
  aloud. The "I read X as Y" sentence is the user's only warning.
- Replaying the saved transcripts of the 30 recordings: domain words right after correction
  60.0% -> 68.6%, fixes 3 -> 6, false corrections 0 -> 0, questions asked 8 -> 2. But the
  right value was offered in a question 3 times before and once now.
- These rules were designed around failures on those 30 questions, so that gain is optimistic.
- A partial name can leave stray words ("Jack Czech Republic", "Hip Hop/Rap slash trap").
  A single word must be at least 8 letters to match part of a value.
- Table words must match exactly apart from plurals, so a misheard table word no longer
  steers routing.
- If no connected database has a table or column for the word, only the model's instruction
  stops it answering with something else.
- "How many customers" now gives people, not account rows, so earlier figures change
  (one source: 15,540 account rows in a city are 14,984 people).
- The distinct count is enforced by one retry; if the model ignores it twice the answer is
  used and no "counted once" sentence is said.
- The template sentence used as a fallback is accurate but plain.
- Not changed: "not found" replies from the model can still suggest unrelated values.

## Second spoken test: four more fixes
- A word that is a stored value in an unfitting column ("cassia", a town) no longer hides a
  longer name that fits the question. That longer name is accepted at a lower score (68) if it
  leads the next one by 10. Trade-off: more room for a wrong replacement.
- A corrected value no longer repeats the words it starts with ("OS Os ...").
- Choices that differ only by accents or capitals are one choice, spelled as the fitting
  column stores it. If only one is left, nothing is asked.
- Model wording about prompts, corrections, the system or SQL is never spoken. Trade-off: a
  real value containing such a word makes the plainer template speak instead.
