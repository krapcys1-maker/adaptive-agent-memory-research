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
2. The effect of two walkthroughs is more positive under the adjective: (walkthroughs − no memory, adjective) −
   (walkthroughs − no memory, named) > 0.

The two share a 5% error, so each interval has a 97.5% level. **Confirmed**: interval above 0. **Contradicted**: below
0. **Open**: contains 0. Models are not pooled, and what is written about one says nothing about the other.

Claim 2 can be true while the walkthroughs *harm* in both wordings, only less under the adjective. And filler could do
the same. So two more claims follow, one after the other, each at the 97.5% level, and **only if claim 2 is confirmed**:

3. Under the adjective the walkthroughs win more often than no memory.
4. (only if 3 is confirmed) The same holds against filler: walkthroughs − filler under the adjective is above 0, **and**
   so is its difference between the two wordings. Both are needed.

### What we will write

| Claim 1 | Claim 2 | Sentence |
|---|---|---|
| confirmed | confirmed | The wording changes the result: the named action wins more often. In percentage points of games won, the effect of the walkthroughs is more positive under the adjective than under the named action. |
| confirmed | open | The wording changes the result: the named action wins more often. In percentage points of games won, it is not shown that the walkthroughs work differently under the two wordings. |
| confirmed | contradicted | The wording changes the result: the named action wins more often. In percentage points of games won, the effect of the walkthroughs is more positive under the named action than under the adjective, against our expectation. |
| open | confirmed | An effect of the wording without memory is not shown. In percentage points of games won, the effect of the walkthroughs is more positive under the adjective than under the named action. |
| open | open | An effect of the wording without memory is not shown. In percentage points of games won, it is not shown that the walkthroughs work differently under the two wordings. |
| open | contradicted | An effect of the wording without memory is not shown. In percentage points of games won, the effect of the walkthroughs is more positive under the named action than under the adjective, against our expectation. |
| contradicted | confirmed | The wording changes the result against our expectation: the adjective wins more often. In percentage points of games won, the effect of the walkthroughs is more positive under the adjective than under the named action. |
| contradicted | open | The wording changes the result against our expectation: the adjective wins more often. In percentage points of games won, it is not shown that the walkthroughs work differently under the two wordings. |
| contradicted | contradicted | The wording changes the result against our expectation: the adjective wins more often. In percentage points of games won, the effect of the walkthroughs is more positive under the named action than under the adjective, against our expectation. |

If claim 2 is confirmed, one sentence is added for claim 3:

- confirmed: "Under the adjective, the walkthroughs win more games than no memory."
- otherwise: "It is not shown that the walkthroughs win more games than no memory under the adjective; only the
  difference between their effects is shown."

and, if claim 3 is confirmed, one for claim 4:

- confirmed: "The walkthroughs also win more often than filler of about the same length under the adjective, and their
  lead over filler is larger there."
- otherwise: "It is not shown that they do better than filler of the same length; added text may do it too."

**Next to claim 2 there is always this sentence**, whatever the verdict, because its unit is percentage points of games
won and these depend on where a wording starts. In the earlier run Qwen3-4B already won 61% of the games with the named
action without memory, against 11% with the adjective, so for this model the walkthroughs have less room to add points
under the named action:

"Without memory <p> of the games are won under the named action and <p> under the adjective; the wording that starts
higher has less room to gain points. Of the games lost without memory, the walkthroughs save <p> (net) under the named
action and <p> (net) under the adjective."

If there is no verdict on claim 1 or 2, we write only: "No verdict on claim 1: <reason>." (or 2, or both). The reason
is one of: too few complete games; too few rooms; every game has the same value.

The table is in the code too ([`wording_analysis.py`](src/wording_analysis.py)), and a test compares the two. The
sentences are about tasks that need cleaning, heating or cooling, this prompt and this choice of walkthroughs. If claim
1 is confirmed, our earlier results **for these tasks** are also shown separately by wording. We publish the result
whatever it is. No claim is added, dropped or reworded after the run.

