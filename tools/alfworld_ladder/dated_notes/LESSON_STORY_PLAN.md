# Plan: does a lesson need its story?

Written on 25 December 2026, before the first game of this study. **Status: played with Qwen3-4B on 25 and 26 December 2026:** [result](../../../data/lab/alfworld-lesson-story-90-qwen3-4b/README.md). Below this line nothing was changed after the first game.

## The question

In the [study on old memories](../../../data/lab/alfworld-old-lesson-121-qwen3-4b/README.md) one note about a lost game helped Qwen3-4B a lot in games where something has to be cooled:

> Day 9: you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable.

It won 77.8% of its plays with this note, 14.3% without any note on a lost game, and 7.9% when the note told of the lost game but gave another reason, not the lesson. The note does several things at once. It names the fridge, it says what to do, and it tells of a lost game. We do not know which part did the work.

- If the **name of the fridge** is enough, the gain is a hint about a place, not a lesson. If the note works as well without that name, the place is not what helps.
- If the **bare advice** does as well as the whole note, the memory of the lost game adds little, and an agent can store short instructions.
- If the same advice **from a game that was won** does as well, it does not matter that the note comes from a failure.

## The versions

Every game gets the same list of dated notes on where things are now, and one more line. Only that line differs. An example:

| Version | The line after "Day 9:" |
|---|---|
| **whole note** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **from a won game** | you played another game and solved it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **without the fridge** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug first, before putting it in the sidetable. |
| **advice only** | always cool the mug in the fridge first, before putting it in the sidetable. |
| **name only** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. There was also a fridge in that room. |
| control | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. |

There is a second set of these sentences with another object and destination. The line is never about the object or the destination of the game at hand. No other note mentions the fridge.
The game itself does: its first message lists the fridge among the places, in every version.

## The games

Qwen3-4B on one 12 GB card, at most 20 actions, 6 versions, 3 repeats, 90 games: 1,620 plays, about 14 hours. All are `train` games that need an object cooled, from 24 rooms.

- 63 are the cooling games of the study on old memories, with the same notes. The model has played them, in that study and in others; it keeps nothing from one play to the next.
- 27 are new: they appear in no file of this repository. We started from all 47 such games and kept those where the notes can be built.

Where the game says "cool some mug and put it in cabinet" we show "put a cool mug in cabinet".

## How we read the result

The measure is games won: for each game the mean of its three plays, then the difference between two versions on the same games. Four comparisons, each with a 98.75% interval (95% together), the wider of two: resampling games, or rooms.

1. name only against control
2. without the fridge against the whole note
3. advice only against the whole note
4. from a won game against the whole note

| Interval | What we will say |
|---|---|
| all above 0 | more games won, and how many |
| all below 0 | fewer games won, and how many |
| contains 0 and lies between −15 and +15 points | no large difference; a smaller one is possible |
| anything else | open |

If fewer than 5 games differ and the difference is below 5 points, we also say "no large difference".

First the lesson has to work again: the whole note must beat the control by more than 15 points (lower end of the 95% interval). If it does not, comparisons 2 to 4 get no verdict, because "no large difference" could then hide that the whole gain is gone.

A simulation, with a spread between games close to the one in the study on old memories, gives these rough chances. If the true difference in comparisons 2 to 4 is zero, we find "no large difference" in 65 to 82% of runs.
We detect a loss of 15 points in 73 to 86%, and a loss of 10 points in only 38 to 49%. In comparison 1 we detect a gain of 10 points in 67 to 77% and of 15 points in 95 to 99%.

Without a verdict we also describe: whether the object was cooled before it was first put at its destination, whether the agent went to the fridge with it, name only against the whole note, the other three against control, and the old and the new games apart.
Only a complete run gets a verdict. Before it, a separate program compares the notes with the rooms, and a trial of 3 games, not counted, must pass a fixed check.

## Earlier work

We found no test that keeps the advice the same and changes only what is told around it; we may have missed one. Close to it:

- [2611.14320](https://arxiv.org/abs/2611.14320) builds lessons from lost runs, from won runs, or from both, in PlanCraft and ScienceWorld. Lost runs alone do better than won runs alone, and both together do best. There the lessons themselves differ.
- [2612.07398](https://arxiv.org/abs/2612.07398) reports that what it takes from lost runs adds 10.0 points in ALFWorld when nothing else is given, and 0.5 points on top of a procedure taken from won runs. Its explanation is one action that the game never accepts.
- [2601.07470](https://arxiv.org/abs/2601.07470) removes a whole module that learns from failures and sees results drop in ALFWorld.

## What this study cannot tell

- One small model, one game, one kind of step, and lessons that we wrote. The advice is true and fits every game here; we do not test what it does in games where nothing has to be cooled.
- The games behind the two lessons were lost. The line "and solved it" is made up for this test.
- "Advice only" is also shorter, and it loses the example of a task together with the news of the loss. If it does worse, we cannot say which of the two was missing. Comparison 4 helps: it changes only the news.
- "Name only" still tells of a lost game, speaks of a fridge in another room, and does not link it to cooling. If it does not help, we will say that the mention of a fridge in such a note was not enough, not that the name does nothing.
