# Notes on UNSEEN_PLAN, written before any result

Written on 20 December 2026, 05:52 UTC. The games were opened on 19 December at 19:04 UTC and the first model is playing. Nobody has looked at a
win of these games: only the number of finished episodes, times, errors and total tokens are watched.

**One slip, 20 December, about 06:10 UTC.** While estimating costs, the person who runs the study printed the mean number of steps and tokens per condition for the first
1,388 episodes of Qwen3.5-9B. A won game ends earlier, so this hints at the order of the conditions. Everything below except this paragraph was written before that,
and nothing in the plan, the code or the run was or will be changed because of it.

A model of another family criticised the plan during the run. The plan, the prediction and the analysis code stay as they are. We checked its
objections ourselves. Here is what we accept, so that it is on record before the result.

## What the opened list looks like

134 games in 4 rooms: one kitchen with 77 games, one bedroom with 27, one bathroom with 19, one living room with 11. There are 47 combinations of goal and
room; the simulation in the plan assumed about 67. All 44 cooling and heating games are in the one kitchen, and all 18 lamp games in the one bedroom.

## The chances in the plan are too high

In the simulation, a game that loses its lead became exactly 0. A real game without a lead still varies by chance. So the columns "keeps 75%" and "keeps
50%" looked too certain. [`src/unseen_chances.py`](src/unseen_chances.py) repeats them with this corrected, the real rooms and groups, and the difficulties together
(500 draws each, so within about 4 points). Use this table, not the one in the plan:

| Chance to confirm | keeps 100% | 75%, in the plan | **75%** | **50%** | **75%, games of a group and of a room alike** |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B 1 examples − nothing, 20 steps | 100% | 99% | 96% | 55% | 74% |
| 2 examples − filler, 20 steps | 100% | 100% | 97% | 64% | 83% |
| 3 examples − random of the type, 20 steps | 89% | 76% | 50% | 18% | 45% |
| 4 examples − nothing, 50 steps | 77% | 62% | 47% | 15% | 35% |
| 5 examples − rule, 20 steps | 90% | 77% | 54% | 20% | 42% |
| Qwen3.5-9B 1 | 100% | 100% | 99% | 90% | 95% |
| 2 | 100% | 100% | 100% | 89% | 93% |
| 3 | 31% | 21% | 13% | 4% | 19% |
| 4 | 100% | 98% | 95% | 74% | 88% |
| 5 | 94% | 85% | 68% | 27% | 50% |
| the prediction (both models) | 81% | 65% | 46% | 24% | 37% |

"Alike" means correlations of 0.3 in a group and 0.03 in a room. In the corrected columns a game without its lead varies as much as the others; that
is a little too much, so the truth lies between the two 75% columns. The prediction is also helped by the choice of its task types on the same games (see the
plan). So "open" is a likely answer for several claims, and "open" will not mean "no effect".

Without any true lead, a claim gets a verdict in about 1% of the draws when only the games of a group are alike, and in 3 to 7% when the games of a room are
alike too. For the prediction it is about 5% and 7%.

## How we will read the result

1. **Only these four rooms.** A confirmed claim is about the 134 games in these four rooms. It is not a test of new rooms in general. The word "confirmed" can also
   appear when a small room goes the other way. So the lead in each room will stand next to every verdict, and so will the plain mean of the four rooms.
2. **"The prediction holds" is a statement about points within 20 steps, in one kitchen.** It does not show by itself that cooling and heating *need* examples. In the
   earlier games, the rule left more room for gains in cooling and heating. As a share of the room left above the rule, Qwen3.5-9B gained most in lamp games
   (53%) and plain placement (47%), then cooling (46%) and heating (32%). With Qwen3-4B it was cooling 43%, placement 38%, heating 24%. So if the prediction
   holds, the report will say in the same paragraph:
   - whether the share of the room left is also larger for the predicted types, in all rooms and inside the kitchen;
   - whether the difference is still there within 50 steps;
   - how much of the lead over the rule random examples of the same type already have. If they have most of it, the lead is about seeing any solved game of
     that type, not about choosing it by goal.

   If one of these fails, the report will call the prediction confirmed only in the narrow sense above.
3. **Eleven verdicts.** Each model has its own 5%, and the prediction has another 5%. Over all of them the chance of at least one wrong verdict is up to about 15%.
4. **Length of the rule.** The report compares the length of the filler and of the random examples with the matching examples, but not that of the padded rule. We will add it
   from the records. The random examples differ by more than 3% in 19 of 134 games, at most by 28%.
5. **If the run stops early,** the reason, the number of games and the number of repeats of each model will be given. Qwen3.5-9B plays first, so only Qwen3-4B
   could lose a repeat. The rules of the plan for this case stay.

Added to the report as description, with no verdict: wins for each room and task type in all five conditions; random examples − rule and matching − random by task type; the
share of the room left by task type and inside the kitchen; wins within 15, 20, 25, 30 and 50 steps.

## Objections we did not accept

- *Games that share a shown example make the intervals too short.* Possible in principle. On the 285 games of the last test, grouping by room and by first
  example together changes no standard error by more than 0.01 points.
- *The check without the 11 defective examples misses the random condition.* It does not: a game is left out if either condition shows one of them.
