---
title: "Should agent memory store rules or worked examples?"
description: "Two worked examples beat a short rule for the task type by 12 to 16 points in Claude Haiku 5.5 and Qwen3-4B when games were scored at step 20."
---
# Should agent memory store rules or worked examples?

[Project home](../../README.md) · [All questions](README.md) · [Start here](../../START_HERE.md)

**Short answer: worked examples beat a plain rule when the agent has to finish early. One extra sentence in the rule can change that.** We compared two expert walkthroughs of
similar tasks with a short rule: the steps shared by at least 80% of the expert walkthroughs of that task type. Within 20
steps the examples won by 15.7 percentage points in both Claude Haiku 5.5 and Qwen3-4B. That rule was padded with filler to the same
length. Against the bare rule they won by 13.3 points in Qwen3-4B and 12.3 in Claude Haiku (descriptive).

**In Qwen3-4B we added one sentence to the rule: where the object is usually found.** That memory is about a quarter as long as
two examples. It won 153 games against 143 at step 20 and met our planned limit for replacing the examples at step 50. See
[below](#one-sentence-about-usual-places).

## The numbers

Gains over the placebo in Claude Haiku 5.5, both blocks matched in Qwen tokens. In Haiku tokens the ALFWorld filler is about 14% longer. The rule's result is inconclusive.

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: two expert walkthroughs | +22.3 | +15.5 to +29.2 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `type_rule`: the rule, padded with filler | +6.7 | −0.0 to +13.4 |

[Qwen3-4B on the same games](../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md): walkthroughs beat the
padded rule by 15.7 points (+8.1 to +23.3). The bare rule, without filler, still helped this small model a little: 7.7 points
over no memory (+1.8 to +13.6). In Claude Haiku the bare rule added nothing.

Each RULE-V2 interval in the table is a 98.3% interval when taken alone, because the study made three comparisons with the placebo.

## A third model: Qwen3.5-9B

@kangtegong ran the same 300 games on [Qwen3.5-9B](../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md)
([#399](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/399)). We recomputed the counts, replayed 120 random episodes and had a second AI model audit the records. The numbers hold.

- **Examples beat the rule again.** Walkthroughs led the padded rule by 13.7 points (+5.9 to +21.5) and the placebo by 26.0
  points (+15.6 to +36.4).
- **The bare rule helped more here:** 17.0 points over no memory (+10.0 to +24.0).
- **The lead did not fade away.** At step 50 the walkthroughs were still 7.7 points ahead of the padded rule (+2.9 to +12.5,
  descriptive).
- **Examples seem to help by showing where to look** (exploratory, chosen after seeing the data). In 184 games a shown
  walkthrough pointed to the right kind of place; there examples won 39 more games than the rule. In the other 116 games
  they won 2 more. Qwen3-4B shows the same pattern (40 and 7). [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357) can test this directly.
- **Caveat.** Between 10% and 15% of the answers were cut off at the token limit, more often with memory than without.

## The scoring step matters

All games ran for up to 50 steps and were scored at step 20. Scoring the same Qwen3-4B games at step 50, the lead of the
walkthroughs over the padded rule shrinks to 4.0 points (−1.7 to +9.7). So in that model examples helped the agent finish
sooner than the rule did, and did not clearly help it solve more games in the end. Over the placebo the walkthroughs still
led at step 50, by 12.0 points (+6.2 to +17.8).

## One sentence about usual places

[SHORT-4B](../../data/lab/alfworld-short-v1/README.md) played the same 300 games again with Qwen3-4B. The rule here has no filler.

| Memory | Won by step 20 | Won by step 50 |
| --- | ---: | ---: |
| none | 80 | 154 |
| rule | 99 | 172 |
| rule and one sentence about usual places | 153 | 203 |
| two worked examples | 143 | 187 |

- **The sentence helped early:** +18.0 points over the rule at step 20 (97.5% interval +11.6 to +24.4).
- **It is enough, not better.** Against the examples it is at +5.3 points at step 50 (−1.6 to +12.3). Our limit, fixed before the
  run, allowed a loss of up to 8 points.
- **The gain is in games where the places are right.** In the 65 games with a wrong list or none it won 30 games, the plain rule 34.
- **Two objects stay a problem.** In those 53 games no memory won 27, the short memory 20 and the examples 12.

## Does the example have to be complete?

In an earlier study Qwen3-4B got the same walkthroughs in three forms:

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) · Qwen3-4B, ALFWorld · 300 games · `retrieved_task`: the full walkthrough | +13.0 | +4.9 to +21.1 ¹ |
| [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) · Qwen3-4B, ALFWorld · 300 games · `retrieved_steps`: only its actions | +13.7 | +5.5 to +21.9 ¹ |
| [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) · Qwen3-4B, ALFWorld · 300 games · `retrieved_plan`: an abstract plan ² | +13.0 | +6.0 to +20.0 ¹ |

¹ Wider than a 95% interval, see the [erratum](../11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md).

² This condition also changed the format of the answers, so its gain cannot be put down to the content alone.

The study compared each form with the placebo and not with the other forms. It does not show that they are equally good.

## How far this goes

- "Rule" here means one thing: the steps that code found in most expert walkthroughs of a task type. A better written
  rule might do better. The sentence about places does not change the rule, it adds a fact about the object.
- In Qwen3-4B the padded rule and the walkthroughs also differ in answer format by more than our tolerance, and so do
  the bare rule and no memory. Format may explain part of those two differences.
- Claude Haiku and the Qwen models ran with different prompts, so compare the pattern and not the levels.

**Next:** [Do irrelevant examples help an LLM agent?](irrelevant-examples.md) · [All questions](README.md)
