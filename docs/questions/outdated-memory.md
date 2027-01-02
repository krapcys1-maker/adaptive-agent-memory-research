---
title: "What happens when an LLM agent's memory is out of date?"
description: "A stale note lowered correct first choices in three models by 12 to 66 points, even next to a reminder to check it. A targeted instruction repaired it in one model."
---
# What happens when an LLM agent's memory is out of date?

[Project home](../../README.md) · [All questions](README.md) · [Start here](../../START_HERE.md)

**Short answer: in our test it hurt, and "please check first" was not enough.** Agents got a note with a procedure that
used to work. When the note no longer fitted the world, all three models made fewer correct first choices than without it,
although they were also told to make sure that everything the plan needs is available.

## The numbers

Tasks whose note was stale. Correct first choice, reminder without the note minus reminder with the note:

| Model | Lost with the stale note | 95% interval |
| --- | ---: | --- |
| Claude Haiku | 66.0 points | 57.1 to 74.6 |
| Gemma 4 12B | 47.4 points | 38.5 to 56.3 |
| Qwen3.5 9B | 11.5 points | 4.3 to 18.8 |

All numbers on this page are from runs with ample steps, unless it says otherwise. Claude Haiku ran harder tasks than the
other two, so compare conditions within a model and not models with each other.

## Can an instruction repair it?

We named the item that decides whether the note still works and told the agent to test it first.

- **Claude Haiku:** repaired. It completed 152 of 156 stale tasks, against 124 of 156 with no help at all.
- **Gemma 4 12B and Qwen3.5 9B:** both still completed fewer stale tasks than with no help at all. Both showed it in a
  first run. The repeat confirmed it for Gemma; for Qwen the repeat failed a check on malformed replies and is descriptive.
- **The step limit can turn the sign.** In the two small models the note with the targeted check led the plain reminder
  when steps were scarce and fell behind it when they were ample. A test at one limit can mislead.
- **The small models acted against their own test.** In about one of five stale tasks they tested the item, wrote that it
  was missing and then took the step that needs it. (This observation was exploratory.)

With a valid note all three models completed more tasks than with the reminder alone. The cost appears when notes go out
of date, so test valid and stale notes separately: an average hides the loss.

## Does a date on the note help?

A separate study in ALFWorld, with one small model (Qwen3-4B) and notes about where an object is. The agent saw five notes about each
object in mixed order: four invented old places and the place where the object really was.

- **First place visited:** with dates it was the current one in 86.7% of 180 games, without dates in 15.6%.
- **Whole games:** 59.7% won with dates, 53.1% without: +6.7 points (2.2 to 11.4). A list of only current notes gave about the same as
  the dated list (+0.8 points, −3.3 to +4.6). Without any notes the agent won 34.2%.

So here even an undated list was far better than no notes. It always contained the right place; we did not test a list with old places only. The plans of these two runs were not public before them.

**Without dates** it depends on how the list is shown (same games, first place visited, plan public before the run):

| Five notes per object | Current place first |
| --- | ---: |
| no dates, oldest first | 24.7% |
| no dates, oldest first, and a sentence says so | 81.4% |
| no dates, newest first, and a sentence says so | 51.1% |
| no dates, mixed, the latest one marked | 89.2% |
| dates, oldest first | 90.3% |

So for this model: list notes from oldest to newest and say so, or mark the latest one. With the newest note first it often went to the place of the last note about the object, the oldest one, although the prompt gave the order.

[First move](../../data/lab/alfworld-dated-notes-217-qwen3-4b/README.md) · [Whole games](../../data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/README.md) · [Order of the notes](../../data/lab/alfworld-note-order-180-qwen3-4b/README.md)

## What if the newest note repeats old information?

A date of writing can mislead: today's note may hold what somebody read on a sheet from two years ago. We asked Qwen3-4B 53 questions about two books, with short notes and no games. In 28 of them the newest note repeats an old state, in 25 it is a real change. The plan was not public before the run.

| What stands before each note | Newest note is old: right | Newest note is a real change: right |
| --- | ---: | ---: |
| day written down | 21.4% | 71.2% |
| the same, who said it and how they know | 24.3% | 40.0% |
| the same day, and the month of the information as the model read it | 32.1% | 68.8% |
| the same day, and that month set with care by a stronger model | 52.1% | 72.0% |

Our two main comparisons, the second and third row against the first, are open: +2.9 points (−12.1 to 17.9) and +10.7 (−3.6 to 25.0). The names and sources cost 31.2 points where the newest note was true (14.7 and open without the questions of our small trial). The last row is an additional comparison: +30.7 points (14.3 to 47.1). So for this model the month of the information may be worth a try, but somebody has to get it right: the small model placed the old information before the change in only 20 of 140 answers.
We cannot say that the model compares the months. The newest note showed two different months in all 28 traps and in none of the 25 real changes, so it is enough to distrust such a note. When we moved the month of a true newest note back by one, the model lost 45.0 points.

