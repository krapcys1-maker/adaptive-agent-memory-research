---
title: "Why does an agent memory benchmark need a placebo control?"
description: "Meaningless filler text alone changed an agent's success rate by -10 to +13 points. How a length-matched placebo separates memory from extra text."
---
# Why does an agent memory benchmark need a placebo control?

**Short answer: because text in the prompt changes an agent's results even when it says nothing useful.** In our studies a
block of neutral filler moved the success rate by anything from −10.0 to +13.0 percentage points. A test that compares
"with memory" only with "without memory" mixes that effect with the value of the memory.

## What a placebo is here

The agent gets a block of neutral text in the same place and of the same length as the memory block, matched in tokens of
the model the study was built for. If memory beats the placebo, the gain comes from what the memory says and not from its
length.

## What filler alone did

Solved tasks, placebo minus no memory, in percentage points:

| Study | Agent and tasks | What the agent saw | Difference | Interval | Games |
| --- | --- | --- | ---: | --- | ---: |
| [V3](../../data/lab/autolab-alfworld-ladder-r4-v3/README.md) | Qwen3-4B, ALFWorld | `placebo-none`: filler ¹ | +13.0 | +4.0 to +22.0 | 100 |
| [EM7](../../data/lab/autolab-textcraft-m5-em7/README.md) | Qwen3-4B, TextCraft | `placebo-none`: filler | +8.0 | +2.4 to +13.6 | 300 |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | Claude Haiku 5.5, ALFWorld | `placebo-none`: filler | +0.7 | −5.7 to +7.0 | 300 |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | Claude Haiku 5.5, ALFWorld | `placebo-none`: filler | −3.0 | −9.7 to +3.7 | 300 |
| [V6-W2](../../data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) | Qwen3-4B, ALFWorld | `placebo-none`: filler | −6.3 | −13.1 to +0.4 | 206 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | Claude Haiku 5.5, ALFWorld | `placebo-none`: filler | −10.0 | −16.2 to −3.8 | 300 |

¹ In V3 the filler also changed how often the model returned an empty answer, so part of this is a fault of the test.

The [full list](../../README.md#current-findings) has every study. In most of them the interval includes zero. HARD and
RULE-V2 show how far repeats can differ: the same model played the same 300 games.

## What to do with it

- **Report both comparisons.** In RULE-V2 expert walkthroughs gained 22.3 points over the placebo and 12.3 over no memory.
  The first number tells what the content is worth, the second what a user would gain.
- **Count format failures.** Empty, cut-off or untagged answers can create or hide an effect.
- **Match the length in the tokens of the model you test.** Our filler was matched for Qwen. For Claude Haiku it is about
  14% longer than the memory block in ALFWorld.
- **Add a content control.** [Examples of the wrong task](irrelevant-examples.md) tell whether relevance matters, which a
  placebo cannot.

You can [run the placebo check on your own model](../challenges/placebo-check.md); results are collected in
[a public table](../challenges/RESULTS.md).

**Next:** [What happens when an agent's memory is out of date?](outdated-memory.md) · [All questions](README.md)
