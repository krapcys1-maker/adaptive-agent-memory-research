# Confirmation on 285 unused games: Qwen3.5-9B

Played on 17–18 December 2026 on two rented RTX 3090 cards. Model: Qwen3.5-9B (BF16, thinking off). Game: ALFWorld. The
[plan](../../../tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md) (#456) was fixed before the first game: 285 games that no
study of ours had played, shown or reserved, four conditions, three repeats, 3,420 episodes. The run for Qwen3-4B on
the same games is in [its own folder](../alfworld-confirm-285-qwen3-4b/README.md); each model is judged alone. One caveat on "unused": the start states of these games
(where objects lie) were among the rows of an earlier offline analysis of all `train` start states that we ran on
12 December; no model played or saw them there.

**Short answer.** All four claims of the plan are confirmed. Two solved examples with a similar goal raise wins within
20 steps from 46.8% without memory to 75.9%. Filler text of nearly the same length gives 48.7%. Two random solved
examples of the same task type (drawn to match the length, never the matching pair) give 67.8%, so most of the gain
comes from seeing solved games of the right type. Choosing by goal adds 8 points within 20 steps; over the whole game
its lead is +1.6 points with an interval that includes zero, so it is not shown there.

Every episode was replayed from its actions without the model and gave the same result (3,420 of 3,420). 134 episodes
hit a server or network error and were played again, as the plan says (no memory 29, filler 47, random 33, matching
25); none was given up and each was played to its end once.

## The four claims

Unit: a game, its value the share of wins over three repeats. The four claims share a 5% error, so each interval is
98.75%, the wider of two: games independent and games grouped by room.

| Claim | Difference | Interval | Games better / worse | Verdict |
|---|---:|---:|---:|---|
| matching examples − no memory, 20 steps | **+29.1 points** | +22.2 to +36.1 | 127 / 14 | confirmed |
| matching examples − filler, 20 steps | **+27.3 points** | +19.8 to +34.7 | 123 / 20 | confirmed |
| matching examples − random of the same type, 20 steps | **+8.1 points** | +2.4 to +13.8 | 66 / 41 | confirmed |
| matching examples − no memory, whole game of 50 steps | **+21.4 points** | +13.8 to +29.0 | 102 / 16 | confirmed |

Wins, of 855 episodes per condition:

| Condition | Within 20 steps | Within 50 steps |
|---|---:|---:|
| no memory (`none`) | 400 | 555 |
| filler (`placebo`) | 416 | 558 |
| random examples of the same type (`random_same_type`) | 580 | 724 |
| matching examples (`retrieved_task`) | 649 | 738 |

Described only (95%): filler − no memory +1.9 points (−0.9 to +4.6) at 20 steps and +0.4 at 50; matching − random of
the same type over the whole game +1.6 points (−1.7 to +5.0), so we do not claim that choosing by goal helps when the
agent has 50 steps.

## Checks

- **Without the 7 games whose object starts in two places** (278 games): +28.5, +26.9, +8.5 and +21.0 points, all
  positive (95%).
- **Every task type counted the same**: +33.2, +31.1, +6.9 and +26.6 points, all positive (95%).
- **The game counts some wins that are not real.** In 29 won episodes the agent never put the object at the target;
  all are in 4 of those 7 games (a mug and a coffee machine), where the game ends with a win right after the mug is
  cleaned, cooled or heated. 10 of the 29 are with matching examples, 7 without memory. Counting all 29 as losses:
  +28.5, +26.7, +7.7 [+2.0, +13.5] and +21.1 points, all four still confirmed. Column `put_down` marks them.
- **11 of the 350 solved games in the memory bank have the same defect** (won without the final move). They were shown
  in 10 games with matching examples and 17 with random ones (18 games in all). Leaving out the union of the 7
  two-place games and those 18 games (265 games left), the four claims stay positive: +27.8, +26.2, +8.4 and +20.1
  points. The bank will be checked for this before its next use.
- **Copied solutions.** In 28 won episodes (12 games; column `copied`) with matching examples the agent's actions are exactly those of
  one shown example; never from the same scene, and short tasks have few short solutions. Without those 12 games the
  lead over random examples is +6.7 points [+1.1, +12.4]. Counting all 28 as losses, a deliberately one-sided test, it
  is +4.8 [−1.0, +10.6]. Claim 3 is the least robust of the four.
- **Room or type.** Leaving out any single room keeps all four claims. Without the 72 cool and heat games they stay
  confirmed (+21.9, +19.6, +8.1, +11.3). Without the 106 plain placement games claim 3 is +7.6 [−0.3, +15.6].
- **Examples about the same thing.** In 149 of the 285 games a matching example has the same object and the same
  destination as the game. There the four differences are +29.5, +27.1, +9.4 and +22.6 points. In the other 136 games
  they are +28.7, +27.5, +6.6 and +20.1; the third interval then includes zero (98.75%, −0.4 to +13.7).
- **Equal conditions.** Filler length is within 5 tokens of the matching examples in every game. Per step, invalid
  actions are 11.6% without memory and 14.7% with matching examples, truncated answers 8.8% and 9.6%; the memory
  conditions are not favoured by these. Server errors were most frequent with filler, whose episodes ran longest.

## Where it helped and why

| Task type | Games | No memory | Filler | Random same type | Matching |
|---|---:|---:|---:|---:|---:|
| place an object | 106 | 245 | 244 | 255 | 283 |
| clean, then place | 65 | 67 | 77 | 129 | 155 |
| cool, then place | 46 | 7 | 7 | 68 | 82 |
| heat, then place | 26 | 1 | 2 | 32 | 35 |
| place two objects | 42 | 80 | 86 | 96 | 94 |

Wins within 20 steps, of 3 × games. The three types that need a step on the way (clean, cool, heat) give 79% of the
extra wins. The counts in the rest of this section come from the actions of the first 20 steps, which are not
published, so they are a description and not reproducible from this folder. Without memory the model mostly skips
that step: in cool games it went to the fridge in 97 of 138 episodes,
but only 9 times while holding the right object; it put the object at the target without cooling it in 39. With
matching examples it used `cool` on the object it held in 86 of 138. Heating is similar: the model puts the food into the
microwave and takes it out instead of using `heat`. In "place two objects" the procedure is already known (93% without
memory over 50 steps) and examples add little (80 → 94 within 20 steps, 117 → 121 within 50).

Matching examples lost to no memory in 14 games at 20 steps; 10 of them are even at 50 steps. In 12 of the 14, neither
example picks up its own object from the kind of place where the tested object starts (in 9 of those 12 at least one
example is about the same kind of object). Over all games, matching examples gained +41.5 points where one of them
did pick its object up from that kind of place (175 games) and +9.4 where none did (110 games). This is a description,
not a measured cause.

**Added on 24 December 2026.** In the games that need an object cleaned, heated or cooled, these results depend on how
the goal is worded. A later study played the same games in both wordings and shows this table split by wording:
[goal wording](../alfworld-goal-wording-137/README.md).

## What this does not show

- that choosing examples by goal beats random examples of the same type over the whole game;
- that the agent learns or keeps anything: it is shown fixed examples;
- that the gain is only procedural knowledge: shown places and copied short solutions also play a part;
- anything about other rooms, games, models, or agents without the list of admissible actions.

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode: game, repeat, condition, `solved` (within 20 steps), `won` (within 50), `won_step`, `steps`, `put_down` (the object was moved to the target), `two_places`, `scene`, the two shown examples, token counts, invalid and truncated answers, `copied` (the actions equal a shown example) |
| `report.json` | the output of `confirm_analysis.py report` on the full records |
| `check.py` | recomputes from `per_episode.csv` the wins, the four claims with their verdicts, the checks and described comparisons of the plan, wins by task type, the `put_down` and `copied` sensitivity rows and the split by object and destination, and stops if any differs from `report.json`; standard library only |

The actions and answers of each episode are not published. An auditor of another model family recomputed the claims,
checks and sensitivity rows from the full records without our analysis code and tried to refute the result; it found
the two defects described in Checks and no others. It could not rerun the game itself or see the model weights.
