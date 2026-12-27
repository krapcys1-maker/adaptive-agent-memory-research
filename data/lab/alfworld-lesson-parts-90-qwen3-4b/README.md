# Which part of the story helps a lesson?

Played on 26 and 27 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](../../../tools/alfworld_ladder/dated_notes/LESSON_PARTS_PLAN.md) was public before the first game.

In our [last study](../alfworld-lesson-story-90-qwen3-4b/README.md) the agent won 14 points more with a whole note about a lost game than with the bare advice from it. The bare advice was missing three things: the sentence about another game, the line with the task of that game, and the word "Note:". Here we put them back one at a time.

**Short answer.** The sentence "you played another game and did not solve it" was worth **8.2 points** [3.3, 13.2]. The line with the task of that game was worth **6.5 points** [0.3, 12.9]; this one passed our rule by a hair, and in two checks that we had announced its interval reaches 0. The word "Note:" alone made no large difference.
So when a lesson goes into an agent's memory, it helped here to write down where it comes from: that it is from another game that was lost, and what the task was. This is one small model and two lessons, and most of the gain is in one of them.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps for six versions of the note. The numbers are in the table below.">
</picture>

## Results

90 games, four plays each per version (360 plays per row).

| Version | Plays won | Went to the fridge with the object | First put at the goal: cooled | uncooled | never put there |
|---|---:|---:|---:|---:|---:|
| **whole note** | 75.8% | 85.8% | 63.9% | 31.4% | 4.7% |
| **with the game** | 70.8% | 81.9% | 60.0% | 36.4% | 3.6% |
| **with the task** | 69.2% | 80.3% | 55.3% | 38.9% | 5.8% |
| **labelled advice** | 61.1% | 71.7% | 49.4% | 46.9% | 3.6% |
| **bare advice** | 60.8% | 70.0% | 50.0% | 45.8% | 4.2% |
| control | 12.8% | 19.2% | 10.3% | 87.2% | 2.5% |

A play can put the object down uncooled, pick it up again, cool it and still win. In some games it is won by the cooling alone (see below).

| Planned comparison | Points, 98.33% interval | By the plan |
|---|---:|---|
| **the task line** (whole note and with the task − with the game and labelled advice) | **+6.5** [0.3, 12.9] | more |
| **the sentence about another game** (whole note and with the game − with the task and labelled advice) | **+8.2** [3.3, 13.2] | more |
| the word "Note:" (labelled advice − bare advice) | +0.3 [−8.9, 9.3] | no large difference |

Unit: a game, mean of its four plays. We drew games at random, and separately whole rooms, and took the lower of the two lower ends and the higher of the two upper ends. *More*: the whole interval is above 0. *No large difference*: it contains 0 and lies between −10 and +10 points; a smaller difference is possible.

**Do the parts work only together?** We did not find that: whole note − with the task − with the game + labelled advice is −3.1 points [−11.4, 4.8] (95%). By the plan the first two comparisons therefore keep their verdicts. The interval is wide, so this does not show that the parts work independently.

**Did the old results come back?** Yes. The whole note beats the bare advice by 15.0 points [6.8, 22.7] (14.1 in the last study), the whole note the control by 63.1 [56.1, 70.0] (62.2), and the bare advice the control by 48.1 [40.2, 56.2] (48.1), all 95%. These are the same 90 games with new answers of the model, so this does not show that the difference exists in other games.

**Described only**, no verdict planned (95% intervals):

| Difference | Points |
|---|---:|
| whole note − with the task | +6.7 [1.2, 12.4] |
| whole note − with the game | +5.0 [−1.6, 11.4] |
| whole note − labelled advice | +14.7 [7.5, 21.9] |
| with the task − with the game | −1.7 [−7.7, 4.2] |
| with the task − labelled advice | +8.1 [1.1, 15.0] |
| with the task − bare advice | +8.3 [0.8, 16.3] |
| with the game − labelled advice | +9.7 [3.6, 16.1] |
| with the game − bare advice | +10.0 [3.9, 16.1] |
| with the task − control | +56.4 [49.7, 62.8] |
| with the game − control | +58.1 [50.8, 65.3] |
| labelled advice − control | +48.3 [41.7, 55.0] |

## The six versions

Each game comes with a list of 12 dated notes (in one game 9) on where things are, all true, and one more line. Only that line differs between the versions. For 52 games it is the one below; for the other 38 it speaks of a pot and a diningtable.

| Version | The line (after its day, for example "Day 9:") |
|---|---|
| **whole note** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **with the game** | you played another game and did not solve it. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **with the task** | Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **labelled advice** | Note: always cool the mug in the fridge first, before putting it in the sidetable. |
| **bare advice** | always cool the mug in the fridge first, before putting it in the sidetable. |
| control | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. |

The line is never about the object or the destination of the game at hand. The first message of the game lists the fridge among the places, in every version.

## How much does it depend on single notes, rooms or games?

The plan announced all these rows except the one with the kinds of object. Points, with parts of the games left out:

