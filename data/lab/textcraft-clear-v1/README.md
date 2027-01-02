# TEXTCRAFT-CLEAR-V1: what changes when the game explains the mistake

**Short answer.** Our crafting game gave a vague answer when the agent used the right ingredients in the wrong amounts. With one clearer sentence the same agent solved more tasks in all three conditions we tested: **230 instead of 191.5** of 300 without memory, **271 instead of 242** with two solved examples. Memory still helped in the clearer game: **+9.7 points** over filler text and **+13.7 points** over no memory.

So for this model part of the difficulty came from the game, not from the agent. The gain from memory does not come down to that flaw.

Measured on 15–17 December 2026. Model: Qwen3-4B-Instruct-2507 (FP8), run locally. Game: TextCraft, our re-implementation with Minecraft 1.16.5 recipes, at most 50 steps. The plan and the analysis script were fixed before the first game, but they were not public.

## What was changed

The prompt lists every recipe the task needs. One recipe may say `craft 4 polished diorite using 4 diorite`. If the agent asks for 6 from 6, the game refuses, because it accepts only whole multiples.

| | Answer of the game |
|---|---|
| old | `Could not find a valid recipe for polished diorite` |
| clear | `The ingredients for polished diorite are right but the quantities are wrong: use the quantities of its crafting command or a whole multiple of them` |

The old answer sounds as if the recipe did not exist. In the [earlier run](../textcraft-loop-v1/README.md) the agent made exactly this mistake, right ingredients and wrong amounts of a listed recipe, in 4,191 of 18,251 moves of the three conditions used here.

The clear answer appears only if the recipe is listed in the prompt and the set of ingredients is exactly right. It names no number. It is also longer and repeats a rule from the prompt, so **we measured the whole sentence, not truth alone**.

## How it was measured

1. We took the recorded games of the earlier run: 300 tasks with no memory, with filler text and with two solved examples.
2. Each game was replayed up to its first wrong amount. From there it was played on twice with the old answer and twice with the clear one, with the same two random seeds: 276 games, 1,104 continuations.
3. A game without this mistake keeps its recorded result in both versions. All 300 tasks stay in every number. A replayed task counts as the mean of its two seeds, which is why there are halves. It is also why the old-answer numbers differ a little from the earlier run, which solved 183, 200 and 246.

The earlier run had a fourth condition, a warning about loops. We did not test it again, so its effect in the clearer game is unknown.

## Results

| Solved by step 50, of 300 | Old answer | Clear answer | Change (95% interval) |
|---|---:|---:|---|
| no memory | 191.5 | **230** | +12.8 points (+9.3 to +16.5) |
| filler text | 201.5 | **242** | +13.5 (+10.2 to +17.0) |
| two solved examples | 242 | **271** | +9.7 (+6.7 to +12.8) |

| Gain from the examples | Old answer | Clear answer |
|---|---|---|
| over filler text | +13.5 points (+8.8 to +18.2) | **+9.7** (+5.3 to +14.0) |
| over no memory | +16.8 (+12.2 to +21.5) | **+13.7** (+9.0 to +18.3) |

- **We did not show that the gain became smaller.** The estimate is −3.8 points against filler, with an interval from −7.7 to exactly 0. The plan asked for an interval fully below zero.
- **By step 30 the picture is the same:** +11.7 points over filler (+7.0 to +16.3) and +15.0 over no memory (+10.3 to +19.7) in the clearer game.
- **Clear answer without memory against old answer with memory:** 230 and 242 tasks, −4.0 points (−9.0 to +1.0). This is not decided.

**The same start and the same seed, under both answers.** The clear answer turned 229 lost continuations into wins and 13 wins into losses.

| | Won only with the clear answer | Won only with the old one | Both | Neither |
|---|---:|---:|---:|---:|
| no memory | 84 | 7 | 50 | 61 |
| filler text | 85 | 4 | 63 | 58 |
| two examples | 60 | 2 | 48 | 30 |

## Where it helped

| Crafting stages | Tasks | No memory, old → clear | Filler | Examples |
|---:|---:|---:|---:|---:|
| 1 | 76 | 63.5 → 65.5 | 67.5 → 70 | 74 → 74 |
| 2 | 144 | 102 → 118 | 109.5 → 125 | 127.5 → 136.5 |
| 3 | 74 | 26 → **45** | 24.5 → **46.5** | 39.5 → **58.5** |
| 4 | 6 | 0 → 1.5 | 0 → 0.5 | 1 → 2 |

