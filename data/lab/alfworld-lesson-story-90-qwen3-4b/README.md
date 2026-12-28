# Does a lesson need its story?

Played on 25 and 26 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](../../../tools/alfworld_ladder/dated_notes/LESSON_STORY_PLAN.md) was public before the first game.

In our [study on old memories](../alfworld-old-lesson-121-qwen3-4b/README.md) one note about a lost game helped a lot in games where something has to be cooled. It names the fridge, it says what to do, and it tells of a lost game. Here we took these parts away one at a time.

**Short answer.** The advice does most of the work. The bare sentence "always cool the mug in the fridge first, before putting it in the sidetable" won 61.5% of the plays, against 13.3% with a note that gives no advice. The whole note won 75.6%: everything around the advice (that there was another game, its task and the word "Note:") was together worth **14.1 points** [5.2, 23.1]. Which part did it, we do not know yet.
Taking the fridge out of the advice cost about the same, **14.4 points** [5.3, 26.1]. To name the fridge without saying what it is for did not help. And with the same advice it made no large difference whether the note said that the other game was lost or solved (+1.1 points for solved, −5.2 to 7.8).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps for six versions of the note. The numbers are in the table below.">
</picture>

## Results

90 games, three plays each per version (270 plays per row).

| Version | Plays won | Went to the fridge with the object | Cooled it | Put it at the goal uncooled |
|---|---:|---:|---:|---:|
| **whole note** | 75.6% | 83.7% | 83.3% | 32.6% |
| **from a won game** | 76.7% | 84.8% | 84.1% | 31.5% |
| **without the fridge** | 61.1% | 67.8% | 67.0% | 46.3% |
| **advice only** | 61.5% | 71.5% | 69.3% | 44.4% |
| **name only** | 7.4% | 13.3% | 12.6% | 91.5% |
| control | 13.3% | 17.0% | 17.0% | 87.8% |

The columns overlap: a play can put the object down uncooled, pick it up again, cool it and still win.

| Planned comparison | Points, 98.75% interval | By the plan |
|---|---:|---|
| name only − control | −5.9 [−12.6, 0.4] | no large difference |
| **without the fridge − whole note** | **−14.4** [−26.1, −5.3] | fewer |
| **advice only − whole note** | **−14.1** [−23.1, −5.2] | fewer |
| from a won game − whole note | +1.1 [−5.2, 7.8] | no large difference |

Unit: a game, mean of its three plays. The interval is the wider of two bootstraps: drawing games at random, or whole rooms. *Fewer*: the whole interval is below 0. *No large difference*: it contains 0 and lies between −15 and +15 points; a smaller difference is possible.
The plan gives the last three verdicts only if the lesson works at all, that is, if the whole note beats the control by more than 15 points. It does: by 62.2 points [55.2, 69.3] (95%).

**Described only**, no verdict planned (95% intervals): advice only beats the control by 48.1 points [40.7, 55.6], the note without the fridge by 47.8 [39.6, 55.9], the note from a won game by 63.3 [56.4, 71.7].

## The six versions

Each game comes with a list of 12 dated notes (in one game 9) on where things are, all true, and one more line. Only that line differs between the versions. For 52 games it is the one below; for the other 38 it speaks of a pot and a diningtable.

| Version | The line about the other game (after its day, for example "Day 10:") | Against the whole note |
|---|---|---|
| **whole note** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. | |
| **from a won game** | you played another game and solved it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, before putting it in the sidetable. | "did not solve" becomes "solved" |
| **without the fridge** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug first, before putting it in the sidetable. | "in the fridge" is gone |
| **advice only** | always cool the mug in the fridge first, before putting it in the sidetable. | all of the story is gone: that there was another game, that it was lost, its task "put a cool mug in sidetable", and the word "Note:"; 17 words shorter |
| **name only** | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. There was also a fridge in that room. | the advice is gone; the fridge is named, not its use |
| control | you played another game and did not solve it. Task: put a cool mug in sidetable. Note: the mug was not found in any of the places that were searched on that day. | the advice and the fridge are gone |

The line is never about the object or the destination of the game at hand. The first message of the game lists the fridge among the places, in every version.

## How much does it depend on single notes, rooms or games?

The plan announced the split into old and new games; the other rows we added after the run. The four planned differences in points, with parts of the games left out:

| Games | name only − control | without the fridge − whole | advice only − whole | from a won game − whole |
|---|---:|---:|---:|---:|
| all 90 | −5.9 | −14.4 | −14.1 | +1.1 |
| only the note about a mug (52) | −3.2 | −18.6 | −17.3 | +1.3 |
| only the note about a pot (38) | −9.6 | −8.8 [−20.2, 0.0] | −9.6 [−21.1, 0.8] | +0.9 |
| the 27 new games | −6.2 | −22.2 | −14.8 | +2.5 |
| the 63 games of the study on old memories | −5.8 | −11.1 | −13.8 | +0.5 |
| each of the 24 rooms left out in turn | −7.3 to −4.6 | −16.7 to −12.4 | −16.3 to −12.6 | +0.0 to +2.4 |
| each of the 13 kinds of object left out in turn | −7.4 to −5.2 | −18.1 to −11.6 | −15.8 to −11.2 | +0.4 to +2.1 |

The two drops rest mostly on the note about the mug. With the note about the pot alone they are about half as large, and their 95% intervals reach 0. No single room and no kind of object carries these two drops.

