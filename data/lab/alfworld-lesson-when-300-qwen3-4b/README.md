# When should a lesson say when it applies?

Played on 1 and 2 January 2027 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld, whole games of at most 20 actions.
The [plan](frozen/PLAN.md) (in Polish) was fixed before the first game. It was **not public** before the run.

In an [earlier study](../alfworld-lesson-condition-235-qwen3-4b/README.md) a lesson about cleaning worked far better once it said when it applies. That was seen in games in which we had already studied this lesson. Here we ask the same in 150 other games, and we ask what the opening does where the lesson does not fit.

**Short answer.**
- **Where the lesson fits, saying when it applies helped a lot:** 95.7% of the cleaning plays won with an opening such as "when the task asks for a clean object: ...", against 64.7% with one of the same length that says nothing about the task (**+31.0 points** [23.2, 40.1]).
- **Where it does not fit, the cost of the opening is open:** −2.5 points [−9.0, 3.9] in games where something has to be heated. That is no proof that it costs nothing.
- **An opening such as "some tasks ask you for a clean object: ..."** won 93.7%. Whether "when ..." is better is open (+2.0 [−2.7, 7.0]); we did not show that the two are equal. For a lesson that is known to fit, the plan said to take this second opening unless "when" is shown to be better, so that is what it recommends.

Every opening came in three wordings, and each of these numbers is the mean over all three.

And where the lesson may not fit? By the rule that we fixed before the run, "when" pays against the neutral opening if the lesson fits in more than 22.5% of the tasks in which the agent sees it: 9.0 / (31.0 + 9.0), from the measured gain and the worst loss that the interval allows, 9.0. With the low end of the gain, 23.2, it would be 28%. That is a rule for a decision, no promise for another mix of tasks. This is one small model and two lessons, written by us.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of plays won within 20 steps with each version of the note, in cleaning games and in heating games. The numbers are in the tables below.">
</picture>

## Results

**Cleaning**, where the lesson fits: 150 games.

| Version | Plays won | First put at the goal: cleaned | not cleaned | never put there |
|---|---:|---:|---:|---:|
| **when** | 287 of 300 (95.7%) | 287 | 6 | 7 |
| **words of the task** | 281 of 300 (93.7%) | 278 | 17 | 5 |
| **neutral opening** | 194 of 300 (64.7%) | 192 | 93 | 15 |
| lesson alone | 88 of 150 (58.7%) | 86 | 62 | 2 |
| control, no lesson | 1 of 150 (0.7%) | 1 | 144 | 5 |

**Heating**, where it does not fit: 150 games, each with the lesson about cleaning and with a lesson about cooling.

| Lesson | Version | Plays won | First put at the goal: hot | not hot | never put there |
|---|---|---:|---:|---:|---:|
| cleaning | **when** | 160 of 300 (53.3%) | 147 | 106 | 47 |
| cleaning | **neutral opening** | 161 of 300 (53.7%) | 143 | 114 | 43 |
| cleaning | control, no lesson | 83 of 150 (55.3%) | 74 | 54 | 22 |
| cooling | **when** | 95 of 300 (31.7%) | 82 | 174 | 44 |
| cooling | **neutral opening** | 109 of 300 (36.3%) | 92 | 164 | 44 |
| cooling | control, no lesson | 70 of 150 (46.7%) | 62 | 71 | 17 |

| Planned comparison | Points, 98.33% interval | By the plan |
|---|---:|---|
| 1. **fits: when − neutral opening** | **+31.0** [23.2, 40.1] | more |
| 2. does not fit: when − neutral opening, mean of both lessons | −2.5 [−9.0, 3.9] | open |
| 3. fits: when − words of the task | +2.0 [−2.7, 7.0] | open |

Unit: a game, mean of its plays. The interval is the wider of two bootstraps: drawing games at random, or whole rooms. The three intervals together aim at 95%. With few rooms that is not guaranteed: in our simulations before the run, a wrong verdict came up in 4.1 to 4.9% of the cases, and in 6.2% when rooms differed far more than in our older data. *More*: the whole interval is above 0. *Open*: it contains 0, which does not mean that there is no difference. Before the run we estimated that comparison 2 would show a loss of 8 points in 51 to 64 of 100 such studies.

**Described only**, no verdict planned (95% intervals, 12 comparisons, not corrected):

