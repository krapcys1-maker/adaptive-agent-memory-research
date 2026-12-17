# #409 on Qwen3.5-9B: does it matter which solved example the agent sees?

Run on 15 December 2026 for #409. Model: Qwen3.5-9B (BF16, thinking off), served locally with the #399 setup. 300
ALFWorld games, four arms, 1,200 episodes, played to 50 steps. Main measure: won within 20 steps. The plan,
[RELEVANCE_PLAN.md](../../../tools/alfworld_ladder/rule_v2/RELEVANCE_PLAN.md), was fixed before the run. Code and
tables: `main` at `e4df5f1`.

**Short answer.** On this model a random solved example of the same task type is about as good as the ones with the
most similar goal: 197 against 203 wins of 300. By the plan, tuning the choice by goal similarity is not worth it here
(row 4 of its decision table). The task type is what matters: random examples of other types win 124, close to filler
text (114). Qwen3-4B gave the opposite answer (+12.0 points for similar goals). But the average hides two parts. In
the 184 games where a similar example names the right kind of place, it wins more often than a random example of the
same type (141 against 120). In the other 116 games it goes with fewer wins than a random example of the same type (62
against 77), though still more than filler text (46). The games were not split at random.

## Arms

| Arm | Two items in the prompt | Won within 20 steps | Within 50 steps |
|---|---|---:|---:|
| `placebo` | filler text | 114 | 169 |
| `random_other_type` | random solved games of other task types | 124 | 168 |
| `random_same_type` | random solved games of the same task type | 197 | 234 |
| `retrieved_task` | the solved games with the most similar goal | 203 | 243 |

## The three planned comparisons

Won within 20 steps, paired by game. The interval is the wider of Newcombe's and the floor-plan clustered one, at
98.3% (three comparisons). The last column is secondary and at 95%.

| Comparison | Difference | Interval | Won only by the first / only by the second | Reading | Within 50 steps |
|---|---:|---|---:|---|---|
| 1. `retrieved_task` − `random_same_type` | +0.020 | [−0.052, +0.092] | 44 / 38 | open; an advantage above +0.092 is excluded | +0.030 [−0.019, +0.079] |
| 2. `random_same_type` − `random_other_type` | +0.243 | [+0.168, +0.318] | 87 / 14 | positive | +0.220 [+0.155, +0.285] |
| 3. `random_other_type` − `placebo` | +0.033 | [−0.019, +0.085] | 25 / 15 | open | −0.003 [−0.048, +0.042] |

**Decision, as printed by the report.** The known effect comes first: `retrieved_task` − `placebo` = +0.297
[+0.220, +0.373], positive, so the run can be read. The upper limit of comparison 1 is below +0.10, so tuning the
choice by goal similarity is not worth it on this model, and comparison 2 is positive. That is row 4: stop tuning goal
similarity for this model and step limit; candidate for the next test: one fixed pair per type.

The plan's rule for the explanation gives *open*. The step-5 difference between the same two arms (a `take` of the
right object tried within 5 steps) is +0.077 [+0.009, +0.144], but comparison 1 is not above 0.

In the report's four sensitivity checks (blocks within 3% of the target length, two walkthroughs of the game's type,
none from the game's own room, no restarted episode) comparison 1 stays between +0.015 and +0.031.

## Where the place is right

The plan's secondary test: the gain of `retrieved_task` over `random_same_type` in the games where a retrieved
walkthrough names the right kind of place, minus the gain in the other games. It is +0.243, 95% floor-plan bootstrap
[+0.126, +0.361].

| Games | `placebo` | `random_other_type` | `random_same_type` | `retrieved_task` | `retrieved_task` − `random_same_type` (95%) |
|---|---:|---:|---:|---:|---|
| a retrieved walkthrough names the right kind of place (184) | 68 | 75 | 120 | 141 | +0.114 [+0.039, +0.188] |
| none does (116) | 46 | 49 | 77 | 62 | −0.129 [−0.219, −0.036] |

Split by which of the two arms shows a right place, the arm that shows it wins (95%, descriptive):

| Right place shown by | Games | `retrieved_task` − `random_same_type` |
|---|---:|---|
| only `retrieved_task` | 87 | +0.161 [+0.063, +0.259] |
| both | 97 | +0.072 [−0.045, +0.186] |
| neither | 75 | −0.080 [−0.182, +0.025] |
| only `random_same_type` | 41 | −0.220 [−0.388, −0.034] |

The plan names what would count against the explanation by goal similarity: `random_same_type` gaining as much from a
right place as `retrieved_task`. With its own right place `random_same_type` wins 99 of 138 games (0.72), without it 98
of 162 (0.60). For `retrieved_task` it is 141 of 184 (0.77) against 62 of 116 (0.53). These are different games, so
this is not a paired comparison.

