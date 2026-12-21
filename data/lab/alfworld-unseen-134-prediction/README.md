# The prediction on 134 `valid_unseen` games, and what decided the result

Frozen prediction ([`unseen_prediction.json`](../../../tools/alfworld_ladder/rule_v2/data/unseen_prediction.json), SHA-256
`c56874533e9455f2edbdc55545c5e1d43ef48d2248a9eafce2a886c418ec2f2a`, made from `train` results only, published before the games
were opened): *solved examples add most over the rule for cooling and heating; in the other four task types they add less.*
Results of the two models: [Qwen3-4B](../alfworld-unseen-134-qwen3-4b/README.md), [Qwen3.5-9B](../alfworld-unseen-134-qwen35-9b/README.md).
Status: after two rounds of audit by a model of another family; each objection was checked on the records, and what it changed is below (see "Audit notes").

## The test and the verdict

Mean lead of matching examples over the rule in the 44 cooling and heating games (all in one kitchen), minus the mean lead in the other 90
games; each game once, its lead averaged over the two models; within 20 steps.

| | cooling + heating (44 games) | other four types (90) | difference | 95% interval |
|---|---:|---:|---:|---:|
| both models (the test) | +23.5 | +3.5 | **+20.0 points** | +6.0 to +33.9 → **holds in the narrow sense only** (see below) |
| inside the kitchen only (77 games) | +23.5 | −3.5 | +27.0 | +7.3 to +46.8 |
| Qwen3-4B alone | +18.9 | +0.7 | +18.2 | +1.5 to +34.9 |
| Qwen3.5-9B alone | +28.0 | +6.3 | +21.7 | +4.7 to +38.8 |
| without games with the object in two places / without defective bank examples / without both | | | +23.6 / +23.8 / +28.4 | all above 0 |
| within 50 steps | +1.9 | 0.0 | **+1.9** | −10.6 to +14.4 (open; 4B −3.5, 9B +7.3) |

The plan said what the verdict means: *examples speed up cooling and heating so that more of these games are won within 20 steps.*
It does not say that examples are needed there, and it does not say that the smallest sufficient help can be predicted. Read only in
that narrow sense, because of the following (all computed from the records of the run, `check.py` repeats the first two):

1. **Within 50 steps the difference is gone.** In cooling the rule is ahead of the matching examples in both models (4B 53 against 49
   wins, 9B 49 against 44, of 63), in heating in 4B (56 against 51); only Qwen3.5-9B in heating is far ahead (42 against 23): its rule
   wins only 23 of 69 games there, a weakness of that rule, which was already visible on `train`.
2. **Random examples of the same task type give most of it.** The same test with *random* same-type examples instead of the
   matching ones gives +15.8 points of the +20.0 (79%): random against matching: 4B +17.5 against +18.2, 9B +14.1 against +21.7. Without the cleaning games (where the rule
   is better) the same test gives +11.4 with random and +13.9 with matching examples (82%). So most of the prediction is "the rule is weak in cooling and heating, and any solved example of the type beats it".
   Choosing by goal adds a few points (and in cooling nothing for Qwen3.5-9B: random 38 wins, matching 37).
3. **One kitchen.** All 44 games are in one room; the test cannot separate "this task type" from "this kitchen". The same sign inside
   the kitchen is a condition of the verdict, not a second kitchen.
4. **No gain over always giving examples.** An agent that gets the predicted help (nothing, the rule or examples by type, from the frozen file) wins as often as one that always gets
   examples: −0.7 points [−9.5, +8.0] for 4B and +0.3 [−3.6, +4.1] for 9B. It beats "always the rule" by +6.0 and +13.7 and "always nothing" by +19.9 and +30.1.
5. Of the 12 cells "nothing / rule / examples" per model and type, 10 agree with the prediction; the misses are 4B place an object and 9B look under a lamp.

Lead of matching examples over the rule by task type within 20 steps (mean of the two models, points; random examples over the rule in brackets):
heating +28.3 (+15.2), cooling +18.3 (+7.1), place two objects +12.7 (+5.9), place an object +9.7 (+5.6), look under a lamp +6.5 (−13.0), clean, then place **−8.1 (−12.9)**.

## What decided the games