| Difference | Points |
|---|---:|
| cleaning: when − lesson alone | +37.0 [29.4, 45.9] |
| cleaning: words of the task − neutral opening | +29.0 [21.3, 37.2] |
| cleaning: neutral opening − lesson alone | +6.0 [−2.7, 15.7] |
| cleaning: when − control | +95.0 [92.0, 97.3] |
| cleaning: neutral opening − control | +64.0 [56.0, 70.9] |
| cleaning: lesson alone − control | +58.0 [47.6, 66.8] |
| heating, lesson about cleaning: when − neutral opening | −0.3 [−7.7, 7.0] |
| heating, lesson about cleaning: when − control | −2.0 [−12.6, 7.8] |
| heating, lesson about cleaning: neutral opening − control | −1.7 [−11.8, 8.4] |
| heating, lesson about cooling: when − neutral opening | −4.7 [−13.6, 1.7] |
| heating, lesson about cooling: when − control | −15.0 [−24.3, −6.6] |
| heating, lesson about cooling: neutral opening − control | −10.3 [−19.9, 0.3] |

## Fewer wins with the lesson about cooling where it does not fit

In the heating games the lesson about cooling went with fewer wins than no lesson: 15.0 points fewer with "when", and 10.3 with the neutral opening, where the interval contains 0. With the lesson about cleaning the drops were smaller (2.0 and 1.7) and both intervals contain 0. We cannot say that one lesson does harm and the other does not: the drop was 10.8 points larger with the lesson about cooling, but that interval contains 0 too (−26.2 to 4.1), and the two lessons come with different lines about the lost game, so the controls alone differ by 8.7 points. In the study before, the lesson about cleaning with its condition had won 8.8 points less than no lesson in heating games that do not end at a fridge, a group chosen after the run; here, in other games, it is −2.0 [−12.6, 7.8].

We did not plan a verdict on this, and the control is a shorter sentence, so it needs its own test. What the records show:

- The agent seldom went to the fridge: in 13 of 300 plays with "when", in 17 of 300 with the neutral opening and in 10 of 150 without the lesson.
- It heated the object less often: in 129 of 300 plays (43%) with "when", 152 of 300 (51%) with the neutral opening and 82 of 150 (55%) without the lesson.
- More answers were cut at the length limit: 12.9% and 12.1% against 8.4%. That may be a cause of the losses or a result of longer plays.

These records do not establish why.

## The notes

Each game comes with 9 to 12 dated notes on where things are, all true, and one more line about a lost game with another object and another goal. Only the sentence after "Note:" differs between the versions of a lesson:

> - Day 9: you played another game and did not solve it. Task: put a clean bowl in fridge. Note: …

**The two lessons**
- cleaning: "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean."
- cooling: "the object only counts as cool after you cool it in the fridge, even if it looks cool."

**What stands before them.** Every opening has eight words and nine tokens. Each game has one of three wordings, the same in all its versions (for the lesson about cooling, "cool" stands in place of "clean"):

| Version | Wording 1 | Wording 2 | Wording 3 |
|---|---|---|---|
| **when** | when the task asks for a clean object: | if you are asked for a clean object: | in tasks that ask for a clean object: |
| **words of the task** | some tasks ask you for a clean object: | some tasks here ask for a clean object: | there are tasks asking for a clean object: |
| **neutral opening** | this is what was written down that day: | here is what was noted on that day: | the note from that day reads as follows: |

**Control:** "the bowl was not found in any of the places that were searched on that day." It is shorter than the other versions, so it is used for the description only. There was no version without any notes, so this study does not say what the notes as a whole are worth.

## Does it hold in parts of the games?

Points, 95% intervals, no verdict planned.