The two groups of games may differ in more than the place. #357 ran the same 300 games with the same retrieved
walkthroughs, and there only the place changes (NIA's point in the review of this package). `retrieved_task` −
`loc_masked` in #357, split the same way (`followup.py`, 95% floor-plan bootstrap):

| Model | Right place (184) | Not right (116) | Difference of the two |
|---|---:|---:|---|
| Qwen3.5-9B | +0.103 | −0.026 | +0.129 [+0.033, +0.223] |
| Qwen3-4B | +0.239 | −0.043 | +0.282 [+0.172, +0.386] |

So on Qwen3.5-9B the place itself can explain about half of the +0.243 above. The rest may come from the games or from
other parts of the examples. Over all 300 games, hiding the place cost this model little in #357 (+0.053), and a wrong
place cost 0.153.

## Descriptive, not tested

**Finding the object and finishing the task.** In the replay the game confirmed that the object was picked up within
20 steps in 198 (`placebo`), 230 (`random_other_type`), 237 (`random_same_type`) and 243 (`retrieved_task`) games.
Examples of another type help to find the object (+0.107 [+0.050, +0.163] against filler) but not to finish the task:
they win 124 of their 230. Examples of the same type add the rest. The cooling and heating games show it most:

| Type | Games | `placebo` | `random_other_type` | `random_same_type` | `retrieved_task` |
|---|---:|---:|---:|---:|---:|
| cool an object, then place it | 49 | 0 | 1 | 28 | 34 |
| heat an object, then place it | 49 | 1 | 2 | 21 | 25 |

In these 98 games, examples of another type and of the same type lead to the same number of pickups, 65 and 65. But
the agent then heats or cools an object of the target type in 4 against 50 games (`followup.py`, replayed), and wins
3 against 49. The example shows the procedure. Finding the object is not the difference there.

The other types and their comparisons are in `report.txt`. Groups of 46–53 games are too small for conclusions.

**Format.** Untagged answers per step are at most 0.0004 in every arm, far below the plan's gap of 0.03. Cut-off
answers per step: 0.119 (`placebo`), 0.146 (`random_other_type`), 0.143 (`random_same_type`), 0.137
(`retrieved_task`).

## Checks

- **Complete:** 1,200 of 1,200 episodes, 0 errors, 0 jobs given up, 0 restarted episodes. Every record shows the pair
  of the frozen table.
- **Replay:** all 1,200 action sequences reproduce `won`, the winning step and the number of steps on a CPU. In 8
  episodes a `take` was sent but the object was not picked up.
- **Repeat against #399** (`compare_399.py`, same model, checkpoint and games, seed 0):

  | Arm | This run | #399 | Difference (95%) | Games changed |
  |---|---:|---:|---|---:|
  | `placebo` | 114 | 121 | −0.023 [−0.061, +0.015] | 0.110 |
  | `retrieved_task` | 203 | 199 | +0.013 [−0.034, +0.061] | 0.173 |

  Neither differs. The report's own repeat lines compare with two Qwen3-4B runs and print DIFFERS. As #409 says, that
  check does not apply to this model.
- **Same instrument:** the runner and instrument checksums in `card.json` match `main` at `e4df5f1`. The weight
  checksums are the same as in #399 and #357.

## Compared with the other models

| Model | `retrieved_task` − `random_same_type`, within 20 steps |
|---|---|
| Qwen3-4B (FP8), [lab package](../../lab/alfworld-relevance-v1/README.md) | +0.120 [+0.051, +0.187], positive |
| Qwen3.5-9B, this run | +0.020 [−0.052, +0.092], tuning not worth it |
| Claude Haiku (#409) | about equal, 0.723 and 0.727 |

On the same 300 games, the gain is larger on Qwen3-4B than on Qwen3.5-9B by +0.100 [+0.034, +0.166] (paired by game,
95% floor-plan clustered, `followup.py`). The two models also differ in family and precision, so this is not an effect
of size alone.

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16, served from a local folder |
| Server | vLLM 0.33.0, tensor parallel 2, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'`, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0` |
| Hardware | two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07; ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12 |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes |
| Time | 15 December 10:59–19:11 UTC, 8.2 hours, one `run` without interruption |

## Files

- `batch.jsonl`, `card.json`: the 1,200 jobs, and the card written before the run. In the card, `weights.root` is
  shortened to the folder name. Everything else is as `relevance_agent.py card` wrote it.
- `records.jsonl`, with `records.jsonl.started.jsonl` (every start) and `records.jsonl.errors.jsonl` (empty); `run.log`.
- `records.jsonl.replay.jsonl`, `replay.log`: the CPU replay.
- `report.txt`, `report.json`: the output of `relevance_analysis.py report`.
- `compare_399.py`, `compare_399_output.txt`: the repeat check against #399.
- `followup.py`, `followup_output.txt`: the #357 split, the difference between the two models, and the heating and
  cooling games replayed on a CPU. It reads the #357 package, so it needs `main` at `80e179d` or later.

From a checkout of `main` at `80e179d` with this folder added (the replay rewrites `records.jsonl.replay.jsonl`; all
but `followup.py` give the same output on `e4df5f1`):

```bash
cd tools/alfworld_ladder/rule_v2/src
D=../../../../data/contrib/relevance-qwen35-9b-kangtegong
python relevance_agent.py replay --records $D/records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python relevance_analysis.py report --records $D/records.jsonl --replay $D/records.jsonl.replay.jsonl
python $D/compare_399.py
python $D/followup.py --data-root "$ALFWORLD_DATA/json_2.1.1"
```
