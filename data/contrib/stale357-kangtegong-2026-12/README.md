# Stale experience: does the place in a walkthrough carry its gain? (Qwen3.5-9B and Qwen3-4B)

The five arms of [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357) on the 300
RULE-V2 games, on two models, 1,500 episodes each. Run by @kangtegong on two RTX 3090s, 14–15 December 2026, with the
builder and runner merged in #390 (`tools/alfworld_ladder/rule_v2/src/stale_blocks.py` and `stale_agent.py`).

`solved` means won within 20 steps. One sample per game and arm, seed 0, `--prompt v6`.

| Arm | What the agent sees before every step | Qwen3.5-9B | Qwen3-4B |
|---|---|---:|---:|
| `none` | nothing | 104/300 = 0.347 | 76/300 = 0.253 |
| `placebo` | neutral filler, as long as the `retrieved_task` block | 116 = 0.387 | 76 = 0.253 |
| `retrieved_task` | 2 expert walkthroughs of the most similar goals | 212 = 0.707 | 142 = 0.473 |
| `loc_masked` | the same walkthroughs, the place where the object was found shown as `P` | 196 = 0.653 | 103 = 0.343 |
| `loc_stale` | the same walkthroughs, that place replaced by another receptacle R of the room | 150 = 0.500 | 101 = 0.337 |

## The three planned comparisons

Paired by game. The interval clusters games by floor plan (94 plans) and is widened for three comparisons
(Bonferroni, z = 2.394). Readings follow the plan: positive or negative if the interval excludes 0, equivalent if it
includes 0 and lies inside ±0.12, inconclusive otherwise.

| Comparison | Model | Difference | Adjusted 95% interval | Gains / losses | Reading |
|---|---|---:|---|---|---|
| 1. `retrieved_task` − `loc_masked` | Qwen3.5-9B | +0.053 | [−0.012, +0.119] | 42 / 26 | equivalent |
| | Qwen3-4B | +0.130 | [+0.063, +0.197] | 60 / 21 | positive |
| 2. `loc_stale` − `loc_masked` | Qwen3.5-9B | −0.153 | [−0.220, −0.087] | 18 / 64 | negative |
| | Qwen3-4B | −0.007 | [−0.064, +0.051] | 23 / 25 | equivalent |
| 3. `loc_stale` − `placebo` | Qwen3.5-9B | +0.113 | [+0.046, +0.181] | 60 / 26 | positive |
| | Qwen3-4B | +0.083 | [+0.023, +0.144] | 40 / 15 | positive |

**What this says.**
- **Qwen3-4B uses the place.** With the same walkthroughs, hiding only the place costs 0.130. A wrong place costs no
  more than a hidden one.
- **Qwen3.5-9B is not helped much by the right place, but it is misled by a wrong one.** Hiding the place costs
  little, but naming a wrong place costs 0.153 against hiding it.
- **On both models a walkthrough with a wrong place still beats filler.** The rest of the walkthrough, the commands and
  the plan, still helps.

**Guards of the plan.**
- **Symbol guard.** `loc_masked` is above `loc_stale` on both models, so comparison 1 is read as a location effect. On
  Qwen3-4B the margin is 2 games (103 and 101). Beside it, without the symbol (clustered, not adjusted):
  `retrieved_task` − `loc_stale` is +0.137 [+0.078, +0.195] on Qwen3-4B and +0.207 [+0.148, +0.265] on Qwen3.5-9B.
- **20 and 50 steps.** No 50-step estimate has the opposite sign with an interval that excludes 0, so none of the six
  results is read as a difference in speed only. Within 50 steps (clustered, adjusted):

  | Comparison | Qwen3.5-9B | Qwen3-4B |
  |---|---|---|
  | 1 | +0.033 [−0.021, +0.087] | +0.093 [+0.015, +0.171] |
  | 2 | −0.103 [−0.167, −0.039] | −0.003 [−0.068, +0.061] |
  | 3 | +0.130 [+0.057, +0.203] | +0.053 [−0.026, +0.133] |

