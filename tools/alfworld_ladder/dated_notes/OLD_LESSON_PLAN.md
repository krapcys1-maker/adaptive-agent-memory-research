# Plan: does deleting old memories also delete what was learned from them?

Written on 24 December 2026, before the first game of this study and before the result that decides whether it starts (see [When we start](#when-we-start)).
**Status: played with Qwen3-4B in the night of 24 to 25 December 2026:** [result](../../../data/lab/alfworld-old-lesson-121-qwen3-4b/README.md). The condition was met, for the advice (see [When we start](#when-we-start)). Below this line nothing was changed after the first game.
The section [Added before the first game](#added-before-the-first-game) changes how we read a tie.

## The question

An old event in an agent's memory can hold two things: where an object was (no longer true) and what went wrong that day (still useful).
What should a memory do with such an event: delete all of it, delete only the outdated place, or keep it with its date?

We compare three ways of tidying a memory as they would be used. We do not separate every mechanism behind them.

## The versions

Each game gets one list of about 20 dated notes on where things were in the room. Three objects, the wanted one among them, moved three times. One old note on the wanted
object also tells of a mistake. Every other version is this list with something removed; the remaining lines and their order do not change.

| Version | Old places | The event |
|---|---|---|
| **H**, whole history | kept, with dates | the mistake, in an old note |
| **S**, deleted | removed | removed |
| **W**, lesson only | removed | the mistake, without the old place |
| control for W | removed | the same task and loss, another reason |
| control for H | kept, with dates | the same task and loss, another reason |

An old note with the mistake:

> - Day 15: the ladle was at countertop 3. That day you played another game and did not solve it. Task: put a clean fork in sidetable. Note: the fork was put in the sidetable without being cleaned in the sinkbasin first.

In the controls only the last sentence differs: "the fork was not found in any of the places that were searched on that day." The mistake is always about another object and
another destination than in the game at hand, but about the same step (cleaning or cooling). Every version shows the current place of the wanted object.

## The games

Qwen3-4B on one 12 GB card, 20 steps, 2 repeats. The games come from the [failure-note study](../rule_v2/FAILURE_NOTE_PLAN.md): the object must be cleaned or cooled first. The goal always reads
"put a clean apple in fridge"; where the game says "clean some apple and put it in fridge" we reword it as that study does. We keep the games whose room offers three likely old places and at
least nine objects to write about. That leaves 121 of its 179 games (58 to clean, 63 to cool). These games have been played before in other studies, so this is **a trial, not a confirmation**.

## How we read the result

The measure is games won. Three comparisons, H − S, W − S and W − H, each with a 98.3% interval (95% together), the wider of two: resampling games, or rooms.
*Better* or *worse*: the interval excludes 0. *About the same*: all of it lies within 10 points of 0. Otherwise *open*; also when fewer than 5 games differ. With 121 games we can only see differences of roughly 12 points or more.

| W − S | H − S | What we will say |
|---|---|---|
| better | better | Deleting whole old events costs wins. W − H says what to do instead: remove only the old place (better), keep the history (worse), either (about the same) |
| better | anything else | Keeping the event without its old place helps; we did not show that for the whole history. If W − H is better, the old places get in the way |
| anything else | better | The history helps, but the event alone did not repeat it, so the reason need not be the lesson |
| about the same | about the same | Deleting these events cost nothing here, within 10 points (unless W − H shows a difference; only if W beats its control, see [below](#added-before-the-first-game)) |
| every other result | | We did not show a lesson that can be lost, and advise no change |

We speak of a **lost lesson** only if W − S is better and W also wins more games than its control (95% interval above 0). Otherwise we do not know whether the content of the mistake is the reason. Everything else, such as whether the step was done, where the agent went first and
the results by step and by note, is described and decides nothing. Only a complete run gets a verdict.

## Added before the first game

Added on 24 December 2026, after the Qwen3-4B part of the failure-note study was closed and before the first game of this study. Nothing else in the plan changes: same games, versions, limits and three comparisons.

**Why.** In that study the advice helped Qwen3-4B mostly in the cooling games and hardly at all in the cleaning games. Nearly half of the games here are cleaning games. If the lesson has no effect, all versions
win about the same, and the table above would make us say that deleting costs nothing. That would be wrong: there may have been nothing to lose. We publish the numbers of that study when its second model is done.

1. We say "deleting these events cost nothing here" only if W also wins more games than its control (95% interval above 0). Otherwise we say that we did not show the lesson works here, so we cannot tell what deleting costs.
2. If neither W nor H wins more games than its own control, "about the same" in W − H says nothing about the old places.
3. We report cleaning and cooling separately next to the main result, with the share of games in which the step was done once the object was in hand. We expect the lesson to work mainly in cooling. This is described and gets no verdict of its own.

## When we start

1. In the failure-note study with Qwen3-4B, a note about the mistake must win at least 10 points more games than filler, with the interval above 0. We take the plain fact if it does; if not, the advice, by the same rule. If neither does, we have not shown a lesson that could be lost and do not run this study. That study must have at least 164 games in common, its own limit for a verdict.
2. A separate program finds no fault in the notes when it compares them with the rooms.
3. A trial of 3 games, not counted, passes a fixed check.

## Earlier work

We found no test of whether deleting an outdated memory also loses a valid lesson from the same entry; we may have missed one. Close to it:
[RD-Forget](https://arxiv.org/abs/2609.10263) hides outdated values from the model that answers and gets more questions right than when they stay visible (91.9 against 68.6 on one benchmark);
[PACMI](https://arxiv.org/abs/2610.05732) keeps outdated entries as history instead of deleting them. Both test question answering, not an agent that acts.

## What this study cannot tell

One small model, one game, two kinds of step, four notes that we wrote and that always fit. The versions differ in length (about 105, 140 and 220 words), because deleting makes a memory shorter; we do not
separate length from the content of the old places. The agent is shown the notes and does not search for them.
