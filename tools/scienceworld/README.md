# ScienceWorld adapter (#186, part a)

[ScienceWorld](https://github.com/allenai/ScienceWorld) behind the interface that
[`experience_memory`](../experience_memory/README.md) uses for ALFWorld: gold walkthroughs become `Trajectory` items
for `ExperienceBank` and `ExperienceMemory`, and one wrapper reads score and success the same way for every runner.
Nothing here is a measured configuration. The floor pilot that uses it is #182.

The adapter lives here and not inside `experience_memory`, because the package's parity certificate pins its code
(`tests/test_experience_memory_parity_cert.py`). This folder imports the package unchanged, as
`tools/textcraft_syntax` does.

| File | What it does |
|---|---|
| `src/sciworld.py` | `Game` (start, step, gold path, split guard), `play` (one episode with any model), `walkthrough` (a gold path as a bank item), room names and masking. Standard library only |
| `src/sw_tools.py` | CPU checks of the gold paths: `survey` and `overlap` (below). Needs the game |
| `../../tests/test_scienceworld_adapter.py` | tests with a scripted fake game and one recorded episode of the real game. They need neither the game nor Java |

## Install

```
python -m venv sw-venv
sw-venv/bin/pip install scienceworld==1.2.3     # wheel sha256 e9737b9d099bfaad90ef053ad6ac1d795e2063ed320efdfc0e9d9c8b5bebf419
java -version                                  # Java 8 or newer
```

The tests run without either: `python -m pytest -q tests/test_scienceworld_adapter.py`.

**Version.** 1.2.3 is the last release on PyPI. 1.3.0, so far only on GitHub `main`, enumerates objects in a new
order, which changes gold paths and observations. `open_game()` refuses any other version. In 1.2.3 the order of
objects can change from one load to the next, so the same actions can give different text, and two loads of one
variation can give different gold paths (another animal of the same kind, for example). `survey` takes one gold path,
replays it in two fresh loads and records whether the two replays agree.

## Settings and readings

- **`preset`** is ScienceWorld's simplification preset: `easy` (teleport, open doors, self-watering flower pots and,
  outside the electricity tasks, no electrical actions) or `none`.
- **`difficulty`** is ExpRAG's grouping of task types into 17 easy and 13 hard ones (Palmeira Ferraz et al. 2026,
  arXiv 2603.18272, Table 4). It is not the preset. The two are separate fields everywhere.
- **solved**: the game ends the episode with score 100. **ended**: it ends it with a lower score, for example -100 after
  `focus on` the wrong object. **step limit**: neither within `max_steps` answers.
- **invalid**: the game does not parse the action ("No known action matches that input." or "Unknown action."). An
  answer without an `<action>...</action>` pair sends "None", which is invalid, as in the lab's ALFWorld runner.
- **ambiguous**: the game asks which object is meant. The option whose text sorts first is chosen at once, in the same
  step, and counted. "Option 0" would not be reproducible in 1.2.3, because the options come in a different order from
  run to run.

## Success or the graded score (a proposal for the maintainers)

ScienceWorld scores each episode from 0 to 100 with credit for subgoals, and -100 when the game ends a task as
failed. In the recorded episode in `tests/fixtures/scienceworld/` the score is 8 after `look around`, 58 after
`focus on` the animal and 100 once it is in the box. Subgoal weights differ between task types, so a mean score mixes
them, and early credit for steps like `look around` or `focus on` is something a memory or a placebo could move
without moving success.

Proposal: decision rules use **solved** (score 100), as ALFWorld's `won` and ExpRAG's binary success do, and every
report gives the raw score per episode next to it as a descriptive measure.

## Splits

ScienceWorld 1.2.3 has 30 task types with 3,592 `train`, 1,796 `dev` and 1,819 `test` variations (`SPLIT_SIZES`).
`Game` refuses to start a `test` variation unless it is opened with `allow_test=True`. A walkthrough of any split other
than `train` is flagged as test data, which `ExperienceBank` refuses, so only `train` walkthroughs can be shown.

## CPU checks

```
python src/sw_tools.py survey  --split train --out runs/train.jsonl --workers 8
python src/sw_tools.py survey  --split dev   --out runs/dev.jsonl   --workers 8
python src/sw_tools.py overlap --train runs/train.jsonl --dev runs/dev.jsonl --out runs/overlap.jsonl
```

`survey` takes the gold path of each variation from a fresh load, replays it there, and replays the same actions in a
second fresh load. Per variation it writes the steps to the end, whether both replays solved it, `same` (the two
replays gave the same goal, first observation and turns), `gold_same` (the second load's own gold path was the same),
and the rooms visited. Every row carries `scienceworld` (the version) and `preset`. A resume refuses an `--out` whose
rows were played with other settings or of another split, or that has a variation twice; `--tasks` refuses a name given
twice. It refuses `test`.

`overlap` takes the two `train` walkthroughs the measured memory would show for each `dev` variation (k = 2, goal
similarity, only walkthroughs that both replays solved). Per task type it counts how often they visit every room the
`dev` gold path goes to after its starting room, and how often one of them has exactly the `dev` gold path's actions.
Columns of its table: `dev` (all `dev` variations of the type), `dev_unsolved` (a replay did not solve it; left out of
the other columns), `no_room_needed` (the gold path stays in its starting room), `all_rooms_shown` (of the others),
`both_same_type` (both walkthroughs are of the same task type) and `leak`. It refuses inputs with other settings than
each other or another version, repeated variations, and an `--out` that is one of its inputs.

## Licence

ScienceWorld is Apache-2.0, Copyright 2022 Cognitive AI Lab and Allen Institute for Artificial Intelligence. The game
is installed from PyPI and not redistributed. The recorded episode in `tests/fixtures/scienceworld/` is output of the
game; see NOTICE.
