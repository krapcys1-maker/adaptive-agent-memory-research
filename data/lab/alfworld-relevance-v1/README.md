# RELEVANCE-4B: must a solved example match the task?

Measured on the night of 14–15 December 2026. Model: Qwen3-4B-Instruct-2507 (FP8), run locally. Game: ALFWorld, household tasks in a text world. 300 games, each played once in every condition, at most 20 steps.

**Short answer.** Yes. Two solved examples with a similar goal gave 138 wins of 300. Two random examples of the same task type gave 102, and random examples of other types 71. Filler text gave 74, so examples of the wrong type showed no gain. In this game the agent seems to use an example mostly as a hint where to look: with matching examples it failed to find the object in 69 games, with random ones of the same type in 104.

## What was compared

| Condition | Two items in the prompt | Won, of 300 |
|---|---|---:|
| `placebo` | filler text without facts about the game | 74 |
| `random_other_type` | random solved games of other task types | 71 |
| `random_same_type` | random solved games of the same task type | 102 |
| `retrieved_task` | the solved games with the most similar goal text | 138 |

All examples are expert solutions from the same bank of 350 solved games. No tested game is in the bank. The blocks have about the same length, and the [plan](../../../tools/alfworld_ladder/rule_v2/RELEVANCE_PLAN.md) was fixed before the first game.

## Results

| Planned comparison | Difference | Interval | Won only by the first / only by the second |
|---|---:|---:|---:|
| matching goal − same type | **+12.0 points** | +5.1 to +18.7 | 56 / 20 |
| same type − other type | **+10.3 points** | +4.0 to +16.6 | 46 / 15 |
| other type − filler | −1.0 points | −5.7 to +3.7 | 15 / 18 |

The three comparisons share a 5% error, so each interval has a 98.3% level. By the rule in the plan, better choice by goal similarity is worth it.

**Against an agent without memory.** This run had no condition without memory. An [earlier run](../autolab-alfworld-ladder-r4-v6/README.md) played the same 300 games with the same model and won 76 within 20 steps without memory:

| Condition here − no memory there | Difference | 95% interval |
|---|---:|---:|
| matching goal | **+20.7 points** | +14.8 to +26.3 |
| same type | +8.7 points | +3.2 to +14.0 |
| other type | −1.7 points | −6.4 to +3.1 |
| filler | −0.7 points | −4.6 to +3.2 |

These rows compare two runs, so they are descriptive. Filler and matching examples were in both runs and gave nearly the same wins (74 and 74; 138 and 140).

**Over the whole game the gain is smaller.** This run stopped at 20 steps. In the earlier run, with 50 steps, matching examples won 182 games and no memory 160: +7.3 points instead of about +21. So a large part of the gain is that the agent finishes sooner.

## Where it helped

| Task type | Games | Filler | Other type | Same type | Matching goal |
|---|---:|---:|---:|---:|---:|
| cool an object, then place it | 49 | 3 | 7 | 11 | **27** |
| look at an object under a lamp | 50 | 6 | 5 | 14 | 21 |
| clean an object, then place it | 53 | 9 | 9 | 10 | 17 |
| place an object | 46 | 35 | 32 | 33 | 40 |
| heat an object, then place it | 49 | 18 | 17 | **32** | 29 |
| place two objects | 53 | 3 | 1 | 2 | 4 |

- **Cooling gives 16 of the 36 extra wins.** Without cooling games the lead over the same type is +8.0 points (95% interval +2.0 to +13.8).
- **Heating is the exception.** Random examples of the same type did as well as matching ones.
- **Two objects stay unsolved.** No example helped within 20 steps.

## Why, as far as the records show

**The agent goes where the example found the object.** Its first move went to a kind of place shown in the matching examples in 193 games. With filler, the agent's first move fell on those same places in 47 games. It then tried to take the right object within five steps in 139 games, against 85 with random examples of the same type.

**The gain is mostly in games where the hint was right.** In 184 games a matching example had found its object in a kind of place that also held this game's object. There the lead over the same type was +17.9 points. In the other 116 games it was +2.6. This difference, 15 points, was a planned check (95% interval +5 to +25).

**A wrong hint is followed too.** In one game the agent had to heat a potato. One example had found a potato in the garbage can, and the agent went to the garbage can three times without success. With random examples of the same type, the agent found a potato on the counter and won.

**Why games were lost** (each lost game replayed and sorted by a script):

| Cause | Filler | Other type | Same type | Matching goal |
|---|---:|---:|---:|---:|
| never saw the object | 128 | 113 | 104 | **69** |
| held the object, did not deliver it | 23 | 27 | 42 | 32 |
| saw the object, did not take it | 18 | 31 | 18 | 17 |
| held it, did not heat, cool or clean it | 26 | 25 | 13 | 13 |
| one of two objects not delivered | 15 | 22 | 11 | 18 |
| held it, did not use the lamp | 14 | 10 | 9 | 9 |
| delivered, but the goal was not met | 2 | 1 | 1 | 4 |
| **All lost games** | **226** | **229** | **198** | **162** |

Examples of the right type, matching or not, halve the games in which the agent skips heating, cooling or cleaning (from 26 to 13). Matching examples add the search.

## Read this before you cite it

A second AI model (GPT) audited the raw records and tried to refute the result. The lead of matching examples held in every check. The audit found these limits:

1. **The cause is not proven.** A matching example usually shows the same object *and* a right place, so this run cannot separate the two. [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357) hides or changes the place and tests it directly.
2. **Our place labels had an error, now corrected.** The old code also counted the destination in the goal as a start place, in 185 of 300 games. The label is used only in the analysis. With the old labels the planned check gave 12 points instead of 15. The reading did not change.
3. **Many examples are very close.** In 167 games a matching example had the same task type, object and destination. In the other 133 games the lead is +9.0 points: above zero at the 95% level (+0.7 to +17.2), but not at the stricter level of the plan (−1.3 to +19.4).
4. **The environment accepts a few odd wins.** In four episodes the game reported a win although the prepared object was never put down. Without those two games the lead is +11.7 points.
5. **One model, one draw of random examples, one play per condition.** The same 300 games were used in earlier runs.

## What we would test next

If the place is what helps, a short list could replace long examples: "this object was found on a counter 6 times, on a stove 5 times". The idea of a place list comes from @kangtegong, who will test it on a larger model in [#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404). For the same comparison as here on Qwen3.5-9B, see [#409](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/409).

## Credit

Both random controls were proposed and written by @Yusyer174 ([#332](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/332), [#373](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/373)). @2018cx found two flaws of the earlier runner that this run handles ([#240](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/240), [#241](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/241)). The place table comes from @kangtegong's work on #357.

## Files

- `per_unit.csv`: one row per game and condition, with the shown examples, the places and the cause of a loss. An empty cell means "none" or "did not happen".
- `check.py`: recomputes the tables above. Run `python data/lab/alfworld-relevance-v1/check.py`; it needs only Python.

The figures in point 4 and the potato example come from the raw game logs, which are not public yet. All 1,200 games were replayed from their recorded actions, and every result was reproduced.
