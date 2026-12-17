# Plan: do remembered wins beat one sentence and two invented examples?

Program `textcraft-syntax-v1`. Fixed on 14 December 2026, before any episode. Changes after the first counted episode get
a new program name.

On 15 December we tried the runner with the 4B model on an RTX 3060: start, interruption, resuming and `check`. The trial
played 43 episodes of chunk 8. They are not part of the data, and chunk 8 is played from the start like every other chunk.

On 17 December, before the first counted episode, we changed one message of the game. For right ingredients in wrong
amounts it used to answer "Could not find a valid recipe for X", although X's recipe stood in the prompt. Now it says that
the amounts are wrong and that the recipe's amounts or a whole multiple of them are needed. Our
[study of this message](../../data/lab/textcraft-clear-v1/README.md) shows why: with it the 4B model solved 9.7 to
13.5 points more games in each of the three conditions tested. The question, the conditions and the decision table stay as they were.

## Question

In our [last TextCraft study](../../data/lab/textcraft-loop-v1/README.md) an agent that saw two solved examples won 246
of 300 games. With filler text of the same length it won 200. An audit of the records suggests that the examples mostly
showed how to write a command that the game accepts. Every game already lists all the recipes it needs.

**Does one sentence of instruction plus two invented examples of commands help as much as a memory of real wins?** If it
does, nobody needs to build a memory for this kind of environment. If it does not, this memory beats this hint, and the
reason is the next question. We compare two concrete additions to a prompt, not "content" with "form".

**What we do with the answer.** The number is the share of games solved with memory minus the share solved with the hint,
with its 95% interval.

| Interval of memory − hint | Answer | Decision |
|---|---|---|
| ends below +5 points | the hint is enough | We build no memory for this environment and write the rule into the prompt. Memory is studied where knowledge is missing, not the form of a command. |
| all above 0, mean at least +5 | memory beats this hint | We keep the memory. Next question: which content helps. First candidate: a shown step that the new game also needs. |
| all above 0, mean below +5, ends at +5 or above | memory adds something, size not settled | The hint is the default. A memory that is there anyway may stay. We build none for this gain. |
| contains 0, ends at +5 or above | not settled | We report the interval and change nothing. No extra chunks. |

**Not worse than no help.** The addition that a row recommends (memory in the second row, the hint in the first and third)
is also compared with `none`. If the whole 95% interval of that difference is below 0, we do not recommend it.

**Why 5 points?** It is our choice: one more solved game in 20. The whole gain of the memory over filler was 12.7
points in two runs, and 9.7 in the game with the clearer message. Measured against that 9.7, a lead below 5 means that a sentence
gives about half of it or more for free. If the gain is smaller this time, the share is smaller too.

## Conditions

| Condition | What is added to every prompt of the game |
|---|---|
| `none` | nothing |
| `placebo` | neutral filler |
| `syntax_hint` | one sentence and two invented examples, then filler |
| `experience_memory` | two solved games with the most similar goals, as in the last study |

The sentence: *"Rule: the number after craft must be a full batch of the recipe or a multiple of it, even if you need
only one; copy names exactly, with spaces, and get one kind of raw item at a time."* The examples craft a *blick tove*
and a *wug*. No word of them is in the game's item names, and no real recipe has the same numbers. The sentence was
written from the list of common mistakes in the last study. It names no item and no recipe.

`placebo`, `syntax_hint` and `experience_memory` have the same headings, the same place in the prompt and the same length
(within 3% or 12 tokens, filler makes up the difference). Read all four prompts of a game with the `show` command.

## Games

The game is our re-implementation of TextCraft with 548 craftable items of Minecraft 1.16.5. One item is one game.

- **Tuning:** 40 items, the pilot games of the earlier studies. Only for the check of difficulty below.
- **Measured:** the other 508 items in two halves. A chunk measures 127 items of one half. Its memory comes only from the
  other half. The stored games are solved by a fixed program, as in the last study.
