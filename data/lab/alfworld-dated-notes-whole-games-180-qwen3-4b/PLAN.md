# Plan: dates on notes, whole games

English translation of the plan written on the morning of 24 December 2026, before the first whole game and after the result of the
[first-move study](../alfworld-dated-notes-217-qwen3-4b/README.md) was known. **It was not public before the run**, so nobody outside can
confirm its date. SHA-256 of the original file (Polish): `f884208a77d1d2df7da5187a4b2886faecc4ddfe3a75f32057b02e79696df934`.

**Departure from the first plan.** There, whole games were to follow only if comparison 2, 3 or 4 of the first-move study showed a difference.
None did. We play them because another question is left: does a better first move give more wins? This is a separate study with its own
plan. Games and notes are the same as in the first-move study, so it is not a confirmation on new games.

## Questions (two main comparisons)

Measure: the game is won within 20 actions. Unit: a game, mean of 2 plays.

1. dates, mixed − no dates, mixed: does a date give more wins?
2. only the current notes − dates, mixed: does removing the old notes give anything beyond the date?

A 97.5% interval for each (95% together), drawing whole families of games. **A difference** if the interval excludes zero. **About the
same** if it contains zero and lies wholly within ±10 points. Otherwise **open**.

## Games and versions

The 180 games of the first-move study that are not lamp games, after 4 moves of the object (5 notes about each object). Versions: no notes; no dates,
mixed; dates, mixed; only the current notes. The first prompts are word for word those of the first-move study (checked by hash).
180 × 4 × 2 = 1,440 plays. The second repeat starts after the whole first one. If the run breaks off, only full repeats count.

*Note added after the run:* "only the current notes" also shows current notes about other objects in the free lines, so comparison 2 does not isolate the
removal of old notes. How that list is made was fixed in the first-move study.

Qwen3-4B-Instruct-2507 (FP8), settings as in the first-move study, new random seeds.

## Descriptive only (95% intervals)

Wins against no notes; whether and at which action the model took the object; wins by task type; both main comparisons separately
for goals that name the step as an adjective ("put a hot/clean/cool ..."), goals that name it as an action, and goals without such a step;
invalid and truncated answers.

## What we expected (won within 20 actions)

No notes 15%, no dates 20%, dates 35%, only the current notes 38%. So: 1 a difference, 2 about the same.

## Limits

One small model, one game, notes written by us, dates in their simplest form. The notes say where an object is, not how to
solve the task, so games can be lost for other reasons.

## Trial

3 games (12 plays) with other random seeds. They do not count.
