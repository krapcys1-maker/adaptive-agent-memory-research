# ScienceWorld: does one solved walkthrough of the same task help Claude Haiku 5.5?

Played on 5 December 2026 as part of our stale-notes project
([preprint, doi:10.5281/zenodo.25143782](https://doi.org/10.5281/zenodo.25143782)); this run is not in that preprint and
is published here because it answers a question of this repository (#182, #186). Model: Claude Haiku 5.5 through the
Messages API, JSON action schema. Game: [ScienceWorld](https://github.com/allenai/ScienceWorld) (Apache-2.0), no
simplification preset, 80 actions at most.

**Short answer.** With the gold actions of one solved `train` variation of the same task in the prompt, Haiku solved 57
of 72 `test` variations; with an empty list instead, 44. +18.1 points, 95% interval +6.9 to +29.2; 17 variations
gained, 4 lost (exact two-sided p = 0.007). The run had **no placebo condition**, so it does not separate the
walkthrough from extra prompt text.

## Design

- **Conditions.** The prompts differ only in one list: empty (`none`) or the gold action sequence of one `train`
  variation of the same task (`walkthrough`). One walkthrough per task, the same for all its variations. It may name
  objects of its own variation.
- **Variations.** Six task types chosen before the run. For each, official `test` variations whose gold path takes 12
  to 64 actions, at most 22 eligible per type, 72 in all, drawn by a frozen rule. `inclined-plane-determine-angle` had
  only 5 such variations, so the cohort is 14/14/13/13/5/13.
- **Game version.** In the PyPI release 1.2.3 two identical resets gave different first observations, and the replay
  check stopped the calibration. The run then used the deterministic build of ScienceWorld upstream (version 1.3.0,
  commit e8216d6044e8e39be9fcb185e3b2dfb602584b52). 1.3.0 orders objects differently from 1.2.3, so results of the two
  should not be pooled. The adapter of #186 pins 1.2.3 and replays every gold path twice instead.
- **Solved** means the game ended the episode with score 100. Every episode was replayed from its actions without the
  model and gave the same result (144 of 144).
- **Calibration.** Before the full run, 14 `dev` variations were played once with an empty list (listed below). They are
  not part of the result.

## Results

| Task | Variations | Without → with the walkthrough | Walkthrough from `train` variation |
|---|---:|---:|---:|
| measure-melting-point-known-substance | 14 | 12 → 14 | 178 |
| measure-melting-point-unknown-substance | 14 | 6 → 12 | 0 |
| test-conductivity | 13 | 8 → 8 | 104 |
| test-conductivity-of-unknown-substances | 13 | 10 → 10 | 251 |
| inclined-plane-determine-angle | 5 | 5 → 5 | 39 |
| inclined-plane-friction-named-surfaces | 13 | 3 → 8 | 149 |
| all | 72 | **44 → 57** | |

Mean score 45.9 → 72.8. Turns 2,267 and 2,241; malformed or truncated answers 12 and 3. The interval resamples
variations within each task (paired bootstrap).

The gain sits in the melting-point tasks and in friction, where the procedure is long and fixed. In conductivity and
angle the number solved stayed the same; in `test-conductivity` one variation was lost (688) and another gained (788),
and the mean score fell from 56.5 to 48.1.

## Variations used

So that later studies can leave them out (#186 keeps `test` unused until the confirmation reserve is marked):

| Task | `test` variations played (both conditions) | `dev` variations played in calibration |
|---|---|---|
| measure-melting-point-known-substance | 331, 334, 336, 358, 364, 372, 378, 392, 402, 404, 406, 410, 421, 429 | 223, 251, 283 |
| measure-melting-point-unknown-substance | 233, 234, 237, 240, 243, 246, 252, 263, 273, 276, 277, 279, 287, 299 | 151, 207 |
| test-conductivity | 688, 754, 782, 788, 806, 812, 824, 835, 841, 848, 869, 895, 898 | 610, 613 |
| test-conductivity-of-unknown-substances | 474, 483, 494, 498, 525, 530, 548, 555, 558, 569, 578, 584, 586 | 368, 374 |
| inclined-plane-determine-angle | 147, 148, 150, 151, 152 | 85, 88 |
| inclined-plane-friction-named-surfaces | 1057, 1058, 1076, 1171, 1187, 1198, 1203, 1236, 1247, 1341, 1353, 1358, 1361 | 817, 925, 978 |

## What this does not show

- that the walkthrough helps more than any extra text of the same length (no placebo);
- anything about other tasks, other models, other seeds, or version 1.2.3;
- that a walkthrough chosen by goal similarity would do better than this one per task.

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode: task, variation, condition, `solved`, final `score`, `turns`, `malformed` answers, the walkthrough's `train` variation and length, the gold path length of the tested variation |
| `check.py` | recomputes the results (totals, difference, interval, exact test, table by task) from `per_episode.csv`, standard library only; the selection, the calibration and the replay check are described from the run's records and cannot be recomputed from this table |

The actions, observations and answers of each episode and the costs are not published. A separate audit recomputed the
paired result from the full records before this folder was written.
