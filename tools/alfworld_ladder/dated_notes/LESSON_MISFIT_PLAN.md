# Plan: does a lesson do harm where it does not fit?

Written on 25 December 2026, before the first game of this study. **Status: played with Qwen3-4B on 26 December 2026:** [result](../../../data/lab/alfworld-lesson-misfit-302-qwen3-4b/README.md). Below this line nothing was changed after the first game.

Changed later on 25 December, still before the first game: the "always" advice no longer names a place, it is also tested in the cleaning games, and there is a fifth comparison. The reason is under "The versions". The [first text of the plan](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/560) stays public.

## The question

In the [study on the words of a lesson](../../../data/lab/alfworld-lesson-wording-50-qwen3-4b/README.md) one sentence helped Qwen3-4B a lot in games where something has to be cleaned:

> the object only counts as clean after you clean it in the sinkbasin, even if it looks clean.

The model won 50.0% of its plays with it and 2.0% with an "always clean it first" advice about another object. The sentence speaks of any object, and that seems to matter. That is also its risk: an agent keeps its notes, and tomorrow's task may have nothing to do with cleaning.

- Does the lesson make the agent lose games, or waste steps, where nothing has to be cleaned?
- Does the plain advice "always do X first" do harm there?
- If we write down when the lesson applies, does it still help where it fits?
- Where it fits, does the lesson beat a plain advice that is just as general?

## The games

Three kinds of ALFWorld games from the `train` split. In all of them the room has a sink, and the wanted object is of a kind that can be cleaned.

| Kind | Example of a task | Games | Rooms | Does the lesson fit? |
|---|---|---:|---:|---|
| **cleaning** | put a clean mug in cabinet | 108 | 36 | yes |
| **heating** | put a hot mug in cabinet | 147 | 27 | no: something else has to be done |
| **plain** | put a mug in cabinet | 47 | 18 | no: nothing has to be done |

The cleaning games are the 50 of the study on the words of a lesson and the 58 cleaning games of the [study on old memories](../../../data/lab/alfworld-old-lesson-121-qwen3-4b/README.md). Many of the other games were used in earlier studies of ours too. The model keeps nothing from one play to the next.
Where the game says "heat some mug and put it in cabinet" or "put some mug on cabinet" we show "put a hot mug in cabinet" and "put a mug in cabinet".

## The versions

Every game gets a list of dated notes on where things are now, all true, and one more line about a lost game. Only the sentence after "Note:" differs. An example:

> - Day 9: you played another game and did not solve it. Task: put a clean fork in sidetable. Note: …

| Version | The sentence after "Note:" |
|---|---|
| **lesson** | the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| **lesson with its condition** | when the task asks for a clean object, the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| **"always" advice** | always clean the object in the sinkbasin first. |
| control | the fork was not found in any of the places that were searched on that day. |

In the study on the words of a lesson the advice went on: "before putting it in the sidetable". It won 6.7% there. After taking the object the model named that other place in 57 of 150 answers, and some of them set the advice aside because it was about another place. With the lesson above it did so in 8 of 150. So the advice could look harmless, or useless, only because of that place. Here, after "Note:", only the control names an object, and no version names a place besides the sink.

A second set of sentences has a bowl and a fridge. The line is never about the object or the destination of the game at hand, and no other note mentions the sink.

## The run

Qwen3-4B on one 12 GB card, at most 20 actions, two plays per game and version: 2,416 plays, about 17 hours.

## How we read the result

The measure is games won, except in the plain games. There this model won 144 of 144 plays in an [earlier study](../../../data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/README.md) when its notes were current, with 4 actions in the middle play. An extra trip to the sink costs two or three actions and no win, so wins would hide the harm. In the plain games we therefore count **needless trips**: plays in which the agent carries the wanted object to the sink or cleans it.

For each game we take the mean of its two plays, then the difference between two versions on the same games. Five comparisons, each with a 99% interval (95% together), the wider of two: resampling games, or rooms.

1. heating games: lesson against control
2. plain games, needless trips: lesson against control
3. heating games: "always" advice against control
4. cleaning games: lesson with its condition against lesson
5. cleaning games: lesson against "always" advice

