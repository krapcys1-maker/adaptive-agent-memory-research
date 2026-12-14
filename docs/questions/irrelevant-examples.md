---
title: "Do irrelevant examples help an LLM agent?"
description: "Walkthroughs of unrelated tasks gave 2 to 8 points over a placebo, against 13 to 26 points for matching ones. Results from four controlled studies."
---
# Do irrelevant examples help an LLM agent?

**Short answer: less than relevant ones, and in some studies not measurably.** If any example helped equally, an agent
would not need a memory that searches for the right one. So we also gave agents walkthroughs of the wrong kind of task,
with the same length and the same format.

## The numbers

| Study | Agent and tasks | What the agent saw | Difference | Interval | Games |
| --- | --- | --- | ---: | --- | ---: |
| [V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | Qwen3-4B, ALFWorld | `retrieved_task`: similar tasks | +16.9 | +5.3 to +28.5 ¹ | 201 |
| [V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | Qwen3-4B, ALFWorld | `mismatched_type`: another type of task | +1.5 | −6.7 to +9.7 ¹ | 201 |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_task`: similar tasks | +13.3 | +6.7 to +19.9 | 300 |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | Claude Haiku 5.5, ALFWorld | `mismatched_type`: another type of task | +8.3 | +1.7 to +15.0 | 300 |
| [COMPOUND](../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | Claude Haiku 5.5, TextCraft | `experience_memory`: similar goals | +26.0 | +18.7 to +33.3 ² | 300 |
| [COMPOUND](../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | Claude Haiku 5.5, TextCraft | `mismatched_target`: wrong goals | +6.0 | −1.7 to +13.7 ² | 300 |
| [RT-SWAP](../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | Claude Haiku 5.5, TextCraft | `retrieved_task`: similar goals | +25.0 | +17.0 to +33.0 ² | 240 |
| [RT-SWAP](../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | Claude Haiku 5.5, TextCraft | `mismatched_target`: wrong goals | +2.9 | −5.2 to +11.0 ² | 240 |

Differences are in percentage points of solved tasks against a placebo of the same length.

¹ Wider than a 95% interval, see the [erratum](../11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md).
² Treats tasks as independent. The registered intervals, clustered by target item, are wider:
[COMPOUND](../11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md),
[RT-SWAP](../11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md).

In TextCraft we can say more: solutions of similar goals beat solutions of wrong goals directly, by 20.0 points in COMPOUND
(+9.1 to +30.8, clustered) and 22.1 points in RT-SWAP (+10.0 to +34.3, clustered).

## Is it the procedure or the objects that must match?

One study split the two apart in Claude Haiku 5.5. Examples of the same type of task with none of the same objects gave
nearly the full gain. Examples with the same objects but another type of task gave about half.

| Study | Agent and tasks | What the agent saw | Difference | Interval | Games |
| --- | --- | --- | ---: | --- | ---: |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_task`: similar tasks | +14.0 | +6.7 to +21.3 | 300 |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | Claude Haiku 5.5, ALFWorld | `type_only`: same type, other objects | +13.7 | +6.8 to +20.5 | 300 |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | Claude Haiku 5.5, ALFWorld | `entity_only`: same objects, other type | +7.0 | +0.3 to +13.7 | 300 |

These rows compare each condition with the placebo, not with each other.

## How far this goes

- In HARD even unrelated examples helped, so an irrelevant example is not always neutral.
- A fifth study, [TextCraft with Qwen3-4B](../../data/lab/autolab-textcraft-m5-em7/README.md), failed its registered
  check of answer format. We make no claim about content from it and leave it out of the table.
- Whether careful retrieval beats a random example of the same type is
  [still open](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/167).

**Next:** [Why does an agent memory benchmark need a placebo?](placebo-control.md) · [All questions](README.md)
