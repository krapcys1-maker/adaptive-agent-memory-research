# Plan: are two worked examples still needed after the first five steps?

**Status:** plan and code, written on 20 December 2026, before any measured episode. Program `first-steps-v1`.

## Question

Two solved examples help an agent in ALFWorld, but they are sent again in every step: about 760 extra tokens each time. With
Qwen3-4B a game with the examples used 78 thousand tokens, 10% more than without, although it was shorter.

**Do the examples still help when they are shown in the first five steps only?** If so, a game costs up to about 24% fewer tokens.
That number assumes that the games stay equally long.

What others found points in different directions. In code repair, a record shown once and then removed was not worse than one that
stayed (27.6% against 24.9% solved, 99 repairs, difference not significant,
[2610.27377](https://arxiv.org/abs/2610.27377)). In web tasks, a helpful memory worked 2.0 to 4.1 times better when shown in
every step ([2607.10608](https://arxiv.org/abs/2607.10608)). We found no such test for full examples in a text game.

## Conditions

| Condition | Steps 1 to 5 | From step 6 |
|---|---|---|
| `none` | no examples | no examples |
| `retrieved_first5` | two solved bank games with the most similar goal | the prompt of `none` |
| `retrieved_task` | the same two examples | the same two examples |

The agent always sees its own earlier actions and observations. So from step 6, for the same history, the only difference is the block of examples.

**Why five?** In two earlier runs, the agent with examples had picked up the right kind of object by step five in 133 and 139 of 300 games,
and had won only 36 and 34. So the cut falls where about half of the searches are over and most of the later work is still to do.
The number was chosen from runs on these same games, not from this test.

The 300 RULE-V2 games, 50 steps, Qwen3-4B-Instruct-2507-FP8, all settings as in [SHORT_PLAN](SHORT_PLAN.md). No tested game and
none of its family is in the bank. These are games of the training split. No `valid_unseen` game is used.

- **Round 1:** every game once in all three conditions, 900 episodes in one mixed order. It alone gives the answer and all tables.
- **Round 2:** the two conditions with examples once more, in the same order of games, with new sampling seeds. It is played as far as the
  rented time allows; nobody looks at wins before the end. It adds one more estimate and no verdict. The reason: how far it gets depends
  on how long round 1 took, and won games are shorter.

## Two tests, fixed now

Both use games won within 50 steps and share a 5% error, so each interval has a 97.5% level. The unit is the game. We take the wider of two intervals: games as independent, and games clustered by floor plan.

1. **Are five steps enough?** `retrieved_first5` − `retrieved_task`. Enough if the whole interval is above **−8 points**. Worse if it is
   not enough and lies wholly below 0. Otherwise open.
2. **Do the first five steps help at all?** `retrieved_first5` − `none`. Yes if the interval is above 0.

| Test 1 | Test 2 | Answer | What we do |
|---|---|---|---|
| enough | yes | five steps are enough | repeat on another model and on other games before it becomes advice |
| enough | no | little is lost, but no gain over no memory was shown | change nothing |
| worse | yes | five steps help, but less than every step | next: show them again when the object is in hand |
| worse | no | five steps are worse than every step, and no gain over no memory was shown | keep them in every step |
| open | yes | the first steps help; enough or not is open | keep them in every step, report the estimate |
| open | no | this run cannot tell | report it, change nothing |

**Why 8 points?** The same limit as in SHORT_PLAN and #415. It is our choice. "Enough" can therefore hide a loss of a few points. The
report always gives the estimate and the interval next to the word.

**The run is not read** if `retrieved_task` − `none` at step 20 is not clearly above 0 (95%), if a replay on the CPU gives another
result, or if round 1 is not complete. An incomplete round 1 can be continued later with the same code, model and server version.

**Always reported, descriptive:** all pairs at 20 and 50 steps, results by task type, tokens per game and per win, format errors, and
the results of games in which the object had or had not been picked up by step five (it may have been put down again). Until then the two
conditions with examples build the prompt in the same way, so this split is fair between them. It is not fair against `none`.

## Predictions

Earlier runs on these games, won of 300 within 50 steps: `none` 146, 152 and 154; examples 181, 187 and 196.

| | `retrieved_first5` − `retrieved_task` | where |
|---|---:|---|
| **our view:** the examples mostly show where to look, and looking is half over by step five | −4 points | small losses everywhere |
| **rival 1:** the examples also teach the command that cools, heats or cleans, and that comes after step five | −8 to −12 | the loss is in cooling, heating and cleaning |
| **rival 2:** the agent copies the style of the first steps, which stays in its history | 0 | no loss |

We do not trust our own view much. It also has an awkward result: at −4 points, test 1 most often stays open.

## Power

Approximate, for each test on its own, with an assumed standard error of 3.3 points. That is the typical error of examples − no memory
in four earlier runs of this model on these games (`python first_steps_analysis.py power`).

| True difference, test 1 | "enough" | "worse" |
|---:|---:|---:|
| −12 | 0.00 | 0.92 |
| −8 | 0.01 | 0.57 |
| −4 | 0.15 | 0.15 |
| 0 | 0.57 | 0.01 |
| +3 | 0.86 | 0.00 |

Test 2 shows a true gain of 8 points with 0.57 and of 12 points with 0.92. So a loss of the whole gain would usually be seen. A small loss, or
none, will often stay open. This is a small study for a machine that is already rented, not a final answer.

## What could fool us

- **The change itself.** From step 6 the prompt gets shorter at once. A loss could come from the switch and not from missing content. This
  run cannot separate the two.
- **The length.** There is no filler condition. The question is what to use, not whether content or length does it.
- **Cheaper in tokens is not always cheaper in money.** The block stands at the end of the prompt. A server that reuses the start of a prompt
  gains less from the cut, or nothing.
- **The games are well known to us.** They were used in several runs, and the question grew out of them.

## What this cannot show

One model, one environment, one cut point. The examples come from an expert program, not from the agent's own games.