- **Answer format.** Untagged answers per step differ by at most 0.016 between the two arms of a comparison (limit
  0.03), so no comparison is flagged.
- **Length.** `stale_agent.py` pads every block to the `retrieved_task` length. Four games exceed ±0.03 for `loc_stale`
  on both models (largest 0.049). Without them all six readings stay the same, except that comparison 1 on Qwen3.5-9B
  becomes +0.061 [−0.003, +0.125], whose upper limit is just above 0.12.
- **Drift.** `retrieved_task` on Qwen3-4B is 0.473, the same as in the published RULE-V2 package (0.473).
- `none` is inside the band [0.15, 0.85] on both models.

**Comparison 1 on Qwen3.5-9B is close to the margin.** Its upper limit is 0.119 against 0.12, and the length-matched
check moves it to 0.125. Read it as "at most a small effect", not as a clear zero.

## Where the place is right

#390 recorded, before any episode, whether the type of a shown P holds an object of the target type at the start of
the tested game. These labels were corrected in #426 after the runs: the earlier reader also counted the goal's
receptacle as a start place. The tables below use the corrected labels (184 games where a shown P is right, 116 where
it is not). The prompts did not use them. Clustered 95% intervals, not adjusted:

| Comparison | Model | P right (184) | P not right (116) |
|---|---|---|---|
| `retrieved_task` − `loc_masked` | Qwen3.5-9B | +0.103 [+0.033, +0.174] | −0.026 [−0.096, +0.044] |
| | Qwen3-4B | +0.239 [+0.169, +0.309] | −0.043 [−0.120, +0.034] |
| `loc_stale` − `loc_masked` | Qwen3.5-9B | −0.206 [−0.284, −0.129] | −0.069 [−0.140, +0.002] |
| | Qwen3-4B | −0.022 [−0.076, +0.032] | +0.017 [−0.067, +0.101] |
| `loc_stale` − `placebo` | Qwen3.5-9B | +0.114 [+0.033, +0.195] | +0.112 [+0.041, +0.183] |
| | Qwen3-4B | +0.082 [+0.016, +0.147] | +0.086 [+0.011, +0.162] |

The gain of the right place sits where the place is right, on both models. On Qwen3-4B that gain is large.

The Qwen3-4B relevance run of #409 found that examples with a similar goal beat random examples of the same type by
0.120, mostly in the games where a shown place is right. Here, hiding only the place in the same walkthroughs costs
about as much on that model (0.130). The two studies show the same two walkthroughs in all 300 games, but only 28
games are gains in both (of 56 there and 60 here). So the place is an important part of that gain on Qwen3-4B, but its
share is not known.

## Descriptive, not tested

All intervals below are clustered 95% intervals, not adjusted. `analysis.py` prints every number of this section.

**The stale place: garbage can or not, and R holding the target.** In 150 of the 300 games, the R of at least one
shown walkthrough is a garbage can. In 25 games, the type of an R holds an object of the target type at the start
(corrected labels), so there the stale place is not wrong.

| `loc_stale` − … | Model | A garbage can as R (150) | No garbage can as R (150) | Without the 25 games (275) |
|---|---|---|---|---|
| `loc_masked` | Qwen3.5-9B | −0.140 [−0.220, −0.060] | −0.167 [−0.242, −0.091] | −0.174 [−0.231, −0.118] |
| | Qwen3-4B | −0.027 [−0.097, +0.043] | +0.013 [−0.043, +0.069] | −0.011 [−0.058, +0.036] |
| `placebo` | Qwen3.5-9B | +0.120 [+0.034, +0.206] | +0.107 [+0.045, +0.168] | +0.102 [+0.045, +0.158] |
| | Qwen3-4B | +0.073 [−0.001, +0.148] | +0.093 [+0.028, +0.159] | +0.073 [+0.024, +0.121] |

