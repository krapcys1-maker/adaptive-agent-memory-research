---
title: "Can an LLM agent learn from its own successful runs?"
description: "Claude Haiku 5.5 solved 18 to 21 points more ALFWorld games when shown two of its own earlier successes than when shown neutral filler text."
---
# Can an LLM agent learn from its own successful runs?

[Project home](../../README.md) · [All questions](README.md) · [Start here](../../START_HERE.md)

**Short answer: Claude Haiku 5.5 did, without any training.** We saved its successful runs and, before each step of a new
game, showed it the two whose goals were most similar, trimmed to the length of two expert walkthroughs. It solved 17.7
and 21.3 percentage points more games within 20 steps than with a block of neutral filler. The expert walkthroughs
supplied with the environment gained about as much.

## The numbers

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_self`: two of its own successful runs | +17.7 | +11.1 to +24.2 |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: two expert walkthroughs | +14.3 | +7.9 to +20.8 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_self`: two of its own successful runs | +21.3 | +14.0 to +28.7 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: two expert walkthroughs | +22.3 | +15.5 to +29.2 |

The difference is the share of games solved within 20 steps, in percentage points, against the placebo.
The filler was matched in length with Qwen's tokens; in Claude Haiku's tokens it is about 14% longer than the expert block.
Taken alone, the SELFBANK intervals are 97.5% intervals and the RULE-V2 ones 98.3%, because each study made several comparisons.

## What about small open models?

For Qwen3-4B the question is open. In [the same test](../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md)
its own runs also beat the placebo, by 18.0 points (descriptive). Compared directly with expert walkthroughs they scored
5.3 points lower, with an interval from −12.5 to +1.8. That shows neither a difference nor equality.

For Qwen3.5-9B there is one answer so far, from [a run by @kangtegong](../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md)
([#399](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/399)). Its own runs beat the placebo by 14.7 points (+8.5 to +20.9, descriptive). They scored
11.3 points lower than expert walkthroughs (−19.3 to −3.3). An audit confirmed the numbers; nearly all of the gap is in heating and cooling tasks.

## And from its failures?

A lost game can teach too, if somebody writes down what went wrong. We took four real mistakes (an object put down without being cleaned or cooled first) and wrote each as a fact, a ban and advice of equal length.
Then two small models played 179 new ALFWorld games in which the same kind of step is needed, with another object and another place. The plan was public before the run.

| Games won within 50 steps | Filler | Fact | Ban | Advice |
| --- | ---: | ---: | ---: | ---: |
| Qwen3-4B | 1.3% | 7.3% | 12.8% | 16.8% |
| Qwen3.5-9B | 16.9% | 50.3% | 57.2% | 58.1% |

Even the plain fact helps, and advice helps more than the fact. For Qwen3.5-9B that second result rests on a third repeat that we could finish only after raising the limit of money during the run, when the results of Qwen3-4B were known; with two repeats it would be open.
The filler has one entry less in the prompt than the notes, so a small part of the gain may come from that.
We wrote the notes ourselves, so this does not show that an agent understands its own mistake. In the cleaning games no form helped Qwen3-4B much; in another study, with other games and 20 steps, [other words did](outdated-memory.md#a-kept-lesson-can-still-be-ignored).

[Fact, ban or advice](../../data/lab/alfworld-failure-note-179/README.md)

## How far this goes

- Both Haiku studies use the same 300 games, with fresh runs of every condition. They repeat the measurement, not the
  sample of games.
- The bank of the Haiku studies holds only runs that succeeded. The agent needs some successes before it has anything to reuse.
- In the Haiku studies games were scored at step 20. Part of a gain at an early cut-off can be finishing sooner.
- The runs were shown trimmed: on average 13 of 30 steps, idle ones removed first. Two full runs are another prompt.
- The tasks are simulated household chores in text. Nothing here measures chat memory or coding agents.

**Next:** [Should agent memory store rules or worked examples?](rules-or-examples.md) ·
[All questions](README.md)
