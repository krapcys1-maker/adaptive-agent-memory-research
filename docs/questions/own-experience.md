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

## How far this goes

- Both Haiku studies use the same 300 games, with fresh runs of every condition. They repeat the measurement, not the
  sample of games.
- The bank holds only runs that succeeded. The agent needs some successes before it has anything to reuse.
- Games were scored at step 20. Part of a gain at an early cut-off can be finishing sooner.
- The runs were shown trimmed: on average 13 of 30 steps, idle ones removed first. Two full runs are another prompt.
- The tasks are simulated household chores in text. Nothing here measures chat memory or coding agents.

**Next:** [Should agent memory store rules or worked examples?](rules-or-examples.md) ·
[All questions](README.md)
