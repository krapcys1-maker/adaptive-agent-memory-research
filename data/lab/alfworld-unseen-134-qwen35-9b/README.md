# Confirmation on 134 `valid_unseen` games in four new rooms: Qwen3.5-9B

Played on 19–21 December 2026 on two rented RTX 3090 cards. Model: Qwen3.5-9B. Game: ALFWorld, the `valid_unseen` split: 134
games in **four rooms** (a kitchen with 77 games, a bedroom with 27, a bathroom with 19, a living room with 11) that the memory
bank, built from `train` games, never saw. The [plan](../../../tools/alfworld_ladder/rule_v2/UNSEEN_PLAN.md) (#477, #478) and the
frozen prediction were published before the games were opened; the [notes](../../../tools/alfworld_ladder/rule_v2/UNSEEN_NOTES.md)
were written during the run, about eleven hours after the games were opened and before anyone had looked at a win;
five conditions, three repeats, 2,010 episodes per model. The same games, examples and
rules were used for [Qwen3-4B](../alfworld-unseen-134-qwen3-4b/README.md); each model is judged alone. **Status: after one round of
audit by a model of another family; its objections are answered in [the prediction folder](../alfworld-unseen-134-prediction/README.md).**

**What the verdicts cover.** The 134 games of these four rooms. Four rooms give three degrees of freedom, so no interval over
rooms is a result of the plan, and nothing here is a claim about new rooms in general. The words are "four new rooms", not "new
environments".

**Short answer.** Four claims are confirmed, one is open (examples against random examples of the same type). Two solved
examples with a similar goal raise wins within 20 steps from 37.3% without memory to 67.2%; filler of the same length gives
35.8%, the rule of the task type 53.7%, two random solved examples of the same task type 60.9%. Over the whole game of 50 steps
the lead over no memory is +23.6 points, **but it is carried by the kitchen (+39.4 there, +2.3 in the other three rooms taken
together; mean of the four rooms +11.0)**. Against the rule the lead is +13.4 points, positive in all four rooms; half of it (27 of the 54 extra wins) is in heating, where the rule wins only 10 of 69 episodes, and over the whole game of 50 steps the lead over the rule narrows to +5.7 points (not a claim of the plan; in cooling the rule is ahead, 49 wins against 44).

Every episode was replayed from its actions without the model and gave the same result (2,010 of 2,010). The run had connection
errors and restarts; each affected episode was played again from the start and none was given up (see the notes below).

## The five claims

Unit: a game, its value the share of wins over three repeats. The five claims share a 5% error, so each interval is 99%, the
wider of two: games independent, or games grouped by goal and room (47 groups). A verdict also needs a positive mean lead when
any one room is left out.

| Claim | Difference (points) | Interval | Games better / worse | Verdict |
|---|---:|---:|---:|---|
| matching examples beat no memory, 20 steps | **+29.9** | +17.3 to +42.4 | 65 / 9 | confirmed |
| matching examples beat filler, 20 steps | **+31.3** | +19.5 to +43.2 | 67 / 7 | confirmed |
| matching examples beat random examples of the same task type, 20 steps | **+6.2** | -2.3 to +14.8 | 39 / 24 | open |
| matching examples beat no memory, whole game of 50 steps | **+23.6** | +9.5 to +37.7 | 47 / 9 | confirmed (carried by the kitchen, see below) |
| matching examples beat the task-type rule, 20 steps | **+13.4** | +2.6 to +24.2 | 43 / 14 | confirmed |

Wins, of 402 episodes per condition:

| Condition | Within 20 steps | Within 50 steps |
|---|---:|---:|
| no memory (`none`) | 150 | 226 |
| filler (`placebo`) | 144 | 215 |
| task-type rule, padded (`type_rule`) | 216 | 298 |
| random examples of the same type (`random_same_type`) | 245 | 304 |
| matching examples (`retrieved_task`) | 270 | 321 |

## The lead in each room, and without each room

Points; for each claim "in this room / mean of the games of the other three rooms".

| Claim | kitchen (77 games) | bedroom (27) | bathroom (19) | living room (11) |
|---|---:|---:|---:|---:|
| 1 | +41.1 / +14.6 | +11.1 / +34.6 | +24.6 / +30.7 | +6.1 / +32.0 |
| 2 | +42.0 / +17.0 | +18.5 / +34.6 | +22.8 / +32.8 | +3.0 / +33.9 |
| 3 | +5.6 / +7.0 | +4.9 / +6.5 | +12.3 / +5.2 | +3.0 / +6.5 |
| 4 | +39.4 / +2.3 | +0.0 / +29.6 | +10.5 / +25.8 | -6.1 / +26.3 |
| 5 | +14.3 / +12.3 | +9.9 / +14.3 | +14.0 / +13.3 | +15.2 / +13.3 |

## Wins by task type within 20 steps (of 3 × games)

| Task type | Games | none | filler | rule | random, same type | matching |
|---|---:|---:|---:|---:|---:|---:|
| look under a lamp | 18 | 44 | 37 | 42 | 45 | 49 |
| place an object | 24 | 57 | 57 | 56 | 58 | 58 |
| clean, then place | 31 | 20 | 17 | 49 | 45 | 47 |
| cool, then place | 21 | 1 | 1 | 27 | 38 | 37 |
| heat, then place | 23 | 0 | 1 | 10 | 21 | 37 |
| place two objects | 17 | 28 | 31 | 32 | 38 | 42 |

**Claim 4 and the kitchen.** The plan's condition "the mean lead stays above 0 when any one room is left out" is the sign of the mean only. Without the kitchen it is +2.3 points, which meets the condition; the 57 games outside the kitchen give +2.3 [−2.9, +7.6] (95%, games independent, t interval; about [−4.4, +9.1] when grouped by the 21 goal-and-room groups there), not distinguishable from 0. Claim 4 is confirmed, and carried by the kitchen: by room the lead is +39.4 (kitchen), 0.0 (bedroom), +10.5 (bathroom), −6.1 (living room).

## Notes on the run

- 8 connection errors, all played again, none given up.
- On 20 December at about 06:10 UTC the person who runs the study printed mean steps and tokens per condition for the first 1,388
  episodes of Qwen3.5-9B (a hint of the order of the conditions); see `UNSEEN_NOTES.md`. Nothing in the plan, prediction or code
  was changed after it.
- Padding: the rule and the filler differ from the matching pair by at most 1.0% in length; random examples by up to 27.6% (14% of episodes over 3%).
- Eleven of the 350 examples of the memory bank end without the last move (known defect, kept so that the result is comparable with
  the 285-game confirmation); 14 games have the object in two places. Without games shown such an example (116 games) or without both defects (109 games) the
  claims 1, 2, 4 and 5 stay above 0 in the 95% checks of `report.json` (claim 4 falls from +23.6 to +17.1 without both defects); the comparison with random examples of the same type is +7.8 [+0.9, +14.6] without the defective examples and +7.0 [−0.2, +14.3] without both (95%), so it stays open in the plan's 99% test.
  The checks in `report.json` describe: they do not repeat the plan's 99% test with leave-one-room-out, and only the five claims have a verdict.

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
