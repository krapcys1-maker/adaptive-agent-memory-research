# Dates on notes about places: do they win more games?

Played on 24 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.

The [first-move study](../alfworld-dated-notes-217-qwen3-4b/README.md) asked where an agent goes first when most of its notes are old.
Here the same model plays the same 180 games to the end.

**Short answer.** With five notes about each object in mixed order, one of them current, the model won 59.7% of the plays when the notes had dates and 53.1%
when they had none: **+6.7 points [2.2, 11.4]**. A list of only current notes gave about the same as the dated list: 60.6%, +0.8 points [−3.3, 4.6]. Without any
notes it won 34.2%.

So with dates the first visit changes a lot and the win rate a little. A likely reason, which we did not test: the undated list also contains the right place, and an agent that walks
through it mostly finds the object, only later.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps and share whose first place visited is the current one, for four versions of the notes. The numbers are in the table below.">
</picture>

## Results

180 games, two plays each per version (360 plays per row).

| Version of the notes | Won | First place visited is the current one | Took an object of the wanted kind | Median action of the first taking | Won, of the plays that took one |
|---|---:|---:|---:|---:|---:|
| no notes | 34.2% | 4.4% | 52.2% | 9 | 65.4% |
| no dates, mixed | 53.1% | 10.8% | 86.4% | 8 | 61.4% |
| dates, mixed | 59.7% | 82.8% | 93.6% | 3 | 63.8% |
| only the current notes | 60.6% | 96.7% | 95.0% | 2 | 63.7% |

"The current place" is the one named by the latest note. "First place visited" is the first "go to" that arrived, sometimes after other actions such as looking around. In 115 of the 180 games
an object of the wanted kind lies in another place too (in 3 of them it is one mug that the game lists in two places). Taking either counts as "took"; in the games with two objects, taking the first one does.

| Planned comparison | Points, 97.5% interval | By the plan |
|---|---:|---|
| 1. dates − no dates, both mixed | **+6.7** [2.2, 11.4] | difference |
| 2. only current notes − dates, mixed | +0.8 [−3.3, 4.6] | about the same |

Unit: a game, mean of its two plays. The intervals come from drawing whole families of games (same type, object, goal place and room). By the
[plan](PLAN.md) a **difference** is an interval that excludes 0, and **about the same** is an interval that contains 0 and lies wholly within 10 points of it.

The last column of the first table compares plays that differ in more than the notes: which plays take an object is itself a result of the notes. It is a description, not a test.
It says that about a third of the plays that took one are still lost, with every version. The notes say where things are, not what to do next.

## By kind of goal

Descriptive, 95% intervals.

| Goal | Games | No notes | No dates | Dates | Only current | Dates − no dates |
|---|---:|---:|---:|---:|---:|---:|
| no cleaning, heating or cooling | 112 | 42.0% | 62.9% | 66.5% | 68.8% | +3.6 [0.9, 6.7] |
| the step named as an action ("heat some egg and put it in ...") | 37 | 31.1% | 55.4% | 73.0% | 71.6% | +17.6 [3.8, 32.4] |
| the step named as an adjective ("put a hot egg in ...") | 31 | 9.7% | 14.5% | 19.4% | 17.7% | +4.8 [−4.8, 16.1] |

In the 72 games with one object and no such step, the model won 96.5% without dates and every play with them, so there was hardly room for more. The 40 games with
two objects were almost all lost (2.5% to 12.5% won) with every version. [`numbers.txt`](numbers.txt) has the numbers for every task type.

## How it was done

- **Games, notes, prompts.** The 180 games, the notes after four moves of the object and the first prompts are those of the first-move study; `check.py` compares the hashes.
  All versions with notes say that things are moved from time to time and that today is day 30. The notes stay in the prompt at every step. How the notes were made is described [there](../alfworld-dated-notes-217-qwen3-4b/README.md#how-it-was-done).
- **"Only the current notes" is more than a list with the old notes taken out.** It shows one note per object and fills the free lines with 3 to 12 current notes about other objects of the room. In 87 of the 180 games
  this keeps the full 15 lines; in 93 the list is shorter. So comparison 2 says how the two lists did, not what deleting old notes from a memory would do.
- **Plan.** Written before the first whole game and after the first-move result was known. It was **not published before the run**. The first-move plan foresaw whole games only if one of its comparisons
  2 to 4 showed a difference; none did, and we played them for a separate question. Both points are in the [plan](PLAN.md). We give no intervals for the median action and for
  invalid and cut answers, although the plan lists them among the numbers with intervals.
- **What we expected.** 15%, 20%, 35% and 38%. The model won far more than that in every version, and we overrated the date: we expected 15 points from it.
- **The run.** 1,440 plays, no play failed with an error. It was stopped once in the first repeat and went on with the same files. Of 20,144 answers 1,921 held no action that the game allowed at that moment (from 1,160 our parser could extract none) and 1,006 were cut at the length limit.
- **Wins checked in the game.** We replayed the actions of all 1,440 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 26 wins the last action is heating or cooling a mug. There the coffee machine is the goal, and at the start the game lists the same mug both in the
  coffee machine and on a counter or table. When the agent takes it from the counter, the game still counts it as being in the machine. Counting these 26 as lost changes the two comparisons to +6.1 [1.7, 10.7] and +1.1 [−2.8, 4.8].

## What this does not show

One small model, one game, notes written by us, dates in their simplest form, and at most five notes about an object. The same games as in the first-move study, so this is not a confirmation on new games. With 20 actions
there was time to walk through four old places and the current one; with a longer list or fewer actions a date may be worth more. We compare whole prompts: a date also makes a note longer. The moves of the objects before the game are invented by us; nothing moves during the game.

## Check it

```sh
python data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/check.py
```

It rebuilds the first prompt of all 1,440 plays and compares its SHA-256, follows every object through the replies of the game to check that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `records.jsonl` | one line per play, sorted by game: `order` (the order in which the plays ended; 16 ran at a time, so the two repeats overlap a little), version, repeat, result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer |
| `PLAN.md` | the plan, translated |
| `replay.txt` | the replay of all plays in the game |

The full answers of the model are not in this folder. The notes and the starts of the games are in the folder of the first-move study.
