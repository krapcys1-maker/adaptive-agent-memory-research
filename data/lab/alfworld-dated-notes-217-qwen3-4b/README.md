# Notes go out of date: is a date enough, or must old notes be removed?

Played on 23 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: ALFWorld. Only the **first move to a
place** is measured, not whether the game is won. For wins see the [whole games](../alfworld-dated-notes-whole-games-180-qwen3-4b/README.md) with four of these versions:
there the date added 6.7 points.

An agent has notes about where the object it needs has been. The object was moved, so some notes are old. Where does the
agent go first?

**Short answer.** Shown five notes about each object in mixed order and without dates, the model went to the current place in 15.6% of
the games. With a date on the same notes it did in 86.7%, a difference of **+71.1 points [62.2, 79.3]**. With dates, oldest first and
newest first count as the same by our rule; whether oldest first is better than mixed stays open. Showing only current notes gave 96.7%, 6.1 points
[1.7, 11.1] more than all notes with dates from oldest to newest. That is below the 10 points that our plan asked for, so by the
plan it stays open.

"The current place" is the one named by the latest note. The object lies there. In 115 of the 180 games an object of the same kind lies
somewhere else too (in 3 of them it is one mug that the game lists in two places); going there counts as "elsewhere". Counting every place that holds one changes the numbers for 4 moves by at most 0.6 points,
except without notes (10.6% instead of 5.0%).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of games in which the first place visited is the current one, for eight versions of the notes after four moves of the object. The numbers are in the table below.">
</picture>

## Where the model went first

180 games, each played once in every version. "Moves" is how often each object was moved: 1 means two notes about each
object, 4 means five.

| Version of the notes | 1 move: current place | 4 moves: current place | 4 moves: an old place | 4 moves: elsewhere |
|---|---:|---:|---:|---:|
| no notes | 8.3% | 5.0% | 35.0% | 60.0% |
| no dates, mixed | 50.6% | 15.6% | 81.7% | 2.8% |
| no dates, oldest first | 19.4% | 26.7% | 70.0% | 3.3% |
| no dates, newest first | 65.6% | 33.9% | 60.0% | 6.1% |
| dates, mixed | 90.0% | 86.7% | 8.3% | 5.0% |
| dates, oldest first | 89.4% | 90.6% | 4.4% | 5.0% |
| dates, newest first | 93.9% | 89.4% | 7.2% | 3.3% |
| only the current notes | 96.1% | 96.7% | – | 3.3% |

"No notes" was played once per game. That one play is judged against the notes for 1 move and for 4 moves; where several objects of the kind
exist, the two can name a different current place.

## The planned comparisons, 4 moves

Unit: a game. Intervals are 98.75% each (95% together), from drawing whole families of games (same type, object, goal
place and room). The plan calls it a **difference** if the interval excludes 0 and the difference is at least 10 points,
**the same** if the whole interval lies within 10 points of 0, and otherwise **open**.

| Comparison | Points | By the plan |
|---|---:|---|
| 1. dated − undated, both mixed | **+71.1** [62.2, 79.3] | difference |
| 2. oldest first − mixed, both dated | +3.9 [−3.2, 10.8] | open |
| 3. oldest first − newest first, both dated | +1.1 [−5.1, 7.4] | the same |
| 4. only current − all notes, dated, oldest first | +6.1 [1.7, 11.1] | open |

Without dates the model mostly took the first or the last of the five notes about the object: in 119, 127 and 124 of the
180 games for mixed, oldest first and newest first. Nothing in that prompt says in which direction the list runs, so the
order alone could not tell it which note is current. We tested a list that states its order [the next day](../alfworld-note-order-180-qwen3-4b/README.md):
oldest first with the sentence 81.4%, newest first with it 51.1%.

## The lamp games, counted apart

217 games were played. In 37 the task is to look at an object under a lamp. In a test on 6 games the model read one such
task as if the object already stood under the lamp and went there whatever the notes said. We decided to count these games apart
after that test, before reading any result of the run itself. In them the date added 21.6 points [5.7, 40.0], and removing the
old notes 13.5 [2.5, 29.4] over dated notes from oldest to newest. All numbers are in [`numbers.txt`](numbers.txt).

## How it was done

- **Games.** From 348 `train` games that no earlier study of ours had played we kept the 217 in which believable notes could be
  made. Six of them were first used in a technical test of this program, with the same prompts; they are listed in [`technical_test.txt`](technical_test.txt). None of the 217 is among the 179 games of the
  [failure-note plan](../../../tools/alfworld_ladder/rule_v2/FAILURE_NOTE_PLAN.md).
- **Notes.** The current place is where the object really is at the start. The old places are invented by us: they exist in the room,
  do not hold the object, and are of a kind in which this object lies in other games. No place in a note about the object is the goal place or a
  device that the task needs. Two other objects of the room get as many notes.
- **Same facts.** The six versions with old notes show the same notes and differ only in the order within each object and in the date.
  "Only the current notes" shows one note per object and fills the remaining lines with current notes about other objects of the room. Lamps are left out, and so are
  objects that lie only at the goal place or in a device the task needs. At 4 moves 89 of the 217 games have enough of them for the full 15 lines; in the others this version is shorter.
- **What differs besides the point.** We compare whole prompts. A date makes a note longer. "Only the current notes" also mentions the object once instead of five times,
  often in another line, among more other objects. So the numbers say what each way of showing the notes gives, not why.
- **Prompt.** All versions with notes say: "Things in this room are moved from time to time, so a note can be out of date. Today is day 30."
  Notes read "Day 20: the mug was at cabinet 7." The rest is the prompt of our
  [V6 agent](../../../tools/alfworld_ladder/v6/src/agent.py), temperature 0.7.
- **End of a play.** The first valid "go to". Other valid first moves (look, inventory) and invalid ones got the real answer of the game, recorded before;
  after four answers a play would have ended without a place, which never happened. Of 4,006 answers 160 were invalid and 132 were cut at the length limit.
- **Plan.** It was **not published before the run**, so nobody outside can confirm its dates. The first version was saved before the run started (SHA-256
  `4f1da61023fd0b24a769fcaa15d79fa416395d7e0005ba26d16342969e1264ff`), the final one three minutes after the start, before we read any result of the run
  (`bc3942a16b8eb838f8e0b05d8ca234343cf39dd4a3ef2f8b440e4612c8609839`). It adds that lamp games are counted apart and one more descriptive count. For 4 moves we had expected 65% for mixed notes with dates and 85% for dated
  notes from oldest to newest, so the small effect of the order is not what we expected.

## What this does not show

One small model, one game, one play per game and version, notes written by us, and dates in their simplest form. All versions with notes
say that notes can be out of date and which day it is; without that sentence a date may do less. A first
move to the right place is not a won game. At most five notes about an object were shown; a real memory can hold many more.

## Check it

```sh
python data/lab/alfworld-dated-notes-217-qwen3-4b/check.py
```

It rebuilds the first prompt of all 3,255 plays and compares its SHA-256, checks that the notes shown are the history of the object and that no old place holds it, derives every
result from the place visited, and recomputes [`numbers.txt`](numbers.txt). The full answers of the model are not in this folder.

| File | Content |
|---|---|
| `per_play.csv` | one row per play: game, moves, version, place visited, result; `true_place` is 1 if any object of the kind lies there. The rows without notes have moves 0 and are judged against the notes for 4 moves |
| `notes.jsonl` | the notes of every version, with the places of the object over time |
| `games.jsonl` | start of every game: what the agent sees, the allowed actions and where everything lies |
