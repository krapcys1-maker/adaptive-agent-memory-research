# The 54 games of #403 with the place hidden

A small test proposed in the review of
[PR #446](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/446), with its rule fixed there before
the run. In 54 of the 300 RULE-V2 games, the walkthroughs shown in one seed of #403 point to a right kind of place and
those of the other seed do not. This run plays `loc_masked` of #357 (the same two walkthroughs, with the place where each
found its object replaced by the symbol P) on these 54 games with seeds 1 and 2: 108 episodes on Qwen3.5-9B, run by
@kangtegong on 17 December 2026 with the server and settings of #403 and #404.

**Short answer.** The gap falls from 18 to −3. By the rule of the review, the named place steers the first move. With
the place hidden, the seed whose walkthroughs point to a right place also no longer wins more games: 28 against 33,
where the same walkthroughs with the place visible won 37 against 27.

## The rule and the result

The rule, as fixed in the review: with the place visible (`retrieved_task` in #403), the first move goes to a right kind
of place in 31 games in the seed with a right place and in 13 in the other seed. If the named place steers the first
move, this gap of 18 falls to 5 or less when the place is hidden. If it stays at 12 or more, something else in the
walkthroughs does it. Between 6 and 11 it is open.

The first move is the first `go to` of the episode. It goes to a right kind of place if a receptacle of that type holds
an object of the target type at the start of the game.

| Arm | Seed with a right place | Other seed | Gap |
|---|---:|---:|---:|
| `retrieved_task` (#403, place visible) | 31 | 13 | +18 |
| `loc_masked` (this run, place hidden) | 21 | 24 | −3 |
| `type_rule` (#403) | 19 | 21 | −2 |
| `placebo` (#403) | 21 | 21 | 0 |
| `none` (#403) | 22 | 19 | +3 |

With the place hidden, the gap is as small as in the arms that show no walkthrough.

## Descriptive

Games won within 20 steps, of 54 (within 50 in brackets):

| Arm | Seed with a right place | Other seed |
|---|---:|---:|
| `retrieved_task` (#403) | 37 (43) | 27 (34) |
| `loc_masked` (this run) | 28 (38) | 33 (36) |
| `type_rule` (#403) | 26 (33) | 30 (35) |
| `placebo` (#403) | 17 (27) | 17 (28) |
| `none` (#403) | 22 (29) | 17 (28) |

The first move goes to a right kind of place:

| Arm | In both seeds | Only in the seed with a right place | Only in the other seed | In neither |
|---|---:|---:|---:|---:|
| `retrieved_task` (#403) | 10 | 21 | 3 | 20 |
| `loc_masked` (this run) | 18 | 3 | 6 | 27 |

Answers cut off by the 2,048-token limit, per step on these 54 games: 0.168 for `loc_masked`, against 0.156 for
`retrieved_task`, 0.131 for `type_rule`, 0.105 for `placebo` and 0.107 for `none` in #403. Untagged answers that were not
cut off: at most 0.0004 per step.

## What to know before using these numbers

- **54 games, one sample per game and seed.** The two seeds differ in which walkthroughs are shown, so the two groups
  are not randomised. Within a game, `retrieved_task` and `loc_masked` show the same walkthroughs in the same seed
  (108 of 108), and only the place differs.
- **Two batches.** The other arms come from the #403 run, made on the same server on 15–16 December. In #404 the same
  server gave `type_rule` 0.5875 again against 0.5625 in #403 on 80 episodes.
- **The rule counts the first move only.** It says where the agent looks first, not why it wins.

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16, the checkpoint of #399, #403 and #404 |
| Server | the same vLLM 0.33.0 process as #403 and #404, not restarted in between; tensor parallel 2, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'` |
| Hardware | two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07; ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12 |
| Runner | `tools/alfworld_ladder/rule_v2/src/stale_agent.py` on `main` at `11f2652`, unchanged |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes |
| Time | 17 December 04:19–05:09 UTC, 12.4 minutes per episode on average with 32 in parallel |

The batch is `stale_agent.py batch --arms loc_masked --seed N` for N = 1 and 2, kept to the 54 games, then
`stale_agent.py run` twice (the second pass found nothing left to run).

## Files

- `batch.jsonl`, `records.jsonl`: the 108 jobs and episodes with their full action sequences, unedited.
- `run.log`: the log of the run, with the folder of the output files removed.
- `replay.py`, `replay_output.txt`: every action sequence played again in ALFWorld on a CPU. All 108 episodes
  reproduce `won`, the winning step and the number of steps.
- `analysis.py`, `analysis_output.txt`: the checks, the rule and every number of this README. Standard library only.

From a checkout of `main` at `11f2652` with this folder and the #403 folder added:

```bash
python data/contrib/masked54-qwen35-9b-kangtegong/analysis.py
cd data/contrib/masked54-qwen35-9b-kangtegong
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
```