[Old information in the newest note](../../data/lab/novel-memory-dated-notes-53-qwen3-4b/README.md)

## Delete the old note, or only what is outdated in it?

An old note can also hold a lesson that is still true. In 121 ALFWorld games one old note told Qwen3-4B where the object had been and, from another game that day, what to do first (cool the pot before putting it down).
We removed parts of the memory and played the same games; the plan was public before the run.

| What the memory keeps | Games won |
| --- | ---: |
| the whole history, with dates | 39.7% |
| the current notes and the lesson, without any old place | 41.3% |
| only the current notes | 7.4% |

So here: delete the outdated place, or keep it with its date, but do not throw the lesson away with it. Almost the whole gain comes from the cooling games (77.8% against 14.3%). In the cleaning games the lesson did not work and the agent
lost nearly every game with every version. In the cooling games alone it is open whether the whole history does as well as the lesson. The lesson is also an instruction that names the device ("in the fridge first"); we did not test the instruction without the event. Every lesson fitted the game at hand; what it costs to keep many old events of no use now, we did not test.

[Old lesson](../../data/lab/alfworld-old-lesson-121-qwen3-4b/README.md)

## A kept lesson can still be ignored

In the cleaning games above the lesson did not work. In 50 other cleaning games we changed only its words (same model, plan public before the run):

| The lesson | Games won |
| --- | ---: |
| always clean the fork in the sinkbasin first, before putting it in the sidetable | 2.0% |
| always clean the object in the sinkbasin first, before putting it in the sidetable | 6.7% |
| the fork only counts as clean after you clean it in the sinkbasin, even if it looks clean | 12.0% |
| the object only counts as clean after you clean it in the sinkbasin, even if it looks clean | 50.0% |

So here the large gain came only when the sentence did both: it contradicted the wrong belief that made the agent skip the step, and it spoke of any object, not only the one from the old game. Half of the plays were still lost.
This is one small model, one kind of step and two sets of sentences written by us. What such a general lesson does where nothing has to be cleaned is the last test on this page.

[Lesson wording](../../data/lab/alfworld-lesson-wording-50-qwen3-4b/README.md)

## Keep only the advice, or the whole note?

In the cooling games the lesson worked. In 90 of them (63 from the study above, 27 new) we took its parts away one at a time (same model, three plays per game, plan public before the run):

| The line about the other game | Plays won |
| --- | ---: |
| lost game, its task, and "always cool the mug in the fridge first, before putting it in the sidetable" | 75.6% |
| the same words, but "solved it" instead of "did not solve it" | 76.7% |
| the same as the first, without "in the fridge" | 61.1% |
| only "always cool the mug in the fridge first, before putting it in the sidetable" | 61.5% |
| lost game and its task, no advice, "there was also a fridge in that room" | 7.4% |
| lost game and its task, no advice | 13.3% |

So here: if you shorten old notes, keep what to do **and** where. The advice alone kept most of the gain, but the whole note was 14.1 points better (5.2 to 23.1), and dropping "in the fridge" cost 14.4 points (5.3 to 26.1). Which part of the story helps is the next question on this page; "solved" or "did not solve" made no large difference (+1.1 points, −5.2 to 7.8).
We used two notes. With the one about a pot both drops were smaller (8.8 and 9.6 points) and their intervals reach 0. This is one small model and one kind of step, and we wrote the advice so that it fits every game.

[Lesson and its story](../../data/lab/alfworld-lesson-story-90-qwen3-4b/README.md)

## Which part of the story helps?

The bare advice left out three things: the sentence about another game, the line with its task, and the word "Note:". In the same 90 games we put them back one at a time (new answers of the same model, four plays per game, plan public before the run):

| The line about the other game | Plays won |
| --- | ---: |
| you played another game and did not solve it. Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, ... | 75.8% |
| you played another game and did not solve it. Note: always cool the mug in the fridge first, ... | 70.8% |
| Task: put a cool mug in sidetable. Note: always cool the mug in the fridge first, ... | 69.2% |
| Note: always cool the mug in the fridge first, ... | 61.1% |
| always cool the mug in the fridge first, ... | 60.8% |
| lost game and its task, no advice | 12.8% |

So here: when you store a lesson, store where it comes from. The sentence about another, lost game helped (8.2 points, 3.3 to 13.2), and so did the line with its task (6.5 points, 0.3 to 12.9), which is less certain: in two checks that we had announced its interval reaches 0. The word "Note:" alone made no large difference.
Both parts also make the note longer, and we did not test filler of the same length. Most of the gain is in one of the two lessons. This is one small model and one kind of step.

[Parts of a lesson](../../data/lab/alfworld-lesson-parts-90-qwen3-4b/README.md)

## Does a lesson do harm where it does not fit?

An agent keeps a lesson, and the next task may have nothing to do with it. We gave the lesson about cleaning in three kinds of games (same model, two plays per game, plan public before the run):

