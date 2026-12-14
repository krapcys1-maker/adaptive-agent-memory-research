---
title: "Should agent memory store rules or worked examples?"
description: "Two worked examples beat a short rule for the task type by about 16 points in both Claude Haiku 5.5 and Qwen3-4B when steps were limited."
---
# Should agent memory store rules or worked examples?

**Short answer: worked examples, at least when the agent has few steps.** We compared two full walkthroughs of similar
tasks with a short rule for the task type, made from the same walkthroughs. The examples won by 15.7 percentage points in
both models we tested.

## The numbers

Gains over a placebo of the same length, in Claude Haiku 5.5:

| Study | Agent and tasks | What the agent saw | Difference | Interval | Games |
| --- | --- | --- | ---: | --- | ---: |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | Claude Haiku 5.5, ALFWorld | `retrieved_task`: two expert walkthroughs | +22.3 | +15.5 to +29.2 | 300 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | Claude Haiku 5.5, ALFWorld | `type_rule`: a rule for the task type | +6.7 | −0.0 to +13.4 | 300 |

[Qwen3-4B on the same games](../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md): walkthroughs beat the rule
by 15.7 points (+8.1 to +23.3). The rule alone still helped this small model a little, by 7.7 points over no memory
(+1.8 to +13.6).

## The step limit matters

Those results use a limit of 20 steps. When Qwen3-4B had 50 steps, the lead of the walkthroughs over the rule shrank to
4.0 points (−1.7 to +9.7). In that model examples clearly helped the agent finish sooner. They did not clearly help it
solve more games when time was not short.

## Does the example have to be complete?

In an earlier study Qwen3-4B got the same walkthroughs in three forms:

| Study | Agent and tasks | What the agent saw | Difference | Interval | Games |
| --- | --- | --- | ---: | --- | ---: |
| [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) | Qwen3-4B, ALFWorld | `retrieved_task`: the full walkthrough | +13.0 | +4.9 to +21.1 ¹ | 300 |
| [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) | Qwen3-4B, ALFWorld | `retrieved_steps`: only its actions | +13.7 | +5.5 to +21.9 ¹ | 300 |
| [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) | Qwen3-4B, ALFWorld | `retrieved_plan`: an abstract plan ² | +13.0 | +6.0 to +20.0 ¹ | 300 |

¹ Wider than a 95% interval, see the [erratum](../11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md).
² This condition also changed the format of the answers, so its gain cannot be put down to the content alone.

The study compared each form with the placebo and not with the other forms. It does not show that they are equally good.

## How far this goes

- "Rule" here means one thing: the steps found in most expert walkthroughs of a task type. A better written rule
  might do better.
- The comparisons with the rule in Qwen3-4B also differ in answer format by more than our tolerance.
- The two models ran with different prompts, so compare the pattern and not the levels.

**Next:** [Do irrelevant examples help an LLM agent?](irrelevant-examples.md) · [All questions](README.md)
