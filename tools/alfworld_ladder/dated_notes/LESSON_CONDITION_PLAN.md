# Plan: what in the condition of a lesson helps?

Written on 27 December 2026, before the first game of this study, and changed once on the same day, also before the first game: the opening of "longer only" was "the end of that other game showed this: ...", which tells the model that the lesson is about another game and might do harm. **Status: played with Qwen3-4B on 27 and 28 December 2026:** [result](../../../data/lab/alfworld-lesson-condition-235-qwen3-4b/README.md). Below this line the plan is as it was before the first game.

## The question

In the [last study](../../../data/lab/alfworld-lesson-misfit-302-qwen3-4b/README.md) Qwen3-4B got a note about a lost game with this lesson:

> the object only counts as clean after you clean it in the sinkbasin, even if it looks clean.

In games where something has to be cleaned it won 54.6% of its plays. With eight more words in front, "when the task asks for a clean object, ...", it won 97.2%. We did not expect that, and we do not know why. The eight words do three things at once: they say when the lesson applies, they use the words of the task ("a clean object"), and they make the sentence longer.

In games where the object has to be heated the lesson does not fit. There the version with these words had the lowest share of wins: 37.1% against 43.2% with no lesson (−6.1 points, −12.2 to 0.0). No verdict was planned for that, so it needs its own test.

- Which of the three things helps?
- Does the lesson with its condition cost wins where it does not fit?

## The games

Games of the ALFWorld `train` split, all from the last study, with the same lists of notes. The model keeps nothing from one play to the next. The plays are new, with other seeds.

We leave out its 20 heating games about a plate: there the goal reads "put a hot plate in ...", and the model never took a plate and never won. Without them the last study has 42.9% against 50.0% for the comparison above (−7.1 points, −14.2 to 0.0).

| Kind | Example of a task | Games | Rooms | Plays per version |
|---|---|---:|---:|---:|
| **cleaning** | put a clean mug in cabinet | 108 | 36 | 2 per game |
| **heating** | put a hot mug in cabinet | 127 | 27 | 6 per game |

Some games word the goal differently: "clean some X and put it in Y" (58 games) or "heat some X and put it in Y" (75). As in the last study we show them as "put a clean X in Y" and "put a hot X in Y".

## The versions

Every game gets a list of dated notes on where things are now, all true, and one more line about a lost game. Only the sentence after "Note:" differs. An example:

> - Day 9: you played another game and did not solve it. Task: put a clean fork in sidetable. Note: …

In the cleaning games five versions. Each addition has eight words (and nine tokens of the model); "…" stands for the lesson above, which never changes.

| Version | The sentence after "Note:" | Says when it applies | Says "a clean object", close to the words of the task ("a clean mug") |
|---|---|---|---|
| **lesson** | … | no | no |
| **condition** | when the task asks for a clean object, … | yes | yes |
| **general condition** | when the task at hand depends on it, … | yes | no |
| **words of the task** | some tasks ask you for a clean object: … | no | yes |
| **longer only** | this is what was written down that day: … | no | no |

In the heating games two versions: **condition**, and a control without a lesson ("the fork was not found in any of the places that were searched on that day."). The line is never about the object or the destination of the game at hand, and no other note mentions a sinkbasin. (In 3 games, 2 of them heating games, a note says where an object called "sink" was. We keep these lists as they were.)

## The run

Qwen3-4B on one 12 GB card, at most 20 actions: 1,080 plays of cleaning games and 1,524 of heating games, 2,604 in all, about 21 hours.

## How we read the result

The measure is games won. For each game we take the mean of its plays, then the difference between two versions on the same games. Five comparisons, each with a 99% interval (nominally 95% together). The interval comes from 10,000 redraws of the games, and once more of the rooms, where a room counts with all its games; we use the wider of the two.

