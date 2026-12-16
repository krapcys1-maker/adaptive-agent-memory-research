# RULE-V2 on Qwen3-4B: rule, demonstration or own experience

The six arms of [RULE-V2](../../../tools/alfworld_ladder/rule_v2/README.md) on an open 4B model, all 15 blocks
(300 games, 1,800 episodes), for [#359](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/359).
Run by the maintainer on their own consumer card, 10–12 December 2026.

`solved` means won within 20 steps. One sample per game and arm, seed 0.

| Arm | What the agent sees before every step | Solved | Solved within 50 steps |
|---|---|---:|---:|
| `none` | nothing | 79/300 = 0.263 | 0.513 |
| `placebo` | neutral filler, as long as the `retrieved_task` block | 72/300 = 0.240 | 0.503 |
| `type_rule` | the procedure of the task type, padded with filler | 95/300 = 0.317 | 0.583 |
| `type_rule_bare` | the same procedure, no filler | 102/300 = 0.340 | 0.617 |
| `retrieved_self` | 2 of the model's own earlier successful episodes | 126/300 = 0.420 | 0.560 |
| `retrieved_task` | 2 expert walkthroughs of the most similar goals | 142/300 = 0.473 | 0.623 |

## The four planned comparisons

The comparisons, the equivalence margin (±0.12) and the rule for switching the prompt were written down before the
run in a private note; they were not registered publicly. The interval clusters games by floor plan (94 plans) and is
widened for four comparisons (Bonferroni). `recheck.py` also prints the plain interval.

| Comparison | Difference | Adjusted 95% interval | Gains / losses | Reading |
|---|---:|---|---|---|
| `retrieved_task` − `type_rule` | +0.157 | [+0.081, +0.233] | 63 / 16 | Concrete walkthroughs beat the task-type rule |
| `type_rule_bare` − `none` | +0.077 | [+0.018, +0.136] | 42 / 19 | The short rule helped this model a little |
| `retrieved_self` − `retrieved_task` | −0.053 | [−0.125, +0.018] | 34 / 50 | Inconclusive: neither a difference nor equivalence |
| `retrieved_task` − `placebo` | +0.233 | [+0.174, +0.293] | 77 / 7 | Walkthroughs beat filler of matched length |

Two of these comparisons also differ in answer format. Untagged answers per step were 0.115 for `type_rule` against
0.050 for `retrieved_task`, and 0.073 for `type_rule_bare` against 0.012 for `none`. Both gaps exceed the project's
tolerance of 0.03, so format may explain part of these two differences.

Descriptive, outside that family (clustered intervals, not adjusted): `retrieved_self` − `placebo` = +0.180
[+0.129, +0.231]; `type_rule` − `none` = +0.053 [−0.001, +0.108]; `placebo` − `none` = −0.023 [−0.062, +0.016].

**The lead over the rule holds at 20 steps, not at 50.** With the full 50 steps (descriptive, clustered 95% intervals,
not adjusted), `retrieved_task` − `type_rule` is +0.040 [−0.017, +0.097] and `retrieved_task` − `type_rule_bare` is
+0.007 [−0.052, +0.065]. So this run shows that walkthroughs help the model finish sooner than the rule does. It does
not show that they solve more games when time is not short. `retrieved_task` − `placebo` stays positive at +0.120
[+0.062, +0.178], and `retrieved_self` − `retrieved_task` is −0.063 [−0.115, −0.012].

**Next to Claude Haiku 5.5.** In the [lab's run](../../lab/autolab-alfworld-api-haiku-rule-v2/README.md) on the same
300 games, walkthroughs also beat the rule (+0.157), but the bare rule added nothing (0.000). The two runs use
different prompts (below), so compare the pattern, not the levels. Two models cannot show whether capability makes
the difference.

### Solved by task type

| Type | Games | `none` | `placebo` | `type_rule` | `type_rule_bare` | `retrieved_self` | `retrieved_task` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `look_at_obj_in_light` | 50 | 10 | 10 | 19 | 19 | 20 | 25 |
| `pick_and_place_simple` | 46 | 34 | 33 | 30 | 32 | 35 | 39 |
| `pick_clean_then_place_in_recep` | 53 | 12 | 10 | 16 | 16 | 19 | 21 |
| `pick_cool_then_place_in_recep` | 49 | 3 | 5 | 7 | 8 | 21 | 27 |
| `pick_heat_then_place_in_recep` | 49 | 15 | 13 | 21 | 19 | 27 | 25 |
| `pick_two_obj_and_place` | 53 | 5 | 1 | 2 | 8 | 4 | 5 |

These counts are descriptive. On `pick_two_obj_and_place` no arm solved more than 8 of 53 games.

## What to know before using these numbers

- **Different prompt from the Haiku run.** The first attempt used the default `--prompt hard` and won 0 of 94 stage-1
  games, even within 50 steps. Under the rule set in advance (below 0.15, switch) it was stopped, and everything above
  uses `--prompt v6`: the admissible-action list and reasoning. The 94 records are in
  `hard_aborted_build_records.jsonl`.
- **One interruption.** On 12 December at 12:43 UTC the run stopped with 1,751 of 1,800 records, because the session
  that had started it ended. It resumed five minutes later with the same settings and self bank. Up to 16 episodes of
  block 15 that were in progress were played again from the start. Shorter episodes were more likely to have been saved
  before the stop, so block 15 could be slightly biased. Blocks 1–14 were complete by then, and on those 280 games
  alone the four readings are the same.
- **More invalid actions with memory.** The rate per step was 0.132 for `none`, 0.196 for `placebo`, 0.192 for
  `type_rule_bare`, 0.239 for `type_rule`, 0.282 for `retrieved_self` and 0.314 for `retrieved_task`. The arms with the most invalid actions still solved the most games.
- **The arms differ in answer format.** Answers per step without an action tag, not counting those cut off by the token
  limit: 0.012 for `none`, 0.045 for `retrieved_self`, 0.050 for `retrieved_task`, 0.065 for `placebo`, 0.073 for
  `type_rule_bare` and 0.115 for `type_rule`. The gap is above the 0.03 tolerance the lab uses in two of the planned
  comparisons, `retrieved_task` − `type_rule` and `type_rule_bare` − `none`, so part of those differences may come
  from format. `retrieved_task` − `type_rule_bare` is within the tolerance: +0.133 [+0.075, +0.192] at 20 steps
  (descriptive).
- **One model, one environment, one sample per arm.** Games are from ALFWorld's `train` split; no `valid_seen` or
  `valid_unseen` game was used.
- **Rechecked by @kangtegong** (#388) with separate code and a replay of all 2,244 episodes. The numbers agree
  ([report](../kangtegong-rulev2-qwen-recheck-2026-12/README.md)).

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3-4B-Instruct-2507-FP8`, revision `8591804019c8b22094c3b5b4454e0edc05dffc98` |
| Hardware | One NVIDIA GeForce RTX 3060 12 GB, driver 616.92, WSL 2 |
| Server | vLLM 0.33.0, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0` |
| Environment | ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12.3 |
| Runner | `tools/alfworld_ladder/rule_v2/` as merged in #358; file digests in `card.json` |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 16 parallel episodes |
| Self bank | Stage 1 won 158 of 350 bank games, 0.263 within 20 steps (allowed band 0.15–0.85) |
| Length match | Largest relative difference from the `retrieved_task` block: 0.012 (contract 0.03) |
| Time | About 46 hours from the start of stage 1 to the last record; 18.8 minutes per episode with 16 in parallel |

## Files and checks

- `records.jsonl`, `batch.jsonl`: the 1,800 episodes with their full action sequences, and their jobs. `batch.jsonl` is
  the 15 block files joined in order. The records are unedited.
- `build_records.jsonl`, `build_batch.jsonl`, `self_bank.jsonl`: stage 1, the model's own episodes.
- `card.json`, `summary.json`: written by `rule_agent.py summary`. Its intervals are neither clustered nor adjusted.
- `recheck.py`: recomputes every result above from the records. Standard library only, a few seconds on a CPU.
- `replay.py`: plays every recorded action sequence again in ALFWorld on a CPU (about 25
  minutes with 10 workers). On 12 December all 2,244 episodes (1,800 + 350 + 94) reproduced `won`, the winning step and
  the number of steps. That run needed about 78 GB of free disk, because each finished episode holds 34.7 MB until its
  worker exits. @kangtegong found this (#388) and wrote
  [`replay_recycled.py`](../kangtegong-rulev2-qwen-recheck-2026-12/replay_recycled.py). Since 14 December `replay.py`
  also restarts each worker after 20 episodes; the comparison is unchanged.

```bash
python recheck.py
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
```