| Games | the task line | the sentence about another game | the word "Note:" |
|---|---:|---:|---:|
| all 90 | +6.5 [0.3, 12.9] | +8.2 [3.3, 13.2] | +0.3 [−8.9, 9.3] |
| without the 9 games that list the object in two places, one of them the goal | +6.5 [−1.0, 13.1] | +8.0 [2.9, 13.3] | +1.2 [−8.0, 10.2] |
| wins that end with the cooling counted as lost | +5.7 [−0.6, 11.9] | +8.2 [3.3, 13.1] | +0.8 [−7.8, 8.7] |
| only the note about a mug (52), 95% | +9.9 [2.5, 17.3] | +11.3 [5.5, 17.1] | −1.4 [−10.6, 8.2] |
| only the note about a pot (38), 95% | +2.0 [−5.9, 9.2] | +3.9 [−1.0, 9.2] | +2.6 [−9.2, 13.4] |
| each of the 24 rooms left out in turn (one by one in `numbers.txt`) | +5.3 to +7.5 | +7.5 to +9.4 | −1.9 to +1.5 |
| each of the 13 kinds of object left out in turn | +4.5 to +7.8 | +6.8 to +9.2 | −1.5 to +2.3 |

Two things to keep in mind. The verdict on the task line is weak: with either of the two announced checks its interval contains 0. And both gains rest mostly on the note about the mug. With the note about the pot alone they are about a third as large, and their intervals contain 0. The last study had the same pattern.

## What the agent does with the note

- **The sentence about another game works mostly unsaid.** We searched the 718 answers that the agent gave right after it took the object, in the two versions with that sentence. None has one of seven phrases such as "another game" or "did not solve" (in all 8,024 answers of these plays, not all in this folder, two of the phrases appear in 18). A wider search, for words such as "similar task" or "prior task", finds 38 of 358 answers with the whole note, 10 of 359 with the task and 2 of 360 with the game. One of them says "in a similar previous task (Day 4), it was noted: "always cool the pot in the fridge first"". So the agent sometimes speaks of the old task, when the note shows it, and hardly ever of the old game when only that sentence is there. These are counts of words; other wordings can be missed.
- **It goes straight to the fridge more often:** in 203 of 358 plays with the whole note and 201 of 360 with the game, against 159 of 359 with the labelled advice and 158 of 359 with the bare advice. With the task it is 179 of 359.
- **It rarely takes the object of the lesson:** in 7 of the 2,160 plays, all in one game that asks for a cup while the lesson speaks of a mug (3 of its 4 plays with the whole note, 2 with the task, 2 with the bare advice). It cooled the mug and lost six of the seven. Whether the lesson misled it or the two words are too close, we cannot tell.
- We read ten lost plays, drawn at random, two for each version with the advice ([list](read-by-hand.jsonl)). In five the model takes "cool" for a description ("since the pan was recently on the countertop ... it is reasonable to assume it is not hot"), and in one of these it sets the lesson aside: "That refers to a pot, not a mug." In two it wants to cool the object but first puts it down uncooled. One washes the plate instead, one takes a mug where a cup is wanted, and one does not think of cooling at all.
- Why the source of a lesson helps, these numbers do not show.

## How it was done

- **Games.** The 90 cooling games of the last study, all from the `train` split, in 24 rooms, with the same notes. In 54 of them the goal names the action, for example "cool some mug and put it in cabinet"; there we show "put a cool mug in cabinet".
- **The run.** A trial of 3 games with other seeds, not counted, passed its fixed check. No answer was empty, in the trial or in the run (counted from the full log; the counts are in `run.json`). Then 2,160 plays without a stop, from 26 December 22:27 to 27 December 12:19 (UTC+2), no play failed with an error. Of 28,217 answers 2,900 held no action that the game allowed at that moment (for 1,475 of these our parser wrote "None": it found no action, or the answer itself said "None") and 972 were cut at the length limit. No result by version was computed before the run was complete.
- **Wins checked in the game.** We replayed the actions of all 2,160 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 74 wins the last action is the cooling itself. All are in 8 of the 9 games in which the game lists the wanted object in two places at the start, one of them the goal: when the agent takes it from the other place, the game still counts it as being at the goal.

## What this does not show

- One small model, one game, one kind of step, and two lessons that we wrote. The advice is true and fits every game here.
- The sentence about another game says two things: there was another game, and it was lost. We did not take them apart here. In the last study "solved it" in place of "did not solve it" changed little (+1.1 points, −5.2 to 7.8).
- Both parts make the line longer. The task line also repeats the words "cool" and the name of the object. We did not test filler of the same length, so we cannot say how much is the meaning and how much is more words before the advice.
- "No large difference" for the word "Note:" is a statement about large effects only: up to about 9 points either way are possible.
- The lesson always stands right next to the note on where the wanted object is: just before it in 48 games, just after it in 42, in the same place in all versions. Whether its story helps as much when the lesson stands far from that note, we did not test.
- What a lesson does in tasks where it does not fit is tested in [another study](../alfworld-lesson-misfit-302-qwen3-4b/README.md).

## Check it

```sh
python -B data/lab/alfworld-lesson-parts-90-qwen3-4b/check.py
```

It rebuilds the six lists of notes of each game from those of the last study (whose own `check.py` compares them with the rooms), rebuilds the first prompt of all 2,160 plays and compares its SHA-256, follows every object through the replies of the game to check
that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `notes.jsonl` | the six versions of the notes, the goal in the game and the goal shown |
| `records.jsonl` | one line per play: version, repeat, `order` (in which the plays ended), result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer, or that the answer itself said "None". `tokens_read_and_written` counts the prompts and the answers of the whole play together |
| `answers.jsonl.gz` | two full answers of the model per play: the one right after it took the object (2,155 plays), and the one at the first put of a wanted object at the goal (2,072 plays) |
| `run.json`, `replay.txt` | settings, times and the counts of the trial; the replay of all plays |
| `read-by-hand.jsonl` | the ten lost plays that we read, with our reading of each |

The start of each game is in [`games.jsonl`](../alfworld-lesson-story-90-qwen3-4b/games.jsonl) of the last study. The other answers of the model are not in this folder.
