# Why was the V6-W2 effect smaller? The mix of task types is enough to account for it

Post hoc and descriptive. "Points" are percentage points of solved games; "placebo" is a filler block of matched length.
No new measurement, and no registered state or verdict changes. The question was chosen after
the W2 result was known. This is an internal reanalysis by the lab, not an independent review.

Recompute everything below with `python scripts/w2_task_type_mix.py` (standard library, published files only).

## Question

[V6-W2](../../data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) measured the released memory package on 206 fresh
games: +4.4 points against placebo. The earlier runs of the same model had shown +13.0 points
([V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md)) and +16.9 points
([V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md)).

The W2 pool was what remained fresh, and it holds only three of the six task types: 122 `pick_two` games, 54
`pick_and_place` and 30 `clean`. V6 and V5B hold all six. So did the package do worse, or did W2 ask mostly about games
where memory had not helped before?

## Answer

Give the V6 and V5B effects of each task type the weights of the W2 pool, and both predict roughly nothing:

| source | effect in its own mix | same effects at the W2 mix | W2 minus that prediction |
|---|---:|---:|---:|
| V6 (300 games) | +0.130 | −0.023 [−0.129, +0.080] | +0.067 [−0.059, +0.192] |
| V5B (201 games) | +0.169 | +0.001 [−0.151, +0.154] | +0.042 [−0.123, +0.211] |

W2 measured +0.044 [−0.024, +0.112] with the same bootstrap. The W2 point estimate is above both
predictions, and both differences have intervals that include zero. **The mix of task types
alone is enough to account for the smaller number, and these data give no sign of a weaker package.** The intervals are wide,
so this does not rule out a moderate difference in either direction.

Within a type, W2 looks like the earlier runs. In `clean` games the package gained 8 and lost 1 of 30.

## The pattern behind it: `pick_two`

Games solved only with the memory arm / only with placebo (seed 0 of each published package):

| study | `pick_two` | `pick_and_place` | `clean` | `heat` | `cool` | `look_at` |
|---|---:|---:|---:|---:|---:|---:|
| **Qwen3-4B** | | | | | | |
| V3 | 1 / 5 of 16 | 1 / 2 of 27 | 4 / 1 of 17 | 2 / 1 of 6 | 9 / 3 of 21 | 3 / 1 of 13 |
| V4 | 16 / 14 of 60 | 10 / 1 of 79 | 29 / 2 of 65 | 12 / 1 of 41 | 24 / 1 of 55 | – |
| V5B | 5 / 8 of 29 | 2 / 1 of 28 | 16 / 1 of 41 | 11 / 6 of 38 | 13 / 4 of 35 | 8 / 1 of 30 |
| V6 | 8 / 13 of 53 | 2 / 2 of 46 | 16 / 4 of 53 | 14 / 4 of 49 | 20 / 5 of 49 | 12 / 5 of 50 |
| V6-W2 | 19 / 21 of 122 | 4 / 0 of 54 | 8 / 1 of 30 | – | – | – |
| **Claude Haiku 5.5** | | | | | | |
| HARD-V1 | 10 / 5 of 53 | 3 / 0 of 46 | 6 / 4 of 53 | 14 / 2 of 49 | 8 / 6 of 49 | 16 / 0 of 50 |
| RULE-V2 | 10 / 5 of 53 | 4 / 1 of 46 | 15 / 0 of 53 | 18 / 5 of 49 | 13 / 0 of 49 | 18 / 0 of 50 |
| SELFBANK-V1 | 7 / 8 of 53 | 2 / 1 of 46 | 10 / 3 of 53 | 21 / 1 of 49 | 11 / 4 of 49 | 11 / 2 of 50 |
| REP-T20-V1B | 11 / 4 of 50 | 5 / 0 of 50 | 9 / 3 of 50 | 15 / 5 of 50 | 9 / 10 of 50 | 17 / 2 of 50 |

The memory arm is `retrieved_task`, except in V6-W2, where it is the released `experience_memory` package.

In five Qwen runs, two retrieved walkthroughs never gave a clear net gain in `pick_two`, the type that asks for two
objects. The same walkthroughs do help the same model in `clean` and `cool` games. With Haiku, the rows
lean towards a gain in `pick_two` on both sets of games (10 / 5 and 11 / 4), except SELFBANK-V1 (7 / 8).

## What this does not show

- A W2 number inside a wide interval is not proof. The weights put 59% on `pick_two`, which rests on 53 (V6) and 29 (V5B)
  games.
- The comparison also mixes in a difference of arm: V6 and V5B used the instrument's `retrieved_task`, W2 used the
  package. The package had been certified to reproduce that arm on V5B inputs.
- The runs are not independent replications. The V6 memory bank is made of V5B's test pool. HARD-V1, RULE-V2 and
  SELFBANK-V1 measured the same 300 games as V6, and REP-T20-V1B shares 180 games with V5B, with another model and prompt
  mode. The Haiku rows therefore cover two sets of games, not four, so do not add the rows up. V3 ran on `valid_seen`
  games with a placebo later found not to be neutral.
- One seed per study is shown. At V6's second seed the net gain in `pick_two` was 0 instead of −5
  ([addendum](errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md)), which would raise the V6 prediction to
  about +0.03.
- W2's work order named the `pick_two` stratum as a secondary contrast before the data. The reweighting and the six-type
  table across studies were done afterwards, with no correction for multiple looks.

## What it suggests

1. Report the effect by task type next to every overall number, and fix the mix of types when the pool is drawn. A
   pool made of leftovers can change the headline without any change in the method.
2. Test `pick_two` directly. One idea is that a walkthrough of a two-object task leads the small model to stop after the
   first object; nobody has checked this in the episode records yet.
