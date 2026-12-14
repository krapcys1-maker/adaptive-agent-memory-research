# RULE-V2 on Qwen3.5-9B: rule, demonstration or own experience

The six arms of [RULE-V2](../../../tools/alfworld_ladder/rule_v2/README.md) on Qwen3.5-9B, all 15 blocks (300 games,
1,800 episodes), for [#359](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/359). Run by
@kangtegong on two RTX 3090s, 13–14 December 2026.

`solved` means won within 20 steps. One sample per game and arm, seed 0. Thinking is off (see Setup).

| Arm | What the agent sees before every step | Solved | Solved within 50 steps |
|---|---|---:|---:|
| `none` | nothing | 109/300 = 0.363 | 0.553 |
| `placebo` | neutral filler, as long as the `retrieved_task` block | 121/300 = 0.403 | 0.557 |
| `type_rule` | the procedure of the task type, padded with filler | 158/300 = 0.527 | 0.727 |
| `type_rule_bare` | the same procedure, no filler | 160/300 = 0.533 | 0.727 |
| `retrieved_self` | 2 of the model's own earlier successful episodes | 165/300 = 0.550 | 0.713 |
| `retrieved_task` | 2 expert walkthroughs of the most similar goals | 199/300 = 0.663 | 0.803 |

## The four planned comparisons

These are the same four comparisons as in the Qwen3-4B package. The interval clusters games by floor plan (94 plans)
and is widened for four comparisons (Bonferroni). `recheck.py` also prints the plain interval.

| Comparison | Difference | Adjusted 95% interval | Gains / losses | Reading |
|---|---:|---|---|---|
| `retrieved_task` − `type_rule` | +0.137 | [+0.059, +0.215] | 63 / 22 | Concrete walkthroughs beat the task-type rule |
| `type_rule_bare` − `none` | +0.170 | [+0.100, +0.240] | 66 / 15 | The short rule helped this model |
| `retrieved_self` − `retrieved_task` | −0.113 | [−0.193, −0.033] | 29 / 63 | The model's own episodes helped less than expert walkthroughs |
| `retrieved_task` − `placebo` | +0.260 | [+0.156, +0.364] | 94 / 16 | Walkthroughs beat filler of matched length |

Unlike the Qwen3-4B run, the arms do not differ in answer format here. No arm gave an answer without an action tag
other than answers cut off by the token limit (0.000 per step in every arm). Cut-off answers are covered below.

Descriptive, outside that family (clustered intervals, not adjusted): `retrieved_self` − `placebo` = +0.147
[+0.085, +0.209]; `type_rule` − `none` = +0.163 [+0.108, +0.218]; `placebo` − `none` = +0.040 [+0.001, +0.079].

**The lead over the rule is smaller at 50 steps, but still there.** With all 50 steps (descriptive, clustered 95%
intervals, not adjusted), `retrieved_task` − `type_rule` is +0.077 [+0.029, +0.125] and `retrieved_task` −
`type_rule_bare` is +0.077 [+0.026, +0.128]. In the Qwen3-4B run both intervals included 0 at 50 steps.
`retrieved_task` − `placebo` is +0.247 [+0.171, +0.322], `retrieved_self` − `retrieved_task` is −0.090
[−0.143, −0.037] and `type_rule_bare` − `none` is +0.173 [+0.102, +0.244].

**Next to Qwen3-4B and Claude Haiku 5.5.** On the same 300 games, all three runs find that walkthroughs beat the rule
(+0.137 here, +0.157 for Qwen3-4B, +0.157 for Haiku) and beat matched filler. They differ on the bare rule: +0.170
here, +0.077 for Qwen3-4B and 0.000 for Haiku. Own episodes against expert walkthroughs: −0.113 here, −0.053 with an
interval that includes 0 for Qwen3-4B, −0.010 for Haiku. The Haiku run uses a different prompt, so compare the pattern,
not the levels.

### Solved by task type

| Type | Games | `none` | `placebo` | `type_rule` | `type_rule_bare` | `retrieved_self` | `retrieved_task` |
|---|---:|---:|---:|---:|---:|---:|---:|
| `look_at_obj_in_light` | 50 | 31 | 34 | 34 | 37 | 37 | 40 |
| `pick_and_place_simple` | 46 | 38 | 37 | 41 | 38 | 40 | 42 |
| `pick_clean_then_place_in_recep` | 53 | 10 | 13 | 21 | 20 | 29 | 25 |
| `pick_cool_then_place_in_recep` | 49 | 1 | 1 | 22 | 19 | 15 | 35 |
| `pick_heat_then_place_in_recep` | 49 | 0 | 0 | 10 | 13 | 6 | 19 |
| `pick_two_obj_and_place` | 53 | 29 | 36 | 30 | 33 | 38 | 38 |

These counts are descriptive. With nothing or with filler, the model solved 0 of 49 heating games and 1 of 49 cooling
games within 20 steps. Every arm with a procedure or with episodes solved some of both.

## What to know before using these numbers

- **Thinking is off.** Qwen3.5 thinks by default. The server was started with
  `--default-chat-template-kwargs '{"enable_thinking": false}'`, so the runner and its prompts stay unchanged. With
  thinking on, the results would be a different cell.
- **`--prompt v6`, not HARD.** The issue's rule is to switch when `none` wins fewer than 15% of a block within 20
  steps. Both HARD-mode record sets are kept apart from the main run:
  - `hard_block1_records.jsonl`: block 1, arm `none`, 20 games; won 2, 1 within 20 steps (0.050), invalid actions
    per step 0.604.
  - `hard_build_records.jsonl`: stage 1 in HARD mode, all 350 bank games and all six task types; won 37, 13 within 20
    steps (0.037), invalid actions per step 0.544. Same jobs as `build_batch.jsonl`. I ran it because block 1 is all
    lamp-inspection games.

  Everything else uses `--prompt v6`, the same prompt as the Qwen3-4B package.
- **`none` within 20 steps** on the 300 games: 109/300 = 0.363, inside the band [0.15, 0.85]. The stage-1 figure,
  0.366, is from the 350 bank games.
- **Cut-off answers.** Answers that reached the 2,048-token limit, per step: 0.105 for `none`, 0.120 for `placebo`,
  0.126 for `retrieved_self`, 0.131 for `type_rule`, 0.145 for `type_rule_bare` and 0.145 for `retrieved_task`
  (Qwen3-4B: 0.037 to 0.068). The model sometimes keeps reasoning until the limit. A cut-off answer has no action and
  counts as an invalid action, so these are most of the invalid actions: 0.129 per step for `none`, 0.154 for
  `placebo`, 0.188 for `type_rule_bare`, 0.192 for `type_rule` and `retrieved_self`, 0.224 for `retrieved_task`. They
  are more frequent with memory, so they lower the memory arms rather than raise them.
- **No interruption.** Every job has one record, and no episode ended in an error.
- **One model, one environment, one sample per arm.** Games are from ALFWorld's `train` split.

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16 |
| Hardware | Two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07, Linux |
| Server | vLLM 0.33.0, tensor parallel 2, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'` |
| Environment | ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12.11 |
| Runner | `tools/alfworld_ladder/rule_v2/` unchanged; file digests in `card.json` |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes |
| Self bank | Stage 1 won 192 of 350 bank games, 0.366 within 20 steps (allowed band 0.15–0.85) |
| Length match | Largest relative difference from the `retrieved_task` block: 0.0076 `placebo`, 0.0083 `type_rule`, 0.0136 `retrieved_self` (tolerance 0.03) |
| Time | Stage 1: 13 December 18:47–21:38 UTC. Main run: 13 December 21:39 UTC to 14 December 10:45 UTC, 13.1 hours; 11.3 minutes per episode on average with 32 in parallel |

The main run went through the runner in pieces of 120 jobs, each in a new process. Every finished episode leaves a
34.7 MB library copy that its process holds until it exits (see the #365 re-check), so a single process for all 1,800
episodes would have filled the disk.

## Files and checks

- `records.jsonl`, `batch.jsonl`: the 1,800 episodes with their full action sequences, and their jobs. `batch.jsonl`
  is the 15 block files joined in order. The records are unedited.
- `build_records.jsonl`, `build_batch.jsonl`, `self_bank.jsonl`: stage 1, the model's own episodes.
- `hard_block1_records.jsonl`, `hard_block1_batch.jsonl`, `hard_build_records.jsonl`: the two HARD-mode sets.
- `card.json`, `summary.json`: written by `rule_agent.py summary`. Its intervals are neither clustered nor adjusted.
  `card.json` lists every GPU in the machine; the server ran on the two RTX 3090s only.
- `recheck.py`: recomputes every result above from the records. Standard library only, a few seconds on a CPU.
- `replay.py`: plays every recorded action sequence again in ALFWorld on a CPU and restarts its workers every 20
  episodes. On a CPU with 6 workers, all 2,520 recorded episodes reproduce `won`, the winning step and the number of
  steps (1,800 main, 350 stage 1, 20 and 350 HARD), in 37 minutes.

```bash
python recheck.py
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
```
