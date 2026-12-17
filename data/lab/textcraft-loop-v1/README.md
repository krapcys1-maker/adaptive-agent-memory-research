# TEXTCRAFT-LOOP-V1: solved examples against a "you are repeating yourself" line

Measured 13–14 December 2026. Model: Qwen3-4B-Instruct-2507 (FP8), run locally. Game: TextCraft, our re-implementation with Minecraft 1.16.5 recipes. 300 crafting tasks, each played once in every condition, at most 50 steps.

**Short answer.** Two solved examples of similar tasks raised the number of solved tasks from 200 to 246 of 300. One line that tells the agent its last action changed nothing gave 218, and the data do not show that the line itself caused that gain. The examples seem to teach mostly how to write a valid command in this game.

**Note of 17 December 2026.** The game gave a vague answer to wrong amounts: "Could not find a valid recipe". We tested no memory, filler and examples again with a clearer answer. All three solve more tasks and the examples still help: [TEXTCRAFT-CLEAR-V1](../textcraft-clear-v1/README.md). The loop warning was not tested again, so its effect in the clearer game is unknown.

## What was compared

| Condition | Prompt | Solved, of 300 |
|---|---|---:|
| `none` | the task only | 183 |
| `placebo` | filler text of the same length as the examples, without facts about the game | 200 |
| `placebo_loop_note` | the same filler, plus one line whenever the last action returned the same observation again | 218 |
| `experience_memory` | two solved examples of tasks with a similar goal | 246 |

Every task prompt already lists all the recipes it needs, among others that it does not need.

## Results

| Comparison | Difference | Interval | Won only by the first / only by the second |
|---|---:|---:|---:|
| examples − filler (planned) | **+15.3 points** | +9.7 to +21.0 | 55 / 9 |
| loop line − filler (planned) | **+6.0 points** | +0.8 to +11.2 | 34 / 16 |
| examples − nothing | +21.0 points | +16.0 to +26.0 | 67 / 4 |
| filler − nothing | +5.7 points | +1.1 to +10.2 | 33 / 16 |
| examples − loop line | +9.3 points | +4.7 to +14.0 | 41 / 13 |

The two planned comparisons share a 5% error, so each of their intervals has a 97.5% level. The other rows are descriptive 95% intervals.

The threshold for a practically useful gain was set at 12 points before the run. The gain from the examples is above zero, but its interval still includes values below 12. The gain from the line is below 12 over its whole interval, if tasks count as independent.

**Second run on the same tasks.** The [earlier run](../autolab-textcraft-m5-em7/README.md) used the same 300 tasks and the same examples. Its registered analysis ended as a measurement problem, because the share of badly formatted answers differed between conditions. Over both runs the examples lead the filler by **+12.7 points** (95% interval +8.9 to +16.4). This pooling was not planned, and it is a repeat on the same tasks, not a replication on new ones.

## Where the examples helped

| Crafting stages | Tasks | Nothing | Filler | Loop line | Examples |
|---:|---:|---:|---:|---:|---:|
| 1 | 76 | 63 | 66 | 69 | 74 |
| 2 | 144 | 94 | 109 | 115 | 129 |
| 3 | 74 | 26 | 25 | 32 | 42 |
| 4 | 6 | 0 | 0 | 2 | 1 |

## Why, as far as the records show

**The examples teach the form of a command.** The game accepts `craft` only for whole batches of a recipe. For *stone brick slab* the agent with filler asked 42 times for 1 slab from 3 stone bricks. The agent with examples asked for 6 at once and won.

- A correct `craft` command within the first five steps: 246 games with examples, 186 with filler.
- We recounted the recorded games under a looser rule that accepts a smaller stated amount of the final item. The lead of the examples falls from 15.3 to 10.0 points.
- In the earlier run, examples with unrelated recipes also beat the filler, by 6.0 points.

We cannot separate the form of commands from general planning here. No condition showed the command form alone.

**The examples prevent loops more than they end them.** 208 games with examples never repeated a useless action, against 157 with filler.

**What went wrong in the lost games** (most frequent kind of wrong step in each game, sorted by a script):

| Cause | Filler, 100 lost | Examples, 54 lost |
|---|---:|---:|
| right recipe, wrong amount | 35 | 24 |
| an item that does not exist | 25 | 7 |
| an invented or unrelated recipe | 11 | 4 |
| right recipe, wrong spelling of a name | 9 | 6 |
| right recipe, ingredients missing | 6 | 8 |
| no command in the answer | 5 | 3 |
| other | 9 | 2 |

## Read this before you cite it

A second AI model (GPT) audited the raw records. It replayed all 1,200 games with its own simulator and found no wrong score. It also found limits on what the result means:

1. **The loop line is not shown to be the cause of its +6.0 points.** The two filler conditions were meant to be identical until the first line appeared. In 232 of 300 tasks they had already diverged before that. In 18 of the 34 games won only with the line, the line was never shown.
2. **That gain also depends on how tasks are counted.** Grouped by shared raw materials, its interval is −0.05 to +12.05 points and touches zero. The result for the examples does not change.
3. **The line changes behaviour more than results.** After a useless action, agents with the line did something else 36 points more often (95% interval +31 to +41). About half of those new actions were rejected too.
4. **Some examples show the answer.** In 17 tasks the shown text contained the recipe of the target item. Without these tasks the lead of the examples is +16.6 points, so this does not explain it.
5. **One model, one set of tasks, one run per condition.** The line was tested only next to filler text, not in a plain prompt.

## What we would test next

Do the examples teach anything beyond the form of commands? The test: two made-up examples of valid commands with no real recipe, against one sentence that explains batch sizes, against retrieved examples. If one sentence does as well, memory is not needed here.

## Files

- `per_unit.csv`: one row per task and condition. An empty cell means not reported, not zero.
- `check.py`: recomputes the results, the pooled rows, the stages and the loop counts. Run `python data/lab/textcraft-loop-v1/check.py`; it needs only Python.

The figures from the replay (batch rule, first five steps, causes, shared materials, shown recipes) come from raw game logs that are not public yet. The lab's full decision record for this study will follow as a separate package.
