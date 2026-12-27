# How must a lesson be written so that the agent acts on it?

Played on 25 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](../../../tools/alfworld_ladder/dated_notes/LESSON_WORDING_PLAN.md) was public before the first game.

In our [study on old memories](../alfworld-old-lesson-121-qwen3-4b/README.md) the lesson "always clean the fork in the sinkbasin first" did almost nothing in games where something had to be cleaned. The model took the object in its hand to be clean already.
Here we changed only the words of that lesson.

**Short answer.** The words decided. With the old wording the model won 2.0% of the plays. With a lesson that speaks of any object **and** says what was wrong, "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean", it won **50.0%: +48.0 points [34.8, 59.7]**.
Each change alone did little: +4.7 points for general words, +10.0 for the correction.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps for five wordings of the same lesson. The numbers are in the table below.">
</picture>

## Results

50 games, three plays each per version (150 plays per row).

| Version | The lesson in the note | Won | Went to the sink with the object | Cleaned it | Put it at the goal uncleaned |
|---|---|---:|---:|---:|---:|
| **specific** | always clean the fork in the sinkbasin first, before putting it in the sidetable. | 2.0% | 3.3% | 2.7% | 94.7% |
| **general** | always clean the object in the sinkbasin first, before putting it in the sidetable. | 6.7% | 8.7% | 8.7% | 92.7% |
| **correcting** | the fork only counts as clean after you clean it in the sinkbasin, even if it looks clean. | 12.0% | 16.0% | 15.3% | 88.7% |
| **general and correcting** | the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. | 50.0% | 62.7% | 60.7% | 53.3% |
| control | the fork was not found in any of the places that were searched on that day. | 0.0% | 1.3% | 1.3% | 95.3% |

| Planned comparison with *specific* | Points, 98.3% interval | By the plan |
|---|---:|---|
| general | +4.7 [−1.1, 11.6] | does not help |
| correcting | +10.0 [2.1, 20.0] | helps |
| **general and correcting** | **+48.0** [34.8, 59.7] | helps |

Unit: a game, mean of its three plays. The interval is the wider of two: drawing games, or rooms. *Helps*: at least 10 points more and the whole interval above 0. *Does not help*: the upper end is below 15 points.

**What the plan lets us say.** The belief was in the way: write down what was wrong, not only what to do. And both changes together do better than each alone: +43.3 points [31.7, 54.4] over general and +38.0 [26.7, 47.7] over correcting (95%).

**What we add after seeing the numbers.** By the rule of the plan only the correction passes on its own, which points to the wrong belief alone. But most of the gain needs both changes. The correction alone is a borderline case: it reaches exactly the limit of 10 points, one win fewer would change the word, and with only the wins counted that end with putting the object down (see below) it is +8.7 [1.3, 18.5], which the plan would call open.
The combined version does not depend on such details: 37 of 50 games went better with it and none worse.

## Why both?

We read 33 answers, drawn at random. They suggest two separate reasons why the lesson is not used. We did not count them over all plays.
The plan also announced a search by words for "the object is clean". It finds such a sentence in nearly all plays with an uncleaned put, in every version (80 of 80 for the combined one), also when the model only weighs the question. So we do not use it to compare the versions.

- **"It is clean already."** Of 19 answers from the moment when an uncleaned object was put at the goal, at least 12 took it to be clean, because it had been taken from a fridge or a table, or because "examine" showed nothing special.
- **"That rule is about a fork."** With the correction for a fork only, one answer quotes the note, says that "cleanliness is determined by action", and goes on: "However, for the ladle, there is no such rule mentioned."

With both changes, the winning answers we read quote the note and apply it to the object in hand. Half of the plays are still lost. In some of these the model reads the note and still calls the object clean.
In others it wants to clean, but looks for a "clean" action where it stands, does not find it, and puts the object down. The game offers that action only at the sink.

## What the agent saw

A list of about 12 dated notes on where things were in the room, all still true, and one note on a lost game:

> - Day 22: you played another game and did not solve it. Task: put a clean fork in sidetable. Note: always clean the fork in the sinkbasin first, before putting it in the sidetable.

Only the sentence after "Note:" differs between the versions. There are two sets of sentences, one with a fork and a sidetable, one with a bowl and a fridge (33 and 17 games; the combined version won 50.5% and 49.0%).
The lesson is never about the object or the destination of the game at hand. The words "Task: put a clean fork in sidetable." stay in every version, so the general ones also mention a fork.

## How it was done

- **Games.** 50 games of the `train` split that need an object cleaned, from 23 rooms. As far as our records show, the model had not played any of them before. The solutions of 14 are in a collection of solved games that other studies of ours show to the model; here it saw no solved games.
  Where the game says "clean some mug and put it in cabinet" (25 games) we show "put a clean mug in cabinet".
- **The run.** A trial of 3 games with other seeds, not counted, passed its fixed check. Then 750 plays, 25 December 07:53 to 14:16, no play failed with an error. Of 13,778 answers 1,377 held no action that the game allowed at that moment (from 699 our parser could extract none) and 270 were cut at the length limit. Per answer the combined version had the highest share of both (12.9% and 4.6%); its plays are shorter because more of them are won.
- **Wins checked in the game.** We replayed the actions of all 750 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 8 wins the last action is the cleaning itself. In two of the rooms the game lists the same mug or pan in two places at the start, one of them the goal. When the agent takes it from the other place, the game still counts it as being at the goal.
  With these counted as lost, the three comparisons are +3.3 [−2.0, 9.3], +8.7 [1.3, 18.5] and +45.3 [31.7, 56.8].

## What this does not show

- One small model, one game, one kind of step, two sets of sentences that we wrote and that are true. Other words, models or steps may behave differently.
- The correcting sentences differ from the others in more than the correction: they have no "always" and no "before putting it".
- The general lesson still names the place of another game ("before putting it in the sidetable"); the combined one does not. After taking the object the model named that place in 57 of 150 answers with the general lesson and in 8 of 150 with the combined one. Of 12 such answers that we read, 5 set the lesson aside because it was about another place or object. So a part of the +43.3 points may come from leaving that place out, not from the correction.
  Added 27 December 2026: a [later study](../alfworld-lesson-misfit-302-qwen3-4b/README.md) tested "always clean the object in the sinkbasin first" without the place. In these 50 games it won 12.0% of the plays, the combined lesson 56.0%. So without the place the advice is still far behind. How much the place matters stays open, because the 6.7% and the 12.0% come from separate runs.
- Every lesson fitted the game at hand. A lesson in general words may do harm where nothing has to be cleaned. We did not test that here. Added 27 December 2026: the [later study](../alfworld-lesson-misfit-302-qwen3-4b/README.md) saw no large difference in games won where something has to be heated, and no needless trip to the sink where it only has to be moved. Smaller losses are not ruled out.
- We knew the failure before we wrote the correcting sentence. An agent that writes its own lessons would have to notice its wrong belief first.

## Check it

```sh
python data/lab/alfworld-lesson-wording-50-qwen3-4b/check.py
```

It rebuilds the five lists of notes of each game from the control, compares every place with the room, rebuilds the first prompt of all 750 plays and compares its SHA-256, follows every object through the replies of the game to check
that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `games.jsonl` | the start of each game: first observation, allowed actions, where every object is |
| `notes.jsonl` | the five versions of the notes, the goal in the game and the goal shown |
| `records.jsonl` | one line per play: version, repeat, `order` (in which the plays ended), result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer. `tokens_read_and_written` counts the prompts and the answers of the whole play together; until 26 December 2026 it was wrongly called `output_tokens` |
| `answers.jsonl.gz` | two full answers of the model per play: the one right after it took the object (all 750 plays), and the one at the first put of a wanted object at the goal (727 plays) |
| `run.json`, `replay.txt` | settings and times; the replay of all plays |

The other answers of the model are not in this folder.