**The interval.** The wider of two: games independent, and games grouped by room (37 rooms, the largest has 10 of the
137 games). It speaks about games and rooms like these, for these two models. No interval is given for fewer than 11
rooms or if all games have the same value. For each claim we also give both standard errors, the largest and smallest
value when one room is left out, and the lowest and the highest value the claim could have had if the games left out
had been complete.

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
of the words, the length and "and put it" change too. For cleaning and cooling the word stays the same. **For heating it
changes, and only the named action uses the verb of the game's own command ("heat").** If heating comes out different
from cleaning and cooling, this is a possible reason. The report shows the three actions separately. The goal stands in
the prompt twice from the second step on (in the instruction and in the first observation), until the first observation
leaves the window of 50 steps. The number of tokens by which the two prompts differ is measured before the run and
published.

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
- **The card is an extra comparison, described only.** It is the frozen text of the earlier runs, the padded version
  that was also used on the unseen games. Nothing new was written. It spells out both sentences and the steps for them,
  so it tells the agent directly what the adjective asks for. How we will read it: "If the card closes the gap between
  the wordings about as far as the walkthroughs do, this speaks for the missing piece being just that step. This is a
  description, not a tested claim, and a difference that is not shown does not mean that the two are equal."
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
- **Models:** `Qwen/Qwen3-4B-Instruct-2507-FP8` and `Qwen/Qwen3.5-9B` (thinking off), with the revisions, server
  version, prompt and settings of [CONFIRM_PLAN.md](CONFIRM_PLAN.md).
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
side in the untouched game and in both wordings. At the start and after every step the whole observation, the list of
actions, winning, the end and the whole prompt must be equal once the goal line is masked. The goal may stand in its
line and nowhere else. One exception: a sentence that the agent itself wrote as its action may come back in the text.
The first prompt must be the one of the earlier run, and the result too. The memory text of all four conditions must be
the same in both wordings, and filler and card must be within 3% of the length of the walkthroughs. The digest of the
exact text for each game and condition is noted; the run and the analysis accept no other text. The tokenizer must be
the one of the server that plays. **One difference and nothing is started.** The run refuses to start without the result
of this check from the same machine and code.

During the run the same is watched: a goal in a wrong place, another memory text, another prompt, or any crash while
these are built or checked is an **instrument error**, also if the replay finds it later. It stops the run at once and
leaves a marker file; as long as that exists, the run is not resumed and there is no report. It is never counted as a
failed try, because that would quietly remove games. After a repair everything starts again. The digest of the prompts
covers the text that was sent to the server, not the tokens the server made of it.

## Chance to confirm a true difference

`wording_analysis.py power`, 1,000 simulated runs per line, with the real games and rooms. The columns with claims give
the share of runs that confirm them. Games of one room share a part of their difficulty, of the effect of the wording
and of the help. The spread between games is an assumption, set close to that of the earlier run. Filler does nothing
unless the line says so.

| Case | True claim 1 | True claim 2 | Repeats | Claim 1 | Claim 2 | Claims 2 and 3 | Claims 2, 3 and 4 | Walkthroughs above card, adjective* |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| no effect of the wording, walkthroughs +20 | +0 | +0 | 3 | 0% | 1% | 1% | 0% | 45% |
| +15 and +10 | +15 | +10 | 3 | 97% | 47% | 47% | 32% | 43% |
| +15 and +10 | +15 | +10 | 2 | 90% | 35% | 35% | 21% | 41% |
| +15 and +10 | +15 | +10 | 1 | 70% | 21% | 21% | 9% | 34% |
| +20 and +15 | +20 | +15 | 3 | 100% | 88% | 88% | 81% | 44% |
| +20 and +15 | +20 | +15 | 2 | 100% | 74% | 74% | 64% | 42% |
| +20 and +15 | +20 | +15 | 1 | 94% | 46% | 46% | 32% | 33% |
| +20 and +15, filler does half of it | +20 | +15 | 3 | 100% | 87% | 87% | 27% | 41% |
| +20 and +15, filler does all of it | +20 | +15 | 3 | 100% | 85% | 85% | 0% | 42% |
| the earlier gap, Qwen3.5-9B | +30 | +28 | 3 | 100% | 100% | 100% | 100% | 82% |
| the earlier gap, Qwen3-4B | +50 | +35 | 3 | 100% | 100% | 100% | 100% | 56% |
| +15 and +10, 125 games left | +15 | +10 | 3 | 96% | 45% | 45% | 30% | 41% |
| +20 and +15, 125 games left | +20 | +15 | 3 | 100% | 85% | 85% | 76% | 42% |