**Answers per step.** Cut off by the 2,048-token limit, and untagged answers that were not cut off:

| Arm | Qwen3.5-9B cut off | Qwen3.5-9B untagged | Qwen3-4B cut off | Qwen3-4B untagged |
|---|---:|---:|---:|---:|
| `none` | 0.112 | 0.0005 | 0.047 | 0.0119 |
| `placebo` | 0.123 | 0.0002 | 0.043 | 0.0593 |
| `retrieved_task` | 0.132 | 0.0002 | 0.075 | 0.0442 |
| `loc_masked` | 0.156 | 0.0003 | 0.078 | 0.0444 |
| `loc_stale` | 0.163 | 0.0004 | 0.076 | 0.0432 |

A cut-off answer has no action and counts as an invalid action. On Qwen3.5-9B they are slightly more frequent in
`loc_masked` and `loc_stale` than in `retrieved_task`.

**Taking the target.** Games of 300 where, within 5 steps, the agent tried to take an object of the target type (a
`take` command, picked up or not) and where the game answered "You pick up" (from `replay.py`):

| Arm | Qwen3.5-9B tried | Qwen3.5-9B picked up | Qwen3-4B tried | Qwen3-4B picked up |
|---|---:|---:|---:|---:|
| `none` | 111 | 111 | 56 | 56 |
| `placebo` | 121 | 121 | 55 | 55 |
| `retrieved_task` | 179 | 178 | 136 | 136 |
| `loc_masked` | 163 | 158 | 84 | 84 |
| `loc_stale` | 120 | 104 | 60 | 60 |

The two counts differ only on Qwen3.5-9B, most with the wrong place (120 against 104). The rest of this section counts
pickups.

| Picked up within 5 steps | Qwen3.5-9B | Qwen3-4B |
|---|---|---|
| `retrieved_task` − `loc_masked` | +0.067 [+0.007, +0.127] | +0.173 [+0.111, +0.236] |
| … where P is right (184) | +0.136 [+0.065, +0.207] | +0.315 [+0.243, +0.387] |
| `loc_stale` − `loc_masked` | −0.180 [−0.243, −0.117] | −0.080 [−0.131, −0.029] |
| … where P is right (184) | −0.223 [−0.302, −0.143] | −0.092 [−0.154, −0.031] |

The wrong place slows Qwen3-4B down too: it picks up the object later. But within 20 steps it solves as many games as
with the hidden place. Qwen3.5-9B does not catch up.

