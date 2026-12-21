# RULE-V2 on Qwen3-4B, seeds 1 and 2 (#403)

Two more seeds of RULE-V2 on Qwen3-4B-Instruct-2507 (FP8), played on one RTX 3060 from 17 to 19 December 2026. The
plan and the decision rule are those of #403, the same that @kangtegong ran on Qwen3.5-9B
([package](../rulev2-qwen35-9b-kangtegong-seeds-1-2/README.md)). Seed 0 of this model is
[rulev2-qwen3-4b-krapcys1-maker-b1-15](../rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md). The runner, the scripts
`replay.py` and `analysis.py` and the place labels are the same as in the 9B package; only the model and the seed 0
folder differ.

**Short answer.** Both tests of #403 are confirmed on this model too. Two solved walkthroughs with a similar goal beat
the one-sentence task-type rule by **+13.0 points** within 20 steps (seeds 1 and 2 averaged, interval +7.2 to +18.8,
two tests adjusted). The lead sits where a shown walkthrough points to a right kind of place: there it is +23.9
points, elsewhere −3.8, a difference of **+27.7** (+17.2 to +38.2). Over the whole game of 50 steps the lead over the
rule is +4.2 (−0.8 to +9.2), so it is not shown there.

## Wins within 20 steps (of 300 games); within 50 in brackets

| arm | seed 0 | seed 1 | seed 2 |
|---|---:|---:|---:|
| no memory (`none`) | 79 (154) | 76 (152) | 77 (146) |
| filler (`placebo`) | 72 (151) | 73 (148) | 75 (139) |
| one-sentence rule (`type_rule`) | 95 (175) | 100 (176) | 99 (176) |
| two similar walkthroughs (`retrieved_task`) | 142 (187) | 138 (196) | 139 (181) |

The totals within 20 steps are close in the three seeds; single games change more (see below), and over 50 steps the
lead over the rule is +6.7 points in seed 1 and +1.7 in seed 2. Seed 0 is reported, not tested. These are the same 300
games that earlier studies used, so this repeats the result with new seeds, not on new games.

## The two tests of #403

Win = solved within 20 steps; intervals clustered by floor plan and adjusted for two tests (z = 2.241).

1. **`retrieved_task` − `type_rule`**, seeds averaged within each game: **+0.130 [+0.072, +0.188], confirmed.** Seed 1
   alone +0.127 (62 games gained, 24 lost), seed 2 alone +0.133 (63 / 23); seed 0 was +0.157 (63 / 16).
2. **The lead where a walkthrough points to a right kind of place, minus the lead elsewhere**, a game in one seed as
   the unit, labels made again for each seed: right place +0.239 (364 game-seeds), other −0.038 (236); difference
   **+0.277 [+0.172, +0.382], confirmed.** The literal reading of the plan (one row per game, seeds averaged) gives a
   slope of +0.333 [+0.212, +0.454]; only the 246 games with the same label in both seeds give +0.317
   [+0.197, +0.437].

The place labels of seeds 1 and 2 are byte-identical to those of the 9B package, as they must be: they depend on the
seed and the memory bank, not on the model.

## Described (95%, no verdict)

- Against filler and no memory, seeds averaged: `retrieved_task` − `placebo` +21.5 points [+16.6, +26.4] and − `none`
  +20.7 [+16.1, +25.3] within 20 steps; +15.0 and +13.2 within 50 steps.
- The filler does not help: 72–75 wins against 76–79 without memory within 20 steps.
- Where the label differs between seeds 1 and 2 (54 games, same game, other walkthroughs), the lead in the seed with a
  right place minus the lead in the other is +3.7 points [−13.6, +21.0]: too few games to say anything.
- The outcome repeats less with walkthroughs: seeds 1 and 2 agree in 247 of 300 games with `retrieved_task`, 263–267
  with the other arms.
- Answers without an action tag: 10.5–10.8% of steps with the rule, 4.6–4.9% with walkthroughs, 1.3% without memory.

## What this adds

With seed 0, RULE-V2 on Qwen3-4B now has three seeds, as Qwen3.5-9B has (#399, #446). On both models a solved example
beats one sentence about the task type within 20 steps, and the lead is found in the games where a shown example points
to a right kind of place. That is a comparison of different games, not a shown cause: labels taken from the other
examples of seed 0 also split the games (+19.1 points, +7.5 to +30.7), and inside the same game the difference is small
and uncertain (+3.7, above). It is not a test of whether the agent learns: the walkthroughs are fixed and shown before every step.

## How it was run

| | |
|---|---|
| Model | `Qwen/Qwen3-4B-Instruct-2507-FP8`, revision as in seed 0 |
| Server | vLLM 0.33.0 on one NVIDIA GeForce RTX 3060 12 GB, `--max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0`, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0` |
| Runner | `tools/alfworld_ladder/rule_v2/` at `71e3d71`, `--prompt v6`, 16 parallel episodes; file digests in `card-s1.json` and `card-s2.json` |
| Commands | per block of 20 games and each seed: `rule_agent.py batch --seed N --block B --arms none,placebo,type_rule,retrieved_task`, then `guarded_run.py rule_v2 run --prompt v6` |
| Time | 2026-12-17 07:26 UTC to 2026-12-19 15:44 UTC, one server start, 30 blocks, every block exited 0 |

## Files

- `batch-s1.jsonl`, `batch-s2.jsonl`: the jobs of the 15 blocks of each seed, joined in block order.
- `records-s1.jsonl`, `records-s2.jsonl`: the 2,400 episodes with their full action sequences, unedited. Every job has
  exactly one record.
- `card-s1.json`, `summary-s1.json`, `card-s2.json`, `summary-s2.json`: from `rule_agent.py summary --records
  records-sN.jsonl --card-dir`, one seed per summary; their intervals are neither clustered nor adjusted.
- `place_table_s1.csv`, `place_table_s2.csv`: `stale_agent.py pr-table --seed N`.
- `replay.py`, `replay_output.txt`: every action sequence played again in ALFWorld on a CPU. All 2,400 episodes
  reproduce `won`, the winning step and the number of steps.
- `analysis.py`, `analysis_output.txt`: the two tests and every number of this README; standard library only. It reads
  the seed 0 records from the folder named above.
- `run.log`: the run log, with local paths removed.

From a checkout of `main` with this folder:

```bash
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
python analysis.py
```
