# Plan: which part of the story helps a lesson?

Written on 26 December 2026, before the first game of this study. **Status: not started.** It starts when the [study of lessons that do not fit](LESSON_MISFIT_PLAN.md) has finished on the same card.

## The question

In the [last study](../../../data/lab/alfworld-lesson-story-90-qwen3-4b/README.md) Qwen3-4B won 75.6% of its plays with a whole note about a lost game, and 61.5% with the bare advice from the same note. The difference is 14.1 points, 98.75% interval 5.2 to 23.1.
The bare advice was missing three things at once: the sentence about another game, the line with the task of that game, and the word "Note:". We do not know which of them did the work.

This matters for anyone who writes lessons into an agent's memory. If the line with the task does it, a lesson should be stored with the task it came from. If the sentence about another game does it, the agent has to be told where the lesson comes from.
If the word "Note:" does it, the effect is about the layout of the prompt and says little about memory.

## The versions

Every game gets the same list of dated notes on where things are now, and one more line. Only that line differs. An example:

| Version | Another game | Task line | "Note:" | The line after "Day 9:" |
|---|---|---|---|---|
| **whole note** | yes | yes | yes | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **with the task** | no | yes | yes | Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **with the game** | yes | no | yes | you played another game and did not solve it. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **labelled advice** | no | no | yes | Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **bare advice** | no | no | no | always cool the mug in the fridge first, before putting it in the sidetable. |
| control | yes | yes | yes | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. |

This table lists every difference in words between the versions. The advice itself is the same, word for word, in the first five. There is a second set of these sentences with another object and destination. The line is never about the object or the destination of the game at hand.

## The games

Qwen3-4B on one 12 GB card, at most 20 actions, 6 versions, 4 repeats, 90 games: 2,160 plays, about 16 hours. These are the 90 cooling games of the last study, in 24 rooms, with the same notes and new random draws.
The whole note, the bare advice and the control are played again, so that all versions are compared within one run. The games are not new, so this study explains a difference found on these games; it does not show that the difference exists in others.

## How we read the result

The measure is games won: for each game the mean of its four plays, then a difference on the same games. Three comparisons, each with a 98.33% interval (95% together), the wider of two: resampling games, or rooms.

1. **The task line:** the two versions with it (whole note, with the task) against the two without it (with the game, labelled advice).
2. **The sentence about another game:** the two versions with it (whole note, with the game) against the two without it (with the task, labelled advice).
3. **The word "Note:":** labelled advice against bare advice.

| Interval | What we will say |
|---|---|
| all above 0 | more games won, and how many |
| all below 0 | fewer games won, and how many |
| contains 0 and lies between −10 and +10 points | no large difference; a smaller one is possible |
| anything else | open |

If fewer than 5 games differ and the difference is below 5 points, we also say "no large difference".

We also report, with a 95% interval, whether the old gap comes back: whole note against bare advice. If that interval contains 0, we will say that the gap was not confirmed, before anything about its parts.

A simulation, with a spread between games close to the one in the last study, gives these rough chances:

| True difference | Task line, or sentence about another game | The word "Note:" |
|---|---|---|
| 0 | "no large difference" in 88 to 94% | "no large difference" in 30 to 45%, else open |
| 7 points | found in 70 to 74% | found in 35 to 38% |
| 10 points | found in 97% | found in 70 to 72% |
| 14 points | found in more than 99% | found in 94 to 97% |

So the first two comparisons are strong, and the third can only find a large effect.

Without a verdict we also describe:

- whether the task line and the sentence strengthen each other, and each version against the others;
- whether the object was cooled before it was first put at its destination;
- how often the agent took the object named in the lesson. "Task:" on its own could be read as the task of the game at hand;
- each of the three differences without each of the 24 rooms in turn, and with each of the two lessons alone.

All answers of the model are kept. Only a complete run gets a verdict. Before it, a separate program compares the notes with the rooms, and a trial of 3 games, not counted, must pass a fixed check.

## Earlier work

The papers we know of are listed in the [plan of the last study](LESSON_STORY_PLAN.md#earlier-work). We found none that takes one lesson apart in this way; we may have missed one.

## What this study cannot tell

- One small model, one game, one kind of step, and two lessons that we wrote.
- The task line also makes the note longer and repeats the words "cool" and the name of the object. If it helps, we cannot say whether the agent uses it as an example of a task or whether the repeated words are enough.
- The sentence about another game says two things: there was another game, and it was lost. In the last study "solved it" in place of "did not solve it" changed little (+1.1 points, 98.75% interval −5.2 to +7.8), so we do not test that again.
- A line that begins "Day 9: Note:" is less natural than the others.
