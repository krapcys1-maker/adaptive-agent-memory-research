---
title: "Why does an agent memory benchmark need a placebo control?"
description: "Neutral filler text went with up to 10 points fewer solved tasks in our studies. What a length-matched placebo can and cannot tell about memory."
---
# Why does an agent memory benchmark need a placebo control?

[Project home](../../README.md) · [All questions](README.md) · [Start here](../../START_HERE.md)

**Short answer: because adding a block to the prompt can change an agent's results even when the block says nothing
useful.** In four of the studies below, adding neutral filler went with changes of −10.0 to +0.7 percentage
points of solved tasks. The other two showed gains (+8.0 and +13.0), but they failed our check of answer format, so part
of that gain can be a fault of the test. A test that
compares "with memory" only with "without memory" mixes that effect with the value of the memory.

## What a placebo is here

The agent gets a block of neutral text in the same place as the memory block, under the same heading, matched in
Qwen tokens to within 3%. If memory beats it, a longer prompt alone is not enough to explain the gain. The two blocks still differ in
more than their message: filler has another form, and in Claude Haiku's tokens it is about 14% longer in ALFWorld. So read
each number below as the difference between two exact prompts.

## What filler alone did

Solved tasks, placebo minus no memory, in percentage points:

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [V3](../../data/lab/autolab-alfworld-ladder-r4-v3/README.md) · Qwen3-4B, ALFWorld · 100 games · `placebo-none`: filler ¹ | +13.0 | +4.0 to +22.0 |
| [EM7](../../data/lab/autolab-textcraft-m5-em7/README.md) · Qwen3-4B, TextCraft · 300 games · `placebo-none`: filler ¹ | +8.0 | +2.4 to +13.6 ² |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `placebo-none`: filler | +0.7 | −5.7 to +7.0 |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `placebo-none`: filler | −3.0 | −9.7 to +3.7 |
| [V6-W2](../../data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) · Qwen3-4B, ALFWorld · 206 games · `placebo-none`: filler | −6.3 | −13.1 to +0.4 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `placebo-none`: filler | −10.0 | −16.2 to −3.8 |

¹ These two studies failed our check of answer format, so part of the change can be a fault of the test.
² The interval of the lab's standard table. The analysis registered for EM7 gives +3.0 to +13.0.

Taken alone, the intervals of HARD and RULE-V2 are 98.3% intervals, those of EM7 and SELFBANK 97.5%, and those of V3 and V6-W2 95%.

Two contributors looked closer at this control. @moxclaw found that filler went with 5.8 points fewer solved games over the 501
games of V5B and V6 together (−10.0 to −1.6, chosen after seeing the results, [#231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231)).
@kangtegong found that in four Claude Haiku studies the harm sits mostly in
[heating tasks](../../data/contrib/kangtegong-heating-baseline-2026-12/README.md): −24.6 points there (−34.5 to −14.7) and +0.4 in
the other tasks (−2.9 to +3.7). In Qwen3.5-9B the filler did no harm: +4.0 points (+0.1 to +7.9,
[#399](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/399)).

The [full list](../../README.md#current-findings) has every study. In most of them the interval includes zero. HARD and
RULE-V2 show how far repeats can differ: the same model played the same 300 games.

## What to do with it

- **Report both comparisons.** In RULE-V2 expert walkthroughs gained 22.3 points over the placebo and 12.3 over no memory.
  The second is the gain we saw over an agent without memory. The first is the lead over this particular filler, which here
  also did harm. Neither isolates the effect of the content alone.
- **Count format failures.** Empty, cut-off or untagged answers can create or hide an effect.
- **Match the length in the tokens of the model you test.** We did not for Claude Haiku, and it weakens those rows.
- **Add a content control.** [Examples of the wrong task](irrelevant-examples.md) tell whether relevance matters, which a
  placebo cannot.

You can [run the placebo check on your own model](../challenges/placebo-check.md); results are collected in
[a public table](../challenges/RESULTS.md).

**Next:** [What happens when an agent's memory is out of date?](outdated-memory.md) · [All questions](README.md)