1. cleaning: condition against lesson (does the last result repeat?)
2. cleaning: longer only against lesson (do these eight words help, which state no condition and do not speak of a clean object?)
3. cleaning: general condition against longer only
4. cleaning: words of the task against longer only
5. heating: condition against control

In 3 and 4 both sentences have the same number of words and of tokens, so a difference is not a matter of length.

| Interval | What we will say |
|---|---|
| all above 0 | more games won, and how many |
| all below 0 | fewer, and how many |
| contains 0 and lies between −15 and +15 points | no large difference; a smaller one is possible |
| anything else | open |

If fewer than 5 games differ and the difference is below 5 points, we also say "no large difference": so few games give no usable interval.

What the answers can tell us about the last result:

- If 1 does not show more wins, we say so first, and 2 to 4 get no verdict; they are only described.
- "More" in 2: this opening helps although it neither states a condition nor speaks of a clean object. How much of the last gain is a matter of length, we will not say.
- "More" in 3 or 4: this sentence helps more than the opening of the same length.
- "No large difference" in 3 or 4: this sentence brings no large gain over the opening of the same length. Both may still help, or neither. "Open" stays open: it does not mean that the sentence does nothing.
- We will not say that both things are needed together, or which of them matters more: no comparison here is planned for that. We show the condition against each of the other three additions with 95% intervals, without a verdict.

Two checks repeat the five comparisons and give no verdict of their own: one leaves out the 22 games in which ALFWorld lists the wanted object in two places at the start, one of them the goal (6 cleaning, 16 heating); one counts only wins that end with putting the object down, and every other play as lost.

We also describe, without a verdict: the first time the object is really put at the goal, was it clean or hot at that moment (heated and then cooled is not hot; plays without such a move are counted apart); needless trips to the sink in the heating games; the two groups of cleaning games apart; and how often the first answer after taking the object repeats "counts as clean".

How sure can we be? For the heating games we drew made-up results 200 times for each case and read them with the same method (2,000 redraws in place of 10,000). Each game was as hard as in the last study; the difference varied from game to game but not from room to room, and its mean is the one in the table.

| True difference in the heating games | "fewer" | "no large difference" | open |
|---|---:|---:|---:|
| 10 points fewer | 96% | 3% | 1% |
| 6 points fewer | 49% | 51% | 0% |
| none | 2% | 98% | 0% |

With 200 draws these shares are good to about 7 points. So a cost of 6 points may be missed, and "no large difference" will not mean "no cost". For the cleaning games we have only a hint: the intervals of the last study reached 10 to 15 points to each side, so an addition that is worth less than about 15 points may stay open.

Only a complete run gets a verdict, and only if every play has the right notes and settings, ends with a win or after 20 actions, and has no win without the step. Before it, a separate program compares the notes with the rooms, and a trial of four games, not counted, must pass a fixed check.

## What this study cannot tell

- One small model, one game, one lesson with two examples, written by us and true in every game.
- Each of the three things is tried in one wording only. "When the task at hand depends on it" is also vaguer than "when the task asks for a clean object", and "some tasks ask you for a clean object" also hints that this task may be one of them. So the three are not cleanly apart.
- Two more things differ. The lesson begins with "the object". After the condition and after the words of the task, "a clean object" stands before it, so it is clearer which object is meant; after the other two openings it is not. And the two conditions end with a comma, the other two openings with a colon.
- "More" in comparisons 3 and 4 is measured against one opening. If that opening does harm of its own, they look better than they are. So we read them together with comparison 2, and show both sentences against the lesson alone as well (95%, no verdict).
- The lesson itself already says "clean", in every version.
- The cleaning games are the ones in which we saw the effect. New plays of the same games show whether it repeats there, not whether it holds in other games.
- In the heating games the lesson with its condition is compared with no lesson. If it costs wins, we do not know whether the condition or the lesson behind it does that. In the last study the lesson alone made no large difference there (−0.4 points, −10.6 to 11.9, without the plates), which leaves room for either.
