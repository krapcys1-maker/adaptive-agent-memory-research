# Plan: does a walkthrough help because it is relevant, or is any walkthrough enough?

> **Correction, 15 December 2026, after the run.** The place labels in this plan came from a reader that also took the
> goal of the game ("a box in a sofa") for a start place. 185 of the 300 games had such an extra place. The label is used
> only in the analysis, never in a prompt, so no episode changes. The frozen text below keeps its original numbers. The
> corrected ones: a right place in 93, 138 and 184 games (instead of 110, 163 and 198); the split is 184 and 116 games
> (instead of 198 and 102); the four cells hold 163, 21, 96 and 20 games (instead of 175, 23, 84 and 18). On RULE-V2,
> `retrieved_task` beats `type_rule` by 40 (4B) and 39 (9B) games with a right place, and by 7 and 2 elsewhere. In V6,
> steps minus plan is +0.196 [+0.112, +0.279] and −0.086 [−0.156, −0.016]. The invented case of the plan review, where only the object in heating games counts, no longer passes the rule; the same
> case in cooling games does, so the warning stays. In the pan example below, the pans start only on a
> stove burner, not on a table. Found by the audit of the first result.

**Status:** plan and code, written on 14 December 2026, before any measured episode.
The result on Qwen3-4B (14–15 December) is in [RELEVANCE-4B](../../../data/lab/alfworld-relevance-v1/README.md).
Two technical trials on the same day played the first two games of the random order in all four arms, to test the server,
an interruption, resuming and the replay. Their 12 episodes are not part of the data; the full run plays these games
again. Wins were looked at in the first trial only (2 `placebo` and 2 `random_other_type` episodes, none won).

