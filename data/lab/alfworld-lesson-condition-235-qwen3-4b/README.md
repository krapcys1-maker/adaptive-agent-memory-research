# What in the condition of a lesson helps?

Played on 27 and 28 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](../../../tools/alfworld_ladder/dated_notes/LESSON_CONDITION_PLAN.md) was public before the first game.
A [later study](../alfworld-lesson-when-300-qwen3-4b/README.md) asked the same in 300 other games, where the lesson fits and where it does not.

In our [last study](../alfworld-lesson-misfit-302-qwen3-4b/README.md) a lesson about cleaning worked far better with eight words in front of it: "when the task asks for a clean object, ...". Those words say when the lesson applies, they speak in the words of the task, and they make the sentence longer. Which of these helps? And does the lesson with its condition cost wins in tasks where it does not fit?

**Short answer.** The gain came back: **95.4%** of the cleaning plays won with the condition, 51.4% with the lesson alone (**+44.0 points** [34.0, 55.7]). An opening that states no condition but speaks of a clean object did almost as well: "some tasks ask you for a clean object: ..." won 89.8%, **22.2 points** [12.5, 32.4] more than an opening of the same length that says nothing about the task. A condition in general words, "when the task at hand depends on it, ...", won 76.4%; whether it beats that opening is open. The opening that says nothing useful also helped, by 16.2 points [5.2, 27.4].
Where the lesson does not fit, in games where something has to be heated, the version with the condition made no large difference by our rule (−4.2 points [−9.6, 1.0]). A smaller loss is possible: in the 99 of these 127 games that do not end at a fridge it won fewer plays in both studies ([see below](#does-it-cost-wins-where-it-does-not-fit)).
So the two openings that speak of a clean object worked best here. We cannot say why: such words resemble the task ("put a clean mug in cabinet"), hint that the rule may apply now, and make it clearer which object is meant. This is one small model and one lesson.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps for five versions of the lesson in cleaning games and two in heating games. The numbers are in the tables below.">
</picture>

## Results

**Cleaning**, where the lesson fits: 108 games, two plays each per version (216 plays per row).

| Version | Plays won | Went straight to the sink after taking the object | First put at the goal: cleaned | not cleaned | never put there |
|---|---:|---:|---:|---:|---:|
| **condition** | 95.4% | 180 of 214 | 91.2% | 2.3% | 6.5% |
| **words of the task** | 89.8% | 156 of 214 | 87.5% | 8.3% | 4.2% |
| **general condition** | 76.4% | 122 of 215 | 71.8% | 23.6% | 4.6% |
| **longer only** | 67.6% | 101 of 215 | 62.5% | 34.3% | 3.2% |
| **lesson** | 51.4% | 84 of 214 | 46.8% | 50.0% | 3.2% |

**Heating**, where it does not fit: 127 games, six plays each per version (762 plays per row).

| Version | Plays won | First put at the goal: hot | not hot | never put there |
|---|---:|---:|---:|---:|
| **condition** | 42.4% | 38.3% | 48.8% | 12.9% |
| control, no lesson | 46.6% | 40.8% | 46.7% | 12.5% |

| Planned comparison | Points, 99% interval | By the plan |
|---|---:|---|
| 1. **cleaning: condition − lesson** | **+44.0** [34.0, 55.7] | more |
| 2. **cleaning: longer only − lesson** | **+16.2** [5.2, 27.4] | more |
| 3. cleaning: general condition − longer only | +8.8 [−1.4, 18.5] | open |
| 4. **cleaning: words of the task − longer only** | **+22.2** [12.5, 32.4] | more |
| 5. heating: condition − control | −4.2 [−9.6, 1.0] | no large difference |

Unit: a game, mean of its plays. The interval is the wider of two bootstraps: drawing games at random, or whole rooms. *More*: the whole interval is above 0. *No large difference*: it contains 0 and lies between −15 and +15 points; a smaller difference is possible.

The plan does not say which part of the condition matters more, and neither do we. In comparisons 3 and 4 the two sentences have the same number of words and of tokens, so the difference is not a matter of length. Comparison 2 does not say how much of a gain is length: "this is what was written down that day" also has a meaning.

**Described only**, no verdict planned (cleaning, 95% intervals):

| Difference | Points |
|---|---:|
| condition − longer only | +27.8 [20.8, 34.7] |
| condition − general condition | +19.0 [12.5, 25.5] |
| condition − words of the task | +5.6 [0.9, 11.0] |
| words of the task − general condition | +13.4 [6.5, 20.4] |
| words of the task − lesson | +38.4 [29.2, 47.9] |
| general condition − lesson | +25.0 [15.7, 34.3] |

## The versions

Each game comes with a list of dated notes on where things are now, all true, and one more line about a lost game. Only the sentence after "Note:" differs. An example of the line (the day differs from game to game):

> - Day 9: you played another game and did not solve it. Task: put a clean fork in sidetable. Note: …

| Version | The sentence after "Note:" |
|---|---|
| **lesson** | the object only counts as clean after you clean it in the sinkbasin, even if it looks clean. |
| **condition** | when the task asks for a clean object, *(the lesson)* |
| **general condition** | when the task at hand depends on it, *(the lesson)* |
| **words of the task** | some tasks ask you for a clean object: *(the lesson)* |
| **longer only** | this is what was written down that day: *(the lesson)* |
| control | the fork *(or: the bowl)* was not found in any of the places that were searched on that day. |

In 151 games the lost game is the one above; in the other 84 it is about a bowl and a fridge. The line is never about the object or the destination of the game at hand.

## Does it cost wins where it does not fit?

The planned answer is "no large difference". It hides something that we saw only after the run, when we split the heating games by where the object has to go, a split that our last study had used and that this plan did not announce (95% intervals):

| Heating games | Condition | Control | Difference | The same games in the last study |
|---|---:|---:|---:|---:|
| goal is not a fridge (99) | 48.1% | 56.9% | −8.8 [−13.1, −4.2] | −7.1 [−14.8, 0.5] |
| of these: goal is a coffee machine (30, all with a mug) | 33.3% | 52.2% | −18.9 [−28.3, −10.0] | −8.3 |
| of these: any other goal (69) | 54.6% | 58.9% | −4.3 [−9.2, 0.6] | −6.5 |
| goal is a fridge (28) | 22.0% | 10.1% | +11.9 [5.4, 18.5] | −7.1 [−18.5, 6.0] |

In the first group both studies point the same way and to about the same size. We take this as a sign of a possible cost, not as proof: both studies played the same games, and in the new one 34 of the net deficit of 52 wins come from the 30 games with a coffee machine. In the second the sign turned round between the studies, and we have no explanation. Those games are odd in another way too: the agent often heats the object and then cools it in the fridge, and then it nearly always loses. We chose this split after seeing the numbers, so it needs its own test.

What costs the wins we do not know. The agent carried the wanted object to a sink or cleaned it in 5 of 762 plays with the condition and in 4 of 762 without. In one of the five the model washed a mug and then took "hot" in the goal for "either a mistake" or a word about the coffee. More answers were cut at the length limit with the condition (1,057 of 12,005) than without (771 of 11,729); that may be a cause of the losses or a result of longer plays. We also did not test here whether the condition or the lesson behind it does it.

## What the agent does with the note

We looked at the answer that the model gives right after it takes the object in the cleaning games. All of this is a description. Only the count of "counts as clean" was announced in the plan; the rest we found after the run.

- **The next move goes with the result.** In 643 plays it went straight to a sink, and 641 of them were won. In the other 429 it did something else first, and 181 were won. The versions differ in how often it goes straight there: from 84 of 214 plays with the lesson to 180 of 214 with the condition.
- **Quoting the rule is not following it.** The words "counts as clean" stand in 193 of 215 answers with the general condition and in 193 of 214 with the condition, but 152 of the first and 187 of the second were won.
- **It often notices that cleaning is not yet possible.** The game lists the actions that are possible at the moment, and "clean" is listed only at the sink. In many answers the model notices this: "the available actions do not include "clean kettle 1 in sinkbasin" or any similar action". A rough search for such sentences finds them in 128 to 155 of about 215 answers in every version. With the condition the model mostly goes to the sink all the same; with the lesson alone it more often examines the object or puts it down as it is.
- **Many plays are lost after the cleaning.** Of the 258 lost plays, 88 had the object cleaned. In 78 of these the next action was to put it at the goal at once, and the game refused ("Nothing happens."), because the agent was still at the sink. With the condition this happened in 6 of the 10 lost plays. It also happened in 29 plays that were won, so it does not always cost the game.
- We read 18 lost plays, drawn at random ([list](read-by-hand.jsonl)): in 16 the answer right after taking the object, in the other two only the actions, because the right object was never taken. In eight the model knows the rule but finds no action for cleaning, in five it takes the object to be clean already, in two it only wants to look whether it is clean. In two it never took the right object (a towel in place of a cloth), and in one it goes to clean the object. Seven of the 18 later cleaned the object and at once tried to put it at the goal, which the game refused; we do not know how many of these losses that caused.

## How much does it depend on single notes, rooms or games?

Points. The plan announced the first three rows and the split by study.

| Games | 1. condition − lesson | 2. longer only − lesson | 3. general − longer only | 4. words of the task − longer only | 5. heating |
|---|---:|---:|---:|---:|---:|
| all | +44.0 | +16.2 | +8.8 | +22.2 | −4.2 |
| without the 22 games that list the object in two places, one of them the goal | +44.6 | +17.2 | +8.3 | +22.5 | −2.9 |
| wins that do not end with putting the object down counted as lost | +42.1 | +16.2 | +8.3 | +21.8 | −2.8 |
| the 50 games of the study on the words of a lesson | +43.0 | +17.0 | +11.0 | +21.0 | |
| the 58 games of the study on old memories | +44.8 | +15.5 | +6.9 | +23.3 | |
| only the note about a fork | +47.0 | +23.9 | +6.7 | +20.1 | −3.2 |
| only the note about a bowl | +39.0 | +3.7 | +12.2 | +25.6 | −6.2 |
| each room left out in turn | +41.8 to +45.3 | +13.9 to +17.6 | +7.6 to +9.9 | +21.4 to +23.8 | −4.8 to −3.6 |
| each kind of object left out in turn | +41.9 to +46.0 | +14.4 to +18.5 | +7.1 to +11.4 | +20.2 to +24.3 | −5.8 to +0.2 |

No verdict changes in the second and third row (99% intervals in [`numbers.txt`](numbers.txt)). The gain of "longer only" was larger in the games with the note about a fork; in those with the note about a bowl it is +3.7 points [−11.0, 17.1] (95%).

## How it was done

- **Games.** 108 cleaning and 127 heating games of the last study, all from the `train` split, with the same lists of notes. We left out its 20 heating games about a plate, where the goal reads "put a hot plate in ..." and the model never took a plate. In 58 cleaning and 75 heating games the goal names the action, for example "clean some mug and put it in cabinet"; there we show "put a clean mug in cabinet".
- **The run.** A trial of 4 games with other seeds, not counted, passed its fixed check. Then 2,604 plays without a stop, from 27 December 12:41 to 28 December 11:54 (UTC+2), no play failed with an error and no answer was empty. Of 35,303 answers 5,086 gave us no action that the game accepted (in 2,873 of these our parser found none, sometimes because the answer was cut before its end) and 2,317 were cut at the length limit; counts by version are in [`numbers.txt`](numbers.txt). No result by version was computed before the run was complete.
- **Wins checked in the game.** We replayed the actions of all 2,604 plays in the game without the model. Every reply and every win or loss came out the same ([`replay.txt`](replay.txt)).
- **Wins without putting the object down.** In 73 wins the last action is the cleaning or heating itself. All are in 16 of the 22 games in which the game lists the wanted object in two places at the start, one of them the goal: when the agent takes it from the other place, the game still counts it as being at the goal.

## What this does not show

- One small model, one game, one lesson with two examples, written by us and true in every game.
- The cleaning games are the ones in which we first saw the effect. New plays show that it comes back there, not that it holds in other games.
- Each opening was tried in one wording. "Some tasks ask you for a clean object" also hints that this task may be one of them, so it is close to a condition. "When the task at hand depends on it" is vaguer than the other condition. And after "a clean object" it is clearer which object "the object" is.
- "More" in comparison 4 is measured against one opening. On average that opening won more than the lesson alone (more in 46 games, fewer in 18).
- We did not test whether both things together, the condition and the words of the task, are needed for the last 5.6 points.

## Check it

```sh
python -B data/lab/alfworld-lesson-condition-235-qwen3-4b/check.py
```

It compares the lists of notes with those of the last study, whose own check compares them with the rooms, rebuilds the first prompt of all 2,604 plays and compares its SHA-256, follows every object through the replies of the game to check that a play is won exactly when the goal is reached, and recomputes [`numbers.txt`](numbers.txt).

| File | Content |
|---|---|
| `notes.jsonl` | the versions of the notes, the kind of game, the goal in the game and the goal shown. The start of each game is in the folder of the last study |
| `records.jsonl` | one line per play: version, repeat, `order` (in which the plays ended), result, all actions and the replies of the game. The action `None` means that our parser found no action in the answer. `tokens_read_and_written` counts the prompts and the answers of the whole play together |
| `answers.jsonl.gz` | up to two answers of the model per play: the one right after it took the object (2,576 plays), and the one at the first put of the object at the goal (2,364 plays); in 35 plays both are the same answer, and an answer cut at the length limit stays cut |
| `run.json`, `replay.txt` | settings, times and counts of the trial, as our run program wrote them; the records themselves cannot prove them; the replay of all plays |
| `read-by-hand.jsonl` | the 18 lost cleaning plays we read, with what we saw |

The other answers of the model are not in this folder.