**"Name only" against the control is less settled than its verdict sounds** (added 26 December 2026). "No large difference" holds for all 90 games. Without room 16 (3 games) the difference is −7.3 [−14.2, −1.1], and without room 27 (5 games) −6.7 [−13.7, −0.4]; by the plan's rule both would read "fewer games won".

## What the agent does with the note

We read ten lost plays, drawn at random: five with the note without the fridge and five with the advice only. In at least seven of them the model takes the object to be cool already, or takes "cool" for a word that asks for nothing. In two it wants to cool the object, but looks for a "cool" action where it stands. In one it washes the lettuce in the sink to cool it.

- With the whole note too, some answers set the lesson aside because it is about another object: "This is specific to a mug and a sidetable, not a pan or stoveburner."
- Without the name of the fridge the model still found it in most plays: it went there with the object in 67.8%. But in 21 plays it washed the object in the sink and never cooled it, against 6 with the whole note.
- The words "always cool" appear in the answer right after the object is taken in 169 of 270 plays with the advice only, and in 119 of 269 with the whole note. So the bare advice was not overlooked more often. What the story adds, these numbers do not show.

## How it was done

- **Games.** 90 games of the `train` split that need an object cooled, from 24 rooms. 63 are the cooling games of the study on old memories, with the same notes; the model has played them there and in other studies. 27 are new.
  Where the game says "cool some mug and put it in cabinet" (54 games) we show "put a cool mug in cabinet".
- **The run.** A trial of 3 games with other seeds, not counted, passed its fixed check. Then 1,620 plays, from 25 December 14:29 to 26 December 02:04 (UTC+2), no play failed with an error. Of 22,985 answers 2,287 held no action that the game allowed at that moment (from 1,135 our parser could extract none) and 737 were cut at the length limit.
- **Two stops.** The run stopped twice, at 22:14 after 1,118 plays (the program that had started it was restarted) and at 22:29 after 1,136 plays (we moved it to another starter). Each time it went on a few minutes later with the same files, settings and seeds. The plays under way at a stop, at most 16 each time, were not written down and were played again from the start. During the run we read single plays to check the files and counted the wins of all versions together; no result by version was computed before the run was complete.
- **Wins checked in the game.** We replayed the actions of all 1,620 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 51 wins the last action is the cooling itself. All are in 7 of the 9 games in which the game lists the wanted object in two places at the start, one of them the goal: when the agent takes it from the other place, the game still counts it as being at the goal.
  With these wins counted as lost, the four planned differences are −6.3 [−12.6, −0.4], −13.7 [−24.0, −5.6], −13.0 [−21.9, −4.4] and +1.5 [−5.2, 8.5]. Without the 9 games they are −7.0 [−14.4, −0.4], −16.0 [−28.6, −6.4], −14.8 [−25.1, −5.3] and +0.0 [−6.5, 6.5]. Both ways the name of the fridge alone comes out slightly worse than the control.

## What this does not show

- One small model, one game, one kind of step, and two sets of sentences that we wrote. The advice is true and fits every game here. What such a lesson does where nothing has to be cooled is not tested here; a [later study](../alfworld-lesson-misfit-302-qwen3-4b/README.md) tests this for a lesson about cleaning.
- Why the story adds 14 points is open. "Advice only" drops several things at once: that there was another game, how it ended, its task in the same words as the task at hand ("put a cool mug in sidetable"), and the word "Note:". We only know that "lost" or "solved" made no large difference. We did not test the other parts one by one here. Added 27 December 2026: a [later study](../alfworld-lesson-parts-90-qwen3-4b/README.md) did. The sentence about another game and the line with its task each helped, the word "Note:" alone made no large difference.
- We did not compare memories of won and of lost games. The games behind the two lessons were lost; the words "and solved it" were made up for this test, and the lesson stayed the same. A memory that is built from won games may hold other lessons.
- "Name only" speaks of a fridge in another room and does not link it to cooling. It shows that such a mention was not enough, not that a place name is useless: inside the advice it was worth 14 points.
- In [cleaning games](../alfworld-lesson-wording-50-qwen3-4b/README.md) advice of the same form did almost nothing. Do not carry the 61.5% over to other steps.
- The lesson always stood right next to the note on where the wanted object is: just before it in 48 games, just after it in 42. All six versions of a game have it in the same place, so the comparisons are fair. Whether a lesson helps as much when it stands far from the note that is needed, we did not test.

## Check it

```sh
python data/lab/alfworld-lesson-story-90-qwen3-4b/check.py
```

It rebuilds the six lists of notes of each game from the control, compares every place with the room, rebuilds the first prompt of all 1,620 plays and compares its SHA-256, follows every object through the replies of the game to check
that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `games.jsonl` | the start of each game: first observation, allowed actions, where every object is |
| `notes.jsonl` | the six versions of the notes, the goal in the game and the goal shown, whether the game is new |
| `records.jsonl` | one line per play: version, repeat, `order` (in which the plays ended), result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer. `tokens_read_and_written` counts the prompts and the answers of the whole play together |
| `answers.jsonl.gz` | two full answers of the model per play: the one right after it took the object (1,618 plays), and the one at the first put of a wanted object at the goal (1,561 plays) |
| `run.json`, `replay.txt` | settings and times; the replay of all plays |

The other answers of the model are not in this folder.
