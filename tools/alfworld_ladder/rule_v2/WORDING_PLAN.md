# Plan: does the wording of the goal cause failures, and does memory help more there?

**Status:** plan and code, written on 22 December 2026, before any episode of this run.

## Why

ALFWorld states one and the same kind of task in two natural sentences, about equally often:

- **named action**: "clean some mug and put it in cabinet";
- **adjective**: "put a clean mug in cabinet". The agent has to infer that it must clean the mug itself.

In our earlier run the two groups of games look very different. In the 285 games of [CONFIRM_PLAN.md](CONFIRM_PLAN.md),
137 need cleaning, heating or cooling: 75 are written with the named action (225 episodes per condition), 62 with the
adjective (186 episodes). Episodes won within 50 steps:

| | Wording | No memory | Filler | Two walkthroughs |
|---|---|---:|---:|---:|
| Qwen3-4B | named, of 225 | 138 (61.3%) | 136 (60.4%) | 150 (66.7%) |
| Qwen3-4B | adjective, of 186 | 20 (10.8%) | 22 (11.8%) | 97 (52.2%) |
| Qwen3.5-9B | named, of 225 | 112 (49.8%) | 102 (45.3%) | 173 (76.9%) |
| Qwen3.5-9B | adjective, of 186 | 38 (20.4%) | 38 (20.4%) | 139 (74.7%) |

Over all 285 games the walkthroughs gave Qwen3-4B 92 more wins than no memory, and **77 of these 92** came from the 62
games with the adjective. For Qwen3.5-9B it was **101 of 183**. We counted this **after** seeing the results, and we
compared **different** games. The groups could differ in something else. Here every game is played in both wordings.

**We are not the first to ask about the wording.** Two papers already show that it matters:

- ALFWorld-Para ([arXiv 2611.07599](https://arxiv.org/abs/2611.07599)) ran 15 models, without memory, on 226 original
  instructions. By our count of its data file these are 113 games, each with both sentences. It gives no separate result
  for the two;
- [arXiv 2610.01834](https://arxiv.org/abs/2610.01834) swapped only the sentence in single decisions, not in whole
  games: the share of right decisions went from 6% to 73% in one case and from 66% to 11% in another. It has no memory
  either.

What this run adds is the **memory**: whether walkthroughs help more where the goal leaves the action unsaid, compared
with filler and with a short card of rules, on whole games.

## The claims, for each model alone

Unit: a game. Value: its share of wins within **50 steps** over the repeats.

1. Without memory, the named action wins more often than the adjective.
2. The effect of two walkthroughs is more positive under the adjective:
   (walkthroughs − no memory, adjective) − (walkthroughs − no memory, named) > 0.

The two share a 5% error, so each interval has a 97.5% level. **Confirmed**: interval above 0. **Contradicted**: below 0.
**Open**: contains 0. Models are not pooled, and what is written about one says nothing about the other.

Claim 2 can be true while the walkthroughs *harm* in both wordings, only less under the adjective. And filler could do
the same. So two more claims follow, one after the other, each at the 97.5% level, and **only if claim 2 is confirmed**:

3. Under the adjective the walkthroughs win more often than no memory.
4. (only if 3 is confirmed) The same holds against filler: walkthroughs − filler under the adjective is above 0, **and**
   so is its difference between the two wordings. Both are needed.

### What we will write

| Claim 1 | Claim 2 | Sentence |
|---|---|---|
| confirmed | confirmed | The wording changes the result: the named action wins more often. The effect of the walkthroughs is more positive under the adjective. |
| confirmed | open | The wording changes the result: the named action wins more often. Whether the walkthroughs work differently under the two wordings is not shown. |
| confirmed | contradicted | The wording changes the result: the named action wins more often. The effect of the walkthroughs is more positive under the named action, against our expectation. |
| open | confirmed | An effect of the wording without memory is not shown. The effect of the walkthroughs is more positive under the adjective. |
| open | open | An effect of the wording without memory is not shown. Whether the walkthroughs work differently under the two wordings is not shown. |
| open | contradicted | An effect of the wording without memory is not shown. The effect of the walkthroughs is more positive under the named action, against our expectation. |
| contradicted | confirmed | The wording changes the result against our expectation: the adjective wins more often. The effect of the walkthroughs is more positive under the adjective. |
| contradicted | open | The wording changes the result against our expectation: the adjective wins more often. Whether the walkthroughs work differently under the two wordings is not shown. |
| contradicted | contradicted | The wording changes the result against our expectation: the adjective wins more often. The effect of the walkthroughs is more positive under the named action, against our expectation. |

If claim 2 is confirmed, one sentence is added for claim 3:

- confirmed: "The walkthroughs save more games where the goal leaves the action unsaid."
- otherwise: "It is not shown that the walkthroughs save games under the adjective; only the difference between their effects is."

and, if claim 3 is confirmed, one for claim 4:

- confirmed: "This is due to what the walkthroughs say, not to the added text."
- otherwise: "It is not shown that this is due to what the walkthroughs say; added text may do it too."

If there is no verdict on claim 1 or 2, we write only: "No verdict: too few complete games."

The table is in the code too ([`wording_analysis.py`](src/wording_analysis.py)), and a test compares the two. The
sentences are about tasks that need cleaning, heating or cooling, this prompt and this choice of walkthroughs. If claim 1
is confirmed, our earlier results **for these tasks** are also shown separately by wording. We publish the result
whatever it is. No claim is added, dropped or reworded after the run.

**The interval.** The wider of two: games independent, and games grouped by room (37 rooms, the largest has 10 of the
137 games). It speaks about games and rooms like these, for these two models. No interval is given for fewer than 11
rooms or if all games have the same value. For each claim we also give both standard errors, the largest and smallest
value when one room is left out, and the value if every game left out had gone against the claim.

### What we expect (not part of the test, which compares with zero)

If the wording were the whole difference between the two groups of games, claim 1 would give +50.6 points (4B) and +29.3
(9B), and claim 2 +36.1 and +27.2. We expect less, because the games differ too: at least +35 and +15 for claim 1, at
least +20 and +10 for claim 2. **The rival view:** the games written with the adjective are harder for another reason.
Then both are near zero.

**What this run cannot say.** Claim 2 is a difference of differences on the scale of wins. Suppose walkthroughs save
half of all losses in both wordings: 60% becomes 80%, and 10% becomes 55%. That is +20 and +45 points, so claim 2 holds
although the help is equally strong. The results on other scales below help to judge this. None of them proves *how*
the walkthroughs help.

## What is changed

**Between the wordings: ALFWorld's one natural sentence for the other.** This is more than naming the action: the order
of the words, the length and "and put it" change too. For heating the word itself changes (heat, hot), for cleaning and
cooling it stays; the two are shown separately. The goal stands in the prompt twice from the second step on (in the
instruction and in the first observation), until the first observation leaves the window of 50 steps. The number of
tokens by which the two prompts differ is measured before the run and published.

**Nothing else.** The room, the objects, the actions and the rule for winning are the same: the game checks the state of
the object, not the words. One wording is the game's own; the other is the same task in the sentence of the other group.
Both go through the same code.

**Four conditions**, each in both wordings, eight cells per game:

| | What the prompt gets |
|---|---|
| `none` | nothing |
| `placebo` | filler of about the length of the walkthroughs |
| `type_rule` | the card of rules for this kind of task from the earlier runs, padded with filler to the same length |
| `retrieved_task` | two walkthroughs with the most similar goals, the pairs of the earlier run |

- **Filler stays in the design** because any added block changes the form of the answers of the 4B model. A comparison
  with no memory alone mixes that with what the memory says.
- **The card is an extra comparison, described only.** It is the frozen text of the earlier runs, the padded version that
  was also used on the unseen games. Nothing new was written. It spells out both sentences and the steps for them, so it
  tells the agent directly what the adjective asks for.
- Walkthroughs and card are chosen with the game's own goal line. The memory text is **the same, letter by letter,** in
  both wordings. The analysis rebuilds it from the bank and refuses any other text, also one that is wrong in the same
  way everywhere. For filler and card only the number of filler lines is taken from the record.
- A walkthrough can state the very same sentence as the goal in one wording and not in the other. A literal match may
  make the agent follow it more closely. So the claims are also shown by what the walkthroughs state:

| The goal of neither wording | The named goal only | The adjective goal only | Both |
|---:|---:|---:|---:|
| 76 | 26 | 28 | 7 |

By the sentence form of the two walkthroughs: 38 games get two with the named action, 35 two with the adjective, 60 one
of each, 4 one of these and one of another kind.

## Games, models, settings

- **Games:** all 137 clean, heat and cool games of the frozen list [`data/confirm_games.json`](data/confirm_games.json)
  (65 clean, 26 heat, 46 cool). They were played before in their own wording, and the pattern was found there. We have
  not played them in the other wording. No game of `valid_unseen` is used.
- **Models:** `Qwen/Qwen3-4B-Instruct-2507-FP8` and `Qwen/Qwen3.5-9B` (thinking off), with the revisions, server version,
  prompt and settings of [CONFIRM_PLAN.md](CONFIRM_PLAN.md).
- **Size:** 137 games × 2 wordings × 4 conditions × 3 repeats = **3,288 episodes per model**.
- **Order:** the eight cells of a game next to each other in random order, the games in random order, one repeat after
  the other. Every cell has its own sampling seeds. So a single game that is won in one wording and lost in the other
  proves nothing; only the shares count.
- **Machine:** one rented machine with **two RTX 3090**, one copy of the model on each, 40 (4B) and 32 (9B) episodes at
  once, as in the earlier run. The model, the games, the replay and the analysis all run there.

**First 4B, then 9B on the same machine. The rule for starting 9B, fixed now:** 9B is started whenever the 4B run is
technically correct, **whatever its claims say**. Technically correct means: no instrument error, every episode replays
to the same result with the planned prompts, all records fit the plan and the card, and at least 125 games are complete
in all repeats that count. A command that prints no wins decides this (`wording_analysis.py technical`). The 4B records
are not touched again; their digest is compared after the 9B run. If 4B is not technically correct, 9B waits for the
repair.

## Before the first episode: is only the goal line different?

`wording_agent.py equiv` takes 274 recorded episodes of the earlier run (each of the 137 games once without memory and
once with walkthroughs; Qwen3-4B, repeat 1; digest fixed in the code). Without a model it plays their actions side by
side in the untouched game and in both wordings. At every step the observation, the list of actions, winning, the end
and the whole prompt must be equal once the goal line is masked. The first prompt must be the one of the earlier run,
and the result too. The memory text of all four conditions must be the same in both wordings. **One difference and
nothing is started.** The run refuses to start without the result of this check from the same machine and code.

During the run the same is watched: a goal in a wrong place, another memory text or another prompt is an **instrument
error**. It stops the run at once, the run is not resumed, and there is no report. It is never counted as a failed try,
because that would quietly remove games. After a repair everything starts again.

## Chance to confirm a true difference

`wording_analysis.py power`, 1,000 simulated runs per line, with the real games and rooms. Games of one room share a
part of their difficulty, of the effect of the wording and of the help. The spread between games is an assumption; for
the help it was set to that of the earlier run (standard deviation of 0.40 to 0.44 per game).

| Case | True claim 1 | True claim 2 | Repeats | Claim 1 confirmed | Claim 2 confirmed | Both | Walkthroughs above card, adjective* |
|---|---:|---:|---:|---:|---:|---:|---:|
| no effect of the wording, walkthroughs +20 | +0 | +0 | 3 | 1% | 1% | 0% | 46% |
| +15 and +10 | +15 | +10 | 3 | 96% | 51% | 50% | 44% |
| +15 and +10 | +15 | +10 | 2 | 90% | 38% | 38% | 41% |
| +15 and +10 | +15 | +10 | 1 | 69% | 22% | 22% | 35% |
| +20 and +15 | +20 | +15 | 3 | 100% | 86% | 86% | 45% |
| +20 and +15 | +20 | +15 | 2 | 100% | 74% | 74% | 43% |
| +20 and +15 | +20 | +15 | 1 | 96% | 48% | 48% | 35% |
| the earlier gap, Qwen3.5-9B | +30 | +28 | 3 | 100% | 100% | 100% | 84% |
| the earlier gap, Qwen3-4B | +50 | +35 | 3 | 100% | 100% | 100% | 58% |
| +15 and +10, 125 games left | +15 | +10 | 3 | 96% | 45% | 44% | 42% |
| +20 and +15, 125 games left | +20 | +15 | 3 | 100% | 83% | 83% | 42% |

\* described only, 95% interval; the true difference is 10 to 15 points.

So claim 1 is safe from +15 points on. For claim 2, +15 points are found in almost 9 of 10 runs and **+10 points only in
about half**. "Open" does not mean "no difference". With no true difference, about 1 run in 100 confirms a claim by
mistake. The intervals of claims 1 and 2 hold the truth in 96 to 99% of the simulated runs. A difference of 10 points
between walkthroughs and card would be missed more often than found.

## What is reported besides the claims

As description only, at 20 and 50 steps, with 95% intervals:

- the effect of the wording in each condition; walkthroughs, card and filler against each other and against no memory, in
  each wording; and how these differences change with the wording;
- **both claims by groups of games:** own wording, the goals and sentence forms in the walkthroughs, heating against
  cleaning and cooling, without the 7 games whose object starts in two places. If an effect appears only where we changed
  the sentence, or only where we did not, the change itself is suspect;
- **the earlier gap taken apart.** The gap between the two groups of games, each in its own wording, is split evenly into
  a part of the wording and a part of the games, for wins without memory and for the gain from walkthroughs;
- **claim 2 on two other scales:** the share of losses saved, and log odds, against no memory and against filler;
- **the steps on the way,** from the replay, as a share of all episodes: object taken, action offered by the game,
  action tried, action done, object put into the goal place before and after its action. The wording may change how the
  object is looked for, so "taken" is a result and not a control;
- **form of the answers** (no action tag, cut off, several actions, invalid action, per step) and tokens, by cell;
- how much the length of filler and card differs from the walkthroughs;
- games left out, errors and given-up jobs by cell.

## Rules for running

- **Which repeats count:** every repeat with at least 133 of the 137 games complete in all eight cells (97%). There may
  be none; then there is no verdict. A game counts if it is complete in all of these repeats. Below **125** games there
  is no verdict (three repeats with 4 different games missing each leave 125).
- **Errors:** a job that failed three times is given up. Errors while the server is down use up no try. `run` is started
  again until it ends with code 0 (all played) or 7 (all played or given up).
- **No look at wins before the run is over.** The technical test (2 games, 16 episodes per model) has other sampling
  seeds and is not counted.
- **Stops** are for money, hardware or an instrument error only, never because of the results. The limits
  of money, one for 4B and one for both models, are set before the first episode, and a counter on the machine keeps
  them. 4B stopped by its limit is over if it is technically correct, and 9B follows. Any other run stopped for money or hardware can be resumed on the same
  machine. Whether it is resumed is decided before anybody reads its table.
- **Every episode is replayed** without the model: same result, really over, and every prompt rebuilt and compared. One
  difference and there is no report.
- **The digests of this plan and of the analysis are on the card of the run.** If one of them is changed later, the
  report is only made with `--changed "<reason>"`, and the reason is printed in it.

## Run it

```sh
cd tools/alfworld_ladder/rule_v2/src
export LADDER_VLLM=http://127.0.0.1:8000 LADDER_MODEL=Qwen/Qwen3-4B-Instruct-2507-FP8
export LADDER_SERVER_INFO=server.json LADDER_EQUIV=equiv.json     # server.json: written again before every start
D=$ALFWORLD_DATA/json_2.1.1
python wording_agent.py equiv --records archive.jsonl --data-root $D --tokenizer $MODEL_FOLDER/tokenizer.json --out equiv.json
python wording_agent.py batch --out batch.jsonl
python wording_agent.py card --batch batch.jsonl --out card.json --parallel 40                  # 32 for Qwen3.5-9B
python wording_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root $D --parallel 40
#   again after code 3 (restart the server first) and 6; the end is 0 or 7; 8 is an instrument error
python wording_agent.py replay --records records.jsonl --data-root $D
python wording_analysis.py technical --records records.jsonl --card card.json
python wording_analysis.py report --records records.jsonl --card card.json --json report.json
```

The recorded episodes for `equiv` hold single actions and are not published; their digest is in the code.