Both random controls come from @Yusyer174: the whole-bank control (#332) and the same-type control (#373). Nobody has
measured them. @2018cx found the two flaws of the V6 runner that this run handles (#240, #241). The place table comes
from @kangtegong's work on #357.

## The question and the decision

Two expert walkthroughs of similar goals raise the share of games Qwen3-4B wins within 20 steps from 0.24 to 0.47.
Which part of that gain needs a *relevant* walkthrough?

The run answers two questions, and they are kept apart:

- **The decision.** Is it worth improving how walkthroughs are chosen by goal similarity, for this model and a limit
  of 20 steps? Comparison 1 below decides.
- **The explanation.** Why do retrieved walkthroughs help more, if they do? This run can only show whether the results
  agree with our explanation. The cause is tested by #357.

**Our explanation: the example tells the agent where to look.** A retrieved walkthrough is usually about the same
object and often shows the kind of place where that object lies.
**The simple rival: command syntax and the general plan of the task type are enough.** Then a random walkthrough of the
same type does as well as a retrieved one.

## Why the data we have cannot answer it

- **RULE-V2 on Qwen3-4B and Qwen3.5-9B.** If a shown walkthrough found its object in a kind of place that also holds
  the tested game's object (198 of 300 games), `retrieved_task` beats `type_rule` by 42 games (4B) and 37 games (9B).
  In the other 102 games it leads by 5 and 4. But rule and walkthrough differ in much more than the place, and games
  with a good place hint may simply be other games.
- **V6, same model, same 300 games.** `retrieved_steps` and `retrieved_plan` render the same two walkthroughs, with
  and without places and numbers. Steps minus plan is +0.167 [+0.085, +0.247] in those 198 games and −0.069 [−0.144,
  +0.007] in the other 102. This supports our explanation, but both arms use *retrieved* walkthroughs, the rendering
  changes too, and the split was made after the run.
- **V5B, same model.** Walkthroughs of the *wrong* type added +0.040 [−0.011, +0.091] over filler within 20 steps.
  They were picked to be the least similar ones, so this is no random example, and there was no same-type arm.
- **REP-T20, Claude Haiku 5.5.** Same-type walkthroughs whose goals had another object and another destination did as
  well as retrieved ones (0.723 and 0.727). This speaks *against* our explanation. It is another model with another
  prompt and a strong baseline (0.62 without memory).
- **HARD, Claude Haiku 5.5.** Walkthroughs of the wrong type gained +0.083 [+0.017, +0.150] over filler. So for that
  model even an unrelated example may help.

Whether retrieval beats a random example of the same type is the open question of #167.

## The smallest case and its nearest counterexample

Both are from the earlier Qwen3-4B run. They illustrate the idea and prove nothing.

- **Case.** "Put a cool pan in the dining table", room 21; pans lie on a stove burner and the dining table. Both
  retrieved walkthroughs took a pan from a stove burner. The agent goes to stove burner 1 first and wins; with the
  rule it opens cabinets and loses. The random same-type pair (lettuce, cup) took its objects from a sink. Our
  explanation expects it to lose, the rival expects it to win.
- **Nearest counterexample.** "Put a clean mug in the coffee machine", room 30; mugs are in the coffee machine, on a
  counter and in the microwave. Both retrieved walkthroughs are about the same goal, but found the mug in a cabinet
  and on a dining table. The agent opens cabinet after cabinet and loses; with the rule it wins. A goal can match
  perfectly while the place hint is wrong. So similarity of the goal and the right place must be counted separately.

## Design

Model, prompt and games are those of the earlier run: `Qwen/Qwen3-4B-Instruct-2507-FP8` (revision `8591804…`), vLLM
0.33.0, `--prompt v6`, the 300 RULE-V2 games. **An episode ends after 20 steps.** Main measure: won within 20 steps.
Four arms, 1,200 episodes, one sample each:

| Arm | What is shown |
|---|---|
| `placebo` | neutral filler |
| `random_other_type` | 2 random walkthroughs of the other five task types |
| `random_same_type` | 2 random walkthroughs of the game's task type |
| `retrieved_task` | the 2 walkthroughs with the most similar goals |

All four arms of a game are played next to each other, in random order, and the games are in random order. Nothing is
compared with an earlier run except for the repeat check below.

**What the 20-step limit costs.** The result holds for a short budget only. In RULE-V2 the lead of `retrieved_task`
over `placebo` falls from +23 points within 20 steps to +12 points within 50, because 79 `placebo` games and only 45
`retrieved_task` games are won between step 21 and 50. So much of the gain is speed: many games lost here would be won
later. This run cannot say how many. 50 steps are "not measured", and the report says so. The limit halves the work
(49% fewer steps in these two arms of RULE-V2). A 50-step run is a possible next task for a larger card.

**Where the pairs come from.** The two samplers are used unchanged: 400 seeded pairs, the 8 closest in length measured
in tokens, the closest one shown. They never get the tested game, its family, or the two retrieved walkthroughs of that
game. All pairs were drawn before the run and are in [`data/relevance_blocks.csv`](data/relevance_blocks.csv); the
runner shows these pairs and no others.

**Change to the second control.** On the whole bank, the length match favours walkthroughs of the game's own type,
because length depends on the type: 166 of 300 games would show at least one same-type walkthrough, and 49 would show
two. "Any example" would then partly be "an example of the right type", and both comparisons with this arm would be
blurred. So the same sampler gets the bank without the game's own type. `random_bank` itself stays available as an
option (`--arms`), and its pairs are in the table.

**Length.** The shown pairs are real walkthroughs and are not padded. 34 same-type and 26 other-type blocks (57 games)
are more than 3% off the length of the retrieved block, mostly two-object games. These games stay in; an analysis
without them is fixed below.

**What each arm shows, known before the run** (games out of 300):

| | `random_other_type` | `random_same_type` | `retrieved_task` |
|---|---:|---:|---:|
| at least one walkthrough names a kind of place that holds the object | 110 | 163 | 198 |
| at least one is about the same object | 12 | 50 | 259 |
| at least one has the same object and destination | 3 | 23 | 198 |

A random pair can name a right kind of place by chance, because counters and tables hold many things. In 67 games no
walkthrough in the bank has the game's object and destination together.

## Comparisons

1. `retrieved_task` − `random_same_type`: relevance beyond the task type.
2. `random_same_type` − `random_other_type`: the task type.
3. `random_other_type` − `placebo`: examples of other task types against neutral filler. They show the command syntax,
   but also a plan that is wrong for the task. If this comparison shows nothing, syntax may still help and the wrong
   plan hurt.

On games with a record in every arm they add up exactly to `retrieved_task` − `placebo`, and the report splits the
gain on those games. Each gets a paired Newcombe interval and an interval clustered by floor plan, both widened for
three comparisons (Bonferroni). The wider limit on each side counts. Exact McNemar tests with Holm's correction are
reported too. Readings: *positive* or *negative* if the interval excludes 0, otherwise *open*, together with the
differences the interval excludes. There is no verdict "equal".

**The practical answer** comes from the interval of comparison 1:

- *advantage* if the whole interval is above 0;
- *tuning not worth it* if its upper limit is below +0.10. A smaller advantage may exist, but less than half of the
  whole gain is then at stake;
- otherwise *open*.

The first line that fits counts, and the answer always names the advantage that is excluded.

**Two registered secondary measures for the explanation:**
- the first attempt to take the right object comes by step 5;
- the place hint test: comparison 1 in the 198 games where a retrieved walkthrough names a right kind of place, minus
  comparison 1 in the other 102.

**Place and object come together.** In the 198 games with a right place, 175 retrieved pairs also show the right
object. In the other 102 it is 84. So a model that uses only the object, and nothing about places, can pass the rule
for our explanation. The independent review of this plan built such a case on the real 300 games: all arms win the
first 96 games, and in heating games an arm also wins if its walkthrough has the right object. Comparison 1 is then
+0.093, and the place hint test +0.097. This case is now a test of the analysis. For this reason the result is never
called "confirmed", and the report shows the four cells (right or wrong place × same or other object; 175, 23, 84 and
18 games) next to the split by place.

**Also fixed now, descriptive:** all of it by task type; every arm by the place and object in *its own* walkthroughs;
every comparison in four cells (right place shown by both arms, only the first, only the second, neither); by whether
the bank has the object and destination together; object really picked up within 20 steps (the game's answer in the
replay, not the command sent) and wins given that; games won or lost by one arm only. And the main comparisons
without: the 57 games with a length gap; the 41 games where `retrieved_task` itself shows another task type; the 37
games where a shown walkthrough comes from the game's own room; games with a restarted episode. A subset without games
is reported as "cannot be computed".

## Predictions, written before the run

| | Our explanation | Rival: syntax and plan |
|---|---:|---:|
| won within 20: `placebo` / other type / same type / retrieved | 0.24 / 0.28 / 0.36 / 0.47 | 0.24 / 0.30 / 0.46 / 0.47 |
| 1. retrieved − same type | **+0.11** | **+0.01** |
| … in the 198 games with a right place | +0.16 | +0.01 |
| … in the other 102 | +0.01 | +0.01 |
| 2. same type − other type | +0.08 | +0.16 |
| 3. other type − placebo | +0.04 | +0.06 |
| right object tried by step 5: same type / retrieved | 0.28 / 0.45 | 0.43 / 0.45 |

A third, simplest view, "any example is enough", predicts about +0.21 for comparison 3 and about 0 for the other two.
The V5B result above already makes it unlikely.

**The rule for our explanation.** It uses comparison 1 and the step-5 difference between the same two arms (95%).

- *Consistent with the place explanation*: both intervals lie above 0, and the place hint test is at least +0.08. This
  last value is a point estimate with a standard error of about 0.07, so it is weak support.
- *Inconsistent*: the upper limits of both intervals are below +0.10. We predict +0.11 and +0.17.
- Otherwise *open*.

**What else would count against us:** `random_same_type` gains as much from a right place as `retrieved_task` does. Then
the place matters, but similarity of the goal is only one way to get it.

## What we do with each result

The first row that fits counts. Rows 1–5 speak only about the ways of choosing that were compared.

| Row | Result | What follows |
|---|---|---|
| 0 | The run cannot be read: `retrieved_task` − `placebo` is not positive, more than 2% of an arm is missing, a record shows another pair than the table, or the replay differs | No comparison is interpreted. Find the cause first |
| 1 | Comparison 1 negative | Unexpected. Check the instrument, then look at wrong place hints |
| 2 | 1 positive, consistent with the place explanation | Look first at the four cells of place and object: the object alone can lead here too. Next study: choose by the place where the object was found, against goal similarity. #357 tests the cause |
| 3 | 1 positive, anything else | Read the games on which the two arms differ, wins and losses, before planning anything |
| 4 | Tuning not worth it, 2 positive | Stop tuning goal similarity for this model and step limit. Candidate for the next test: one fixed pair per type. This run does not measure it: `random_same_type` shows 279 different pairs |
| 5 | Tuning not worth it, 2 not positive, 3 positive | Stop tuning goal similarity, as above. Candidate for the next test: an example with format only, no content (the idea of @2018cx in #239) |
| – | Every other combination | Report the intervals. The practical answer still holds, nothing else follows. A second sample only as a new plan |

**Together with #357.** @kangtegong keeps the retrieved walkthrough and changes only the name of the place. That
isolates the place, but only for retrieved walkthroughs. This study swaps the whole walkthrough. It shows whether
relevance is needed at all, but not which part of it. If hiding the place costs wins there and comparison 1 is
positive here, the two agree. If hiding the place costs nothing there but comparison 1 is positive here, relevance
works through something else. We add no arm with a hidden place, since that is the subject of #357.

## Power

`python src/relevance_analysis.py power --sims 4000` prints these numbers. On the same 300 games, with this model, two
runs of the *same* arm differ in 9% (`placebo`) to 20% (`retrieved_task`) of games within 20 steps. Arms with
different walkthroughs differ in 18–31%. A single game therefore proves nothing.

The simulation plays the 300 real games with their floor plans and uses the interval function of the report. Games in
one room are a little alike (clustered / plain standard error 1.1, the measured pairs have 0.8–1.15). Winning and the
early take are correlated as measured (about 0.4).

| Comparison | Games that differ (assumed) | Chance of "positive" for +0.05 / +0.08 / +0.10 / +0.12 / +0.15 |
|---|---:|---|
| 1 | 0.28 | 0.20 / 0.50 / 0.73 / 0.89 / 0.99 |
| 2 | 0.25 | 0.20 / 0.57 / 0.80 / 0.93 / 1.00 |
| 3 | 0.15 | 0.39 / 0.84 / 0.97 / 1.00 / 1.00 |

| If this is true (comparison 1 with / without a right place; step 5) | Practical answer: advantage / not worth it / open | Explanation: consistent / inconsistent / open |
|---|---|---|
| Our prediction: +0.16 / +0.01; +0.17 | 0.83 / 0.00 / 0.17 | 0.74 / 0.00 / 0.26 |
| Half of it: +0.08 / +0.005; +0.085 | 0.24 / 0.16 / 0.60 | 0.12 / 0.03 / 0.86 |
| The rival's prediction: +0.01 / +0.01; +0.02 | 0.02 / 0.62 / 0.36 | 0.00 / 0.45 / 0.55 |
| No difference: 0 / 0; 0 | 0.01 / 0.72 / 0.27 | 0.00 / 0.61 / 0.39 |
| +0.05 in all games; +0.05 | 0.20 / 0.20 / 0.60 | 0.01 / 0.11 / 0.88 |
| +0.10 in all games; +0.10 | 0.73 / 0.01 / 0.26 | 0.06 / 0.00 / 0.94 |

So 300 games find a difference of 0.10 about three times out of four, and usually miss one of 0.05. If tuning has
nothing to gain, the run says so in about 70% of cases. It would wrongly say "not worth it" in 1% of cases if the true
advantage were 0.10. If the rival is right, the explanation stays *open* in more than half of the runs, so the run is
better at the decision than at the explanation.

Results by task type (46–53 games) are far too small for conclusions.

## Can the run be trusted? Checked before reading the comparisons

- **Known effect:** `retrieved_task` − `placebo` is positive (95%).
- **Repeat:** `placebo` and `retrieved_task` are compared with the two earlier runs on these games (V6: 0.247 and
  0.467; RULE-V2: 0.240 and 0.473). A 95% interval that excludes 0 is reported as a changed setup.
- **Two action pairs in one answer.** V6 plays the last pair without a trace (#240). Here each such answer is counted,
  and separately if the pairs differ. The played action stays the last one, so the arms remain comparable with V6.
- **No answer.** V6 can go on with an empty action after a mix of empty answers and server failures (#241). Here any
  answer that is still empty after four attempts ends the episode as an error. Errors are stored apart, are never
  losses, and the job is played again. Their number is reported per arm.
- **Format:** a gap of more than 0.03 in untagged answers per step between two compared arms is reported next to the
  result. Cut-off answers are reported per arm.
- **Replay:** every action sequence is played again on a CPU and must give the same win and step. Whether the object
  was really picked up is read from this replay.
- **Same server:** `card.json` holds the vLLM version, the model revision and the SHA-256 of the weights. A resumed
  run is refused if one of them changed. The same seed still does not promise the same answer twice.

## Stopping rule

The run ends when all 1,200 episodes have a record. Nobody looks at wins before that: `status` shows only progress and
format counters, and the analysis refuses an incomplete file.

- **An error of the episode** (the server works, but the episode ends without a result): the job is played again, at
  most three times in all. Then it is given up.
- **A failure of the infrastructure** (the server is gone, a process died, the computer was switched off): counted
  apart, and it uses up none of the three tries. The same command continues the run.

An interruption hits long episodes more often than short ones, and long ones are mostly losses. Finished records are
never replaced, every start is logged, and the analysis is repeated without the games that were started more than
once.

If episodes are missing at the end, each comparison uses the games both arms have. The report also prints the
difference with every missing episode counted for and against the first arm, and splits the whole gain only on the games
with a record in every arm. More than 2% missing in an arm stops the interpretation. If the run has to be given up, the
finished part is published as incomplete. No games or samples are added after seeing a result.

## How this runner differs from the RULE-V2 runner

The rules of the game, the prompt, the model settings, the memory bank, the filler and the retrieval are the same. They
come from the RULE-V2 and V6 files, which are loaded unchanged and pinned by SHA-256. `src/relevance_agent.py` changes
only what is listed here, in private copies in memory.

| | RULE-V2 | Here |
|---|---|---|
| All four tries for an answer fail, at least one with an empty answer and one with a server error | An empty action is played, and the episode can be counted as a loss | The episode is an error without `solved`, and is played again |
| All four answers are empty | An empty action is played | The same: an error, played again |
| Several `<action>` pairs in one answer | The last one is played, nothing is recorded | The last one is played; `multi_action_answers` and `multi_action_conflicts` are in every record |
| Step limit | 50, the main measure is read at 20 | 20. The first 20 steps have the same prompt and settings; the step limit is not mentioned to the model |
| Worker processes | Live until the run ends and keep 34.7 MB per finished episode | Replaced after 20 episodes |
| Order of the episodes | Blocks sorted by task type | Games in random order, all arms of a game together in random order |
| Sampling seeds | unit prefix `rv2~` | unit prefix `rel1~`, so `placebo` and `retrieved_task` are a fresh sample |
| After an interruption | Finished episodes are skipped | The same; a half-written last line is removed, a complete one is kept; every start, attempt and error is logged |
| An episode that ends in an error | Played again by hand | Played again at most three times; failures of the server are counted apart |
| Server and weights | Written into the card | Also compared when a run is resumed |

The table's second row is a small change of outcome: a model that gives four empty answers in a row lost a step
before, and now the episode is repeated. The number of such errors is reported per arm, because dropping them could
favour one arm. `empty_retries` is recorded as before.

## Choices that limit what the run can say

- The random arms exclude the retrieved walkthroughs, and the second one excludes the game's own type.
- There is no `none` arm. In the six earlier runs with both arms (V3, V4, V5B, V6, V6-W2, RULE-V2), `none` − `placebo`
  within 20 steps was between −0.06 and +0.04. Comparison 3 is therefore "against filler", not "against nothing".
- 50 steps are not measured (see "What the 20-step limit costs").
- There is no `type_rule_bare` arm. It would make the run a quarter longer. The runner accepts it (`--arms`).

Any later change goes into this list with its date and reason. An independent review read the first version before the
run. It led to the 20-step limit, the separate practical answer, the weaker wording for the explanation, the order of
the decision table, and the repairs to resuming and reporting.

## Limits

One model, one environment, a limit of 20 steps, one sample per arm, and expert walkthroughs only. The prompt
introduces every block, filler and wrong types included, as "trajectories on similar tasks". The random pairs are
matched in length, so they are not a uniform sample. Whether a pair names a right place was not assigned at random for
`retrieved_task`; for the random arms it depends on the draw, but also on how many places hold the object.

## Run it

```bash
cd tools/alfworld_ladder/rule_v2/src
python relevance_agent.py batch --out batch.jsonl
# start the vLLM server with the model, then write the card once
python relevance_agent.py card --batch batch.jsonl --out card.json
python relevance_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python relevance_agent.py status --batch batch.jsonl --records records.jsonl
python relevance_agent.py replay --records records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python relevance_analysis.py report --records records.jsonl --replay records.jsonl.replay.jsonl
```

The same `run` command continues after an interruption. These 1,200 episodes need about 20,000 steps. At the speed of the
earlier run on one RTX 3060 (16 in parallel) that is 9 to 13 hours. In the trials the server was limited by one busy CPU
thread, so other work on the same computer can make it two to three times slower.
