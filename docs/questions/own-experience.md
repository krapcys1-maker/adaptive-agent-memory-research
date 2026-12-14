---
title: "Can an LLM agent learn from its own successful runs?"
description: "Claude Haiku 5.5 solved 18 to 21 points more ALFWorld games when shown two of its own earlier successes than with a placebo of the same length."
---
# Can an LLM agent learn from its own successful runs?

**Short answer: Claude Haiku 5.5 did, without any training.** We saved its successful runs and, before each step of a new
game, showed it the two whose goals were most similar. It solved 17.7 and 21.3 percentage points more games than with
filler text of the same length. That is close to what the expert walkthroughs supplied with the environment gave.

## The numbers

| Study | Agent and tasks | What the agent saw | Difference | Interval | Games |
| --- | --- | --- | ---: | --- | ---: |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_self`: two of its own successful runs | +17.7 | +11.1 to +24.2 | 300 |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_task`: two expert walkthroughs | +14.3 | +7.9 to +20.8 | 300 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_self`: two of its own successful runs | +21.3 | +14.0 to +28.7 | 300 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_task`: two expert walkthroughs | +22.3 | +15.5 to +29.2 | 300 |

The difference is the share of games solved within 20 steps, in percentage points, against a placebo of the same length.

## What about a small open model?

For Qwen3-4B the question is open. In [the same test](../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md)
its own runs also beat the placebo, by 18.0 points (descriptive). Compared directly with expert walkthroughs they scored
5.3 points lower, with an interval from −12.5 to +1.8. That shows neither a difference nor equality.

## How far this goes

- Both Haiku studies use the same 300 games, with fresh runs of every condition. They repeat the measurement, not the
  sample of games.
- The bank holds only runs that succeeded. The agent needs some successes before it has anything to reuse.
- The limit was 20 steps. Part of a gain at a tight limit can be finishing sooner.
- The tasks are simulated household chores in text. Nothing here measures chat memory or coding agents.

**Next:** [Should agent memory store rules or worked examples?](rules-or-examples.md) ·
[All questions](README.md)