\* described only, 95% interval; the true difference is 10 to 15 points.

**The smallest true difference that 8 of 10 runs would confirm** (three repeats, all games, in whole points). Each model
starts where it started in the earlier run with the named action; for claim 2 the wording itself is taken to cost the
least that we expect below (35 points for 4B, 15 for 9B):

| | Claim 1 | Claim 2 |
|---|---:|---:|
| Qwen3-4B | 12 points | 14 points |
| Qwen3.5-9B | 12 points | 14 points |

For Qwen3.5-9B we expect at least +10 points on claim 2. **That is less than this run finds reliably**: at +10 points
claim 2 is confirmed in about half of the runs only. "Open" does not mean "no difference". Claim 4 needs more: if filler
does half of the work, claims 2, 3 and 4 are confirmed together in 27% of the runs, and if it does all of it, in 0%.
With no true difference, at most about 2 runs in 100 confirm claim 1, or claim 2, by mistake. The intervals of claims 1
and 2 hold the truth in 97 to 98% of the simulated runs. A difference of 10 points between walkthroughs and card would
be missed more often than found.

All this holds for the assumed spread. The simulation loses games at random; it does not show what happens if hard
games, or games of one condition, are lost more often.

## What is reported besides the claims

As description only, with 95% intervals that are not adjusted for their number:

- at 20 and 50 steps: the effect of the wording in each condition; walkthroughs, card and filler against each other and
  against no memory, in each wording; and how these differences change with the wording;
- **both claims by groups of games**, at 50 steps: own wording, the goals stated in the walkthroughs, both walkthroughs
  in one sentence form, heating, cleaning and cooling, without the 7 games whose object starts in two places. If an
  effect appears only where we changed the sentence, or only where we did not, the change itself is suspect;
- **the earlier gap taken apart**, at 20 and 50 steps. The gap between the two groups of games, each in its own wording,
  is split evenly into a part of the wording and a part of the games, for wins without memory and for the gain from
  walkthroughs over no memory and over filler;
- **claim 2 on two other scales**, at 20 and 50 steps: the share of losses saved (net: games won more minus games lost
  more), in each wording and as a difference, and log odds, against no memory and against filler;
- **the steps on the way**, from the replay of the whole episode, as a share of all episodes: object taken, action
  offered by the game, action tried, action done, object put into the goal place after the game had reported its action,
  or without such a report. The last two follow the game's text only: they do not prove which state the object was in.
  How many of these texts are read rightly is counted before the run on the recorded episodes and published. An interval
  is given for the effect of the wording without memory only. The wording may change how the object is looked for, so
  "taken" is a result and not a control. A game can also be won without putting anything down: in the earlier run this
  happened in 4 of the 137 games, all with a coffee machine, at the moment of the action (a cup that starts inside the
  machine seems to go on counting as being there);
- **skipped transform**, at 20 and 50 steps: the tag of section 7 of our first report, computed by the same code
  ([`failure_tags.py`](../../alfworld_cpu/failure_tags.py)). It marks an episode that is lost within the limit and in
  which the agent tried to put the object into the goal place before it tried the action, even if it did the action
  later. It reads the commands, not what the game did with them, so it is not the same as the step above. The definition
  is unchanged. The shares still differ from that section in two ways: there they are of games of all six kinds and of
  one run each, here every game needs the action and the repeats are averaged. A test repeats that section's counts for
  Qwen3-4B with this code;