| The note after a lost cleaning game | Something has to be cleaned (108 games) | Something has to be heated (147) | Only moved (47) |
| --- | ---: | ---: | ---: |
| when the task asks for a clean object, the object only counts as clean after you clean it in the sinkbasin, even if it looks clean | 97.2% | 37.1% | 100.0% |
| the object only counts as clean after you clean it in the sinkbasin, even if it looks clean | 54.6% | 42.9% | 100.0% |
| always clean the object in the sinkbasin first | 9.7% | 42.2% | 97.9% |
| no lesson | 0.0% | 43.2% | 100.0% |

So here the lesson made no large difference to the games won where it did not fit: −0.3 points in the heating games (−8.8 to 11.1), where a loss of up to about 9 points is not ruled out. (In 20 of these games the goal says "put a hot plate in ..."; the model never took a plate and never won; without them −0.4 points, −10.6 to 11.9.) Where the object only had to be moved, the agent never took it to the sink. To say when the lesson applies helped a lot where it fits, +42.6 points (32.6 to 55.6). The next section compares four such openings; why they help stays open.
In the heating games the version with the condition had the lowest share of wins (6.1 points below no lesson, 95% interval −12.2 to 0.0). We had planned no verdict on that; its own test is in the next section too. This is one small model and one lesson, written by us.

[Lesson that does not fit](../../data/lab/alfworld-lesson-misfit-302-qwen3-4b/README.md)

## What in the condition helps?

The eight words "when the task asks for a clean object, ..." say when the lesson applies, use the words of the task, and make the note longer. We compared four openings in the same 108 cleaning games (same model, new plays, two per game and version, plan public before the run). Each opening has eight words:

| What stands before "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean" | Plays won |
| --- | ---: |
| when the task asks for a clean object, ... | 95.4% |
| some tasks ask you for a clean object: ... | 89.8% |
| when the task at hand depends on it, ... | 76.4% |
| this is what was written down that day: ... | 67.6% |
| nothing | 51.4% |

The two openings that speak of a clean object worked best. We cannot say whether the shared words, the hint that the rule applies or the clearer object does it. "Some tasks ask you for a clean object" won 22.2 points more than the opening that says nothing about the task (12.5 to 32.4). Whether the condition in general words beats that opening is open (+8.8, −1.4 to 18.5). The next move goes with the result: the agent won 641 of the 643 plays in which it went straight to a sink after it took the object.
In 127 games where something has to be heated the version with the condition made no large difference (−4.2 points, −9.6 to 1.0). After the run we split these games: in the 99 that do not end at a fridge it won 8.8 points less (95% interval −13.1 to −4.2), as in the study before (−7.1), and in the other 28 it won more. So it may cost some wins where it does not fit. This is one small model and one lesson.

[Condition of a lesson](../../data/lab/alfworld-lesson-condition-235-qwen3-4b/README.md)

## Does it hold in other games, and what does it cost?

We asked again in 300 games in which we had never studied a lesson (same model, plan not public before the run). Each opening has eight words and came in three wordings. The table names the first one; the numbers are the mean over all three:

| What stands before the lesson | It fits: cleaning (150 games) | Lesson about cleaning in heating games (150) | Lesson about cooling in the same heating games |
| --- | ---: | ---: | ---: |
| when the task asks for a clean (cool) object: ... | 95.7% | 53.3% | 31.7% |
| some tasks ask you for a clean object: ... | 93.7% | not run | not run |
| this is what was written down that day: ... | 64.7% | 53.7% | 36.3% |
| no lesson | 0.7% | 55.3% | 46.7% |

So here: write into a lesson what kind of task it is for. Where it fits, "when ..." gave +31.0 points over the opening that says nothing (23.2 to 40.1) and "some tasks ..." +29.0. Whether "when ..." is better than "some tasks ..." is open (+2.0, −2.7 to 7.0). What "when ..." costs where the lesson does not fit is open too: −2.5 points over both lessons (−9.0 to 3.9). By the rule of our plan, which takes the worst loss in that interval, "when ..." pays against the opening that says nothing if the lesson fits in more than 22.5% of the tasks.
The lesson about cooling went with fewer wins in heating games than no lesson. We had planned no verdict on that, so it needs its own test. This is one small model and two lessons, and "fits" means cleaning only.

[When a lesson applies](../../data/lab/alfworld-lesson-when-300-qwen3-4b/README.md)

## How far this goes

- The numbers in the first two sections are from one synthetic crafting task family with three models, one run per task and condition.
- In that test two thirds of the notes were stale. That share was fixed by design and says nothing about real use.
- That study is a preprint and has not been peer reviewed. Totals are public, single runs are not.

**Sources:** [results and data in this project](../../data/lab/stale-notes-v1/README.md) ·
[preprint, doi:10.5281/zenodo.25143782](https://doi.org/10.5281/zenodo.25143782) ·
[code and protocols](https://github.com/krapcys1-maker/stale-notes-llm-agents)

[All questions](README.md)