| Games | 1. fits: when − neutral | 2. does not fit: when − neutral | 3. fits: when − words |
|---|---:|---:|---:|
| all (98.33%) | +31.0 [23.2, 40.1] | −2.5 [−9.0, 3.9] | +2.0 [−2.7, 7.0] |
| only games with no record of this model playing them (47, 31, 47) | +37.2 [26.5, 48.9] | −4.8 [−17.8, 7.4] | +3.2 [−2.8, 11.4] |
| without games of an earlier study with rules (134, 103, 134) | +32.1 [24.9, 39.9] | −2.4 [−10.5, 3.1] | +1.9 [−2.2, 6.0] |
| without games with such an object listed at the goal (150, 90, 150) | +31.0 [24.6, 38.2] | −5.0 [−11.9, 1.9] | +2.0 [−1.7, 6.0] |
| without the 12 games that list the same mug at the goal too (150, 138, 150) | +31.0 [24.6, 38.2] | −1.4 [−7.1, 4.0] | +2.0 [−1.7, 6.0] |
| after the run: without all 23 games that list the same mug in two places (150, 127, 150) | +31.0 [24.6, 38.2] | −1.8 [−7.7, 4.1] | +2.0 [−1.7, 6.0] |
| wording 1 (50 each) | +27.0 [16.9, 37.7] | −6.0 [−14.0, 1.5] | +8.0 [0.3, 16.4] |
| wording 2 (50 each) | +33.0 [20.2, 46.9] | +1.0 [−7.0, 9.0] | −2.0 [−11.2, 7.7] |
| wording 3 (50 each) | +33.0 [21.8, 44.0] | −2.5 [−13.5, 8.5] | +0.0 [−4.8, 3.7] |
| each room left out in turn | +29.4 to +31.8 | −3.5 to −1.7 | +1.4 to +2.8 |

No verdict changes when one room is left out. The gain in comparison 1 is there with all three wordings. In comparison 3 the three wordings gave +8.0, −2.0 and +0.0. These are estimates without a planned verdict, and each wording was played in 50 other games, so they do not show that one wording is better.

## How it was done

- **Games.** 150 cleaning and 150 heating games from the `train` split. They are 134 and 94 different tasks (object, goal and room) in 26 and 25 rooms, which is why we also draw whole rooms. In none of them had we studied a lesson before. For 47 and 31 of them we found no record of this model playing them; the others stand in files of our other studies, which does not prove that each was played. The model does not remember games between studies.
- **Cooling games fell out before the run.** The plan had a third group, 150 cooling games with the lesson about cooling. In a trial of 24 other cooling games the lesson with the neutral opening won 48 of 48 plays, so there was no room for a gain, and the rule fixed before the trial removed the group. So every conclusion on a lesson that fits is about cleaning only.
- **The run.** 2,700 plays in random order, the versions of a game next to each other, from 1 January 04:05 to 2 January 04:42 (UTC+2). No play failed with an error and none was interrupted. No result by version was computed before the run was complete.
- **The goal is shown in short form:** "put a clean bowl in cabinet". Some games word it as "clean some bowl and put it in cabinet"; `goal_in_game` has the original.
- **Wins that end with the heating.** In 45 heating wins the last action is the heating itself. All are in games that list the same mug in two places at the start, the coffee machine and a counter or table. We knew of 12 such games before the run, with the coffee machine as the goal. After the run we found 11 more with another goal; three of the 45 wins are there. There the agent put the cold mug at the goal, took the same mug from its other place again and heated it.

## What this does not show

- One small model, one game, two lessons, and one kind of task where they do not fit.
- Fitting and not fitting are measured in different games. Without the lesson the model almost never wins a cleaning game, so there a lesson that does not fit would have nothing to spoil.
- We did not test "words of the task" where the lesson does not fit. So we recommend it only where you know that the lesson fits.
- "Some tasks ask you for a clean object" also hints at a condition.

## Check it

```sh
python -B data/lab/alfworld-lesson-when-300-qwen3-4b/check.py
```

It needs numpy. It checks that all 2,700 plays are there once, rebuilds the sentence after "Note:" for every version, checks that everything else in the notes is the same in all versions of a lesson, checks that each reply that takes, puts, cleans, heats, cools or reaches something answers its action, follows every object of the wanted kind through the replies to check that a play is won exactly when the goal is first reached, and recomputes [`numbers.txt`](numbers.txt). `listed_in_two_places` names both places for the 23 games that list a mug twice, and for one cleaning game with a pan across two stove burners; we read them from the games. The counts of cut answers and refused actions are taken from our run program; without the answers they cannot be rebuilt here.

| File | Content |
|---|---|
| `games.jsonl.gz` | the 300 games: goal, lost game, wording, all versions of the notes, and what we knew about the game before the run |
| `plays.jsonl.gz` | one line per play: version, result, all actions and the replies of the game, cut answers, refused actions. The action `None` means that our parser found no action in the answer |
| `frozen/` | the plan of 31 December and the longer plan of 29 December that it builds on, the programs that played and counted, the result of the trial and the first output, all in Polish. From the plan we removed one quoted chat message and links to files that are not here |

The answers of the model are not in this folder; they are too large.