- **No leaks:** a stored game that lists or uses the recipe of the measured item is left out for that item. Recipes of
  *intermediate* steps may be shown. The task text lists them anyway, and they may be what makes memory useful.

Chunks 1–4 play every item once, chunks 5–8 play every item a second time with other random numbers. One chunk is 127
games × 4 conditions = **508 episodes** in one mixed order. All eight are 4,064 episodes and 1,016 pairs.

300 of the 508 items were measured in the earlier studies, where the sentence's list of mistakes comes from. The other 208
are new. The hint was never tried on any of them.

## Fixed details

- Prompts, choice of examples, answer parser and sampling (temperature 0.7, at most 2,048 tokens per answer, 50 steps) are
  those of the last study. Three things differ: the message for wrong amounts (see the top), the memory holds 254 games
  instead of 203, and it leaves out games that show the target's recipe.
- **Two models, two separate answers, never pooled.** `Qwen/Qwen3.5-9B` (BF16, thinking off) for a 24 GB card.
  `Qwen/Qwen3-4B-Instruct-2507-FP8` for a 12 GB card. Both have eight chunks. Model revisions are pinned.
- Every comparison is made inside a chunk, on one machine. So the GPU, the number of parallel episodes, the vLLM version
  and the context length (16,384 or more) may differ between chunks.
- **An answer that reaches 2,048 tokens is not a server error.** The limit is part of the agent's budget and the same in
  every condition. Such a cut-off answer stays as it is. If it holds no command, it is a wasted step. It is counted in
  `cut_off`.
- A server error, an empty answer or an answer that the server broke off is never a lost game. The episode is played again
  from the start and the failure is logged. An episode that fails five times by itself leaves its chunk incomplete.
- **Difficulty first.** The 4B model solved 61–63% of the earlier games without help. Nobody has tried the 9B model here.
  So the first person with it runs `tune`: 40 games twice, without help. Outside 15–85% no chunk is started. `run` refuses
  the 9B model without the result of `tune`.

## The one test

**Main comparison:** `experience_memory` − `syntax_hint`, mean over all 1,016 pairs. The 95% interval treats all games
that are made from the same raw materials as one group, so also the two plays of an item. There are 255 groups, the
largest has 19 items. Then the table above is read. One analysis per model, after all eight chunks.

**Control:** `syntax_hint` − `placebo`, the same kind of interval. It cannot change the decision. It says whether the hint
helps at all here.

**Cut-off answers are reported and block nothing.** `summary` and `decide` give their share per step in every condition,
and the differences. If memory and hint differ by more than 0.03 per step, in either direction, the answer gets a fixed
note: a part of the difference may come from the cut-offs, and it must not be explained by content or by the form of
commands. This is no reason to refuse an answer, because running out of tokens is part of how an agent plays. In an earlier
run the share was 0.072 with memory and 0.107 with unrelated examples.

**No answer is given** if

- a chunk is missing, incomplete, fails `check` or was run with other settings;
- `experience_memory` − `placebo` is not clearly above 0, because then there is no gain to explain;
- `none` solves less than 15% or more than 85% of the games;
- answers without an action tag that were not cut off differ by more than 0.03 per step between memory and hint.

Chunks of different models or of different versions of the runner's files are not put together at all.

**Partial results change nothing.** Nobody stops, extends or changes the study because of the first chunks. Every started
chunk is reported. With fewer than eight, the numbers are published without an answer.

**After the answer** `decide` and `summary` also sort every lost game by its most frequent mistake, and split the results
by crafting stages, by batch recipes and by whether the memory showed a step that the game needs. This describes. It
decides nothing.

## What we expect

**These numbers come from the game with the old message.** With the new one, 300 of the same items gave about 0.77 with
nothing, 0.81 with filler and 0.90 with two solved games, so the lead of memory over filler was 9.7 points. The new message
also names the batch rule, as the hint does. That may make the lead of memory over the hint smaller or larger. We keep our
guess of 0 to +4 and did not recompute the power.

Numbers from the two published runs with Qwen3-4B on the same 300 games (`python src/syntax_forecast.py`):