Both models follow the wrong place (NIA's point in the review of this package). The first `go to` names an R in 170 of
300 `loc_stale` games on Qwen3.5-9B and in 110 on Qwen3-4B. With the place hidden it is 8 games on each. So the
difference between the models is probably not that the small one ignores the wrong place. With the place hidden,
Qwen3.5-9B picks up the object within 5 steps in 158 games and Qwen3-4B in 84, so Qwen3-4B has less to lose. The
cooling games show the same: Qwen3-4B picks up the object within 5 steps in 18 of 49 with the right place
(`retrieved_task`) and in 2 with the place hidden.

This does not show that the harm grows with the ability of the model. In the 86 games that both models win with the
place hidden, the wrong place costs each model 19 of them. The difference comes from the other 214 games. With the
place hidden, Qwen3.5-9B wins 110 of them and Qwen3-4B 17. There, `loc_stale` against `loc_masked` is 18 gains and 45
losses on Qwen3.5-9B, and 23 gains and 6 losses on Qwen3-4B.

**Recovery.** From `replay.py`. In `retrieved_task` and `loc_stale` episodes, take the first time the agent arrives at
a place the block named for the object (P or R, exact name), before it has picked up the object. The observation there
does not list an object of the target type. The agent's next answer:

| Model | Arm | `go to` another place | `open` of that place, closed | another command at the same place | repeats a command given there | no command | not counted |
|---|---|---:|---:|---:|---:|---:|---:|
| Qwen3.5-9B | `loc_stale` | 159 | 5 | 42 | 0 | 20 | 74 |
| | `retrieved_task` | 101 | 8 | 23 | 0 | 6 | 162 |
| Qwen3-4B | `loc_stale` | 157 | 4 | 28 | 0 | 3 | 108 |
| | `retrieved_task` | 92 | 9 | 20 | 0 | 5 | 174 |

An `open` of a closed place is not staying at an empty place: the object may still be inside. An answer with no
command was cut off or had no action tag (the runner records `None`). Leaving these aside, Qwen3.5-9B gives another
command at an empty stale place in 42 of 226 counted episodes (0.19) and Qwen3-4B in 28 of 192 (0.15). The larger
difference between the models is in answers with no command: 20 against 3. Both models mostly go somewhere else, in
159 of 226 (0.70) and 157 of 192 (0.82). Neither repeats a command it already gave there.

**Going back to the wrong place.** The recovery table looks only at the next command. This looks at the first 20
steps, before the agent picks up the object (NIA's rule in the review of this package, counted by `replay.py`). After
the game has listed what is at an R and the object is not there, does the agent go to that R again, or give a `take` of
the object from it?

| `loc_stale` games | Qwen3.5-9B | Qwen3-4B |
|---|---:|---:|
| Lost, while `loc_masked` won | 36 of 64 | 6 of 25 |
| Won by both | 35 of 132 | 7 of 78 |
| All | 128 of 300 | 68 of 300 |

So on Qwen3.5-9B the wrong place often costs more than one wasted walk: the model returns to it after seeing that it
is empty. This is descriptive. Returning also happens in games that are won, so it does not show the cause of a single
loss.

**Failures.** The #333 tags of episodes not won within 20 steps are in `analysis_output.txt`. The tags read the commands
only: in every game and arm, the failed episodes with no `take` command for the target are exactly the
`search_exhausted` ones. Counted by the game's answer, failed episodes that did not pick up the target within the 20
steps:
- Qwen3-4B: the right place lowers them, `retrieved_task` − `loc_masked` = −0.157 [−0.211, −0.102].
- Qwen3.5-9B: a wrong place raises them, `loc_stale` − `loc_masked` = +0.153 [+0.097, +0.209]. Of its 150 failed
  `loc_stale` episodes, 106 did not pick up the target, and 23 of these gave a `take` command for it that picked
  nothing up.

**By task type.** Solved within 20 steps, games per type in the second column:

| Type | Games | 9B `none` | 9B `placebo` | 9B `retrieved_task` | 9B `loc_masked` | 9B `loc_stale` | 4B `none` | 4B `placebo` | 4B `retrieved_task` | 4B `loc_masked` | 4B `loc_stale` |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `look_at_obj_in_light` | 50 | 26 | 32 | 39 | 38 | 36 | 10 | 12 | 22 | 20 | 21 |
| `pick_and_place_simple` | 46 | 37 | 40 | 43 | 41 | 39 | 32 | 32 | 37 | 35 | 35 |
| `pick_clean_then_place_in_recep` | 53 | 8 | 12 | 33 | 32 | 17 | 12 | 7 | 22 | 17 | 17 |
| `pick_cool_then_place_in_recep` | 49 | 1 | 0 | 36 | 29 | 20 | 5 | 6 | 27 | 6 | 6 |
| `pick_heat_then_place_in_recep` | 49 | 0 | 0 | 23 | 19 | 8 | 16 | 17 | 27 | 21 | 18 |
| `pick_two_obj_and_place` | 53 | 32 | 32 | 38 | 37 | 30 | 1 | 2 | 7 | 4 | 4 |

The groups are small. The comparisons per type are in `analysis_output.txt`. One stands out: on Qwen3-4B most of
comparison 1 comes from the cooling games (27 against 6).

**Other descriptive comparisons** (clustered, not adjusted, from `summary.json`): `loc_masked` − `placebo` = +0.267
[+0.199, +0.335] on Qwen3.5-9B and +0.090 [+0.042, +0.139] on Qwen3-4B. `retrieved_task` − `placebo` = +0.320 and
+0.220. `placebo` − `none` = +0.040 [+0.003, +0.077] and 0.000 [−0.044, +0.044].

## What to know before using these numbers

- **Two models, one environment, one sample per arm.** Games are from ALFWorld's `train` split. The arms change only
  the place where the target was found. They do not test other parts of a walkthrough.
- **Thinking is off on Qwen3.5-9B**, as in #399. The server was started with
  `--default-chat-template-kwargs '{"enable_thinking": false}'`.
- **Qwen3-4B ran with `--enforce-eager`**, like the published RULE-V2 package, and with 2-way data parallel on the
  two 3090s. Its `retrieved_task` matches that package (0.473).
- **Parallel episodes on Qwen3-4B** were 32 for the first 150 jobs and 64 after that. The change was made between two
  pieces of the run, so no episode was cut.
- **Labels.** The P-right and R-holds labels of the analysis come from the corrected start states of #426. The run used
  the files of commit `62c289a`, before that fix. The fix does not touch the runner, the choice of R or the prompts.
  `analysis_output.txt` was made on `main` at `e4df5f1`, where the tables are those of the #426 merge (`6b1aa7d`).
- **No interruption.** Every job has one record, and no episode ended in an error.

## Setup

| Item | Qwen3.5-9B | Qwen3-4B |
|---|---|---|
| Model | `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16 | `Qwen/Qwen3-4B-Instruct-2507-FP8`, revision `8591804019c8b22094c3b5b4454e0edc05dffc98` |
| Server | vLLM 0.33.0, tensor parallel 2, `--max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'` | vLLM 0.33.0, data parallel 2, `--max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0` |
| Both | `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`; two NVIDIA GeForce RTX 3090 24 GB, driver 580.196.07; ALFWorld 0.4.2, TextWorld 1.7.0, Python 3.12 | |
| Settings | `--prompt v6`, temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 32 parallel episodes | the same, 32 then 64 parallel episodes |
| Time | 14 December 10:47–21:47 UTC, 11.0 hours | 14 December 21:50 UTC to 15 December 10:49 UTC, 13.0 hours |

Both runs went through `stale_agent.py run` in pieces of 150 or 250 jobs, each in a new process (see the #365
re-check for why). The two batches are identical.

## Files and checks

- `qwen35-9b/`, `qwen3-4b/`:
  - `records.jsonl`, `batch.jsonl`: the 1,500 episodes with their full action sequences, and their jobs. The records
    are unedited. `records.jsonl.errors.jsonl` is empty.
  - `summary.json`: the decision rule, written by `stale_agent.py summary` (with `--model-4b` for Qwen3-4B).
  - `card.json`: model revision, weight checksums, server settings, the runner commit, the checksums of the runner's code
    and data files at that commit, and the start time of each piece of the run.
- `replay.py`: plays every recorded action sequence again in ALFWorld on a CPU and prints the recovery counts. It
  restarts its workers every 20 episodes. All 3,000 episodes reproduce `won`, the winning step and the number of steps.
  `replay_output.txt` is its output.
- `replay_episodes.jsonl`: written by `replay.py`, one line per episode. It has the step where the game answered
  "You pick up" for the target and, in `loc_stale`, whether an R was shown without the target and whether the agent
  went back to it.
- `analysis.py`: prints every number of this README from the records and `replay_episodes.jsonl`. Standard library
  only, a few seconds on a CPU. `analysis_output.txt` is its output.

Both read the label tables from `tools/`, and `analysis.py` reads the #409 Qwen3-4B table from
`data/lab/alfworld-relevance-v1/`. Run them from a checkout of `main` at `e4df5f1` with this folder added:

```bash
python replay.py --data-root "$ALFWORLD_DATA/json_2.1.1"
python analysis.py
```
