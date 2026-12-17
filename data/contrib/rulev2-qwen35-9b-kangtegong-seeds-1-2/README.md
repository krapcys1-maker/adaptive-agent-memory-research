# #403 on Qwen3.5-9B: RULE-V2 again with seeds 1 and 2

The four arms of [#403](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/403) (`none`, `placebo`,
`type_rule`, `retrieved_task`) on the 300 RULE-V2 games, seeds 1 and 2, 2,400 episodes. Seed 0 is #399. Run by
@kangtegong on two RTX 3090s, 15–16 December 2026, with the setup of #399. Win = solved within 20 steps.

**Short answer.** Both tests of #403 are confirmed. Two walkthroughs beat the rule card by +0.157 [+0.100, +0.213],
seeds averaged. The lead is larger where a shown walkthrough points to a right kind of place, by +0.195
[+0.076, +0.315], with the place computed for each seed as #403 asks. Read literally, with one row per game, the plan
gives +0.181 [+0.043, +0.318], also confirmed (see below). The seed also changes which walkthroughs are shown, and in
54 games only one of the two seeds shows a right place. In the same game, the walkthroughs did better in that seed
(37 against 27 wins), while the rule card did not (26 against 30). An easier game cannot explain that part, but the
place is not the only thing that changes there, and part of it can be luck.

## Games won

