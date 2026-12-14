# Plan: does an agent keep learning from its own experience?

Program `growing-bank-v1`. Fixed on 14 December 2026, before any episode. Changes after the first episode get a new
program name.

## Question

We know that an agent solves more ALFWorld games when it is shown two of its own earlier wins
([own experience](../../../docs/questions/own-experience.md)). In those studies the bank of wins was built once and
then frozen. Here the bank grows while the agent works. **Is the agent better after 300 games than after 50, or is
everything learned in the first few wins?** It could also get worse, if its own clumsy wins crowd the bank.

**What we do with the answer**

| Answer | Decision |
|---|---|
| It keeps learning | Let agents store every win. Next: a longer stream, and what to store when the bank gets large. |
| It levels off | Stop growing the bank after about 50 games. Next: better use of a small bank (#404), not more experience. |
| It gets worse | Do not store every win. Next: a filter for wins. |
| Open | We report the interval and change nothing. No extra chunks for this test. |

## What the published runs already show (CPU, `python src/forecast.py`)

**The question can be answered in ALFWorld.** There is room to learn and room to see it:

| Qwen3.5-9B, held-out games | after 50 games | after 150 | after 300 |
|---|---:|---:|---:|
| own wins in the bank | 29 | 93 | 198 |
| shown runs that have the game's task type | 0.63 | 0.77 | 0.85 |
| games where a shown run points to the right kind of place | 0.55 | 0.68 | 0.73 |
| games whose object and destination are in the bank | 0.16 | 0.38 | 0.58 |
| forecast: solved within 20 steps (0.39 without memory) | 0.47 | 0.53 | 0.56 |

The ceiling is not close: with expert walkthroughs this model solved 0.66 of the same games. The forecast comes from
a fit on the finished RULE-V2 runs. It describes which games were won and proves no cause.

**The smallest case.** Without memory, Qwen3.5-9B won 1 of 49 cooling games within 20 steps. With its own wins in the
prompt it won 15. An agent that has not yet won a cooling game has nothing to show for the next one. After its first
wins of this kind, it has.

**The closest case where this fails.** Qwen3-4B won 5 of 53 two-object games without memory and 4 with its own wins in
the prompt, although its bank held 23 such runs. Having the runs is not always enough.

## Two explanations and what they predict

Difference on held-out games, bank after 300 games minus bank after 50:

- **Better-fitting experience:** a larger bank holds runs closer to the new game. Forecast: about **+9 points**.
- **Any own win will do:** the first wins show how a solution looks, and more add nothing. Forecast: **0**.
- If the agent's own mistakes accumulate: below 0.

## Design

**One chunk** is one independent repeat: 300 stream games (50 per task type) drawn and ordered by a hash of the chunk
number, and 120 held-out games (20 per type).

1. **Stream.** Two agents play the same 300 games in the same order: `grow` is shown its two most similar earlier
   wins, `none` has no memory. Games are played in rounds of 25, 25, 50, 50, 50, 50 and 50. A round sees only the wins
   of earlier rounds, so the bank does not depend on how fast parallel episodes finish.
2. **Held-out games.** The banks are frozen, and the same 120 games are played under six conditions in one mixed
   order. Nothing is stored in this step.

| Condition | What the agent sees |
|---|---|
| `none` | no memory |
| `placebo` | filler text as long as the memory block |
| `grow@50`, `grow@150`, `grow@300` | two own wins, from the bank after 50, 150 or 300 stream games |
| `nomem@300` | two wins of the `none` agent, after the same 300 games |

That makes 600 + 720 = **1,320 episodes per chunk**.

**Why this separates "more experience" from "easier games later":** the main comparison uses the same held-out games
for both banks. The stream of `none` shows how hard each part of the stream is.

**Fixed details**

- A win counts only if the environment reports it. A win within 50 steps enters the bank. `solved` = won within 20
  steps, as in RULE-V2.
- Retrieval, trimming and padding are those of `retrieved_self` in RULE-V2. Every memory block is trimmed or padded to
  the same target length for a game (the length of the `retrieved_task` block). So the banks are compared at equal
  length. Expert walkthroughs set that length and are never shown.
- Held-out games are the 300 RULE-V2 games, all from `train`. No stream game shares a family (task type, object,
  destination and room) with a held-out game. Each held-out game is used in 3 or 4 chunks.
- The held-out conditions share sampling seeds per game, so two banks that show the same two runs get similar luck.
- Model: `Qwen/Qwen3.5-9B`, BF16, thinking off, prompt `v6`, temperature 0.7, 50 steps, as in
  [the RULE-V2 run](../../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md).

## The one test

**Main measure:** share of the 120 held-out games solved within 20 steps, `grow@300` minus `grow@50`, one number per
chunk. Games within a stream depend on each other, so the unit is the chunk: a 95% t interval over **8 chunks**
(7 degrees of freedom).

| 95% interval | Answer |
|---|---|
| all above 0 | it keeps learning ("by less than 8 points" if it also ends below +0.08) |
| all below 0 | it gets worse |
| contains 0 and lies within −0.08 to +0.08 | it levels off, to within 8 points |
| anything else | open |

The 8 points are the order of the forecast. They are stricter than the 12 points this project calls practical.

**No answer is given** if a chunk is missing or incomplete, if chunks use different settings, if answers without an
action tag differ between the two banks by more than 0.03 per step, if a compared block is off its length by more than
3%, or if `none` solves less than 0.15 or more than 0.85 of the games.

**Stop rule.** Chunks 1 to 8, then one analysis. Nobody computes the main measure across chunks before all eight are
in. Every started chunk is reported. With fewer than eight, the numbers are published without an answer.

**Reported next to it, without a decision** (95% t intervals over chunks, not adjusted): `grow@300` against `none`,
`placebo`, `grow@150` and `nomem@300`; the same at 50 steps; the lead of `grow` over `none` in each round. In round 1
both agents have no memory, so that lead shows pure noise.

**After the answer:** for every held-out game won with one bank and lost with the other, we list what changed in the
shown runs (task type, object, place) and how the lost game ended, by task type.

## Power

Simulated with 120 paired games per chunk, the disagreement seen between two kinds of shown runs (92 of 300 games) and
a spread of 2.5 points between chunks:

| True difference | keeps learning | levels off | gets worse | open |
|---:|---:|---:|---:|---:|
| −8 points | 0 | 0.01 | 0.93 | 0.06 |
| 0 | 0.03 | 0.82 | 0.03 | 0.13 |
| +3.5 | 0.33 | 0.40 | 0 | 0.27 |
| +5 | 0.58 | 0.17 | 0 | 0.25 |
| +6.5 | 0.80 | 0.05 | 0 | 0.15 |
| +8 | 0.93 | 0.01 | 0 | 0.06 |

Effects of 3 to 5 points can end either way. `grow@300` minus `grow@150` (forecast +3) and `grow@300` minus `nomem@300`
(forecast +2) are too small for this design, so they are not tests.

## Cost

About 10 hours per chunk and 80 hours in total on two RTX 3090, estimated from the RULE-V2 run on that machine (11.4
minutes per episode with 32 in parallel) plus the waits between rounds. Every chunk can run on a different machine.

## Considered and left out

- **Reading the curve from the stream alone.** Later games differ from earlier ones, and a game cannot be repeated with
  another bank. The held-out games are the cleaner measure.
- **Filler in the stream.** It would add 300 episodes per chunk and would not enter the main comparison, which has
  blocks of equal length. The filler is used on the held-out games only.
- **Qwen3-4B as the registered model.** Its forecast is +5 points, where this design finds "keeps learning" only about
  half the time. It fits a 12 GB card, so chunks with it are welcome as a separate, descriptive set.
- **A longer stream.** From 150 to 300 games the forecast gain is only 3 points. A longer stream is worth its cost only
  if 50 to 300 shows growth.

## Limits

- One environment, one model, wins only, two shown runs, retrieval by words of the goal. A flat curve would not show
  that agents cannot learn from experience; failures and lessons are not stored here.
- Streams and held-out games come from fixed lists and from the same rooms (with other objects and places). The
  interval covers new streams and repeats, not new rooms.
- A larger bank also offers more choice. The study shows whether more own experience helps through this retrieval rule.
  It does not separate a better match from a better run.
- The wins are trimmed to the block length, so long searches are partly hidden, as in RULE-V2.
- Sampling on a busy server is not repeatable bit by bit. A continued run keeps its finished episodes, and the bank
  follows from them.

## Related work

Self-Generated In-Context Examples (arXiv 2505.00234) grew a bank from an agent's own ALFWorld wins and reported a
large gain for GPT-4o-mini, starting from 18 human examples and retrieving at every step. Here the agent starts with
nothing, an open model plays, and equal-length banks from two points of the same stream are compared.
