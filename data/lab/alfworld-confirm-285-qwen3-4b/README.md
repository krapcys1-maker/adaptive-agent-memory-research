# Confirmation on 285 unused games: Qwen3-4B

Played on 18–19 December 2026 on two rented RTX 3090 cards. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld. The
[plan](../../../tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md) (#456) was fixed before the first game: 285 games that no
study of ours had played, shown or reserved, four conditions, three repeats, 3,420 episodes. The same games, examples
and rules were used for [Qwen3.5-9B](../alfworld-confirm-285-qwen35-9b/README.md); each model is judged alone. The
caveat on "unused" from that folder holds here too: the start states of these games were among the rows of an offline
analysis of all `train` start states on 12 December; no model played or saw them there.

**Short answer.** All four claims of the plan are confirmed. Two solved examples with a similar goal raise wins within
20 steps from 34.3% without memory to 53.8%. Filler text of nearly the same length gives 33.1%. Two random solved
examples of the same task type give 39.1%, so for this smaller model most of the gain comes from choosing the examples
by goal, not from seeing any solved game of the right type. Over the whole game of 50 steps the lead over no memory is
+10.8 points.

Every episode was replayed from its actions without the model and gave the same result (3,420 of 3,420). 176 episodes
hit a server or network error and were played again, as the plan says (no memory 0, filler 86, random 47, matching
43); none was given up and each was played to its end once (the retries are not in this folder).

## The four claims

Unit: a game, its value the share of wins over three repeats. The four claims share a 5% error, so each interval is
98.75%, the wider of two: games independent and games grouped by room.

| Claim | Difference | Interval | Games better / worse | Verdict |
|---|---:|---:|---:|---|
| matching examples − no memory, 20 steps | **+19.5 points** | +13.5 to +25.6 | 98 / 22 | confirmed |
| matching examples − filler, 20 steps | **+20.7 points** | +14.8 to +26.6 | 103 / 21 | confirmed |
| matching examples − random of the same type, 20 steps | **+14.7 points** | +8.8 to +20.6 | 93 / 30 | confirmed |
| matching examples − no memory, whole game of 50 steps | **+10.8 points** | +4.9 to +16.7 | 84 / 41 | confirmed |

Wins, of 855 episodes per condition:

| Condition | Within 20 steps | Within 50 steps |
|---|---:|---:|
| no memory (`none`) | 293 | 504 |
| filler (`placebo`) | 283 | 490 |
| random examples of the same type (`random_same_type`) | 334 | 525 |
| matching examples (`retrieved_task`) | 460 | 596 |

Described only (95%): filler − no memory −1.2 points (−3.7 to +1.4) at 20 steps and −1.6 at 50; random of the same
type − no memory +4.8 (−0.1 to +9.7) at 20 steps and +2.5 (−1.8 to +6.7) at 50, so random examples of the right type
are not shown to help this model against no memory; against filler they lead by +6.0 (+1.6 to +10.3) at 20 steps and
+4.1 (−0.3 to +8.5) at 50. Matching − filler over the whole game is +12.4 (+7.6 to +17.2). Unlike Qwen3.5-9B, choosing by goal still leads random examples over the whole game:
+8.3 points (+3.6 to +13.0).

## Checks

- **Without the 7 games whose object starts in two places** (278 games): +18.7, +20.3, +15.3 and +10.3 points, all
  positive (95%).
- **Every task type counted the same**: +21.6, +21.4, +12.7 and +12.4 points, all positive (95%).
- **Wins that are not real.** As in the 9B folder, the game counts a win in some mug and coffee-machine games right
  after the mug is cleaned or heated. Here 30 won episodes, all in 3 of the 7 two-place games, never put the object at the target (no memory 7,
  filler 8, random 6, matching 9; column `put_down`). Counting them as losses: +19.1, +20.5, +14.5 and +10.5 points,
  all four still confirmed (98.75%).
- **The memory bank defect** described in the 9B folder touches the same 18 games here, because the shown examples are
  the same. Leaving out the union of those 18 and the 7 two-place games (265 games left), the four differences are
  +17.6, +19.2, +15.6 and +9.4 points (point estimates; the list of defective bank examples is not in this folder, so
  this row cannot be recomputed from it).
- **Copied solutions.** In 12 won episodes (7 games; column `copied`) with matching examples the agent's actions are
  exactly those of one shown example. Without those 7 games the lead over random examples is +13.7 points
  [+7.9, +19.4] (98.75%). Counting those 12 wins as losses instead: +13.3 [+7.6, +19.0].
- **Examples about the same thing.** In 149 of the 285 games a matching example has the same object and the same
  destination as the game. There the four differences are +23.0, +22.8, +16.8
  and +13.4 points. In the other 136 games they are +15.7, +18.4, +12.5 and +7.8; the first three intervals stay above
  zero (98.75%), the last does not (−0.7 to +16.4). So over the whole game of 50 steps the lead is not shown without
  such a close example.
- **Episodes played again.** None of the retried episodes was one without memory (0, 86, 47, 43). We do not know why. All
  855 episodes without memory were started once and finished, so none was silently lost. Without the 82 games that had a
  retry, the differences are +20.7, +22.2, +14.3 and +11.2 points (from the full records).
- **Equal conditions.** Filler length is within 1% of the matching examples in every game. Per step, invalid actions
  are 13.9% without memory, 18.6% with filler, 26.1% with random and 28.0% with matching examples; truncated answers
  3.5%, 3.2%, 5.5% and 5.3%. The memory conditions are not favoured by these.

## Where it helped and why

| Task type | Games | No memory | Filler | Random same type | Matching |
|---|---:|---:|---:|---:|---:|
| place an object | 106 | 205 | 196 | 194 | 251 |
| clean, then place | 65 | 43 | 45 | 55 | 86 |
| cool, then place | 46 | 10 | 3 | 32 | 57 |
| heat, then place | 26 | 24 | 33 | 47 | 50 |
| place two objects | 42 | 11 | 6 | 6 | 16 |

Wins within 20 steps, of 3 × games. Matching examples win more often in every type; in "place two objects" the difference is small and not shown
(+4.0, −5.0 to +12.9). The step on the way (clean, cool, heat)
gives 116 of the 167 extra wins over no memory; cooling goes from 10 to 57. In plain placement random examples of the
same type do not help (194 against 205), and matching ones do (251). "Place two objects" is the weak spot: over the
whole game matching examples give 52 wins against 59 without memory, and random examples of the same type only 33, so
for this model an example of two objects can mislead.

Compared with Qwen3.5-9B on the same games: the 9B model gains more from memory (+29.1 against +19.5 over no memory) but
most of its gain comes already from random examples of the right type; the 4B model gains less, and most of its gain
appears only with examples chosen by goal. Heating is the exception: there random examples do almost as well (47 against
50). The two models were not compared in a test.

**Added on 24 December 2026.** In the games that need an object cleaned, heated or cooled, these results depend on how
the goal is worded. A later study played the same games in both wordings and shows this table split by wording:
[goal wording](../alfworld-goal-wording-137/README.md).

## What this does not show

- that the agent learns or keeps anything: it is shown fixed examples;
- that the gain is only procedural knowledge: shown places and copied short solutions also play a part;
- that examples help in "place two objects" for this model;
- anything about other rooms, games, models, or agents without the list of admissible actions.

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode, the same columns as in the 9B folder: game, repeat, condition, `solved` (within 20 steps), `won` (within 50), `won_step`, `steps`, `put_down`, `two_places`, `scene`, the two shown examples, token counts, invalid and truncated answers, `copied` |
| `report.json` | the output of `confirm_analysis.py report` on the full records |
| `check.py` | recomputes from `per_episode.csv` the wins, the four claims with their verdicts, the checks and described comparisons of the plan, wins by task type, the `put_down` and `copied` sensitivity rows and the split by object and destination, and stops if any differs from `report.json`; standard library only |

The actions and answers of each episode are not published. An auditor of another model recomputed the four claims and
the checks from `per_episode.csv` without our analysis code and tried to break the result: leaving out any single room, any task type
or taking any single repeat alone keeps all four claims (the weakest: claim 4 without the cool games, lower bound
+0.02); claim 3 needs the 32 most favourable games removed before its interval touches zero. Its corrections are in
this text.
