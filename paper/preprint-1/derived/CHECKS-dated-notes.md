# Checks of the four runs on dated notes

Written by `scripts/dated_notes.py`; not counted in `CHECKS.md`.

12 of 12 checks passed.

| Passed | Check | Detail |
|---|---|---|
| yes | dated notes: check.py of alfworld-dated-notes-217-qwen3-4b rebuilds its results | check.py |
| yes | dated notes: check.py of alfworld-dated-notes-whole-games-180-qwen3-4b rebuilds its results | check.py |
| yes | dated notes: shares of the first place visited, counted from per_play.csv, equal the README | undated_mixed 15.6; dated_mixed 86.7; current_only 96.7 |
| yes | dated notes: shares of plays won, counted from records.jsonl, equal the README | none 34.2; undated_mixed 53.1; dated_mixed 59.7; current_only 60.6 |
| yes | dated notes: the planned comparisons used in the text equal the READMEs | [True, True, True] |
| yes | dated notes: check.py of alfworld-note-order-180-qwen3-4b rebuilds its results | check.py |
| yes | dated notes: shares of the third run, counted from plays.jsonl.gz, equal the README | undated_oldest_first 24.7; order_said_oldest_first 81.4; dated_oldest_first 90.3; order_said_newest_first 51.1 |
| yes | dated notes: the planned comparison of the third run equals the README and is a difference by the plan | +56.7 [49.4, 63.9] |
| yes | dated notes: readings of the plan (a difference; about the same) |  |
| yes | dated notes: check.py of alfworld-old-lesson-121-qwen3-4b rebuilds its results | check.py |
| yes | dated notes: shares of the fourth run, counted from records.jsonl, equal the README | whole_history 39.7; deleted 7.4; lesson_only 41.3 |
| yes | dated notes: the comparisons of the fourth run used in the text equal the README | [True, True, True, True] |