| | Run 1 | Run 2 |
|---|---:|---:|
| nothing | 0.61 | 0.63 |
| filler | 0.67 | 0.71 |
| two solved games with *unrelated* recipes | – | 0.77 |
| two solved games with a similar goal | 0.82 | 0.81 |

| If this is true | memory − hint | hint − filler |
|---|---:|---:|
| examples only teach the form of commands, and the hint does it as well | 0 | +13 |
| the hint does as much as unrelated solved games | +4 | +6 |
| only real, fitting content helps | +13 | 0 |

**Our guess is between 0 and +4.** A sentence says the batch rule directly, and the examples never do. Memory should keep
a lead where it shows a needed intermediate step, which it does for 248 of the 508 items.

**The smallest case.** With filler, the agent asked 42 times for 1 *stone brick slab* from 3 stone bricks. The recipe makes
6. In one published run the two examples ended this, in the other they did not. The sentence names the rule, so the hint
should solve this game more often than the filler. With the new message, filler won both continuations of this game (none
with the old one), so here the message alone may already be enough.

**The closest case where it should fail.** For *bricks*, memory shows games with a similar name, and the agent then went for
*stone bricks*. The mistake is the choice of the recipe, not the form of the command. We expect no gain from the hint there.

## Power

The published runs give a standard error of **1.6 points** for eight chunks, so the interval is about ±3.2 points. The
error is scaled from 300 to 508 items and grouped by raw materials. Chance of each answer:

| True lead of memory | hint is enough | adds something, size open | beats this hint | not settled |
|---:|---:|---:|---:|---:|
| 0 | 0.86 | 0.02 | 0 | 0.12 |
| +2 | 0.44 | 0.19 | 0.03 | 0.33 |
| +4 | 0.09 | 0.41 | 0.27 | 0.23 |
| +5 | 0.02 | 0.36 | 0.50 | 0.12 |
| +6 | 0 | 0.22 | 0.73 | 0.04 |
| +8 | 0 | 0.03 | 0.97 | 0 |

**The weak spot is a true lead of +2 to +4 points**, which is inside our own guess. There the answer can come out either
way. Both middle rows lead to the same default, the hint, so the decision still holds. If the error is 1.5 times as large,
a true 0 is recognised only about half the time (0.52). For the 9B model the error is not known.

With four chunks the interval would be about ±4 points or more, and a true 0 would often stay unsettled. So each model
needs all eight.

## Time

The last study took 57 seconds per episode on one RTX 3060 (1,200 episodes in 19 hours, 24 in parallel, server starts
included). That gives **about 8 hours per chunk** for the 4B model and 64 hours for its eight chunks. For the 9B model
on one RTX 3090 we guess 6 to 10 hours per chunk, from its speed in another game on two such cards.

## What this study cannot show

- Whether memory is useless in general. The game lists every recipe, so there is little to remember. The answer holds for
  environments where the agent has the knowledge and fails on the form of commands.
- **Why** one addition beats the other. The hint is not pure syntax: its second example also shows how to plan amounts (10
  *lorp* for 4 *mup*). It states the rule openly, while the memory only shows games. And its block ends with filler lines
  that say "no information here", which the memory block does not have. A lead of memory is a lead over this hint, not
  proof that content matters. A tie does not prove that only form matters.
- Which part of the hint works: the sentence and the examples are tested together.
- Whether the hint is better as a plain instruction. Here it stands under the heading for retrieved examples, so that the
  conditions stay comparable.
- Anything about an agent's own wins. The stored games were solved by a program.
- Other models. Each answer is for one model.
- Without a GPU we can replay every game and rebuild every memory block. We cannot recompute the answers of the model or
  the token counts.

## Considered and left out

- **The sentence alone, or the examples alone.** Useful only if the hint is enough. Then it is the next, smaller question.
- **Unrelated solved games** as a fifth condition. They were measured once (+6 points over filler). They mix form and
  planning, which is why the invented examples replace them.
- **A looser game** that accepts 1 slab instead of 6. That changes the environment, not the memory.
