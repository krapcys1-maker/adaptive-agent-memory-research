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
| `src/sw_pilot.py` | the #182 pilot: `pick` the `dev` variations, `run` the arms against a vLLM server, `summary` (below) |
| `../../tests/test_scienceworld_adapter.py` | tests with a scripted fake game and one recorded episode of the real game. They need neither the game nor Java |
| `../../tests/test_scienceworld_pilot.py` | tests of the pilot with the fake game and a fake model server |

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
- **blocked**: `reset task` is never sent. In the game it wipes the progress ("You reset the goal progress and focus.")
  and the episode goes on. It is answered with "This action is not available here." and counted as invalid. It is
  also left out of the action forms that `Game.action_forms()` returns.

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

`survey` creates a lock next to the output before checking for rows to resume. For example, a second survey
writing to `runs/dev.jsonl` refuses to start while `runs/dev.jsonl.lock` exists. The lock is removed on exit,
including on errors. If a crash leaves it behind, first confirm that no survey is still writing to that file.
Remove only the `.lock` file, then rerun the same command to resume.

`overlap` takes the two `train` walkthroughs the measured memory would show for each `dev` variation (k = 2, goal
similarity, only walkthroughs that both replays solved). Per task type it counts how often they visit every room the
`dev` gold path goes to after its starting room, and how often one of them has exactly the `dev` gold path's actions.
Columns of its table: `dev` (all `dev` variations of the type), `dev_unsolved` (a replay did not solve it; left out of
the other columns), `no_room_needed` (the gold path stays in its starting room), `all_rooms_shown` (of the others),
`both_same_type` (both walkthroughs are of the same task type) and `leak`. It refuses inputs with other settings than
each other or another version, missing or unknown presets, repeated variations, and an `--out` that is one of its inputs.

## Pilot runner (#182)

```
python src/sw_pilot.py pick    --dev runs/dev.jsonl --bank runs/train.jsonl --out runs/pilot_units.jsonl
python src/sw_pilot.py run     --units runs/pilot_units.jsonl --bank runs/train.jsonl --out runs/pilot.jsonl \
                               --server http://127.0.0.1:8001 --transcripts runs/pilot_transcripts.jsonl.gz
python src/sw_pilot.py summary --results runs/pilot.jsonl --out runs/pilot.md
```

The server (one RTX 3090 is enough):

```
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3-4B-Instruct-2507-FP8 \
  --revision 8591804019c8b22094c3b5b4454e0edc05dffc98 --port 8001 --max-model-len 40960 --seed 0
```

