# Plan: does a bank of own wins help more after 300 games than after 50?

Program `growing-bank-v1`. Fixed on 14 December 2026, before any episode. Changes after the first episode get a new
program name.

## Question

We know that an agent solves more ALFWorld games when it is shown two of its own earlier wins
([own experience](../../../docs/questions/own-experience.md)). In those studies the bank of wins was built once and
then frozen. Nobody here has compared a small bank with a larger one from the same agent.

**Does the agent solve more new games with the wins of its first 300 games than with the wins of its first 50?** And if
it does: **is the gain large enough to pay for 250 more games?**

The model itself does not change. Both times it is the same agent with the same rule for picking two runs. Only the
bank differs. So the study compares two banks. It does not show that the agent learned to play better, and it says
nothing about banks beyond 300 games.

**What we do with the answer**

| Difference between the banks | Is collecting from 50 to 300 worth it? | Decision |
|---|---|---|
| The later bank helps more, by 8 points or more on average | Yes | Our next studies in this setting use banks of 300 games. Whether more than 300 helps needs its own test. |
| It helps more, surely less than 8 points | No | We do not play extra games only to fill the bank. Wins that are there anyway may stay, up to 300 games. Next: better use of a small bank (#404). |
| It helps more, the size stays unclear | Not settled | We report the gain and its interval. Same practice as in the row above, no extra chunks. |
| Less than 8 points either way | No | We stop collecting at about 50 games. Next: better use of a small bank. |
| The later bank helps less | No | We do not use the full later bank. Next: a filter for wins. |
| Open | Not settled | We report the interval and change nothing. No extra chunks. |

**A small but certain gain is possible.** If the eight chunks were ahead by 1, 1, 1, 1, 2, 2, 2 and 2 games of 120, the
gain would be 1.25 points with an interval from 0.9 to 1.6. That is more than zero, and it is not worth 250 games.

**Why 8 points?** It is our choice: one more solved game in every 12 or 13. This project calls 12 points a practical
effect. We set the line lower because one bank serves many later games.

## What the published runs already show (CPU, `python src/forecast.py`)

There is room for a larger bank to help:

| Qwen3.5-9B, held-out games | after 50 games | after 150 | after 300 |
|---|---:|---:|---:|
| own wins in the bank | 29 | 94 | 197 |
| shown runs that have the game's task type | 0.63 | 0.77 | 0.85 |
| games where a shown run, in full, found its object in a right kind of place | 0.40 | 0.48 | 0.53 |
| games whose object and destination are in the bank | 0.15 | 0.37 | 0.58 |
| forecast: solved within 20 steps | 0.46 | 0.51 | 0.54 |

*Corrected on 15 December 2026, before any measured episode: the old place labels also counted the goal's destination as
a start place. The last forecast row was 0.47, 0.53, 0.56, and the row on the right place 0.55, 0.68, 0.73. The design,
the 8-point line and the reading rules do not change. The count of 16 in 219 games below still uses the old labels.*

On the same games the model solved 0.37 without memory and 0.41 with filler. With expert walkthroughs it solved 0.66 of
the 300 games, so the ceiling is not close.

**How far to trust the forecast.** It is a fit on the finished RULE-V2 runs. It describes which games were won and proves
no cause. It looks at the **complete** runs, but the agent sees them trimmed. In the earlier run 296 of 300 prompts with
own runs were trimmed and 31% of the steps were left. In at least 16 of 219 games with a "right place", the step that
shows this place cannot have been among them. The fit also uses the games played with expert walkthroughs. Fitted on
own runs only, it gives +7.0 points instead of +8.6.

**The smallest case.** Without memory, Qwen3.5-9B won 1 of 49 cooling games within 20 steps. With its own wins in the
prompt it won 15. An agent that has not yet won a cooling game has nothing to show for the next one.

**The closest case where this fails.** Qwen3-4B won 5 of 53 two-object games without memory and 4 with its own wins in
the prompt, although its bank held 23 such runs. Having the runs is not always enough.

## Two explanations and what they predict

Difference on held-out games, bank after 300 games minus bank after 50:

- **Better-fitting runs:** a larger bank holds runs closer to the new game. Forecast: about **+7 to +9 points**.
- **Any own win will do:** the first wins show how a solution looks, and more add nothing. Forecast: **0**.
- If many clumsy wins crowd out good ones: below 0.

## Design

**One chunk** is one repeat of the whole experiment: 300 stream games (50 per task type) drawn and ordered by a hash of
the chunk number, and 120 held-out games (20 per type).

1. **Stream, up to 50 steps per game.** The agent plays the 300 games and is shown its two most similar earlier wins.
   Games are played in rounds of 25, 25, 50, 50, 50, 50 and 50. A round sees only the wins of earlier rounds, so the
   bank does not depend on how fast parallel episodes finish. The first 25 games see no wins at all.
2. **Held-out games, up to 20 steps per game.** The banks are frozen, and the same 120 games are played under four
   conditions in one mixed order. Nothing is stored in this step.

| Condition | What the agent sees |
|---|---|
| `none` | no memory |
| `placebo` | filler text as long as the memory block |
| `grow@50` | two own wins, from the bank after 50 stream games |
| `grow@300` | two own wins, from the bank after 300 stream games |

That makes 300 + 480 = **780 episodes per chunk** and 6,240 in all.

**Fixed details**

- A win counts only if the environment reports it. A stream win within 50 steps enters the bank. `solved` = won within
  20 steps, as in RULE-V2. Held-out games stop there, because later steps cannot change the result.
- Retrieval, trimming and padding are those of `retrieved_self` in RULE-V2. Every memory block is trimmed or padded to
  the same target length for a game (the length of the `retrieved_task` block). So the banks are compared at equal
  length. Expert walkthroughs set that length and are never shown.
- Held-out games are the 300 RULE-V2 games, all from `train`. No stream game shares a family (task type, object,
  destination and room) with a held-out game.
- The two banks share the sampling seeds of a game, so two banks that show the same two runs get similar luck. `none` and
  `placebo` have other seeds.
- Model: `Qwen/Qwen3.5-9B`, revision `c202236235762e1c871ad0ccb60c8ee5ba337b9a`, BF16, thinking off, prompt `v6`,
  temperature 0.7, as in [the RULE-V2 run](../../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md).
- **Must be the same in every chunk:** model, revision, precision, thinking mode, all prompt and sampling settings, step
  limits, ALFWorld 0.4.2, TextWorld 1.7.0, the time limit and the files of the runner. The runner refuses anything else.
  **May differ between chunks:** GPU, number of parallel episodes, vLLM version, context length (16,384 or more) and
  other server flags. Every comparison is made inside a chunk. Inside a chunk, vLLM version and context length must stay.
  After a failed episode the runner checks the server again and stops if it came back changed.

**Episodes that are played again.** An episode that ends in a server error, an empty answer, an answer that the server
broke off, or a dead process is never counted as lost. It is played again from the start. The time limit of 6 hours per episode only catches a hang: in the
earlier run all 25 episodes over 30 minutes were lost games, so a tight limit would remove losses. An episode that fails
five times by itself ends the chunk, also over several starts of the runner. A repeat can end differently, and in the
stream it can therefore change the later bank. So every start is logged, and failed and interrupted starts are reported
for each condition.

## The one test

**Main measure:** share of the 120 held-out games solved within 20 steps, `grow@300` minus `grow@50`, one number per
chunk. Games within a stream depend on each other, so the unit is the chunk: a 95% t interval over **8 chunks**
(7 degrees of freedom). The verdict uses exact numbers. Rounding is for printing only.

| 95% interval | Difference | Worth collecting from 50 to 300? |
|---|---|---|
| all above 0 | the later bank helps more | yes, if the mean is at least +0.08; no, if the interval ends below +0.08; else not settled |
| all below 0 | the later bank helps less | no |
| contains 0 and lies within −0.08 to +0.08 | less than 8 points either way | no |
| anything else | open | not settled |

**No answer is given** if

- a chunk is missing, incomplete, or does not pass the CPU check (all 780 episodes, banks, shown runs, and a replay of
  every game to its end);
- a chunk was run with settings other than the ones above;
- the answer format of the two banks differs by more than 0.03 per step. Counted are answers that have **no complete
  action tag and were not cut off** at 2,048 tokens. Cut-off answers are counted and reported separately and do not
  block the answer, because thinking too long is behaviour, not format. In the earlier run with own wins, 0.03% of the
  steps had the first problem and 12.6% were cut off;
- a game of the two banks was played without two shown runs of measured length, or a block is off its length by more than
  3%;
- `none` solves less than 0.15 or more than 0.85 of the games.

**Stop rule.** Chunks 1 to 8, then one analysis. Nobody computes the main measure across chunks before all eight are
in. Every started chunk is reported. With fewer than eight, the numbers are published without an answer.

**Reported next to it, without a decision** (95% t intervals over chunks, not adjusted): both banks against `none` and
against `placebo`. The solve rate in each round of the stream is listed too. It is not a learning curve, because later
games are different games.

**After the answer:** `summary.json` lists every held-out game won with one bank and lost with the other: the shown runs,
what they share with the game (task type, object, destination), how the lost game ended, and whether the winning actions
are exactly those of a shown run.

## Power

Simulated with 120 paired games per chunk and the disagreement seen between two kinds of shown runs (92 of 300 games, own
against expert runs). **The spread of the true difference between chunks, 2.5 points, is an assumption.** It comes from the
forecast, which cannot know how much real runs differ.

| True difference | helps more | and "worth it" | less than 8 points | helps less | open |
|---:|---:|---:|---:|---:|---:|
| −8 points | 0 | 0 | 0.01 | 0.93 | 0.06 |
| 0 | 0.03 | 0 | 0.82 | 0.03 | 0.13 |
| +3.5 | 0.33 | 0.01 | 0.40 | 0 | 0.27 |
| +5 | 0.58 | 0.07 | 0.17 | 0 | 0.25 |
| +6.5 | 0.80 | 0.22 | 0.05 | 0 | 0.15 |
| +8 | 0.93 | 0.50 | 0.01 | 0 | 0.06 |
| +9.2 | 0.98 | 0.72 | 0 | 0 | 0.02 |

If the assumption is wrong, the chance of a clear answer drops:

| Spread | "helps more" at +9.2 | "helps more" at +8 | "less than 8 points" at 0 | open at 0 |
|---|---:|---:|---:|---:|
| 2.5 points between chunks (assumed) | 0.98 | 0.93 | 0.82 | 0.13 |
| 5 points between chunks | 0.88 | 0.78 | 0.57 | 0.38 |
| the whole spread doubled | 0.52 | 0.41 | 0.10 | 0.85 |

Effects of 3 to 5 points can end either way even under the first line.

## Cost

About 6 hours per chunk and 50 hours in total on two RTX 3090. This is an estimate: episode times of the RULE-V2 run on
that machine with 32 in parallel, cut at 20 steps for held-out games, put into the rounds of this plan. The stream takes
about 4 of the 6 hours, because a round waits for its slowest game. Every chunk can run on a different machine.

## Considered and left out

- **A second agent without memory on the same stream**, as a check of how hard each part of the stream is. The main
  comparison uses the same held-out games for both banks and does not need it. Whether its wins are as good as those of
  the growing agent is a difference of about 2 points by the forecast, too small for this design.
- **The bank after 150 games.** From 150 to 300 the forecast gain is 3 points, also too small for a test.
- **50 steps on the held-out games.** It adds about 75% more steps with own runs and does not change `solved`.
- **Fewer chunks.** With six, a true difference of 0 would be recognised only about 59% of the time.
- **Qwen3-4B as the registered model.** Its forecast is +5 points, where this design finds "helps more" only about half
  the time. It fits a 12 GB card, so chunks with it are welcome as a separate, descriptive set.

## Limits

- One environment, one model, wins only, two shown runs, retrieval by words of the goal. A flat result would not show
  that agents cannot learn from experience; failures and lessons are not stored here.
- A larger bank holds more runs and other runs. The study shows whether it helps through this retrieval rule. It does not
  separate a better match from a better run.
- **The eight sets of games overlap.** 240 held-out games are used in three chunks and 60 in four; chunks 1 and 6, 2 and
  7, and 3 and 8 share 96 of their 120. The streams draw from 1,045 games and share rooms with the held-out games. The
  interval covers new streams and repeats, not new games or rooms.
- **Some shown runs are complete solutions.** For 247 of the 300 held-out games the stream games include one with the same
  task type, object and destination in another room. Putting the towel into the bin takes the same four actions in two
  different rooms. That is allowed, since rooms differ, but such a win is copying. We count wins whose actions are
  exactly those of a shown run.
- The wins are trimmed to the block length, so long searches are partly hidden, as in RULE-V2. The records keep which
  steps were shown.
- Sampling on a busy server is not repeatable bit by bit. A continued run keeps its finished episodes, and the bank
  follows from them.
- Without a GPU we can replay the games and rebuild the banks and the choice of runs. We cannot recompute the model's
  answers, the block lengths in tokens, or the counts of answer format.

## Related work

Self-Generated In-Context Examples (arXiv 2505.00234) grew a bank from an agent's own ALFWorld wins and reported a
large gain for GPT-4o-mini, starting from 18 human examples and retrieving at every step. Here the agent starts with
nothing, an open model plays, and equal-length blocks from two points of the same stream are compared.
