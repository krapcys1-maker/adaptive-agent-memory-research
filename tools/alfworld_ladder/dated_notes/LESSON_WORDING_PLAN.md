# Plan: how must a lesson be written so that the agent acts on it?

Written on 25 December 2026, before the first game of this study. **Status: played with Qwen3-4B on 25 December 2026:** [result](../../../data/lab/alfworld-lesson-wording-50-qwen3-4b/README.md). Below this line nothing was changed after the first game.

## The question

In the [study on old memories](OLD_LESSON_PLAN.md), played last night, one note told Qwen3-4B a lesson from a lost game: "always clean the fork in the sinkbasin first, before putting it in the sidetable."
The same kind of lesson about cooling helped a lot. The lesson about cleaning did almost nothing: with it the model won 2 of 232 plays.

We looked at why. In 218 of these 232 plays the model put the object down without cleaning it. Of 12 answers from that moment, drawn at random, all 12 took the object to be clean already ("stored in a drawer, so clean").
A search by words, which leaves out the copied task ("put a clean fork"), finds such a sentence in nearly all of the 218; of 10 of its hits that we read, 9 were right. Earlier in the same play the model often also set the note aside because it is about another object.

So two things may stand in the way: the lesson names **another object**, or it does not contradict the **wrong belief** that a thing is clean when it looks clean. We change one, the other, or both.

## The versions

Every game gets the same list of dated notes on where things are now, and one old note on a lost game. Only the sentence after "Note:" differs.

| Version | The lesson |
|---|---|
| **specific** | always clean the fork in the sinkbasin first, before putting it in the sidetable. |
| **general** | always clean the object in the sinkbasin first, before putting it in the sidetable. |
| **correcting** | the fork only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| **general and correcting** | the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| control | the fork was not found in any of the places that were searched on that day. |

There is a second set of these sentences with a bowl and the fridge. The lesson is never about the object or the destination of the game at hand. The line before it, "Task: put a clean fork in sidetable.", stays in every version, so the general ones also mention a fork.

## The games

Qwen3-4B on one 12 GB card, at most 20 actions, 5 versions, 3 repeats, 50 games: 750 plays, about 7 hours. All 50 are `train` games that need an object cleaned, from 23 rooms.
As far as our records show, the model has not played any of them before. The solutions of 14 are in our bank of examples; this study shows no examples. Where the game says "clean some mug and put it in cabinet" we show "put a clean mug in cabinet".

## How we read the result

The measure is games won: for each game the mean of its three plays, then the difference between two versions on the same games. Three comparisons with **specific**: general, correcting, and both. Each has a 98.3% interval (95% together),
the wider of two: resampling games, or rooms.

- **Helps:** at least 10 points more, and the whole interval above 0.
- **Does not help:** the upper end is below 15 points; a version that does worse than the specific one also falls here, and we say so. Also when fewer than 5 games differ and the difference is below 5 points.
- **Open:** everything else.

| Helps | What we will say |
|---|---|
| general; correcting does not | The name of the object was in the way: write lessons in general words |
| correcting; general does not | The belief was in the way: write down what was wrong, not only what to do |
| both of them | Either change is enough |
| only the two together, each alone does not | Both changes are needed |
| none, all three "do not help" | The wording of the lesson is not enough here |
| every other result | We say what helped and what stays open |

We say "together better than each alone" only if general and correcting also beats each of the two directly (95% intervals above 0).

With about 2% wins for the specific lesson, a simulation gives a chance of 82% to detect a gain of 15 points, 96% for 20 points and only 50% for 10 points. It assumes a correlation of 0.5 between the repeats of a game.

We also describe, without a verdict: whether the object was cleaned before it was first put at its destination, whether the agent went to the sink with it, and whether it still writes that the object is clean (a search by words, checked by reading a random sample).
Only a complete run gets a verdict. Before it, a separate program compares the notes with the rooms, and a trial of 3 games, not counted, must pass a fixed check.

## Earlier work

We found no test of one lesson with only these words changed; we may have missed one. Close to it: [2601.07470](https://arxiv.org/abs/2601.07470) carries knowledge from ALFWorld to another game at two levels of detail
(13.54 for detailed knowledge, 17.71 for general, 16.67 without); there the levels also differ in their form.

## What this study cannot tell

One small model, one game, one kind of step, lessons that we wrote and that are true. The correcting sentences differ from the others in more than the correction: they have no "always" and no "before putting it".
A lesson in general words may do harm in games where nothing has to be cleaned; we do not test that here, and would do so next if a general version helps.