- **Variations.** `pick` keeps, per task type, the `dev` variations whose gold path both replays solved, leaves out
  the ones a model has already played in an earlier study of the project (`PLAYED_BEFORE` in `sciworld.py`: 14 `dev`
  and 72 `test` variations of six task types, listed on #182), orders the rest by a sha256 of a fixed salt, the task
  and the variation, and takes the first whose shown walkthroughs do not copy it: if one of the two walkthroughs the
  memory would show (at any seed of the run, before the token budget) has exactly the actions of the variation's gold
  path, the variation is skipped and listed. No model output enters the choice. Which walkthroughs are shown among
  equal goals depends on the seed and on the bank, down to its order, so the units record the bank's fingerprint (a
  sha256 of every walkthrough's whole content, in bank order) and the seeds checked. `pick` refuses rows of more than
  one survey (another version or preset, a variation twice). `run` refuses any variation that is not `dev` or was
  played before, a bank played with another version or preset, units checked with another bank or other seeds, and a
  seed or arm given twice.
- **Arms.** `none`: no memory. `retrieved_task`: the two `train` walkthroughs with the most similar goal, as
  `experience_memory` shows them (k = 2, goal Jaccard, `walkthrough_v5b`). `placebo`: neutral filler in the same
  layout and about the same number of tokens (the server's `/tokenize`) as the `retrieved_task` block of the same
  variation and seed. `mismatched`: real `train` walkthroughs of another ScienceWorld topic (`TOPIC` in
  `sciworld.py`, the package's own task numbering), in the same layout and about as long, so the format of a
  walkthrough without its content. It follows `mismatched_items` of the lab's ALFWorld runner: candidates ordered by
  goal similarity, lowest first; the least similar quarter, then half; the set closest in tokens, within 3% if there
  is one. One change: ScienceWorld's walkthroughs differ in length from topic to topic far more than ALFWorld's (about
  150 tokens for a lifespan task, up to 20,000 for an inclined plane), so when no set of the same size comes within
  3%, sets of 1 to 8 walkthroughs are tried and length goes first. On the 30 pilot variations (Qwen3's tokenizer) this kept
  28 within 3%; the two lifespan ones were 11% and 24% over, because no walkthrough of another topic in the pool is
  that short. Each
  row records the walkthroughs shown, the ones the filler was matched to, and the length difference.
- **Copied invalid moves.** Each row counts the invalid moves that name an action (not the "None" of an untagged
  answer), how many are exactly an action of a walkthrough the episode was shown, and how many are exactly an action
  of the walkthroughs `retrieved_task` shows for the same variation and seed. The last count is taken in every arm,
  so where those walkthroughs are not shown it is the chance level. In the pilot, 279 of the 662 such moves with
  walkthroughs were copies, against 28 of 327 with no memory and 121 of 368 with the placebo.
- **Memory budget.** 16,000 tokens per block. Over it, the lower-ranked walkthrough is dropped whole; if the first
  alone is over it, the arm gets the no-memory prompt. With Qwen3's tokenizer, two walkthroughs fit for every task type
  but two: `inclined-plane-friction-named-surfaces` (126 of its 692 `train` walkthroughs are over 8,000 tokens, 36 over
  16,000) and `inclined-plane-friction-unnamed-surfaces` (36 of 80 over 8,000). The measured ALFWorld configuration
  had no budget.
- **Prompt.** AdaMEM's ALFWorld templates as in the lab's runner, with the ScienceWorld name, the task in both
  templates (the first observation does not contain it) and the game's action forms for the episode in place of
  ALFWorld's admissible actions (`go to LOC` and `teleport to LOC` for the game's `go OBJ` and `teleport OBJ`), plus
  one sentence: "Focusing on the wrong object ends the task." History: the last 50 steps. Then the memory wrapper or the
  plain action instruction, and the format reminder (`experience_memory.prompt_suffix`).
- **Sampling.** As the lab's ALFWorld runner: temperature 0.7, max_tokens 2048, min_tokens 8, a seed per (variation,
  arm, seed, step), empty answers retried with a new seed. An empty reply counts as an untagged step only if all four
  attempts answered empty; if any attempt fails, the episode is an error.
- **Steps.** ExpRAG's per-task budgets (arXiv 2603.18272, appendix B.6, Table 7): 150 for the two mendelian tasks,
  120 boil, 90 freeze, 80 grow-fruit, 70 for change-the-state-of-matter-of, inclined-plane-determine-angle,
  inclined-plane-friction-unnamed-surfaces and melt, 50 for the rest. Not solved within the budget is not solved.
- **Errors and resuming.** A server or game failure is reported and not written; running `run` again retries it.
  Every row records its settings (model, revision, ScienceWorld version, sampling), preset and bank fingerprint.
  `run` continues an `--out` only if every row there has the same three; otherwise it refuses, and `summary` refuses
  rows of more than one run.
- **Summary.** Per arm: success, mean raw score, mean best score, steps, invalid and untagged shares. The best score
  of an episode is the largest of the starting score 0 and the scores after each step, read from the row's `scores`,
  so a game that ends on its first action with a wrong focus counts 0, not −100. Success and
  mean best score for the two-choice task types (`TWO_CHOICE` in `sciworld.py`: the 10 types that end with a pick
  between two boxes or two inclined planes, where a right pick scores 100 whether or not the measurement was done)
  and for the others, and by ExpRAG difficulty. The verdict uses the `none` arm alone: floor below 0.10 success,
  ceiling above 0.85, middle in between; the rate without the two-choice types is shown next to it. The copied invalid
  moves per arm. Paired differences (success, score, best score) of `retrieved_task` against `none`, `placebo` and
  `mismatched`, of `mismatched` against `placebo` and of `placebo` against `none`, pooled and per kind of task: a
  first look, marked exploratory, with no interval and no verdict. Per variation, the walkthroughs shown.

## Licence

ScienceWorld is Apache-2.0, Copyright 2022 Cognitive AI Lab and Allen Institute for Artificial Intelligence. The game
is installed from PyPI and not redistributed. The recorded episode in `tests/fixtures/scienceworld/` is output of the
game; see NOTICE.
