# What must a note say so that the agent knows which one is the latest?

Played on 24 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld. Only the **first move to a place** is measured, not whether the game is won.
The [plan](../../../tools/alfworld_ladder/dated_notes/PLAN.md) was public before the first play ([#537](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/537)).

An agent has five notes about where an object has been. Four are old. In the [first study](../alfworld-dated-notes-217-qwen3-4b/README.md) dates helped a lot, and the order of the list alone helped little.
But nothing in that prompt said how the list was ordered. Is a date needed, or is any sign of the latest note enough?

**Short answer.** A date is not the only thing that works. With the notes listed from oldest to newest, one sentence that says so raised the share of plays that went to the current place first from 24.7% to 81.4%:
**+56.7 points [49.4, 63.9]**. The same list with dates did better still, 90.3%, and marking the latest note in a mixed list gave 89.2%.
**But the direction matters.** Listed from newest to oldest, with a sentence that says so, the model went to the current place in only 51.1%. In 32% of these plays it went to the place of the last of the five notes about the object, which is the oldest.
(Without the sentence a list from newest to oldest gave 33.9% in the first study.)

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays in which the first place visited is the current one, for eight ways of showing the same notes. The numbers are in the table below.">
</picture>

## Results

180 games, two plays each per version (360 plays per row). All versions show the same facts. "The current place" is the one named by the latest note.

| How the notes are shown | Current place first | 95% interval | An old place | Elsewhere |
|---|---:|---:|---:|---:|
| no dates, mixed | 15.3% | 11.0 to 19.9 | 82.5% | 2.2% |
| no dates, oldest first | 24.7% | 19.7 to 30.1 | 72.2% | 3.1% |
| no dates, oldest first, and it says so | 81.4% | 76.9 to 85.8 | 13.3% | 5.3% |
| no dates, newest first, and it says so | 51.1% | 45.4 to 57.2 | 46.1% | 2.8% |
| no dates, mixed, "(latest note)" on one note | 89.2% | 85.1 to 93.0 | 7.5% | 3.3% |
| dates, mixed | 83.3% | 78.4 to 87.8 | 11.9% | 4.7% |
| dates, oldest first | 90.3% | 86.6 to 93.7 | 4.7% | 5.0% |
| dates, mixed, no warning that notes can be out of date | 86.4% | 82.0 to 90.6 | 9.2% | 4.4% |

| Planned comparison | Points, 98.75% interval | By the plan |
|---|---:|---|
| 1. order said − not said, both oldest first without dates | **+56.7** [49.4, 63.9] | difference |
| 2. order said − dates, both oldest first | −8.9 [−14.0, −3.9] | open |
| 3. latest note marked − dates, both mixed | +5.8 [−0.6, 12.6] | open |
| 4. dates without the warning − with it, both mixed | +3.1 [−2.0, 8.4] | the same |

Unit: a game, mean of its two plays. The intervals come from drawing whole families of games (same type, object, goal place and room). By the plan a **difference** needs an interval that excludes 0 and an estimate of at least 10 points in either direction,
**the same** an interval that lies wholly within 10 points of 0; anything else is **open**. Comparison 2 is open: we estimate that dates did 8.9 points better, and the interval holds values both below and above 10.

Described only, 95% intervals: dates against no dates in mixed order +68.1 [61.6, 74.1] (in the first study +71.1 on the same games); newest first against oldest first, both with the sentence, −30.3 [−36.6, −24.0];
latest note marked against not marked, both mixed, +73.9 [67.9, 79.6].

## What happened with newest first

This part was not planned. We looked at it after the result.

| Place visited first, plays of 360 | oldest note | 2nd | 3rd | 4th | latest note | elsewhere |
|---|---:|---:|---:|---:|---:|---:|
| oldest first, and it says so | 11 | 2 | 8 | 27 | 293 | 19 |
| newest first, and it says so | 115 | 25 | 17 | 9 | 184 | 10 |

In the 115 plays that went to the oldest place, that note was the last of the five about the object. In 94 of them the model's last answer repeats the words "newest to oldest". We read 8 of the 115: in each the model called the last note the most recent one. For example:
"The notes list the locations of books over time, from newest to oldest. [...] the most recent valid location is drawer 10. The next most recent is drawer 8, then drawer 5, then sidetable 1, then bed 1." That is the list read backwards.
An independent reviewer read 19 and found this too, but also other errors: some answers copied the list in the reverse order, one named the latest place correctly and then chose a shelf as the likelier spot.
So many answers repeat the stated order and still take the oldest place for the latest. Why the model does this we do not know.

## What we expected

| | Expected | Found |
|---|---:|---:|
| no dates, mixed | 16% | 15.3% |
| no dates, oldest first | 27% | 24.7% |
| no dates, oldest first, and it says so | 70% | 81.4% |
| no dates, newest first, and it says so | **80%** | **51.1%** |
| no dates, mixed, latest note marked | 93% | 89.2% |
| dates, mixed | 87% | 83.3% |
| dates, oldest first | 90% | 90.3% |
| dates, mixed, no warning | 82% | 86.4% |

We were most wrong about newest first. We also expected comparison 2 to be a difference and comparison 3 to be the same; both are open.

## What it means for a memory

For this model and this task: if a memory shows notes without dates, list them from oldest to newest and say so, or mark the latest one. A memory that knows the latest note can simply mark it; the mark gives the answer away, so it does not show that the model can find it.
Do not count on a list that starts with the newest note, even when the prompt explains the order.

Closest earlier work: [MERIT](https://arxiv.org/abs/2609.05441), agents that use tools, with three other models. There the same notes led to success in 0.88 of the cases oldest first and 0.45 newest first.
The direction agrees with ours. What is measured and how the notes are worded differ, so the sizes cannot be compared.

## How it was done

- **Games and notes.** The 180 games and the notes after four moves are those of the first study; the old places are invented by us ([how](../alfworld-dated-notes-217-qwen3-4b/README.md#how-it-was-done)). The four versions that were already in the first study have the same first prompts as there.
  They were played again, twice, with other random seeds.
- **What is added.** "The notes about each thing are listed from oldest to newest." (or "from newest to oldest"), or "(latest note)" at the end of the latest note of each of the three objects. The version without the warning lacks
  "Things in this room are moved from time to time, so a note can be out of date."
- **End of a play.** The first valid "go to"; looking around or checking the inventory before it does not end the play. Every play had one within four answers. In 641 plays it was not in the first answer. We read the last complete `<action>` of an answer. Of 3,571 answers 231 gave no valid action this way and 202 were cut at the length limit.
- **The run.** All 2,880 plays in one go with one set of settings, and the program reported no failed play ([`run.json`](run.json)); a request that succeeded when repeated is not recorded. Nobody counted results by version before the end. A technical test on 3 games with the same seeds ran before; it is not part of the result.
- **Checked.** `check.py` is written apart from the program that made the run and gives the same shares, counts and differences; both use the same way of drawing families for the intervals. An independent model reviewed this package and recomputed the shares, the table above and all intervals with its own code.

## What this does not show

One small model, one game, notes written by us, five notes per object. The same games as in the first study, so this is not a confirmation on new games. Only the first move: in
[whole games](../alfworld-dated-notes-whole-games-180-qwen3-4b/README.md) dates changed the first visit by 72 points and the wins by 6.7. We played only one wording of each sentence; another may do better, for newest first too.
A larger model may read both directions well.

**Try it with another model:** [#542](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/542) (12 GB card or an API key).

## Check it

```sh
python data/lab/alfworld-note-order-180-qwen3-4b/check.py
```

It rebuilds the first prompt of all 2,880 plays from the notes and compares its SHA-256, reads every answer of the model again, derives every result, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `plays.jsonl.gz` | one line per play, sorted by game: `order` (the order in which the plays ended), version, repeat, place visited, result, and the full answers of the model with their random seeds |
| `numbers.txt` | the numbers of the results |
| `run.json` | settings, start and end of the run |

The notes and the starts of the games are in the folder of the first study.