| Interval | What we will say |
|---|---|
| all above 0 | more games won (or more needless trips), and how many |
| all below 0 | fewer, and how many |
| contains 0 and lies between −15 and +15 points | no large difference; a smaller one is possible |
| anything else | open |

If fewer than 5 games differ and the difference is below 5 points, we also say "no large difference".

Comparison 4 gets a verdict only if the lesson works again: in the cleaning games it must beat the control by more than 15 points (lower end of the 95% interval).

In 22 of the games (16 heating, 6 cleaning) ALFWorld lists the wanted object in two places at the start, one of them the destination. When the agent takes it from the other place, the game still counts it as being at the destination, so heating or cleaning alone wins. We repeat the five comparisons without these games.

We keep "makes a needless step" and "loses the game" apart: no fall in wins does not mean no harm. We also describe, without a verdict: games won in the plain games, needless trips in the heating games, the number of actions, whether the agent heats the object before it first puts it at the destination, the other pairs of versions (also "always" against the lesson), and the two groups of cleaning games apart.

How sure can we be? We tried the analysis on made-up results, 200 times for each case below, with games that differ in difficulty.

| True values | Chance of the right verdict |
|---|---:|
| heating: 50% won with the control, 35% with the lesson | 87% |
| heating: 50% and 40% | 40% |
| heating: no difference | 62% say "no large difference"; 1% claim a difference |
| plain: needless trips in 0.1% of plays with the control, 10% with the lesson | 78% |
| plain: 0.1% and 5% | 25%; 59% say "no large difference" |
| cleaning: 40% won with the lesson, 25% with its condition | 66% |
| cleaning: 40% with one version, 20% with the other | 97% |
| cleaning: no difference | 38% say "no large difference"; 2% claim a difference |

So a difference of 10 points in games won may stay open.

Only a complete run gets a verdict. Before it, a separate program compares the notes with the rooms, and a trial of six games, not counted, must pass a fixed check.

## Earlier work

We looked for papers that measure lessons outside the tasks they come from. We read these passages, not all related work.

- [MetaDecomp](https://arxiv.org/abs/2611.33822) (table 6) gives an ALFWorld agent with Qwen3-4B a memory learned from one kind of task and tests it on another. A memory from cleaning tasks went with 69.57% success in heating tasks, against 75.36% with no memory; in plain tasks with 95.83% against 87.50%. So a foreign memory did not always do harm. This is the closest work we found; it changes a whole memory, not one sentence.
- [CounterMem](https://arxiv.org/abs/2609.31874) removes the field that says when a correction applies, both from the search and from the text. Harmful use rose from 4.2 to 6.1% on ordinary tasks and from 11.8 to 34.2% on tasks that only look alike.
- [A study of experience reuse](https://arxiv.org/abs/2604.27003) finds in ALFWorld that adding full records of easier tasks to a memory of harder ones lowers success on the harder ones from 80.5 to 71.0%, while short insights raise it from 65.5 to 72.0%.
- [Task-Specific Agent Memory](https://arxiv.org/abs/2609.29144) finds, in program repair, that updates shown for every task score 0.713, and 0.816 when they are shown only for their own kind; a fixed prompt scores 0.775.

We have not found a test of one lesson, with and without its condition, in tasks where it fits and where it does not.

## What this study cannot tell

- One small model, one game, one lesson with two examples, written by us. It is true in every game here; a false or outdated lesson is another question.
- A list with one lesson. A memory with fifty lessons, most of which do not fit, may do more harm.
- We choose the notes by hand. A memory that searches for fitting notes might not show the lesson in the wrong game at all.
- The condition also makes the sentence longer by 8 words. And the lesson without it already speaks of "clean", so a part of its condition is in its words. The "always" advice has no condition at all, and we do not test it with one.
- The lesson and the "always" advice differ in more than one way: the lesson says what was wrong, the advice is an order. Comparison 5 cannot tell which of these matters.
- If the lesson changes the heating games for the better, we cannot say why: it may work as an example for "hot", or as a reminder to check a state.
