---
title: "Does memory help LLM agents? Controlled experiments on agent memory"
description: "Short answers from placebo-controlled experiments on memory for LLM agents: when past examples help, what to store, and what outdated notes cost."
---
# Does memory help LLM agents?

[Project home](../../README.md) · [Start here](../../START_HERE.md)

**Short answer: in our tests it did when the remembered examples matched the kind of task at hand.** Showing an agent two walkthroughs
of similar tasks raised its success rate by about 13 to 26 percentage points over a block of neutral filler in most
of our studies. Against [no memory at all](../../README.md#the-same-games-against-no-memory) the gain was smaller in most ALFWorld studies. When Claude
Haiku 5.5 could play the whole game, it was 5 to 7 points in ALFWorld and 2.5 points in a TextCraft study. On fresh games, V6-W2 showed no clear gain for Qwen3-4B.

Unrelated walkthroughs gained less, and an outdated note could do more harm than good.

**Adaptive Agent Memory Research (AAMR)** is an open project that measures this with controlled experiments. The agents
(Qwen3-4B on a consumer GPU and Claude Haiku 5.5 through its API; a contributor added Qwen3.5-9B) play the same games with no memory, with a placebo and
with memory. The games come from ALFWorld, a simulated household, and TextCraft, a crafting environment. Every number
links to a package with its caveats. The packages of the lab studies hold the outcome of each game, so you can recompute
them on a CPU; the stale-notes study publishes totals only.

## Questions we can answer so far

| Question | Short answer |
| --- | --- |
| [Can an LLM agent learn from its own successful runs?](own-experience.md) | In Claude Haiku 5.5, yes: +17.7 and +21.3 points over placebo in two studies. For Qwen3-4B we do not know yet whether its own runs are as good as expert ones. In Qwen3.5-9B they helped less than expert ones (one run). |
| [Should agent memory store rules or worked examples?](rules-or-examples.md) | Two examples beat a short rule for the task type within 20 steps, in three models. In Qwen3-4B, the rule plus one sentence about usual places met our planned limit for replacing the examples over 50 steps, with a memory about a quarter as long. In Qwen3.5-9B that sentence added 11 points to the rule. |
| [Do irrelevant examples help an LLM agent?](irrelevant-examples.md) | Mostly not measurably, and less than relevant ones in the four studies where the direct comparison was clear. |
| [Why does an agent memory benchmark need a placebo?](placebo-control.md) | Filler is not neutral: in one study it went with 10 points fewer solved tasks. |
| [What happens when an agent's memory is out of date?](outdated-memory.md) | In a crafting task a stale note hurt three models, even with a reminder to check it. |

## The main studies at a glance

The table shows the main memory condition of each study. Differences are in percentage points of solved tasks, memory minus a placebo block of neutral filler (matched in Qwen tokens; in Claude Haiku tokens the ALFWorld filler is about 14% longer).

| Study and examples | Change | Interval |
| --- | ---: | --- |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: two similar expert walkthroughs | +22.3 | +15.5 to +29.2 |
| [COMPOUND](../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) · Claude Haiku 5.5, TextCraft · 300 games · `experience_memory`: two similar solutions | +26.0 | +18.7 to +33.3 ¹ |
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: two similar expert walkthroughs | +13.3 | +6.7 to +19.9 |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) · Claude Haiku 5.5, ALFWorld · 300 games · `retrieved_task`: two similar expert walkthroughs | +14.0 | +6.7 to +21.3 |
| [V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md) · Qwen3-4B, ALFWorld · 201 games · `retrieved_task`: two similar expert walkthroughs | +16.9 | +5.3 to +28.5 ² |
| [V6-W2](../../data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) · Qwen3-4B, ALFWorld · 206 games · `experience_memory`: the released package | +4.4 | −2.5 to +11.3 |

¹ Treats tasks as independent. [Clustered by target item](../11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md),
the registered interval is +15.5 to +36.6.

² Wider than a 95% interval, see the [erratum](../11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md).

Studies with several comparisons use wider intervals, so that the chance of any false finding stays near 5% for all of them together.
Taken alone, the intervals of RULE-V2, HARD and REP are 98.3% intervals and that of COMPOUND is 97.5%. V6-W2 uses 95%.

V6-W2 is the exception and it matters: on that set of games the released memory package showed no clear gain. The rows
are not all independent: HARD and RULE-V2 use the same 300 games, and 180 of the 201 games of V5B are also in REP. [All published results](../../README.md#current-findings)

## Check it or take part

Recompute the lab tables on a laptop with `python scripts/verify_autolab_packages.py`, or lend a 12 GB GPU for about
two hours. [Start here](../../START_HERE.md) · [Open problems](../research-map/OPEN_PROBLEMS.md) ·
[How to cite](../../CITATION.cff)
