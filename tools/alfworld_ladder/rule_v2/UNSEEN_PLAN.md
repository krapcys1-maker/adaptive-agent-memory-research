# Plan: the one confirmation on `valid_unseen`, and a prediction of which help is enough

**Status:** plan, prediction, code and simulated chances, written on 19 December 2026. The games are closed: no game, goal
or list of names of `valid_unseen` was opened for this plan. The numbers of games come from the ALFWorld paper.
Opening them and renting a machine need the maintainer's approval, which is not given yet. Review: #276.

## Why

All our ALFWorld results come from rooms of the `train` split, the same rooms as the solved games in the memory bank.
`valid_unseen` has other rooms. It is used once. The run answers two questions:

1. Do the main results hold in rooms that the memory bank has never seen?
2. Can we say **before** the games are played which help an agent needs: nothing, one rule about the task type, or two
   solved examples?

## The decision

### Five claims about the effect

| | First | Second | Won within |
|---|---|---|---|
| 1 | two walkthroughs with the most similar goals (`retrieved_task`) | nothing in memory (`none`) | 20 steps |
| 2 | `retrieved_task` | neutral filler of about the same length (`placebo`) | 20 steps |
| 3 | `retrieved_task` | two random walkthroughs of the same task type (`random_same_type`) | 20 steps |
| 4 | `retrieved_task` | `none` | 50 steps, the whole game |
| 5 | `retrieved_task` | the rule for the task type, padded to the same length (`type_rule`) | 20 steps |

