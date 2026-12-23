# Confirmation on 134 `valid_unseen` games in four new rooms: Qwen3-4B

Played on 19–21 December 2026 on two rented RTX 3090 cards. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, the `valid_unseen` split: 134
games in **four rooms** (a kitchen with 77 games, a bedroom with 27, a bathroom with 19, a living room with 11) that the memory
bank, built from `train` games, never saw. The [plan](../../../tools/alfworld_ladder/rule_v2/UNSEEN_PLAN.md) (#477, #478) and the
frozen prediction were published before the games were opened; the [notes](../../../tools/alfworld_ladder/rule_v2/UNSEEN_NOTES.md)
were written during the run, about eleven hours after the games were opened and before anyone had looked at a win;
five conditions, three repeats, 2,010 episodes per model. The same games, examples and
rules were used for [Qwen3.5-9B](../alfworld-unseen-134-qwen35-9b/README.md); each model is judged alone. **Status: after one round of
audit by a model of another family; its objections are answered in [the prediction folder](../alfworld-unseen-134-prediction/README.md).**

**What the verdicts cover.** The 134 games of these four rooms. Four rooms give three degrees of freedom, so no interval over
rooms is a result of the plan, and nothing here is a claim about new rooms in general. The words are "four new rooms", not "new
environments".

**Short answer.** Four of the five claims are confirmed; the one that is not is the comparison with the rule. Two solved
examples with a similar goal raise wins within 20 steps from 28.9% without memory to 49.5%; filler of the same length gives
25.4%, two random solved examples of the same task type 37.1%, the rule of the task type 42.8%. Over the whole game of 50 steps
the lead over no memory is +13.9 points, and it is positive in all four rooms (+12.3 to +15.8). **Against the rule the lead is
+6.7 points and the interval contains 0 (open).** Over the whole game the rule is ahead of the examples by 4.5 points
(not a claim of the plan, described only). Within 20 steps this model rarely finishes "place two objects" (4 to 10% wins in every condition; over 50 steps 16 to 29%).

Every episode was replayed from its actions without the model and gave the same result (2,010 of 2,010). The run had connection
errors and restarts; each affected episode was played again from the start and none was given up (see the notes below).

## The five claims

Unit: a game, its value the share of wins over three repeats. The five claims share a 5% error, so each interval is 99%, the
wider of two: games independent, or games grouped by goal and room (47 groups). A verdict also needs a positive mean lead when
any one room is left out.

| Claim | Difference (points) | Interval | Games better / worse | Verdict |
|---|---:|---:|---:|---|
| matching examples beat no memory, 20 steps | **+20.6** | +9.2 to +32.1 | 54 / 12 | confirmed |
| matching examples beat filler, 20 steps | **+24.1** | +13.5 to +34.8 | 56 / 10 | confirmed |
| matching examples beat random examples of the same task type, 20 steps | **+12.4** | +1.9 to +23.0 | 43 / 19 | confirmed |
| matching examples beat no memory, whole game of 50 steps | **+13.9** | +3.5 to +24.3 | 47 / 19 | confirmed |
| matching examples beat the task-type rule, 20 steps | **+6.7** | -5.7 to +19.1 | 36 / 24 | open |

Wins, of 402 episodes per condition:

| Condition | Within 20 steps | Within 50 steps |
|---|---:|---:|
| no memory (`none`) | 116 | 213 |
| filler (`placebo`) | 102 | 208 |
| task-type rule, padded (`type_rule`) | 172 | 287 |
| random examples of the same type (`random_same_type`) | 149 | 235 |
| matching examples (`retrieved_task`) | 199 | 269 |

## The lead in each room, and without each room

Points; for each claim "in this room / mean of the games of the other three rooms".

| Claim | kitchen (77 games) | bedroom (27) | bathroom (19) | living room (11) |
|---|---:|---:|---:|---:|
| 1 | +23.4 / +17.0 | +24.7 / +19.6 | +14.0 / +21.7 | +3.0 / +22.2 |
| 2 | +26.8 / +20.5 | +29.6 / +22.7 | +8.8 / +26.7 | +18.2 / +24.7 |
| 3 | +12.6 / +12.3 | +24.7 / +9.3 | +3.5 / +13.9 | -3.0 / +13.8 |
| 4 | +13.9 / +14.0 | +12.3 / +14.3 | +15.8 / +13.6 | +15.2 / +13.8 |
| 5 | +9.5 / +2.9 | +3.7 / +7.5 | -1.8 / +8.1 | +9.1 / +6.5 |

## Wins by task type within 20 steps (of 3 × games)

| Task type | Games | none | filler | rule | random, same type | matching |
|---|---:|---:|---:|---:|---:|---:|
| look under a lamp | 18 | 13 | 10 | 31 | 14 | 31 |
| place an object | 24 | 40 | 35 | 41 | 47 | 53 |
| clean, then place | 31 | 24 | 22 | 44 | 24 | 31 |
| cool, then place | 21 | 14 | 13 | 26 | 24 | 39 |
| heat, then place | 23 | 23 | 19 | 28 | 38 | 40 |
| place two objects | 17 | 2 | 3 | 2 | 2 | 5 |

**Whole game of 50 steps.** The rule ahead of the examples (287 against 269 wins) means that for this model the examples make games faster within 20 steps; the rule reaches the same level or higher by step 50 ([details](../alfworld-unseen-134-prediction/README.md)).

## Notes on the run

- This model ran from 20 December 16:30 UTC with 20 parallel boards instead of the 40 of the plan (the host's memory). It changes no game, prompt or seed; the share of wins within 20 steps before and after (730 and 1,280 episodes) is: no memory 0.30 and 0.28, filler 0.28 and 0.24, rule 0.45 and 0.41, random 0.37 and 0.37, matching 0.49 and 0.50 (so the lead of matching over the rule is +4 points before and +9 after, which these sizes do not separate from noise). 59 connection errors and 40 starts without an end happened; all were played again, none given up (99 episodes have a second attempt: no memory 10, filler 28, rule 21, random 21, matching 19). Episodes that were played again won less in every condition, as errors hit long games; as a check, leaving out the 29 games in which any episode was played again (105 games remain) gives claim 1 +21.6, 2 +26.0, 3 +11.4 [+1.2, +21.7], 4 +14.9 and 5 +6.7 [−3.8, +17.1] (99%, games independent): the same verdicts.
- On 20 December at about 06:10 UTC the person who runs the study printed mean steps and tokens per condition for the first 1,388
  episodes of Qwen3.5-9B (a hint of the order of the conditions); see `UNSEEN_NOTES.md`. Nothing in the plan, prediction or code
  was changed after it.
- Padding: the rule and the filler differ from the matching pair by at most 1.0% in length; random examples by up to 27.6% (14% of episodes over 3%).
- Eleven of the 350 examples of the memory bank end without the last move (known defect, kept so that the result is comparable with
  the 285-game confirmation); 14 games have the object in two places. Without games shown such an example (116 games) or without both defects (109 games) the
  claims 1 to 4 stay above 0 in the 95% checks of `report.json`; these describe, they do not repeat the plan's 99% test with leave-one-room-out, and only the five claims have a verdict.

## What this does not show

- anything about rooms other than these four, or about other games, models, or agents without the list of admissible actions;
- that the agent learns or keeps anything: it is shown fixed examples;
- that examples are *needed* for any task type, or that the smallest sufficient help can be predicted ([prediction folder](../alfworld-unseen-134-prediction/README.md));
- that choosing examples by goal is what matters: the data point to whether the shown examples start in the right kind of place (same folder). Hypothesis: an example teaches the place. It is not shown causally here; the test that decides it gives the same game an example with the right place and an example with a wrong place (see also the independent audit in [#465](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/465)).

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode: game, repeat, condition, `solved` (within 20 steps), `won` (within 50), `won_step`, `steps`, `two_places`, room, the two shown examples, token counts, invalid and truncated answers, `attempt` |
| `report.json` | the output of `unseen_analysis.py report` on the full records |
| `check.py` | recomputes from `per_episode.csv` the wins, the five claims with intervals and verdicts, the lead in each room and without each room, and stops if any differs from `report.json`; standard library only |

The actions and answers of each episode are not published.