- **form of the answers** (no action tag, cut off, several actions, invalid action, per step), steps and tokens by cell,
  without intervals. Tokens are those of the answers that were kept; empty answers that were asked again are not in
  them;
- how much the length of filler and card differs from the walkthroughs, over all records;
- games left out, errors and given-up jobs by cell.

## Rules for running

- **Which repeats count:** every repeat with at least 133 of the 137 games complete in all eight cells (97%). There may
  be none; then there is no verdict. A game counts if it is complete in all of these repeats. Below **125** games there
  is no verdict (three repeats with 4 different games missing each leave 125).
- **Errors:** a job that failed three times is given up. Errors while the server is down use up no try. A prompt that
  the server refuses (HTTP 400) is counted as its own kind of error and shown by the technical check. `run` is started
  again until it ends with code 0 (all played) or 7 (all played or given up).
- **Hung runs:** if no episode ends for 40 minutes, or episodes still run 15 minutes after a stop, the runner is killed.
  The cut-off episodes are neither results nor errors, use up no try, and are played again from the start with the same
  seeds.
- **No look at wins before the run is over.** The technical test (2 games, 16 episodes per model) has other sampling
  seeds and is not counted.
- **Stops** are for money, hardware or an instrument error only, never because of the results. The limits of money, one
  for 4B and one for both models, are set before the first episode, and a counter on the machine keeps them.
- **When a run is closed.** The run of a model is closed when every job is played or given up. 4B is also closed when it
  reaches its limit of money: no 4B game is played after that, but its replay and technical check may still be finished,
  and 9B follows if they are passed. Any other stopped run stays open. It is either resumed on the same machine or
  closed by a command of its own, which notes the reason, the date and the digest of the records.
- **A report is made only for a closed run.** For an open one there is the technical check, which shows no wins. Whether
  a stopped run is resumed or closed is decided before anybody sees its wins. The report of 4B is never a condition for
  starting 9B, and 9B may be approved before the 4B report exists.
- **Copies of the raw records are made during the run**, so that a broken machine does not lose them. They are not
  encrypted, so we could read them. We commit ourselves not to read or count wins in them before the run of that model
  is closed.
- **Every episode is replayed** without the model: same result, really over, and every prompt rebuilt and compared. One
  difference and there is no report.
- **The digests of this plan and of the analysis are on the card of the run.** If one of them is changed later, the
  report is only made with `--changed "<reason>"`, and the reason is printed in it.

## Run it

```sh
cd tools/alfworld_ladder/rule_v2/src
export LADDER_VLLM=http://127.0.0.1:8000 LADDER_MODEL=Qwen/Qwen3-4B-Instruct-2507-FP8
export LADDER_SERVER_INFO=server.json LADDER_EQUIV=equiv.json     # server.json: written again before every start; it also
#   names the digests of the text files in the model folder ("text_files", with tokenizer.json)
D=$ALFWORLD_DATA/json_2.1.1
python wording_agent.py equiv --records archive.jsonl --data-root $D --tokenizer $MODEL_FOLDER/tokenizer.json --out equiv.json
python wording_agent.py batch --out batch.jsonl                    # with --test: the 16 episodes of the technical test
python wording_agent.py card --batch batch.jsonl --out card.json --parallel 40                  # 32 for Qwen3.5-9B
python wording_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root $D --parallel 40
#   again after code 3 (restart the server first) and 6; the end is 0 or 7; 8 is an instrument error
python wording_agent.py replay --records records.jsonl --data-root $D
python wording_analysis.py technical --records records.jsonl --card card.json
python wording_analysis.py report --records records.jsonl --card card.json --json report.json
```

The recorded episodes for `equiv` hold single actions and are not published; their digest is in the code.
