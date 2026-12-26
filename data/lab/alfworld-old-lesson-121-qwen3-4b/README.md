# Does deleting an old memory also delete what was learned from it?

Played in the night of 24 to 25 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](../../../tools/alfworld_ladder/dated_notes/OLD_LESSON_PLAN.md) was public before the first game.

An old note can hold two things: where an object was (no longer true) and what went wrong that day (still useful). We took such notes out of the agent's memory in three ways and played the same 121 games.

**Short answer.** Yes, here it does. With all old places and the event deleted the model won 7.4% of the plays; with the old places deleted and the lesson of the event kept 41.3%: **+33.9 points [25.6, 42.6]**. Keeping the whole dated history
gave about the same as keeping only the lesson, over all 121 games: 39.7%, a difference of 1.7 points [−4.1, 7.4]. **Almost all of the gain comes from the cooling games. In the cleaning games the lesson did not work**, so there was nothing to lose.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps for five versions of the notes, in the 63 cooling games and the 58 cleaning games. The numbers are in the tables below.">
</picture>

## Results

121 games, two plays each per version (242 plays per row).

| Version of the notes | Old places | The old event | Won | Did the step (cooled or cleaned) | Put the object at the goal without the step |
|---|---|---|---:|---:|---:|
| **H**, whole history | kept, with dates | the lesson | 39.7% | 42.1% | 61.2% |
| **S**, deleted | removed | removed | 7.4% | 9.9% | 90.9% |
| **W**, lesson only | removed | the lesson, without the old place | 41.3% | 45.5% | 59.5% |
| control for W | removed | the same day, no lesson | 4.1% | 7.0% | 93.0% |
| control for H | kept, with dates | the same day, no lesson | 5.8% | 8.3% | 89.7% |

| Planned comparison | Points, 98.3% interval | By the plan |
|---|---:|---|
| H − S, whole history − deleted | **+32.2** [23.6, 41.3] | better |
| W − S, lesson only − deleted | **+33.9** [25.6, 42.6] | better |
| W − H, lesson only − whole history | +1.7 [−4.1, 7.4] | about the same |

Unit: a game, mean of its two plays. The interval is the wider of two: drawing games, or rooms. *Better*: it excludes 0. *About the same*: all of it lies within 10 points of 0.

**What the plan lets us say.** Deleting whole old events costs wins here. Removing only the old place, or keeping the history with its dates, did about equally well.
We may call it a lost lesson, because the lesson also won more games than its control, an event of the same day with the same task and loss but another reason: +37.2 points [29.8, 45.0] (95%).
Inside the whole history the lesson beat its control by +33.9 [26.4, 41.7]. The control without a lesson did no better than deleting the event (−3.3 [−7.4, 0.4]).

## Cooling and cleaning

Described, no verdict of their own. We announced this split before the first game, because in the failure-note study the same kind of advice had helped this model mostly with cooling. [That study](../alfworld-failure-note-179/README.md) is public now: with the advice Qwen3-4B won 31.4% of the cooling games and 2.9% of the cleaning games within 50 steps.

| Version | Cooling, 63 games: won | did the step after taking the object | Cleaning, 58 games: won | did the step after taking the object |
|---|---:|---:|---:|---:|
| whole history | 76.2% | 101 of 126 plays | 0.0% | 1 of 110 |
| deleted | 14.3% | 24 of 126 | 0.0% | 0 of 113 |
| lesson only | 77.8% | 106 of 125 | 1.7% | 4 of 113 |
| control for W | 7.9% | 17 of 125 | 0.0% | 0 of 114 |
| control for H | 11.1% | 20 of 125 | 0.0% | 0 of 113 |

In cooling the lesson beat deletion by +63.5 points [54.0, 72.2] (95%). In cleaning the model won 2 of all 580 plays. The goal reads "put a clean apple in diningtable", and in the answers we read the model took the object
in its hand to be clean already ("Since the apple was taken from the fridge and no prior indication of contamination exists ..."). It then put it down although a note told it to clean first. We read only a few answers and did not count this;
[`first_put_answers.jsonl.gz`](first_put_answers.jsonl.gz) has the answer before the first put at the goal of every play.

**"About the same" holds only for all 121 games together.** In the cleaning games almost no version wins anything, and that pulls the difference between lesson only and whole history towards 0. In the 63 cooling games alone it is +1.6 points,
with an interval of about −9 to +13 (98.3%): open. (Added on 25 December after an audit by an AI model of another family; counted again from `records.jsonl`.)

