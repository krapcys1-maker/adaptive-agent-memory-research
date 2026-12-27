# Plan: what in the condition of a lesson helps?

Written on 27 December 2026, before the first game of this study. **Status: not started.**

## The question

In the [last study](../../../data/lab/alfworld-lesson-misfit-302-qwen3-4b/README.md) Qwen3-4B got a note about a lost game with this lesson:

> the object only counts as clean after you clean it in the sinkbasin, even if it looks clean.

In games where something has to be cleaned it won 54.6% of its plays. With eight more words in front, "when the task asks for a clean object, ...", it won 97.2%. We did not expect that, and we do not know why. The eight words do three things at once: they say when the lesson applies, they use the words of the task ("a clean object"), and they make the sentence longer.

In games where the object has to be heated, where the lesson does not fit, the version with these words had the lowest share of wins: 37.1% against 43.2% with no lesson (−6.1 points, −12.2 to 0.0). No verdict was planned for that, so it needs its own test.

- Which of the three things helps?
- Does the condition cost wins where the lesson does not fit?

## The games

Games of the ALFWorld `train` split, all from the last study, with the same lists of notes. The model keeps nothing from one play to the next. The plays are new, with other seeds.

| Kind | Example of a task | Games | Rooms | Plays per version |
|---|---|---:|---:|---:|
| **cleaning** | put a clean mug in cabinet | 108 | 36 | 2 per game |
| **heating** | put a hot mug in cabinet | 147 | 27 | 5 per game |

## The versions

Every game gets a list of dated notes on where things are now, all true, and one more line about a lost game. Only the sentence after "Note:" differs. An example:

> - Day 9: you played another game and did not solve it. Task: put a clean fork in sidetable. Note: …

In the cleaning games five versions. Each addition has eight words; "…" stands for the lesson above, which never changes.

| Version | The sentence after "Note:" | Says when it applies | Says "a clean object" |
|---|---|---|---|
| **lesson** | … | no | no |
| **condition** | when the task asks for a clean object, … | yes | yes |
| **general condition** | when the task at hand depends on it, … | yes | no |
| **words of the task** | some tasks ask you for a clean object: … | no | yes |
| **longer only** | the end of that other game showed this: … | no | no |

In the heating games two versions: **condition**, and a control without a lesson ("the fork was not found in any of the places that were searched on that day."). The line is never about the object or the destination of the game at hand, and no other note mentions the sink.

## The run

Qwen3-4B on one 12 GB card, at most 20 actions: 1,080 plays of cleaning games and 1,470 of heating games, 2,550 in all, about 20 hours.

## How we read the result

The measure is games won. For each game we take the mean of its plays, then the difference between two versions on the same games. Five comparisons, each with a 99% interval (95% together), the wider of two: resampling games, or rooms.

1. cleaning: condition against lesson (does the last result repeat?)
2. cleaning: general condition against lesson
3. cleaning: words of the task against lesson
4. cleaning: longer only against lesson
5. heating: condition against control

| Interval | What we will say |
|---|---|
| all above 0 | more games won, and how many |
| all below 0 | fewer, and how many |
| contains 0 and lies between −15 and +15 points | no large difference; a smaller one is possible |
| anything else | open |

If fewer than 5 games differ and the difference is below 5 points, we also say "no large difference".

What the first four can tell us, if comparison 1 repeats:

- Only the **general condition** helps too: saying when the lesson applies is enough.
- Only the **words of the task** help too: it is enough that the note uses the words of the task.
- Both help: either is enough for a part of the gain.
- Neither helps: it takes both together, in this sentence.
- **Longer only** helps: a good part of the gain has nothing to do with the condition.

If comparison 1 does not repeat, we say so first and draw none of these conclusions. "Helps too" does not mean "helps as much"; we show the differences between the additions with 95% intervals, without a verdict.

We repeat the five comparisons without the 22 games in which ALFWorld lists the wanted object in two places at the start (6 cleaning, 16 heating), and counting only plays that end with putting the object down. We also describe, without a verdict: whether the object went to the goal clean or hot the first time, needless trips to the sink in the heating games, the two groups of cleaning games apart, and what the model writes right after it takes the object.

How sure can we be? For the heating games we tried it on made-up results, 120 times for each case, with games as hard as in the last study.

| True difference in the heating games | Chance to say "fewer" |
|---|---:|
| 10 points fewer | 95% |
| 6 points fewer | 49%; else mostly "no large difference" |
| none | never in 120 tries |

So a cost of 6 points may be missed, and "no large difference" will not mean "no cost". In the cleaning games the intervals of the last study reached 10 to 15 points to each side, so an addition that is worth less than about 15 points may stay open.

Only a complete run gets a verdict. Before it, a separate program compares the notes with the rooms, and a trial of four games, not counted, must pass a fixed check.

## What this study cannot tell

- One small model, one game, one lesson with two examples, written by us and true in every game.
- Each of the three things is tried in one wording only. "When the task at hand depends on it" is also vaguer than "when the task asks for a clean object", and "some tasks ask you for a clean object" also hints that this task may be one of them. So the three are not cleanly apart.
- The lesson itself already says "clean", in every version.
- The cleaning games are the ones in which we saw the effect. New plays of the same games show whether it repeats there, not whether it holds in other games.
- In the heating games the condition is compared with no lesson. If it costs wins, we do not know whether the condition or the lesson behind it does that; the lesson alone made no large difference there in the last study (−0.3 points, −8.8 to 11.1).
