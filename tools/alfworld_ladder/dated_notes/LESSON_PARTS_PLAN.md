# Plan: which part of the story helps a lesson?

Written on 26 December 2026, before the first game of this study. **Status: played with Qwen3-4B on 26 and 27 December 2026:** [result](../../../data/lab/alfworld-lesson-parts-90-qwen3-4b/README.md). Below this line the plan is as it was before the first game.

## The question

In the [last study](../../../data/lab/alfworld-lesson-story-90-qwen3-4b/README.md) Qwen3-4B won 75.6% of its plays with a whole note about a lost game, and 61.5% with the bare advice from the same note. The difference is 14.1 points, 98.75% interval 5.2 to 23.1.
The bare advice was missing three things at once: the sentence about another game, the line with the task of that game, and the word "Note:". We do not know which of them did the work.

This matters for anyone who writes lessons into an agent's memory. If the line with the task does it, that is a reason to store a lesson with the task it came from. If the sentence about another game does it, the agent should be told where the lesson comes from.
If the word "Note:" does it, much of the effect may be the layout of the prompt.

## The versions

In ALFWorld an agent acts in a text version of a house: it looks for an object, sometimes cools, heats or washes it, and puts it somewhere. Every game gets the same list of dated notes on where things are now, and one more line. Only that line differs. An example:

| Version | Another game | Task line | "Note:" | The line after "Day 9:" |
|---|---|---|---|---|
| **whole note** | yes | yes | yes | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **with the task** | no | yes | yes | Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **with the game** | yes | no | yes | you played another game and did not solve it. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **labelled advice** | no | no | yes | Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **bare advice** | no | no | no | always cool the mug in the fridge first, before putting it in the sidetable. |
| control | yes | yes | yes | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. |

This table lists every difference in words between the versions. The advice itself is the same, word for word, in the first five. The second lesson is the same with a pot and a diningtable: "always cool the pot in the fridge first, before putting it in the diningtable." The line is never about the object or the destination of the game at hand.

## The games

Qwen3-4B on one 12 GB card, at most 20 actions, 6 versions, 4 repeats, 90 games: 2,160 plays, about 16 hours. These are the 90 cooling games of the last study, in 24 rooms, with the same notes; the model's answers are drawn anew.
The whole note, the bare advice and the control are played again, so that all versions are compared within one run. The games are not new, so this study explains a difference found on these games; it does not show that the difference exists in others.

## How we read the result

The measure is games won: for each game the mean of its four plays, then a difference on the same games. Three comparisons, each with a 98.33% interval (95% together). We resample games, and separately whole rooms with every game counted equally, and take the lower of the two lower ends and the higher of the two upper ends.

1. **The task line:** the two versions with it (whole note, with the task) against the two without it (with the game, labelled advice).
2. **The sentence about another game:** the two versions with it (whole note, with the game) against the two without it (with the task, labelled advice).
3. **The word "Note:":** labelled advice against bare advice.

| Interval | What we will say |
|---|---|
| all above 0 | more games won, and by how many points |
| all below 0 | fewer games won, and by how many points |
| contains 0 and lies between −10 and +10 points | no large difference; a smaller one is possible |
| anything else | open |

If fewer than 5 of the 90 games differ at all, there is no interval and we also say "no large difference".

**If the parts only work together.** The task line could help only next to the sentence about another game, and on its own even mislead. Then the first two comparisons would each tell half a story. So we first compute (whole note − with the task) − (with the game − labelled advice), with a 95% interval made in the same way. If it does not contain 0, comparisons 1 and 2 get no verdict. The same holds if this difference is the same in every game and not 0, when no interval can be computed. We show the four simple differences in every case: an interval that contains 0 does not prove that the parts work independently.

We also report, with 95% intervals, whether the old results come back: whole note against bare advice, and each of them against the control. If the first interval contains 0, we will say that the gap was not confirmed before anything about its parts; the three comparisons keep their verdicts, because they do not depend on it.

A simulation, with a spread between games close to the one in the last study, gives these rough chances:

| True difference | Task line, or sentence about another game | The word "Note:" |
|---|---|---|
| 0 | "no large difference" in 87 to 94% | "no large difference" in 29 to 44%, else open |
| 5 points | found in 30 to 36% | found in 14 to 18% |
| 7 points | found in 68 to 73% | found in 34 to 36% |
| 10 points | found in 96 to 97% | found in 69 to 72% |
| 14 points | found in more than 99% | found in 94 to 97% |

So the first two comparisons can find a part that gives 7 points or more, and the third only a large effect.

The three differences always add up to the whole note minus the bare advice. **So this study looks for one part that does most of the work.** If the 14 points are shared, it may settle little. In the same kind of simulation:

| How 14 points are shared | Result |
|---|---|
| 7 for the task line, 7 for the sentence about another game | both found in 45 to 53% |
| 4.7 for each of the three | the task line found in 31 to 34%, the sentence in 32 to 34%, "Note:" in 13%; the whole note better but no part found in 33 to 36% |

For the same reason, "no large difference" for several parts does not mean that all of them can be left out together.

What we will advise after the result: keep a part that clearly helps; if parts help only together, keep them together; if the whole note is better and no part is found, keep the whole note and leave the cause open.

Without a verdict we also describe:

- all 15 pairs of versions;
- whether the object was cooled when it was first put at its destination, and how often it was never put there;
- the three comparisons, and the whole note against the bare advice, without the 9 games that list the wanted object in two places at the start, one of them the goal. There a play can be won by the cooling alone. We also give them with every win that ends with the cooling counted as lost;
- how often the agent took the object named in the lesson. "Task:" on its own could be read as the task of the game at hand;
- each of the three differences without each of the 24 rooms in turn, and with each of the two lessons alone.

All answers of the model are kept. Only a complete run gets a verdict: every play is there, with its right notes, no empty answer, 20 actions if it was lost, and a cooled object if it was won. Before it, a separate program compares the notes with the rooms, and a trial of 3 games, not counted, must pass a fixed check: the right notes sent in every version, no empty answers, wins only after cooling, and in each version fewer than 35% of answers cut off or not usable as a command, both kinds counted together.

## Earlier work

The papers we know of are listed in the [plan of the last study](LESSON_STORY_PLAN.md#earlier-work). We found none that takes one lesson apart in this way; we may have missed one.

## What this study cannot tell

- One small model, one game, one kind of step, and two lessons that we wrote.
- The task line also makes the note longer and repeats the words "cool" and the name of the object. If it helps, we cannot say whether the agent uses it as an example of a task or whether the repeated words are enough.
- The sentence about another game says two things: there was another game, and it was lost. In the last study "solved it" in place of "did not solve it" changed little (+1.1 points, 98.75% interval −5.2 to +7.8), so we do not test that again.
- As in the last study, the lesson always stands right next to the note on where the wanted object is: just before it in 48 games, just after it in 42, in the same place in all versions of a game. We do not learn whether a part of the story helps as much when the lesson stands far from that note.
- Lines that begin "Day 9: Note:" or "Day 9: Task:" are less natural than the others.
- We test the word "Note:" only right before the bare advice, not as the mark that separates the advice from the story.