**Where the remaining gain from memory lies.** This compares examples with filler in the clearer game. The groups come from the earlier run.

| Wrong amount in the earlier run | Tasks | Examples | Filler |
|---|---:|---:|---:|
| in neither | 180 | 174 | 159 |
| only with filler | 50 | 43 | 41 |
| only with examples | 15 | 13.5 | 9 |
| in both | 55 | 40.5 | 33 |

15 of the 29 extra wins come from tasks in which neither agent made this mistake (18 won only with examples, 3 only with filler). In these 180 tasks neither of the two conditions was played again.

## Why, as far as the records show

**After the clear answer the agent more often goes back to the listed recipe.** This is the very next move, over 552 continuations per version:

| Next move | Old | Clear |
|---|---:|---:|
| the right recipe in right amounts | 62 | **190** |
| the same wrong command again | **185** | 52 |
| another wrong amount of it | 53 | 23 |
| no command in the answer | 45 | 85 |
| anything else | 207 | 202 |

In 9 of the 53 and 3 of the 23 moves in the third row the wrong amount was of a different recipe.

Without memory the agent made 16.0 more wrong amounts per continuation with the old answer and 4.9 with the clear one. With examples it was 14.8 and 2.0.

We cannot separate the parts of the sentence: the diagnosis, the reminder or the extra length. Only 82 of the 229 rescued continuations start with the right recipe, so later moves matter too.

**A side effect.** Answers cut off at the token limit rose from 4.8% to 14.3% of the moves after the branch point. We do not know why. The tokens used after the branch point still fell by 40% over the 552 continuations per version, because games ended sooner.

## How the remaining games were lost

We looked at the command the agent repeated most in its last ten moves, if it did so at least three times. This describes the end of a game. It does not prove the cause.

| With the clear answer | No memory (70 lost) | Filler (58) | Examples (29) |
|---|---:|---:|---:|
| a `craft` with a wrong name or wrong ingredients | 14 | 7 | 8 |
| still a wrong amount | 14 | 9.5 | 2 |
| `get` of an unknown name | 7.5 | 10 | 4 |
| `get` with a name that is off by a final "s" | 6 | 3.5 | 2.5 |
| several items in one `get` | 5 | 4.5 | 1.5 |
| `get` of an item that must be crafted | 3 | 2 | 0 |
| everything else | 20.5 | 21.5 | 11 |

In *daylight detector* the agent keeps writing "acacia slabs" where the game knows "acacia slab". A `get` with several items also receives an answer that does not say what is wrong. That is the next message we would improve.

## Read this before you cite it

1. **One small model, one game, tasks used before.** The starts of all games come from one earlier run. This is not a replication on new tasks.
2. **The old results stay results of the old game.** Do not replace them with the numbers here. The same game was used in [EM7](../autolab-textcraft-m5-em7/README.md), [LOOP-V1](../textcraft-loop-v1/README.md) and the two TextCraft studies with Claude Haiku 5.5. [This note](../../../docs/11-research-laboratory/errata/2026-12-17-textcraft-game-message.md) says what that means for them.
3. **A second AI model (GPT) tried to refute the result.** It rebuilt the game, replayed all 2,004 games and recomputed every interval, without a difference. It also found mistakes in our first explanation: a counter of corrected moves was too high, and a group of lost games had the wrong name. This page contains the corrected numbers, which we recounted with our own code.

## What we take from it

- New memory studies in TextCraft will use the clearer answer.
- Before we credit a memory, we check what the game tells an agent that makes a mistake.

## Files

- `per_run.csv`: one row per continuation. `branch_step` is the move with the first wrong amount.
- `check.py`: recomputes the tables of results, stages, groups and next moves. Run `python data/lab/textcraft-clear-v1/check.py`; it needs only Python.

The intervals on this page come from the analysis fixed before the run: 20,000 resamples of the 300 tasks with numpy (`default_rng(20261215)`, 2.5% and 97.5% quantiles). `check.py` uses 5,000 resamples and another generator, so its limits differ by up to about 0.3 points.

The table of lost games and the count of 4,191 moves come from the full action logs, which are not public.
