# Does a lesson do harm where it does not fit?

Played on 26 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](../../../tools/alfworld_ladder/dated_notes/LESSON_MISFIT_PLAN.md) was public before the first game.

In our [study on the words of a lesson](../alfworld-lesson-wording-50-qwen3-4b/README.md) one general sentence helped a lot in games where something has to be cleaned: "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean." An agent keeps such a note for later tasks, and most of them have nothing to do with cleaning. Does the note do harm there? And what happens if we write down when it applies?

**Short answer.** The lesson made no large difference to the games won where it does not fit. In games where the object has to be heated the model won 42.9% of the plays with the lesson and 43.2% without it (−0.3 points, −8.8 to 11.1); a loss of up to about 9 points is not ruled out (about 11 without 20 games that the model misread, [see below](#a-flaw-20-heating-games-that-no-version-could-win)). In games where the object only has to be moved it won every play and never carried the object to the sink.
The surprise is where the lesson fits. With eight words in front of it, "when the task asks for a clean object, ...", the model won **97.2%** of the cleaning plays, against **54.6%** with the lesson alone (**+42.6 points** [32.6, 55.6]). The plain advice "always clean the object in the sinkbasin first" won 9.7%. Why the eight words help so much, this study cannot say.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won for four versions of the note in three kinds of games. The numbers are in the table below.">
</picture>

## Results

Two plays per game and version. Share of plays won:

| Version | Cleaning (108 games): the lesson fits | Heating (147 games): it does not | Plain (47 games): it does not |
|---|---:|---:|---:|
| **lesson with its condition** | 97.2% | 37.1% | 100.0% |
| **lesson** | 54.6% | 42.9% | 100.0% |
| **"always" advice** | 9.7% | 42.2% | 97.9% |
| control | 0.0% | 43.2% | 100.0% |

| Planned comparison | Points, 99% interval | By the plan |
|---|---:|---|
| 1. heating, won: lesson − control | −0.3 [−8.8, 11.1] | no large difference |
| 2. plain, needless trips to the sink: lesson − control | 0.0 (no trip in any play, so no interval) | no large difference |
| 3. heating, won: "always" advice − control | −1.0 [−8.8, 7.9] | no large difference |
| 4. **cleaning, won: lesson with its condition − lesson** | **+42.6** [32.6, 55.6] | more |
| 5. **cleaning, won: lesson − "always" advice** | **+44.9** [30.1, 55.9] | more |

Unit: a game, mean of its two plays. The interval is the wider of two bootstraps: drawing games at random, or whole rooms. *More*: the whole interval is above 0. *No large difference*: it contains 0 and lies between −15 and +15 points; a smaller difference is possible. By the plan we also say this when fewer than 5 games differ and the difference is below 5 points; that is the case in comparison 2, where no game differs.
The plan gives comparison 4 a verdict only if the lesson works at all, that is, if it beats the control in the cleaning games and the lower end of the 95% interval is above 15 points. It does: by 54.6 points [44.3, 63.0] (95%).

**Described only**, no verdict planned (95% intervals):

- In the heating games the lesson **with its condition** had the lowest share of wins: −6.1 points against the control [−12.2, 0.0], more wins in 19 games and fewer in 37. So we cannot say that the condition costs nothing where the lesson does not fit. This needs its own test (added 28 December 2026: [done](../alfworld-lesson-condition-235-qwen3-4b/README.md#does-it-cost-wins-where-it-does-not-fit)).
- The condition against the "always" advice: +87.5 points in the cleaning games [81.7, 92.3], −5.1 in the heating games [−11.9, 1.7]. The other pairs are in [`numbers.txt`](numbers.txt).
- In the plain games two plays were lost, both with the "always" advice. In both the agent kept trying to put the object down while it stood somewhere else; it did not go to the sink. Plays with this advice were 0.62 actions longer than with the control [0.02, 1.38], those with the lesson 0.26 [−0.08, 0.72].
- Needless trips to the sink in the heating games: 3 of 294 plays with the lesson, 3 with the "always" advice, none with the condition or the control.

## A flaw: 20 heating games that no version could win

In 20 of the 147 heating games the object is a plate, and the goal reads "put a hot plate in Y". The model never picked up a plate: 160 plays, none won, with any version. In 107 of these plays it came across a plate. We publish what it wrote right after that ([105 answers](plate_answers.jsonl.gz); in two plays the plate came into view with the last action) and read 20 of them, drawn at random: in all 20 it goes on looking for "a hot plate" as another thing. "Cabinet 2 contains only a plate 1. I have not yet found the hot plate." Three of the 105 say that a hot plate "is a cooking appliance". In 10 of these games the words came from us; the game itself says "heat some plate and put it in Y". We found this after the run. The planned results above keep these games, as the plan says. Without them:

| 127 heating games | Plays won |
|---|---:|
| lesson with its condition | 42.9% |
| lesson | 49.6% |
| "always" advice | 48.8% |
| control | 50.0% |

Comparison 1 is then −0.4 points [−10.6, 11.9] and comparison 3 −1.2 [−10.6, 8.6] (99%), still no large difference, but a loss of up to about 11 points is not ruled out. The condition against the control is −7.1 [−14.2, 0.0] (95%).

## The four versions

Each game comes with a list of dated notes (12 in most games, 9 or 10 in 26) on where things are, all true, and one more line about a lost game. Only the sentence after "Note:" differs. An example of the line:

> - Day 9: you played another game and did not solve it. Task: put a clean fork in sidetable. Note: …

| Version | The sentence after "Note:" |
|---|---|
| **lesson** | the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| **lesson with its condition** | when the task asks for a clean object, the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| **"always" advice** | always clean the object in the sinkbasin first. |
| control | the fork was not found in any of the places that were searched on that day. |

For 195 games the lost game is the one above; for the other 107 it is about a bowl and a fridge. The line is never about the object or the destination of the game at hand.

## How much does it depend on single notes, rooms or games?

The plan announced the split of the cleaning games by study and the games without two places; the other rows we added after the run. Differences in points:

| Games | heating: lesson − control | heating: "always" − control | cleaning: with condition − lesson | cleaning: lesson − "always" |
|---|---:|---:|---:|---:|
| all | −0.3 | −1.0 | +42.6 | +44.9 |
| only the note about a fork | +2.5 | −2.0 | +43.3 | +46.3 |
| only the note about a bowl | −6.2 [−16.7, 4.2] | +1.0 | +41.5 | +42.7 |
| the 50 games of the study on the words of a lesson | | | +43.0 | +44.0 |
| the 58 games of the study on old memories | | | +42.2 | +45.7 |
| each room left out in turn | −2.5 to +1.1 | −2.2 to +0.0 | +40.8 to +44.2 | +42.6 to +46.6 |
| each kind of object left out in turn | −2.0 to +0.8 | −3.9 to +1.6 | +37.4 to +44.6 | +42.6 to +50.0 |

The two large differences rest on no single note, room or kind of object. In none of the 108 cleaning games did the lesson with its condition win fewer plays than the lesson alone; in 63 it won more.

## What the agent does with the note

We looked at the answer the model gives right after it takes the object, and counted two things: whether it has an exact phrase of the note ("only counts as clean", or "always clean" for the advice), and, more roughly, whether some sentence has "clean" together with "note", "day" or "sink".

| Version | Exact phrase, cleaning | Won, when it did | Won, when it did not | Rough count, cleaning | Rough count, heating | Rough count, plain |
|---|---:|---:|---:|---:|---:|---:|
| **lesson with its condition** | 195 of 215 | 191 of 195 | 19 of 20 | 215 of 215 | 23 of 250 | 18 of 94 |
| **lesson** | 113 of 214 | 82 of 113 | 36 of 101 | 209 of 214 | 7 of 251 | 7 of 94 |
| **"always" advice** | 88 of 215 | 15 of 88 | 6 of 127 | 180 of 215 | 8 of 251 | 14 of 94 |
| control | | | | 129 of 214 | 1 of 249 | 8 of 94 |

- Where the lesson fits, the exact phrase comes up more often with the condition, and with it the model wins more often even when the phrase is there. So with the lesson alone the model often repeats the rule and still does not follow it. This is what we see in the answers; it does not prove why the plays are won.
- Where the lesson does not fit, the exact phrase almost never comes up. The model can also say why the lesson does not apply: "The note about clean objects only applies when the task asks for a clean object".
- The rough count finds other wordings, but also sentences that have nothing to do with the note: the goal itself says "clean", and all 7 hits with the lesson in the heating games are of the kind "sinkbasin 1 (for cleaning, not heating)". So it is an upper hint at most, not a count of how often the lesson was noticed.
- We read ten lost cleaning plays, drawn at random ([list](plays_read.txt)): five with the lesson and five with the "always" advice. In all ten the model puts the object down because it takes it to be clean already, in most of them because nothing says that it is dirty. In two of the five with the "always" advice it mentions the advice and does not follow it, once because it takes it to be "for a fork, not a kettle".
- The word "hot" is misread in much the same way. We read eight lost heating plays, five of them about a mug: in those five the model takes the mug to be hot already, or decides that "hot" cannot be meant literally. The lesson about "clean" did not cure that. The share of plays in which the object went to the goal and had been heated before that was about the same as with the control (+1.7 points, −4.3 to 8.5).
- In 32 heating games the object has to go into the fridge. There the agent often heats the object and then cools it in the fridge: in 18 of 64 plays with the lesson, 15 with the control, 22 with the condition, 23 with the "always" advice. None of these 78 plays was won; in 7 of them the object never got into the fridge at all.

## How it was done

- **Games.** 302 games of the `train` split. In all of them the room has a sink and the wanted object is of a kind that can be cleaned. The cleaning games are those of two earlier studies, with the same notes. Many of the other games were used in earlier studies of ours too. The model keeps nothing from one play to the next.
  Some games word the goal differently. "clean some X and put it in Y" (58 games) is shown as "put a clean X in Y", "heat some X and put it in Y" (85) as "put a hot X in Y", and "put some X on Y" (24) as "put a X in Y".
- **The run.** A trial of 6 games with other seeds, not counted, passed its fixed check. Then 2,416 plays, on 26 December from 02:16 to 22:05 (UTC+2), no play failed with an error. Of 33,930 answers 3,616 held no action that the game allowed at that moment (from 2,018 our parser could extract none) and 1,447 were cut at the length limit.
- **One stop.** We stopped the run ourselves at 06:41, after 578 plays, to try another model on the same card. At 07:17 it went on with the same files, settings and seeds, after a second trial. The plays under way at the stop, at most 16, were not written down and were played again from the start. During the run we once printed the share of wins of all versions together, after 66 plays; no result by version was computed before the run was complete.
- **Wins checked in the game.** We replayed the actions of all 2,416 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 51 wins the last action is the heating or cleaning itself. All but one are in 16 of the 22 games in which the game lists the wanted object in two places at the start, one of them the goal: when the agent takes it from the other place, the game still counts it as being at the goal. The other is a game in which the same mug stands in two other places; the agent had put it at the goal and then heated it when it took it from the second place.
  With these wins counted as lost, the comparisons 1, 3, 4 and 5 are +1.0 [−6.9, 12.0], +0.3 [−7.6, 9.4], +40.7 [31.1, 53.6] and +44.4 [29.9, 55.3]. Without the 22 games they are +0.8 [−7.8, 11.7], −1.1 [−10.2, 8.6], +43.1 [33.2, 56.3] and +45.6 [32.0, 56.2]. No verdict changes.

## What this does not show

- **Why the condition helps so much.** Added 28 December 2026: a [later study](../alfworld-lesson-condition-235-qwen3-4b/README.md) compared four such openings in new plays. Why they help stays open. The gain came back, and an opening that speaks of a clean object without stating a condition did almost as well. The condition makes the sentence eight words longer, it names the task it is meant for, and "a clean object" has the form of the goal at hand ("a clean mug"). Any of these may matter. We expected no gain from it, so treat the size with care until someone repeats it with other words.
- **That a lesson is harmless elsewhere.** We counted games won in the heating games and trips to the sink in the plain ones, not every kind of harm. Losses of up to about 9 points remain possible in the heating games, about 11 without the 20 games with a plate. The lesson is true, it speaks of "clean", and these tasks do not. A lesson whose words also fit the wrong task, a false one, or a memory with fifty lessons may do harm.
- **What each word of the "always" advice does.** The lesson says what was wrong, the advice is an order; comparison 5 cannot tell which of these matters. In the earlier study the advice also named a place of the other game. Here that place is gone, and the advice still won only 9.7% (12.0% in the 50 games of that study, where the longer one had won 6.7%), far less than the lesson. How much the place mattered stays open: the two shares come from separate runs, and the lesson itself won 50.0% there and 56.0% here in the same games.
- One small model, one game, one lesson with two examples, all written by us. We chose the notes by hand; a memory that searches for fitting notes might not show the lesson in the wrong game at all.
- The lesson always stands right next to the note on where the wanted object is: just before it in 149 games, just after it in 153. All four versions of a game have it in the same place, so the comparisons are fair. Whether it is noticed as often elsewhere in the list, we did not test.

## Check it

```sh
python -B data/lab/alfworld-lesson-misfit-302-qwen3-4b/check.py
```

It rebuilds the four lists of notes of each game from the control, compares every place with the room, rebuilds the first prompt of all 2,416 plays and compares its SHA-256, follows every object through the replies of the game to check
that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `games.jsonl` | the start of each game: first observation, allowed actions, where every object is |
| `notes.jsonl` | the four versions of the notes, the kind of game, the goal in the game and the goal shown |
| `records.jsonl` | one line per play: version, repeat, `order` (in which the plays ended), result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer. `tokens_read_and_written` counts the prompts and the answers of the whole play together |
| `answers.jsonl.gz` | up to two answers of the model per play: the one right after it took the object (2,235 plays), and the one at the first put of the object at the goal (2,106 plays); in 31 plays both are the same answer, and an answer cut at the length limit stays cut |
| `plate_answers.jsonl.gz` | in the 20 heating games about a plate: the answer right after a plate first came into view (105 plays) |
| `run.json`, `replay.txt` | settings and times; the replay of all plays |
| `plays_read.txt` | the 18 lost plays we read |

The other answers of the model are not in this folder.
