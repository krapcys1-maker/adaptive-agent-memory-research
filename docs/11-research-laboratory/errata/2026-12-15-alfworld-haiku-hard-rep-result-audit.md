# Addendum: what HARD-V1 and REP-T20-V1B show, where memory helped and why games were lost

Added 2026-12-15. Packages: [`autolab-alfworld-api-haiku-hard-v1`](../../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md)
and [`autolab-alfworld-api-haiku-rep-t20-v1b`](../../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md).
Their published bytes are unchanged. No number and no registered label changes.

After publication we audited both results again. A second model tried to refute them. All 3,000 game records (600 games, 5 arms) were replayed:
0 of 3,000 differed from the replay in the solved flag, the winning step or the actions. We then recounted the
main numbers and the causes of lost games with separately written code, and they matched.

Both studies: Claude Haiku 5.5 in ALFWorld, 300 games each, a game counts as solved by step 20, the same games in every
arm. HARD compares memory with filler text (placebo) and no memory. REP repeats HARD on other game families and splits
the memory into "same task type only" and "same objects only".

## What you can conclude

- **Expert examples help, also against no memory.** HARD: +10.3 points for task-matched memory, +12.0 for experience
  memory. REP: +10.7 for task-matched memory, +10.3 for examples of the same task type.
- **Part of the gain over the filler is the filler hurting.** The filler is longer than the memory block in Haiku's
  tokenizer in all 600 games (about 150 tokens more), because it was matched with another tokenizer. In heating tasks it
  is harmful: 8 of 49 solved in HARD and 9 of 50 in REP, against 17 and 23 without memory.
- **It is not shown that "the procedure helps, not the names of things".** In REP, same-type examples beat same-object
  examples by +6.7 points, but the interval corrected for three comparisons is [−0.6, +13.9]. By the study's own rule
  this is inconclusive. 17 of the 20 net wins come from lamp tasks. Without them the difference is +1.2 points.
- **The "same task type" arm still shows names and places.** 169 of its 300 blocks mention a name from the goal in the
  text, and 66 show the furniture item where the target object lay.
- **The "other task type" control in HARD is not empty.** It shows walking, taking, cleaning and cooling, and sometimes
  where an object is. Against no memory it gives +5.3 points [−1.5, +12.2].

## Where memory helped

Solved games by task type (HARD):

| Task type | Games | No memory | Filler | Task-matched memory | Other task type | Experience memory |
|---|---:|---:|---:|---:|---:|---:|
| Look at an object under a lamp | 50 | 34 | 33 | 49 | 40 | 47 |
| Cool | 49 | 26 | 29 | 31 | 32 | 38 |
| Two objects | 53 | 36 | 35 | 40 | 38 | 41 |
| Clean | 53 | 37 | 37 | 39 | 40 | 38 |
| Simple place | 46 | 43 | 42 | 45 | 43 | 45 |
| Heat | 49 | 17 | 8 | 20 | 16 | 20 |

Solved games by task type (REP):

| Task type | Games | No memory | Filler | Task-matched memory | Same type only | Same objects only |
|---|---:|---:|---:|---:|---:|---:|
| Look at an object under a lamp | 50 | 32 | 29 | 44 | 47 | 30 |
| Cool | 50 | 20 | 28 | 27 | 30 | 33 |
| Two objects | 50 | 35 | 32 | 39 | 36 | 41 |
| Clean | 50 | 34 | 34 | 40 | 40 | 35 |
| Simple place | 50 | 42 | 44 | 49 | 44 | 46 |
| Heat | 50 | 23 | 9 | 19 | 20 | 12 |

The clearest gain is in lamp tasks. In these 50 games every task-matched and same-type block shows the lamp command,
and no "other type" or "same objects" block does. Memory also finds the target object earlier: it is held by step 5 in 218
HARD games with task-matched memory against 165 without memory. The first action copies an example's first action in
178 HARD games, against about 60 expected by chance.

## Why games with memory were lost

One cause per lost game, from the recorded moves up to step 20 (task-matched memory; filler in brackets):

| Cause | HARD | REP |
|---|---:|---:|
| Target object never seen | 22 (33) | 27 (42) |
| Put the object into the microwave before heating it, and never heated it | 23 (27) | 19 (24) |
| Put the object into the fridge before cooling it, and never cooled it | 10 (3) | 10 (1) |
| Took a different object (for example a cup instead of a mug) | 5 (8) | 8 (16) |
| Brought only one of two objects | 6 (8) | 6 (6) |
| Won at step 21 or 22, just after the limit | 5 (14) | 4 (7) |
| Repeated the same command | 1 (10) | 2 (17) |
| Other | 4 (13) | 6 (11) |
| **Lost games** | **76 (116)** | **82 (124)** |

Memory makes the fridge mistake more often than the filler (10 against 3 and 10 against 1). In the replays, heating or
cooling never worked unless the agent held the object. The examples do not prevent this mistake.

## Two smaller points

- The game engine counts 20 game records as solved by step 20 although the final placing step was not done (6 in HARD,
  14 in REP). Counting them as losses leaves task-matched memory minus filler almost unchanged (HARD +13.3,
  REP +13.3), but moves the REP same-objects minus filler result to [−0.3, +12.9].
- The order of the arms was the same in every game, so a position effect cannot be separated.

## Next test

Remove only the lamp command from the examples in the 50 lamp games, keeping the input length the same. If same-type
examples then lose 10 or more of their 47 solved games, copying this one command is a large part of their advantage.
If they keep 44 or more, it is not. A result in between leaves the question open.

Not checked: running ALFWorld again ourselves, the exact rule behind the early wins, and other models.
