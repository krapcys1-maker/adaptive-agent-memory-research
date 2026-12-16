# Addendum: the intervals of ALFWORLD-API-HAIKU-HARD-V1 with games grouped by floor plan

Added 2026-12-16. Package: [`autolab-alfworld-api-haiku-hard-v1`](../../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md).
Its published bytes are unchanged. This is the open part of item 1 in
[#343](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/343).

## Why

The package treats its 300 games as independent. They are not quite: they are played in only 94 rooms (floor plans), with
1 to 11 games in each. If memory helps or fails in the same way in all games of one room, an interval that ignores the rooms is
too narrow. The study did not register this analysis. It is an added check.

## Result

**All seven comparisons keep their label.** Grouping by floor plan changes the width of the intervals by −9% to +17%.

Differences are in percentage points of games won by step 20.

| Comparison | Difference | 95%, games as independent | 95%, grouped by floor plan | Change in width | 98.3%, grouped by floor plan |
|---|---:|---|---|---:|---|
| `experience_memory` − `placebo` | +15.0 | [+9.3, +20.7] | [+9.0, +21.0] | +6% | [+7.6, +22.4] |
| `retrieved_task` − `placebo` | +13.3 | [+7.9, +18.7] | [+7.8, +18.9] | +3% | [+6.5, +20.1] |
| `mismatched_type` − `placebo` | +8.3 | [+2.9, +13.8] | [+3.4, +13.2] | −9% | [+2.3, +14.3] |
| `experience_memory` − `none` | +12.0 | [+6.3, +17.7] | [+5.4, +18.6] | +17% | [+3.9, +20.1] |
| `retrieved_task` − `none` | +10.3 | [+4.4, +16.2] | [+4.2, +16.5] | +4% | [+2.9, +17.8] |
| `mismatched_type` − `none` | +5.3 | [−0.3, +10.9] | [−0.3, +11.0] | +1% | [−1.6, +12.2] |
| `placebo` − `none` | −3.0 | [−8.5, +2.5] | [−8.8, +2.8] | +5% | [−10.1, +4.1] |

- **Use the last column to compare with the package.** Its "95% interval" column is a 98.3% interval
  ([erratum](2026-12-14-alfworld-api-haiku-hard-v1-interval-level.md)).
- **Five comparisons stay positive.** In both grouped columns their lower bound is above zero.
- **The other two labels hold as well.** `mismatched_type` − `none` is still inconclusive. `placebo` − `none` still lies within the
  registered limit of ±12 points, so it stays "equivalent".
- **The change is largest for `experience_memory` − `none`:** the interval is 17% wider.
- **For `mismatched_type` − `placebo` it is 9% narrower.** That can happen when the differences inside a room partly
  cancel out. It is no reason to trust this comparison more.

## Method and checks

The floor plan is the number that ends the game's folder name in `per_unit.csv`. The grouped standard error is the usual one
for a mean with clusters (CR1), with a normal quantile. A bootstrap that draws whole floor plans (20,000 draws, fixed seed)
gives bounds within 0.3 points of these, before rounding.

Yusyer174 computed two of these comparisons separately, with their own script and a bootstrap over the same 94 floor plans
([#414](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/414)): [+7.9, +19.0] for `retrieved_task` − `placebo`
and [+4.3, +16.2] for `retrieved_task` − `none`. Both are within 0.3 points of the table.

This covers rooms only. It says nothing about other models, other games or another run of the same games.

## Recompute it

```sh
python scripts/floor_plan_intervals.py
```

It needs only the published `per_unit.csv` and the Python standard library.
