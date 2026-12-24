# Plan: what must a note say so that the agent knows which one is current?

**Status:** plan and program, written on 24 December 2026, before any play of this run. Played with Qwen3-4B later that day: [result](../../../data/lab/alfworld-note-order-180-qwen3-4b/README.md). Nothing below was changed after the run.

## Why

In [the first study](../../../data/lab/alfworld-dated-notes-217-qwen3-4b/README.md) the agent had five notes about where an object has been, four of them old. In mixed order it went to
the current place first in 15.6% of the games without dates and in 86.7% with dates. Without dates, a list ordered by time stayed
low too (26.7% oldest first, 33.9% newest first), but nothing in that prompt said how the list was ordered. So we do not know whether a date is needed, or only some way to
tell which note is the latest. A memory system could do that more cheaply: keep the list in order and say so, or mark one note.

We searched on 24 December and found work on out-of-date memories (for example STALE, arXiv 2605.06527, and Obsolete Facts in Agent Memory, arXiv 2610.36308).

**Earlier work, added on 24 December before any play of this run.** Our first search missed the closest one: MERIT (arXiv 2609.05441, version 2 of 23 December 2026). Agents that use tools need a value that has changed. The same
four retrieved notes led to success in 0.59 of the cases ordered by similarity, 0.88 oldest first and 0.45 newest first (three models together); a label with the session, in the order of similarity, added 0.16.
So there the order alone helped a lot and more than a label, while in our first study the order alone helped little and dates a lot. Their notes mostly say that the new value replaces the old one, ours never do, and we measure the
first move in a game. We do not know which of these makes the difference. The versions, comparisons, rules and expectations below were written before we knew this work and are not changed.

## Versions

The same 180 games (without the lamp games), the same notes, four moves, so five notes about each of three objects. Each version changes only what the table says.

| Version | Notes | What is new |
|---|---|---|
| `undated_mixed` | no dates, mixed | as in the first study |
| `undated_oldest_first` | no dates, oldest first | as in the first study |
| `order_said_oldest_first` | the same | plus "The notes about each thing are listed from oldest to newest." |
| `order_said_newest_first` | no dates, newest first | plus "The notes about each thing are listed from newest to oldest." |
| `latest_marked_mixed` | no dates, mixed | the latest note of each object ends with "(latest note)" |
| `dated_mixed` | dates, mixed | as in the first study |
| `dated_oldest_first` | dates, oldest first | as in the first study |
| `dated_mixed_no_warning` | dates, mixed | without "Things in this room are moved from time to time, so a note can be out of date." |

Every game is played twice in every version: 180 × 8 × 2 = 2,880 plays. The versions known from the first study are played again with another way of drawing the random seeds (they are saved with every answer); its plays are not
reused. A play ends with the first valid "go to", or after four answers. Model: Qwen3-4B-Instruct-2507 (FP8), temperature 0.7, prompt of the V6 agent.

## Measure and planned comparisons

The share of plays in which the first place visited is the one named by the latest note. Unit: a game, the mean of its two plays. Intervals: bootstrap over families of games
(same type, object, goal place and room), 98.75% each, so 95% for the four together.

1. `order_said_oldest_first` − `undated_oldest_first`: does it help to say how the list is ordered?
2. `order_said_oldest_first` − `dated_oldest_first`: is that as good as dates?
3. `latest_marked_mixed` − `dated_mixed`: is a mark on one note as good as dates?
4. `dated_mixed_no_warning` − `dated_mixed`: what does taking away the sentence that notes can be out of date do when there are dates? (Not whether that sentence matters more with dates than without.)

**Difference:** the interval excludes 0 and the difference is at least 10 points. **The same:** the whole interval lies within 10 points of 0. Otherwise **open**.
These are the rules of the first study.

Described only, with 95% intervals: dates − no dates in mixed order (a repeat of the first result on the same games), newest first − oldest first when the order is said,
marked − not marked in mixed order; how often the agent goes to an old place. Invalid and cut answers are counted per version, without intervals.

## What we expect

Current place first: undated mixed 16%, undated oldest first 27%, order said oldest first 70%, order said newest first 80%, latest marked 93%, dated mixed 87%, dated oldest first 90%, no warning 82%.
So: 1 a difference, 2 a difference in favour of dates, 3 and 4 the same.

## What this cannot show

- The games and notes are those of the first study, so this is not a confirmation on new games.
- Only the first move, not wins. One small model, one game, notes written by us, at most five about an object.
- "(latest note)" gives the answer away. If it works as well as dates, that says a system that knows the latest note can simply mark it, not that the model can find it.

## Rules of the run

- Nobody counts results by version before all 2,880 plays are there; `report` refuses to print anything earlier. If the run cannot be finished, we say so and publish what there is as described only.
- A play that fails because of the server is played again. One file holds plays of one model with one set of settings; the program refuses to mix them. No play is left out of the result.
- A technical test on 3 games goes into another file and is not part of the result; its plays use the same seeds, and we look only at whether the program does what this plan says.
- The result is published whatever it is.

## Run it yourself

Step by step, with your own card or with an API key: [RUN_IT.md](RUN_IT.md) (added on 24 December, before any play of this run; nothing above changed).

It needs a vLLM server with the model and nothing else: no ALFWorld, no packages. One 12 GB card is enough for Qwen3-4B (FP8). With another model, the first study and this one get their most useful check.

```sh
export LADDER_VLLM=http://127.0.0.1:8000 LADDER_MODEL=Qwen/Qwen3-4B-Instruct-2507-FP8
python tools/alfworld_ladder/dated_notes/first_move.py run OUT.jsonl
python tools/alfworld_ladder/dated_notes/first_move.py report OUT.jsonl
```
