---
title: "Do irrelevant examples help an LLM agent?"
description: "Walkthroughs of unrelated tasks gained 2 to 8 points over a placebo, matching ones 13 to 26 points. Results from four controlled studies."
---
# Do irrelevant examples help an LLM agent?

[Project home](../../README.md) · [All questions](README.md) · [Start here](../../START_HERE.md)

**Short answer: mostly not measurably, and less than relevant ones in three of four studies.** If any example helped
equally, an agent would not need a memory that searches for the right one. So we also gave agents walkthroughs of the wrong
kind of task, in the same format and with nearly the same length. In the fourth study (HARD) unrelated examples beat the
placebo too, and the lead of the relevant ones was not clear.

## The numbers

Differences are in percentage points of solved tasks against a placebo block of neutral filler.
In Claude Haiku tokens the ALFWorld filler is about 14% longer than the examples. The blocks were matched in Qwen tokens.

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md) · Qwen3-4B, ALFWorld · 201 games · `retrieved_task`: similar tasks | +16.9 | +5.3 to +28.5 ¹ |
| [V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md) · Qwen3-4B, ALFWorld · 201 games · `mismatched_type`: another type of task | +1.5 | −6.7 to +9.7 ¹ |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: similar tasks | +13.3 | +6.7 to +19.9 |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `mismatched_type`: another type of task | +8.3 | +1.7 to +15.0 |
| [COMPOUND](../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) · Claude Haiku 5.5, TextCraft · 300 games · `experience_memory`: similar goals | +26.0 | +18.7 to +33.3 ² |
| [COMPOUND](../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) · Claude Haiku 5.5, TextCraft · 300 games · `mismatched_target`: wrong goals | +6.0 | −1.7 to +13.7 ² |
| [RT-SWAP](../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) · Claude Haiku 5.5, TextCraft · 240 games · `retrieved_task`: similar goals | +25.0 | +17.0 to +33.0 ² |
| [RT-SWAP](../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) · Claude Haiku 5.5, TextCraft · 240 games · `mismatched_target`: wrong goals | +2.9 | −5.2 to +11.0 ² |

¹ Wider than a 95% interval, see the [erratum](../11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md).

² Treats tasks as independent. The registered intervals, clustered by target item, are wider. For the wrong goals they are
−5.0 to +17.3 in [COMPOUND](../11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md)
and −11.4 to +17.1 in [RT-SWAP](../11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md),
so these studies do not show that wrong examples equal the placebo.
For similar goals, the registered intervals are +15.5 to +36.6 in COMPOUND and +12.1 to +38.1 in RT-SWAP.
In RT-SWAP an example contained the full solution for one target in 16 of 240 tasks. See the [sensitivity check](../11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md#without-the-units-that-show-a-full-solution).

Taken alone, the HARD and REP intervals on this page are 98.3% intervals and the COMPOUND and RT-SWAP ones in the table above 97.5%,
because each study made several comparisons.

## Relevant against irrelevant, directly

| Study | Relevant minus irrelevant | Interval |
| --- | ---: | --- |
| V5B | +15.4 | [+3.5 to +27.3](../11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md) |
| COMPOUND | +20.0 | +9.1 to +30.8, clustered |
| RT-SWAP ³ | +22.1 | +10.0 to +34.3, clustered |
| HARD ⁴ | +5.0 | −0.3 to +10.3 |

³ Each task has two targets. In 16 of the 240 tasks a shown walkthrough contained the full solution of one. Without them the lead is +19.2 (+8.0 to +30.1).
⁴ Calculated for this page from the published game table, not adjusted for the number of comparisons.

## Is it the procedure or the objects that must match?

One study pulled the two apart in Claude Haiku 5.5. Examples of the same type of task, chosen from goals with another
object and another destination, gained 13.7 points. Examples of other types, chosen from goals that share as many of the
two as possible, gained 7.0. The match was not perfect: in 5 of 300 games the second kind shared neither. The text of an example can still mention the same objects along the way.

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: similar tasks | +14.0 | +6.7 to +21.3 |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `type_only`: same type, other goal objects | +13.7 | +6.8 to +20.5 |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `entity_only`: other types, most shared objects | +7.0 | +0.3 to +13.7 |

These rows compare each condition with the placebo, not with each other.

## How far this goes

- In HARD unrelated examples beat the placebo, but not clearly the agent without memory: +5.3 points (−1.5 to +12.2).
- 180 of the 201 games of V5B are also in REP, with another model. They are not two separate samples of games.
- A fifth study, [TextCraft with Qwen3-4B](../../data/lab/autolab-textcraft-m5-em7/README.md), failed its registered
  check of answer format. We make no claim about content from it and leave it out of the table.
- Whether careful retrieval beats a random example of the same type is still open. @Yusyer174 built both random controls
  ([#332](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/332),
  [#373](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/373)); nobody has run them yet.

**Next:** [Why does an agent memory benchmark need a placebo?](placebo-control.md) · [All questions](README.md)
