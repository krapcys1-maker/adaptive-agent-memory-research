# #404 with seed 0 on Qwen3.5-9B: the rule with usual places next to #399

The optional part of the plan of [#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404):
"if the cards are free, I also run the two new arms with seed 0 (600 episodes), for a descriptive comparison with #399
only". `rule_places` and `places_only` on the 300 RULE-V2 games with seed 0, 600 episodes on Qwen3.5-9B, run by
@kangtegong on 17 December 2026. `none`, `placebo`, `type_rule` and `retrieved_task` come from the #399 run
([`../rulev2-qwen35-9b-kangtegong-b1-15`](../rulev2-qwen35-9b-kangtegong-b1-15/)). Win = solved within 20 steps.

**Nothing here is a test.** The decision of #404 uses seeds 1 and 2 only (#447,
[`../places404-qwen35-9b-kangtegong`](../places404-qwen35-9b-kangtegong/)). Seed 0 is reported next to it.

**Short answer.** On seed 0 the rule with the place sentence won 198 games, as many as the two walkthroughs of #399
(199). Read with the outcome table of the plan, seed 0 alone would say "the list closes more than half of the gap:
mainly places", one step further than seeds 1 and 2. The sharper check that the plan named for seed 0 goes the
predicted way.

## Games won

Of 300 games; within 50 steps in brackets.

| Arm | Seed 0 | Source |
|---|---:|---|
| `none` | 109 (166) | #399 |
| `placebo` | 121 (167) | #399 |
| `type_rule` | 158 (218) | #399 |
| `retrieved_task` | 199 (241) | #399 |
| `places_only` | 130 (170) | this run |
| `rule_places` | 198 (233) | this run |

## The three contrasts of the plan on seed 0

Paired by game, clustered by floor plan, with the z of the plan (2.394), descriptive:

| Contrast | 20 steps | Reading | 50 steps |
|---|---|---|---|
| `rule_places` − `type_rule` | +0.133 [+0.054, +0.212] | positive | +0.050 [−0.003, +0.103] |
| `rule_places` − ½ (`type_rule` + `retrieved_task`) | +0.065 [+0.002, +0.128] | positive | +0.012 [−0.028, +0.052] |
| `rule_places` − `places_only` | +0.227 [+0.146, +0.308] | positive | +0.210 [+0.126, +0.294] |

With seeds 1 and 2 (#447) the second contrast was +0.032 [−0.014, +0.078] and its interval included 0.

Other contrasts (95%): `retrieved_task` − `rule_places` +0.003 [−0.051, +0.058], `places_only` − `placebo` +0.030
[−0.017, +0.077], `places_only` − `type_rule` −0.093 [−0.154, −0.033].

## Where the list is right

| Games | n | `rule_places` − `type_rule` | − ½ (`type_rule` + `retrieved_task`) | − `places_only` |
|---|---:|---|---|---|
| list right | 235 | +0.191 [+0.119, +0.264] | +0.113 [+0.055, +0.171] | +0.281 [+0.203, +0.359] |
| list wrong or missing | 65 | −0.077 [−0.186, +0.032] | −0.108 [−0.211, −0.005] | +0.031 [−0.081, +0.143] |

The plan named a sharper check for seed 0: `rule_places` should beat `retrieved_task` where the list is right and the
shown walkthroughs point to a wrong place, and lose in the reverse case. With the labels corrected in #426:

| Games | n | `rule_places` − `retrieved_task` (95%) | Games gained / lost |
|---|---:|---|---|
| list right, walkthroughs wrong | 67 | +0.209 [+0.072, +0.346] | 17 / 3 |
| list wrong or missing, walkthroughs right | 16 | −0.312 [−0.596, −0.029] | 1 / 6 |

Both go the predicted way. The plan counted 67 and 12 games with the labels before the correction.

## `take` commands for the object

Within 20 steps, of 300 games. The game can refuse a `take` command, so a command is not always a pickup.

| Arm | Failed | Failed, no `take` command for the object | A `take` command for it by step 5 |
|---|---:|---:|---:|
| `none` | 191 | 107 | 0.367 |
| `placebo` | 179 | 102 | 0.393 |
| `type_rule` | 142 | 88 | 0.460 |
| `retrieved_task` | 101 | 56 | 0.600 |
| `places_only` | 170 | 53 | 0.550 |
| `rule_places` | 102 | 46 | 0.657 |

## What to know before using these numbers

- **Not a test.** The plan decides with seeds 1 and 2. Seed 0 is one more sample per game, and the idea of #404 came
  from the failure analysis of seed 0 runs (#384).
- **Two runs.** The #399 arms were played three days earlier with another start of the same server. In #404 the drift
  check could not rule out a difference between batches as large as the first contrast.
- **The same 300 games**, one model, one prompt.

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16, the checkpoint of #399 |
| Server | the vLLM 0.33.0 process of #403 and #404; the same flags as #399: tensor parallel 2, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'` |
| Hardware | two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07; ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12 |
| Runner | `tools/alfworld_ladder/rule_v2/src/places_agent.py` on `main` at `11f2652`, unchanged (the commit of #447) |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes |
| Time | 17 December 05:29–10:07 UTC, 11.9 minutes per episode on average with 32 in parallel |

The batch has both new arms with seed 0 on all 300 games in block order, the order of `places_agent.py batch`. It went
through `places_agent.py run` in pieces of 120 jobs, then once more as a whole; no job had ended in an error.

## Files

- `batch.jsonl`, `records.jsonl`: the 600 jobs and episodes with their full action sequences, unedited.
- `run.log`: the start of every piece, with the folder of the output files removed.
- `replay.py`, `replay_output.txt`: every action sequence played again in ALFWorld on a CPU. All 600 episodes reproduce
  `won`, the winning step and the number of steps.
- `analysis.py`, `analysis_output.txt`: the checks and every number of this README except the seed 1 and 2 value from
  #447. Standard library only.

From a checkout of `main` with this folder added:

```bash
python data/contrib/places404-seed0-qwen35-9b-kangtegong/analysis.py
cd data/contrib/places404-seed0-qwen35-9b-kangtegong
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
```