**The start place.** `unseen_blocks.csv` marks how many of the two shown examples start in the right kind of place (`place_right`).
In the 36 games where neither does, the lead of matching over random examples vanishes (Qwen3-4B 0.0, Qwen3.5-9B −6.5 points) and over the rule it is
−5.6 and +3.7, while the rule and random examples still help there as elsewhere (rule − no memory +12.0 and +4.6). In the 98 games where they show the place the leads are +17.0 and +10.9 (over random)
and +11.2 and +17.0 (over the rule). Where matching and random examples show the same, matching − random is +2.7 and −2.7 (49 games); where matching show more, +25.5 and +17.6 (68 games); where random show more, −11.8 and −13.7 (17 games).
The games differ between these groups (task type, difficulty), so this is a pointer. Hypothesis: an example teaches the place. It is not shown causally here; the test that decides it gives the same game an example with the right place and an example with a wrong place (see also the independent audit in [#465](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/465)). What is observed: the lead over random examples, and a good part of the lead over the rule, sit in the games where the examples start in the right kind of place; that is how claims 3 and 5 are to be read. It is not a defect of the measurement.

**Causes of lost games** (within 20 steps, 402 episodes per condition; "took the object" from replaying the actions in the game engine, "did the step of the type" from the
text of the actions, so approximate):

| Model, condition | lost | never took the object from the target | took it, never did the step of the type (cool, heat, clean, lamp) | did the step, did not finish | took it, did not place (plain, two) |
|---|---:|---:|---:|---:|---:|
| 9B no memory | 252 | 118 | **104** | 6 | 24 |
| 9B rule | 186 | 131 | 34 | 3 | 18 |
| 9B matching | 132 | 95 | **12** | 15 | 10 |
| 4B no memory | 286 | 182 | 61 | 9 | 34 |
| 4B rule | 230 | 172 | 15 | 13 | 30 |
| 4B matching | 203 | 93 | 22 | **51** | 37 |

For Qwen3.5-9B the examples remove mainly "took the object but never knew it had to be cooled, heated or washed" (104 → 12) and not "did not find the object in 20 steps" (95 of
the 132 games still lost; the rule alone already brings 104 → 34); within 50 steps "never took it" falls (118 → 52) while the missing step stays (116), so 20 steps mixes "slow" with "stuck". For Qwen3-4B the examples move games from
"never took it" to "did the step and still failed to finish" (9 → 51): wrong place to put it, moves repeated, loops.

## Limits of the claims, said plainly

- **Qwen3.5-9B, claim 4 (50 steps).** The plan's condition for a verdict is that the interval lies above 0 *and the mean lead stays above 0 when any one room is left out* (the sign of the mean only, no interval). Without the kitchen the mean is +2.3 points, so the verdict "confirmed" meets the condition literally. But the 57 games outside the kitchen give +2.3 [−2.9, +7.6] (95%, games independent, t interval; about [−4.4, +9.1] when grouped by the 21 goal-and-room groups outside the kitchen): not distinguishable from 0. By room the lead is +39.4 (kitchen), 0.0 (bedroom), +10.5 (bathroom) and −6.1 (living room); 91 of the 95 extra wins come from the kitchen (77 games). Read the claim as "confirmed, carried by the kitchen"; the mean of the four rooms is +11.0.
- **Qwen3-4B, 50 steps.** The rule wins 287 episodes against 269 for matching examples (−4.5 points [−11.8, +2.8], 95%, from `report.json`). In cooling and heating 0.826 against 0.758, in cleaning 0.68 against 0.52; only "place two objects" favours examples (0.29 against 0.20). Within 20 steps the same examples lead in cooling (0.62 against 0.41) and heating (0.58 against 0.41). So for this model the examples make the games faster; the rule gets to the same level or higher by step 50.

## Words for the result

Allowed (the lead of examples is a lead *within 20 steps*: they speed games up; we do not write that they are needed): in four rooms the bank never saw, within 20 steps matching examples beat no memory and filler for both models (positive in each room and when any room is left out), and within 50 steps they beat no memory on both models (filler was not compared over 50 steps; in Qwen3-4B positive in all four rooms, in Qwen3.5-9B the lead is +39.4 in the kitchen, 0.0 in the bedroom, +10.5 in the bathroom and −6.1 in the living room);
over the rule only for Qwen3.5-9B; over random examples of the same type only for Qwen3-4B; for Qwen3.5-9B over 50 steps the lead is carried by the kitchen; the prediction held in the narrow
sense above. Also allowed: "for Qwen3-4B the rule is ahead of the examples over the whole game of 50 steps (−4.5 points [−11.8, +2.8], 95%, not a claim of the plan)". Not allowed: "needed", "smallest help predicted", "new rooms in general", "new environments".

## Audit notes

After the audit by a model of another family (two rounds), these statistical limits are stated here; none of them changes a verdict of the plan:

- **Estimator.** The frozen `two_groups()` pools one variance factor and uses q−1 degrees of freedom; a two-sample estimate with grouped variances and Welch degrees of freedom gives [+5.6, +34.3] instead of [+6.0, +33.9] for the test. The code stays frozen; the verdict is the same.
- **Four rooms.** With only four rooms, an interval grouped by room has 3 degrees of freedom. As a supplementary analysis, outside the plan, it leaves 4 of the 8 confirmed claims with an interval that contains 0 (Qwen3.5-9B claims 1, 2 and 4, Qwen3-4B claim 3). 26 of the 47 goal-and-room groups lie in the one kitchen. So the verdicts hold for these 134 games, and nothing here is a statement about rooms in general.
- **Many verdicts.** There are 11 verdicts (five claims per model and the prediction); the chance that at least one is wrong by chance is about 15%. Averaging the two models in the prediction also joins two different things: examples are worse than the rule in cleaning for Qwen3-4B (−14.0), and the rule is weak in heating for Qwen3.5-9B (+39.1 for examples).
- **No format control.** No walkthrough of another task type was run, so claims 1, 2 and 4 mix knowledge of the task with knowing how ALFWorld commands are written; filler lowers wins slightly (below no memory in both models), which makes the lead over filler the larger number.

## Files

`prediction.json` is the output of `unseen_analysis.py prediction` on both full records. `check.py` recomputes from the two `per_episode.csv` the test of the prediction (and, for
information, the same test with random examples and within 50 steps) and stops if it differs from `prediction.json`; standard library only.