Claims 1 to 4 are those of the [285-game confirmation](CONFIRM_PLAN.md). Claim 5 is the comparison of RULE-V2 (#403). The
five share a 5% error, so each interval has a 99% level. Each model is judged alone, with its own 5%: over both models the chance
of one wrong verdict is up to 10%.

- **confirmed**: the interval lies above 0, and the mean lead stays above 0 when any one room is left out;
- **contradicted**: the same, below 0;
- **not confirmed, open**: anything else. "Open" does not mean "no difference".

### One test of the prediction

The prediction is in [`data/unseen_prediction.json`](data/unseen_prediction.json), SHA-256
`c56874533e9455f2edbdc55545c5e1d43ef48d2248a9eafce2a886c418ec2f2a`. A program made it from published `train` results only
(`unseen_analysis.py predict-from-train`, RULE-V2, 300 games, three seeds, both models). The runner refuses to open the
games if the file has another digest.

> **Prediction.** Solved examples add most over the rule for **cooling** and **heating**. In the other four task types they
> add less.

A hit means: **examples speed up cooling and heating, so that more of these games are won within 20 steps.** It does not mean
that examples are needed there, nor that the smallest sufficient help can be predicted in general.

How it was chosen: the task types where examples beat the rule by 10 points or more in **both** models.

| Examples − rule on `train`, 20 steps | Qwen3-4B | Qwen3.5-9B | Predicted |
|---|---:|---:|---|
| cool, then place | +36.1 | +27.2 | larger gain |
| heat, then place | +14.3 | +25.2 | larger gain |
| look at an object under a lamp | +8.7 | +16.0 | smaller gain |
| place an object | +10.9 | +5.8 | smaller gain |
| place two objects | +8.8 | +10.1 | smaller gain |
| clean, then place | +5.7 | +6.3 | smaller gain |

We had expected cleaning to need examples too, because it also has a step on the way. The `train` results say
otherwise, and the prediction follows them.

**The choice is not stable.** With one seed alone, the same rule picks lamp and cooling (seed 0), cooling and heating (seed 1), or
lamp, cooling and heating (seed 2). Within 50 steps, all seeds together, it picks only the lamp. The lead of the examples shrinks
there, it does not disappear: cooling +10.2 (Qwen3-4B) and +9.5 (Qwen3.5-9B), heating +2.7 and +21.1. On `train` the difference between the two groups is +16.7 points within 20 steps and +6.7 within 50.

**The test.** The mean lead of examples over the rule in cooling and heating games, minus the mean lead in the other
games. Each game enters once, with its lead averaged over the two models; 95% interval; its own 5% error.
Above 0: **the prediction holds**. Below 0: **the prediction is wrong**. Otherwise: **open**. It needs both models. A verdict
also needs the same sign of the difference (its value, without an interval) in two more places, otherwise it is open:

- inside the rooms that have cooling or heating games, the kitchens (on `train`: +20 points);
- for each of the two models alone (on `train`: +16.8 and +16.6).

The test is about the difference between the two groups. It does not show that the rule equals the examples in the other
types: there the examples led by 6 to 16 points on `train`.

**What the test cannot separate.** Cooling and heating happen only in kitchens, and the split has 4 rooms. Read the test as one
kitchen against the rest: all 44 games in one room. The condition inside the kitchens helps against a kitchen where examples help
more with everything. It does not turn one kitchen into many. If games of one room are alike in their lead (correlation 0.03 or 0.10),
the test gives a wrong verdict in about 10% or 19% of cases instead of 5%. On `train` this correlation was 0.07, an imprecise number
(about 3 games in a room), so a wrong verdict of this kind is a real possibility.

**Described next to it, without a verdict:** the same difference within 50 steps; for both groups the gain as a share of the room
that the rule leaves, (examples − rule) / (1 − rule), because a gain is easier where the rule wins little; for each model and task type the smallest help to which no larger help adds
10 points, predicted and observed; and the wins of an agent that gets this predicted help against one that always gets examples.
The frozen file predicts for each model alone:

| | place | lamp | clean | heat | cool | two objects |
|---|---|---|---|---|---|---|
| Qwen3-4B | nothing | rule | rule | examples | examples | nothing |
| Qwen3.5-9B | nothing | **examples** | rule | examples | examples | **examples** |

In two cells (bold) the prediction for one model is "examples", although the type is not in the group of the test, because
Qwen3-4B missed the 10 points there. The verdict on the prediction comes from the test only, never from these 12 cells. With 17 to
31 games in a cell, several labels would change by chance even if nothing differed from `train`.

**What we expect.** Claims 1, 2 and 5 confirmed for both models. Claim 4 confirmed for Qwen3.5-9B, likely for Qwen3-4B.
Claim 3 likely for Qwen3-4B, open for Qwen3.5-9B, whose chance is low (below). **The rival view:** part of the gain was
knowledge of familiar rooms. Then all leads shrink, and those of claims 3 and 5 first.

We publish the result whatever it is. No claim is dropped, added or reworded after the games are opened.

## The games

All 134 games of `valid_unseen`: place 24, look under a lamp 18, clean 31, heat 23, cool 21, place two 17 (ALFWorld
paper, arXiv 2010.03768, Table 1). The runner compares these numbers with the folder names first and opens nothing if
they differ. No game is left out.

**Four rooms.** ALFRED, the source of the games, has 4 rooms in this split (arXiv 1912.01734, Table 2). The 285 games
came from 91 rooms, and their plan grouped the interval by room. That cannot be done with 4 rooms: the interval would have
3 degrees of freedom. If every type had the rooms we assume in the simulation, the chance to confirm claim 1 would fall from about
100% to 39% for Qwen3-4B and to 9% for Qwen3.5-9B. Here the interval is the wider of two, games independent or games grouped by goal
and room, and the leave-one-room-out condition guards against a result that comes from one room.

**So the verdicts are about the games of these four rooms.** They do not cover new rooms in general, and the report shows the
lead in every room. How much would a claim about rooms in general risk? On `train`, after the task type is taken out, the leads of
two games in one room correlate between −0.07 and +0.11 (17 comparisons, all printed by `power`); most are near 0, the largest is
examples − filler for Qwen3.5-9B on the 300 games. With a true correlation of 0.03 or 0.10, a wrong verdict about rooms in general would come up in
7 to 10% or 20 to 24% of cases for each claim instead of 1%.

**Two known defects, kept and shown.** Some games count a win although the object never reached the target, all seen so far with
a mug and a coffee machine or a similar pair.

- *In the tested games:* games whose object starts in two places are marked when the games are opened.
- *In the memory bank:* we promised to check the bank before its next use. The check finds the 11 walkthroughs reported earlier, of 350, that
  end without the last move (4 clean, 3 cool, 4 heat; 10 with a mug and a coffee machine, 1 with a pan and a stove burner). The bank
  stays as it is, so that this run can be compared with the earlier ones.

The report shows every claim and the test of the prediction without the marked games, without the games that were shown one of the 11
walkthroughs, and without both.

**Limits.** ALFWorld is public; the models may have seen these games in training. That would help all conditions. We had
contact with this split twice before. [`goal_phrasing.py`](../../alfworld_cpu/goal_phrasing.py) counted how goals are worded in all
splits (25% of `valid_unseen` goals have the form "put a cool egg in ..."). And we read the published logs of another agent,
Reflexion, on the 134 tasks ([section G](../../../docs/research-map/README.md)), including its notes about the microwave and the
fridge. We ran no model on the games. Neither source enters the prediction, which a program makes from `train` records only.

## Opening the games

`unseen_agent.py unseal` runs once, after the approval. It writes the list of games (goal line, kinds of places that hold
the object, file digests) and the table of pairs to be shown, drawn with the same method, seed and tokenizer as for the 285 games.
It works only from a clean checkout of a commit that is in `origin/main`. The list names this commit and the SHA-256 of this plan and of
both analysis programs; `report` and `prediction` refuse to run if one of the three has changed since. Every attempt that reaches the
names of the games writes a line before and a line after into `data/unseen_attempts.jsonl`, also if it fails, and a failed attempt has to be
published before the next one (save the log before a machine or a checkout is deleted). It writes no list if a goal matches no single rule, if a game is not marked solvable, or if a room is also in the bank
or in our earlier games. All files are committed before the first episode. Nobody changes the plan, the prediction or the
code in between; if a technical fault in other code forces a
change, the report says what and why.

## The runs

Models, revisions, server, settings, sampling seeds, order of play, errors and resuming are those of
[CONFIRM_PLAN.md](CONFIRM_PLAN.md). Five conditions × 134 games × 3 repeats = 2,010 episodes for each model, 4,020 in all.
Qwen3.5-9B plays first. The rule arm is `type_rule` of [RULE-V2](README.md#the-arms), unchanged, from the frozen
[`rule/type_rules.json`](rule/type_rules.json).

**Which repeats count:** as in CONFIRM_PLAN.md, with 134 games (97% means at least 130). Below 120 complete games there is no
verdict. **If a run has to stop early** (time, money or hardware, never because of the results), nobody looks at wins
before it stops, and the report names the reason.

## Chances to confirm, simulated

`unseen_analysis.py power` draws games from our `train` results, as many of each task type as `valid_unseen` has, and applies the
rules above, with two games to each goal and room (assumed; the real number is not known before opening). "Keeps 75%" means that a quarter of the
games lose their lead, as could happen in new rooms. "Pairs alike" means that the two games of a goal and room have similar
leads (correlation 0.3, assumed).

| | Qwen3-4B: keeps 100 / 75 / 50% | pairs alike | Qwen3.5-9B: keeps 100 / 75 / 50% | pairs alike |
|---|---|---:|---|---:|
| 1 examples − nothing, 20 steps | 100 / 99 / 93% | 99% | 100 / 100 / 100% | 100% |
| 2 examples − filler, 20 steps | 100 / 100 / 97% | 100% | 100 / 100 / 100% | 100% |
| 3 examples − random of the type, 20 steps | 88 / 76 / 49% | 81% | **32 / 21 / 12%** | 24% |
| 4 examples − nothing, 50 steps | 80 / 62 / 39% | 70% | 99 / 98 / 94% | 99% |
| 5 examples − rule, 20 steps | 90 / 77 / 51% | 80% | 95 / 85 / 63% | 85% |
| the prediction (both models) | 82 / 65 / 42% | 72% | | |

- **The chance for the prediction is too good at 82%.** The two task types were chosen on the same games. Chosen on one
  random half of the games and measured on the other half, the difference is +11 points, not +17. The choice also changes with the seed, the simulation assumes that a whole room never
  shifts, and it leaves out a lower general level of wins in new rooms. So expect 40 to 50%.
- Claim 3 for Qwen3.5-9B will most likely stay open. It is kept because dropping it now would hide that.
- The random pairs (claim 3) come from the 285 games, which have no lamp games; for those the lead was drawn from all types.

## Run it

```sh
cd tools/alfworld_ladder/rule_v2/src
python unseen_analysis.py power                                             # CPU, about a minute
python unseen_agent.py unseal --approved "<who, when>" --data-root $ALFWORLD_DATA/json_2.1.1 --tokenizer <Qwen3-4B>/tokenizer.json
# commit the three files in ../data (unseen_games.json, unseen_blocks.csv, unseen_attempts.jsonl), then for each model, with LADDER_* set as in CONFIRM_PLAN.md:
python unseen_agent.py batch --out batch.jsonl
python unseen_agent.py card --batch batch.jsonl --out card.json
python unseen_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
python unseen_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
python unseen_analysis.py report --records records.jsonl --card card.json
# after both models
python unseen_analysis.py prediction --records <4B records> <9B records> --cards <4B card> <9B card>
```

Both reports refuse an unfinished run unless `--stopped` gives the reason, and name what is missing.

`unseal` needs the packages `alfworld` and `tokenizers` in one environment. `tests/test_alfworld_ladder_unseen.py` checks
the frozen prediction, the closed state, the jobs and both analyses with invented games.
