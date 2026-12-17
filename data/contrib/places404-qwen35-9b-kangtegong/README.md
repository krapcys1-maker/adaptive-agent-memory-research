# #404 on Qwen3.5-9B: the rule with usual places

The two new arms of [#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404) on the 300
RULE-V2 games, seeds 1 and 2: `rule_places` (the rule of the task type, then one sentence with the usual places of the
object) and `places_only` (only that sentence). The batch also runs `type_rule` again on blocks 10 and 14 to check for
drift. 1,280 episodes. `type_rule`, `retrieved_task`, `placebo` and `none` come from the #403 run on the same server
([`../rulev2-qwen35-9b-kangtegong-seeds-1-2`](../rulev2-qwen35-9b-kangtegong-seeds-1-2/)). Run by @kangtegong on two
RTX 3090s, 16–17 December 2026. Win = solved within 20 steps.

The plan is the one accepted in #404: the comment of 15 December 01:50 UTC with the changes of 01:59 UTC and the
amendment of 04:55 UTC.

**Short answer.** The places help. The rule with the place sentence beats the bare rule by +0.110 [+0.049, +0.171].
Whether they close more than half of the gap to the walkthroughs stays open: +0.032 [−0.014, +0.078]. The procedure
still adds a lot once the places are given: +0.210 [+0.135, +0.285]. In the outcome table of the plan this reads
"places help; how much of the gap they close stays open". Descriptively, the sentence closes 0.110 of the 0.157 gap.
With it, the agent fails without a `take` command for the object as rarely as with the walkthroughs. Most of what is left of
the gap is in the heating task.

## Games won

Out of 300 games per seed; within 50 steps in brackets.

| Arm | Seed 1 | Seed 2 | Both seeds |
|---|---:|---:|---:|
| `none` (#403) | 119 | 126 | 245 (346) |
| `placebo` (#403) | 115 | 118 | 233 (350) |
| `type_rule` (#403) | 162 | 167 | 329 (435) |
| `retrieved_task` (#403) | 215 | 208 | 423 (490) |
| `places_only` | 133 | 136 | 269 (358) |
| `rule_places` | 204 | 191 | 395 (469) |

## The three tests

Fixed in #404 before the run: seeds 1 and 2 averaged within each game, intervals clustered by floor plan (94 plans)
and adjusted for three tests (z = 2.394). Tests 1 and 2 are read as positive, negative or inconclusive; test 3 as in
#357, with a margin of ±0.12.

| Test | Result | Reading | Within 50 steps |
|---|---|---|---|
| 1. `rule_places` − `type_rule` | +0.110 [+0.049, +0.171] | positive | +0.057 [+0.006, +0.108] |
| 2. `rule_places` − ½ (`type_rule` + `retrieved_task`) | +0.032 [−0.014, +0.078] | inconclusive | +0.011 [−0.031, +0.053] |
| 3. `rule_places` − `places_only` | +0.210 [+0.135, +0.285] | positive | +0.185 [+0.108, +0.262] |

The plan expected +0.125 and +0.056 for tests 1 and 2 if the list gives all of the place effect of a walkthrough, and
+0.062 and −0.006 if it gives half. The result lies between the two. The standard errors were smaller than the plan
assumed (0.025 and 0.019 against 0.028 and 0.025).

Without the two games in which the environment reports a win that the task did not reach (`odd_win_game` in
[`data/lab/alfworld-short-v1/per_unit.csv`](../../lab/alfworld-short-v1/per_unit.csv), as asked in #404), 298 games:
+0.112 [+0.051, +0.174], +0.035 [−0.011, +0.082] and +0.210 [+0.134, +0.286]. The outcome is the same. The review of
#447 found four more such games: six games have a win within 20 steps that ends on `clean`, `cool` or `heat`, 16 wins
over all arms and both seeds (the two above, the pan in floor plan 13 and the mugs in floor plans 2, 14 and 19).
Without all six, 294 games: +0.114 [+0.052, +0.176], +0.036 [−0.012, +0.083] and +0.199 [+0.123, +0.275]. The outcome
is again the same.

Each seed alone (95%, not adjusted):

| Seed | Test 1 | Test 2 | Test 3 |
|---|---|---|---|
| 1 | +0.140 [+0.081, +0.199] | +0.052 [+0.010, +0.094] | +0.237 [+0.165, +0.308] |
| 2 | +0.080 [+0.021, +0.139] | +0.012 [−0.037, +0.060] | +0.183 [+0.120, +0.247] |

## Where the list is right

Descriptive (95%). The list names a kind of place that holds the object at the start in 235 games, the count after the
correction in #357. In the other 65 it is wrong, or missing (the two games without a list).

| Games | n | Test 1 | Test 2 | Test 3 |
|---|---:|---|---|---|
| list right | 235 | +0.157 [+0.103, +0.212] | +0.071 [+0.029, +0.113] | +0.260 [+0.188, +0.331] |
| list wrong or missing | 65 | −0.062 [−0.156, +0.032] | −0.112 [−0.200, −0.023] | +0.031 [−0.041, +0.102] |

The plan named a sharper check: if places are what helps, `rule_places` should beat `retrieved_task` where the list is
right and the shown walkthroughs point to a wrong place, and lose in the reverse case. The walkthroughs differ by seed,
so the groups are counted per seed:

| Seed | List right, walkthroughs wrong | List wrong or missing, walkthroughs right |
|---|---|---|
| 1 | +0.125 [+0.016, +0.234] (72 games) | −0.263 [−0.511, −0.015] (19 games) |
| 2 | +0.175 [+0.038, +0.311] (63 games) | −0.300 [−0.769, +0.169] (10 games) |

Both go the predicted way. The plan counted 67 and 12 games with seed 0 and the labels before the correction. The
groups are not randomised, and the second one is small.

## Finding the object

Per game and seed (600 per arm), within 20 steps. The counts are of `take` commands for an object of the target type;
the game can refuse such a command, so a command is not always a pickup. "No `take` command" means that the episode
failed and the agent never asked for the object; it is the same count as the `search_exhausted` tag of
[`failure_tags.py`](../../../tools/alfworld_cpu/failure_tags.py) (#333).

| Arm | Failed | Failed, no `take` command for the object | A `take` command for it by step 5 | Tag `skipped_transform` |
|---|---:|---:|---:|---:|
| `none` | 355 | 190 | 0.383 | 94 |
| `placebo` | 367 | 195 | 0.397 | 87 |
| `type_rule` | 271 | 178 | 0.427 | 21 |
| `retrieved_task` | 177 | 101 | 0.610 | 19 |
| `places_only` | 331 | 109 | 0.575 | 147 |
| `rule_places` | 205 | 101 | 0.655 | 41 |

With the place sentence the agent fails without a `take` command for the object as rarely as with the walkthroughs,
101 and 101 times, against 178 with the bare rule. `places_only` also finds the object, but without the procedure it often skips
the cleaning, heating or cooling. All tags are in `analysis_output.txt`.

## Task types

Share of games won, the two seeds averaged:

| Type | n | `type_rule` | `retrieved_task` | `places_only` | `rule_places` | `rule_places` − `type_rule` (95%) |
|---|---:|---:|---:|---:|---:|---|
| look at in light | 50 | 0.710 | 0.890 | 0.670 | 0.790 | +0.080 [−0.019, +0.179] |
| pick and place | 46 | 0.870 | 0.946 | 0.935 | 0.913 | +0.043 [−0.029, +0.116] |
| clean | 53 | 0.472 | 0.528 | 0.311 | 0.632 | +0.160 [+0.040, +0.281] |
| cool | 49 | 0.388 | 0.663 | 0.041 | 0.684 | +0.296 [+0.181, +0.411] |
| heat | 49 | 0.224 | 0.510 | 0.041 | 0.255 | +0.031 [−0.030, +0.091] |
| two objects | 53 | 0.642 | 0.717 | 0.708 | 0.689 | +0.047 [−0.077, +0.172] |

In cleaning and cooling the rule with places does as well as the walkthroughs or better. In heating it stays near the
bare rule and far below the walkthroughs. Six types are many comparisons; read this as a pointer.

## Drift between the two batches

`type_rule` again on blocks 10 and 14, both seeds (80 episodes, 40 games: 20 with two objects, 18 cooling and 2
heating), mixed into this batch: 0.5875 won here and 0.5625 in #403 on the same games and seeds, a difference of +0.025
[−0.066, +0.116] (95%, game-seed pairs clustered by floor plan). 11 games changed, 12 game-seed pairs. Not tested, as
planned. The interval includes 0.110, so this check cannot rule out a drift as large as test 1.

## Other descriptive numbers

- `retrieved_task` − `rule_places`: +0.047 [+0.007, +0.086]. `places_only` − `placebo`: +0.060 [+0.022, +0.098].
  `places_only` − `type_rule`: −0.100 [−0.157, −0.043] (95%).
- Answers cut off by the 2,048-token limit, per step: 0.138 (`places_only`) and 0.130 (`rule_places`); 0.107 (`none`),
  0.111 (`placebo`), 0.123 (`type_rule`) and 0.132 (`retrieved_task`) in the #403 records. Untagged answers that were not cut off: at most 0.0006 per step.
- Block length: the largest relative difference from the `retrieved_task` block is 0.0085 (tolerance 0.03).
- Two games have an object that the bank never takes (a vase and a watering can). There `rule_places` shows the
  `type_rule` block and `places_only` the `placebo` block, as planned. Both games stay in.

## What to know before using these numbers

- **The same 300 games**, one model (Qwen3.5-9B, thinking off) and one prompt.
- **Two batches.** The new arms are compared with arms of the #403 batch. The drift check above cannot rule out a drift as large as test 1.
- **The list is by type** ("countertop"), not by instance, and comes from the bank's walkthroughs only.
- **The splits are not randomised.** Only the three tests are the confirmatory result.
- **The companion run of the lab** (`data/lab/alfworld-short-v1`, Qwen3-4B) was posted in #404 before this run started.
  The plan and the runner were final before that, and nothing was changed after it.

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16, the checkpoint of #399 and #403 |
| Server | the same vLLM 0.33.0 process as #403, not restarted in between; tensor parallel 2, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'` |
| Hardware | two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07; ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12 |
| Runner | `tools/alfworld_ladder/rule_v2/src/places_agent.py` on `main` at `11f2652`, unchanged. It refuses to start unless the ten files that decide what the agent sees match their pinned digests. Eight of them, all but the two place files, have the same digests as in the checkout of the #403 run |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes |
| Time | 16 December 17:19 UTC to 17 December 02:54 UTC, 9.6 hours, 11.4 minutes per episode on average with 32 in parallel |

The batch went through the runner in pieces of 120 jobs, each in a new process, and then once more as a whole to re-run
any job that had ended in an error. None had.

## Files

- `batch.jsonl`, `records.jsonl`: the 1,280 jobs and episodes with their full action sequences, unedited. Every job has
  exactly one record.
- `run.log`: the start of every piece, with the folder of the output files removed.
- `summary.json`: the decision rule, written by
  `places_agent.py summary --records records.jsonl --base-records <#403 folder>/records-s1.jsonl <#403 folder>/records-s2.jsonl`.
- `replay.py`, `replay_output.txt`: every action sequence played again in ALFWorld on a CPU. All 1,280 episodes
  reproduce `won`, the winning step and the number of steps.
- `analysis.py`, `analysis_output.txt`: the checks, the three tests and every number of this README. Standard library
  only. It calls `summarize` of the merged runner and checks that it gives `summary.json`.

From a checkout of `main` at `11f2652` with this folder and the #403 folder added:

```bash
python data/contrib/places404-qwen35-9b-kangtegong/analysis.py
cd data/contrib/places404-qwen35-9b-kangtegong
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
```
