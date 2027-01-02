# Checks of the runs on the wording of a short note, and of K1

Written by `scripts/short_notes.py`; not counted in `CHECKS.md`.

30 of 30 checks passed.

| Passed | Check | Detail |
|---|---|---|
| yes | short notes: check.py of alfworld-failure-note-179 rebuilds its results | check.py |
| yes | short notes, Qwen3-4B: shares within 50 steps, counted from per_episode.csv, equal the README | 1.3; 7.3; 12.8; 16.8; 57.2 |
| yes | short notes, Qwen3-4B: shares within 20 steps, counted from per_episode.csv, equal the README | 0.0; 1.7; 1.7; 3.5; 21.6 |
| yes | short notes, Qwen3-4B: the planned comparisons used in the text equal the README | [True, True, True] |
| yes | short notes, Qwen3.5-9B: shares within 50 steps, counted from per_episode.csv, equal the README | 16.9; 50.3; 57.2; 58.1; 70.4 |
| yes | short notes, Qwen3.5-9B: shares within 20 steps, counted from per_episode.csv, equal the README | 5.2; 20.1; 22.7; 26.3; 41.5 |
| yes | short notes, Qwen3.5-9B: the planned comparisons used in the text equal the README | [True, True, True, True, True, True] |
| yes | short notes, Qwen3.5-9B: plays won after the object was put down unprepared equal the README |  |
| yes | short notes, Qwen3.5-9B: wins after the object was only put back equal the README |  |
| yes | short notes: fact against advice without the mug note equals the README on both models | [True, True] |
| yes | short notes, Qwen3-4B: ban against advice without the mug note equals the README | ('-1.0', '[-4.4, 2.3]') |
| yes | short notes: check.py of alfworld-lesson-wording-50-qwen3-4b rebuilds its results | check.py |
| yes | short notes: shares of the lesson-wording run, counted from records.jsonl, equal the README | old 2.0; general 6.7; correcting 12.0; both 50.0; control 0.0 |
| yes | short notes: the comparisons of the lesson-wording run used in the text equal the README | [True, True, True, True, True] |
| yes | short notes: the lesson-wording run with the wins that end in the cleaning counted as lost equals the README | ['+3.3 [-2.0, 9.3]', '+8.7 [1.3, 18.5]', '+45.3 [31.7, 56.8]'] |
| yes | short notes: the answers that name the place of the other game, counted from answers.jsonl.gz, equal the README | 57 and 8 of 150 |
| yes | short notes: check.py of alfworld-lesson-story-90-qwen3-4b rebuilds its results | check.py |
| yes | short notes: games of the lesson-story run are either shared with the failure-note run or new | 63 |
| yes | short notes: shares of the lesson-story run, counted from records.jsonl, equal the README | 75.6; 76.7; 61.1; 61.5; 7.4; 13.3 |
| yes | short notes: the comparisons of the lesson-story run used in the text equal the README | [True, True, True, True, True, True, True, True, True] |
| yes | short notes: check.py of alfworld-lesson-misfit-302-qwen3-4b rebuilds its results | check.py |
| yes | short notes: shares of the lesson-misfit run, counted from records.jsonl, equal the README | 97.2; 54.6; 9.7; 0.0; 37.1; 42.9; 42.2; 43.2; 100.0; 100.0; 97.9; 100.0 |
| yes | short notes: the comparisons of the lesson-misfit run used in the text equal the README | [True, True, True, True, True, True, True, True, True, True, True, True, True, True, True] |
| yes | short notes: check.py of alfworld-lesson-parts-90-qwen3-4b rebuilds its results | check.py |
| yes | short notes: shares of the lesson-parts run, counted from records.jsonl, equal the README; its games are those of the lesson-story run | 75.8; 70.8; 69.2; 61.1; 60.8; 12.8 |
| yes | short notes: the comparisons of the lesson-parts run used in the text equal the README | [True, True, True, True, True, True, True, True, True, True, True, True, True, True, True, True, True, True, True, True, True] |
| yes | short notes: check.py of alfworld-lesson-condition-235-qwen3-4b rebuilds its results | check.py |
| yes | short notes: shares of the lesson-condition run, counted from records.jsonl, equal the README; its games are those of the lesson-misfit run without the plates | 108; 127; 95.4; 89.8; 76.4; 67.6; 51.4; 42.4; 46.6 |
| yes | short notes: the comparisons of the lesson-condition run used in the text equal the README | [True, True, True, True, True, True, True, True] |
| yes | short notes: solved tasks of K1, counted from its eval files, and its interval equal the README | M 154; S 155; N 146; P 142; X 136 |