| Arm | Seed 0 (#399) | Seed 1 | Seed 2 |
|---|---:|---:|---:|
| `none` | 109 | 119 | 126 |
| `placebo` | 121 | 115 | 118 |
| `type_rule` | 158 | 162 | 167 |
| `retrieved_task` | 199 | 215 | 208 |

Within 50 steps: 166, 167, 218, 241 (seed 0); 173, 176, 220, 245 (seed 1); 173, 174, 215, 245 (seed 2).

## The two tests

Fixed in #403 before the run: seeds 1 and 2 only, intervals clustered by floor plan (94 plans) and adjusted for two
tests (z = 2.241). Seed 0 suggested the questions and is shown next to them, not pooled.

| Test | Result | Reading |
|---|---|---|
| 1. `retrieved_task` − `type_rule`, seeds averaged within each game | +0.157 [+0.100, +0.213] | confirmed |
| 2. The same lead where a shown walkthrough points to a right kind of place, minus the lead elsewhere | +0.195 [+0.076, +0.315] | confirmed |
| 2, one row per game (the plan read literally) | +0.181 [+0.043, +0.318] | confirmed |

#403 expected about +0.14 for test 1, and for test 2 about +0.15 if examples show where to look and about 0 if the
split was luck.

Each seed alone (95%, not adjusted):

| Seed | Test 1 | Games gained / lost | Right place in | Lead there | Lead elsewhere | Test 2 |
|---|---|---:|---:|---:|---:|---|
| 0 (#399) | +0.137 [+0.075, +0.198] | 63 / 22 | 184 | +0.212 | +0.017 | +0.195 [+0.082, +0.307] |
| 1 | +0.177 [+0.112, +0.241] | 73 / 20 | 182 | +0.253 | +0.059 | +0.193 [+0.063, +0.324] |
| 2 | +0.137 [+0.080, +0.193] | 62 / 21 | 182 | +0.214 | +0.017 | +0.197 [+0.076, +0.318] |

## How the place was counted

The seed also breaks ties between walkthroughs that match the goal equally well, so some games show other
walkthroughs in another seed. As #403 asks, the place labels were made again for each seed with the code that made the
seed 0 table:

```bash
cd tools/alfworld_ladder/rule_v2/src
python stale_agent.py pr-table --seed 1 --out <this folder>/place_table_s1.csv
python stale_agent.py pr-table --seed 2 --out <this folder>/place_table_s2.csv
```

On `main` at `79d0e63` the same command with `--seed 0` gives the committed `data/stale_pr_table.csv` byte for byte.
The two new tables list the walkthroughs that every `retrieved_task` record shows (300 of 300 in each seed). A game
counts as "right place" if at least one shown walkthrough takes its own object from a kind of receptacle that holds an
object of the tested game's target type at the start (the labels as corrected in #426).

**One choice the plan did not make.** #403 averages the two seeds within each game, but a game can have a right place
in one seed and not in the other (54 of 300 games). For test 2 the unit is therefore a game in one seed, with that
seed's label; both seeds of a game are in the same cluster. I chose this when writing the analysis, after the run.

Read literally, the plan keeps one row per game. Then a game's label is the share of seeds that show a right place (0,
½ or 1), and test 2 is the slope of the averaged lead on that share: +0.181 [+0.043, +0.318] (z = 2.241), also
confirmed. This reading was suggested in the review of #446. `analysis.py` prints two more ways next to it:

| Test 2, other ways | Lead with a right place | Elsewhere | Difference (z = 2.241) |
|---|---:|---:|---|
| The 246 games with the same label in both seeds, seeds averaged | +0.239 (155 games) | +0.066 (91) | +0.173 [+0.035, +0.310] |
| The seed 0 labels for every game, seeds averaged (#403 asks not to do this) | +0.190 (184) | +0.103 (116) | +0.087 [−0.033, +0.207] |

The seed 0 labels describe walkthroughs that seeds 1 and 2 did not always show, and with them the difference is about
half as large. Each seed alone gives about +0.19 with its own labels (table above). So the lead follows the
walkthroughs that were shown, not only the game.

## The same game with other walkthroughs

Descriptive, chosen after the results. In the 54 games where only one seed shows a right place, the lead in that seed
minus the lead in the other seed is +0.259 [+0.052, +0.466] (95%, clustered). `retrieved_task` won 37 of these games
in the seed with a right place and 27 in the other. `type_rule` sees no walkthrough and won 26 and 30. The game and
the model are the same in both seeds, so here the difference does not come from easier games.

The place is not the only thing that changes, though (points from the review of #446):

| 54 games, wins in the seed with a right place / in the other seed | Games | `none` | `placebo` | `type_rule` | `retrieved_task` |
|---|---:|---:|---:|---:|---:|
| all | 54 | 22 / 17 | 17 / 17 | 26 / 30 | 37 / 27 |
| the first walkthrough is the same in both seeds | 26 | 10 / 8 | 8 / 9 | 14 / 15 | 16 / 15 |
| the first walkthrough changes | 28 | 12 / 9 | 9 / 8 | 12 / 15 | 21 / 12 |

- Most of the difference comes from the games in which the first walkthrough changes, so it can come from other
  differences between the shown walkthroughs, not only from the place.
- `none` has the same prompt in both seeds and still won 22 against 17, so part of it can be luck.
- The rule text is the same in both seeds, but its padding is not: the first prompt of `type_rule` is the same in both
  seeds in only 4 of the 54 games.
- 54 games are few.

## How much one run moves

Games with the same outcome (won within 20 steps or not), of 300:

| Arm | Seeds 1 and 2 agree | All three seeds agree | Won in seed 0, lost in both new seeds | Lost in seed 0, won in both |
|---|---:|---:|---:|---:|
| `none` | 265 | 243 | 6 | 16 |
| `placebo` | 265 | 244 | 12 | 9 |
| `type_rule` | 251 | 219 | 13 | 19 |
| `retrieved_task` | 247 | 218 | 8 | 21 |

`retrieved_task` gains a game over `type_rule` in all three seeds in 22 games and loses one in all three in 1.

## Other descriptive numbers

- Within 50 steps, `retrieved_task` − `type_rule` is +0.092 [+0.052, +0.132] (seeds averaged, 95%).
- `retrieved_task` against filler and against no memory, seeds averaged (95%): +0.317 [+0.254, +0.379] and
  +0.297 [+0.237, +0.356] within 20 steps, +0.233 [+0.168, +0.298] and +0.240 [+0.178, +0.302] within 50.
- Answers cut off by the 2,048-token limit, per step: 0.109 and 0.106 (`none`), 0.110 and 0.113 (`placebo`),
  0.122 and 0.125 (`type_rule`), 0.128 and 0.135 (`retrieved_task`) in seeds 1 and 2. Untagged answers that were not
  cut off: at most 0.0007 per step.
- Block length: the largest relative difference from the `retrieved_task` block is 0.0085 (tolerance 0.03).

## What to know before using these numbers

- **The same 300 games.** As #403 says, this measures the luck of a run, not how memory works on new games.
- **One model.** Qwen3.5-9B, thinking off, as in #399.
- **The groups of test 2 are not randomised.** The 54 games above are the closest this run gets to a fair comparison.
  #357 changes only the place and tests it directly.
- **The unit of test 2** was chosen after the run (see above). All four ways are printed.

## Setup

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16, the checkpoint of #399 |
| Server | vLLM 0.33.0, tensor parallel 2, `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'` |
| Hardware | two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07; ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12 |
| Runner | `tools/alfworld_ladder/rule_v2/` on `main` at `e4df5f1`, unchanged; file digests in `card-s1.json` and `card-s2.json`, the same as in #399 and on `79d0e63` |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes |
| Time | seed 1: 15 December 19:13 UTC to 16 December 03:57 UTC; seed 2: 16 December 03:57–12:38 UTC; 17.4 hours, 11.2 minutes per episode on average with 32 in parallel |

Each seed went through the runner in pieces of 120 jobs, each in a new process (see the #365 re-check), with the
commands of #403 (`rule_agent.py batch --seed N --arms none,placebo,type_rule,retrieved_task`, then `run`).

## Files

- `batch-s1.jsonl`, `batch-s2.jsonl`, `records-s1.jsonl`, `records-s2.jsonl`: the jobs and the 2,400 episodes with
  their full action sequences, unedited. Every job has exactly one record.
- `run.log`: the start of every piece, with the folder of the output files removed. No piece found a job already
  done, so no episode was restarted.
- `card-s1.json`, `summary-s1.json`, `card-s2.json`, `summary-s2.json`: written by
  `rule_agent.py summary --records records-sN.jsonl --card-dir`, one seed per summary. Their intervals are neither
  clustered nor adjusted. `card` lists every GPU in the machine; the server ran on the two RTX 3090s only.
- `place_table_s1.csv`, `place_table_s2.csv`: the place labels of each seed (above).
- `replay.py`, `replay_output.txt`: every action sequence played again in ALFWorld on a CPU. All 2,400 episodes
  reproduce `won`, the winning step and the number of steps.
- `analysis.py`, `analysis_output.txt`: the two tests and every number of this README. Standard library only. It reads
  the #399 records for seed 0.

From a checkout of `main` at `79d0e63` with this folder added:

```bash
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
python analysis.py
```