So the average of about 34 points is a mix of a very large effect in half of the games and none in the other half. It is not a number to expect elsewhere.

## The old places

With the whole history the agent went first to the place of the latest note in 73.1% of the plays and to an old place in 19.8%. Without the old places it went to the latest one in 95.5% (W) and 96.3% (S). That detour
did not show up in the wins: W and H are about the same. With fewer than 20 actions or a longer history it may.

## What the agent saw

A list of dated notes on where things were in the room, on average 21 lines for H, 12 for S and 13 for W (220, 106 and 140 words). Three objects, the wanted one among them, moved three times. One old note on the wanted object tells of the event:

> - Day 12: the apple was at diningtable 1. That day you played another game and did not solve it. Task: put a cool pot in diningtable. Note: always cool the pot in the fridge first, before putting it in the diningtable.

In W it reads "- Day 12: you played another game and did not solve it. Task: ..." In the controls the last sentence is "the pot was not found in any of the places that were searched on that day." Every other line and the order are the same
in all versions. The lesson is always about another object and another destination than in the game at hand, but about the same step. There are four lessons, two for each step, written by us. The current place of the wanted object is in every version.

## How it was done

- **Which lesson.** The plan fixed the choice between two wordings of the lesson (the plain fact, or advice) by a rule on the [failure-note study](../../../tools/alfworld_ladder/rule_v2/FAILURE_NOTE_PLAN.md) with the same model. By that rule we used the advice. The numbers behind this choice are in [its result](../alfworld-failure-note-179/README.md). The plan's own example shows the plain fact.
- **Games.** 121 games of the `train` split, taken from the 179 of the failure-note study: 63 to cool, 58 to clean. They have been played in several earlier studies, so this is a **trial, not a confirmation**. Where the game says "cool some apple and put it in fridge" or "clean some ..." (68 games) we show "put a cool apple in fridge" or "put a clean ...".
- **The run.** 1,210 plays, 24 December 19:55 to 25 December 06:33, no play failed with an error. Of 21,521 answers 2,148 held no action that the game allowed at that moment (from 1,141 our parser could extract none) and 515 were cut at the length limit.
- **One thing went wrong before it.** The trial of 3 games, with other seeds, ran without errors, but the program that checks the trial stopped, because it loaded a file of the same name from another folder. We ran the same check with the right file; it passed, and the main run started one minute later. None of the files fixed for the study was changed.
- **Wins checked in the game.** We replayed the actions of all 1,210 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 14 wins the last action is the cooling itself. In those rooms the game lists the same mug or pan in two places at the start, one of them the goal. When the agent takes it from the other place, the game still counts it as being at the goal.
  With these counted as lost, the three comparisons are +31.4 [22.7, 40.5], +31.0 [22.3, 40.1] and −0.4 [−5.8, 5.0].

## What this does not show

One small model, one game, two kinds of step, four lessons that always fit the game at hand. A real memory holds many old events, most of them of no use now; we did not test what keeping all of them costs. The agent is shown the notes and does not have to find them.
The versions differ in length, because deleting makes a memory shorter; the controls of about the same length speak against length as the reason for the gain. We did not test a lesson moved into a note of its own next to the full history.

The lesson also names the step and the device ("cool the pot in the fridge first"). These words are in both versions with the lesson and in none of the other three. So the run shows that the note with its advice helps. It does not show
whether the memory of a lost game helped, or whether the same instruction without any event would have done as much.

## Check it

```sh
python data/lab/alfworld-old-lesson-121-qwen3-4b/check.py
```

It rebuilds every version of the notes from the whole history and compares the places with the rooms, rebuilds the first prompt of all 1,210 plays and compares its SHA-256, follows every object through the replies of the game to check
that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `games.jsonl` | the start of each game: first observation, allowed actions, where every object is |
| `notes.jsonl` | the five versions of the notes, the goal in the game and the goal shown |
| `records.jsonl` | one line per play: version, repeat, `order` (in which the plays ended), result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer. `tokens_read_and_written` counts the prompts and the answers of the whole play together; until 26 December 2026 it was wrongly called `output_tokens` |
| `first_put_answers.jsonl.gz` | the full answer of the model at the first put of a wanted object at the goal, for the 1,155 plays that have one |
| `run.json`, `replay.txt` | settings and times; the replay of all plays |

The other answers of the model are not in this folder.
