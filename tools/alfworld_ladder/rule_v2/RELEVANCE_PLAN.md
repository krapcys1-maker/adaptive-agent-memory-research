# Plan: does a walkthrough help because it is relevant, or is any walkthrough enough?

**Status:** plan and code, written on 14 December 2026, before any measured episode. No result yet.
A technical trial on the same day started 8 episodes of two games with a 20-step limit. It was cut off after 4
(2 `placebo`, 2 `random_other_type`, none won). They are not part of the data; the full run plays these games again.

Both random controls come from @Yusyer174: the whole-bank control (#332) and the same-type control (#373). Nobody has
measured them. @2018cx found the two flaws of the V6 runner that this run handles (#240, #241). The place table comes
from @kangtegong's work on #357.

## The question and the decision

Two expert walkthroughs of similar goals raise the share of games Qwen3-4B wins within 20 steps from 0.24 to 0.47.
Which part of that gain needs a *relevant* walkthrough?

The decision: should work on ALFWorld memory go into choosing better walkthroughs, or is one fixed example per task
type (or one fixed example for everything) as good? The second would be cheaper and needs no retrieval.

**Our explanation: the example tells the agent where to look.** A retrieved walkthrough is usually about the same
object and often shows the kind of place where that object lies.
**The simple rival: command syntax and the general plan of the task type are enough.** Then a random walkthrough of the
same type does as well as a retrieved one.

## Why the data we have cannot answer it

- **RULE-V2 on Qwen3-4B and Qwen3.5-9B.** If a shown walkthrough found its object in a kind of place that also holds the
  tested game's object (198 of 300 games), `retrieved_task` beats `type_rule` by 42 games (4B) and 37 games (9B). In the
  other 102 games it leads by 5 and 4. But rule and walkthrough differ in much more than the place, and games with a good
  place hint may simply be other games.
- **V6, same model, same 300 games.** `retrieved_steps` and `retrieved_plan` render the same two walkthroughs, with and
  without places and numbers. Steps minus plan is +0.167 [+0.085, +0.247] in those 198 games and −0.069
  [−0.144, +0.007] in the other 102. This supports our explanation, but both arms use *retrieved* walkthroughs, the
  rendering changes too, and the split was made after the run.
- **V5B, same model.** Walkthroughs of the *wrong* type added +0.040 [−0.011, +0.091] over filler within 20 steps. They
  were picked to be the least similar ones, so this is no random example, and there was no same-type arm.
- **REP-T20, Claude Haiku 5.5.** Same-type walkthroughs whose goals had another object and another destination did as well
  as retrieved ones (0.723 and 0.727). This speaks *against* our explanation. It is another model with another prompt and
  a strong baseline (0.62 without memory).
- **HARD, Claude Haiku 5.5.** Walkthroughs of the wrong type gained +0.083 [+0.017, +0.150] over filler. So for that model
  even an unrelated example may help.

Whether retrieval beats a random example of the same type is the open question of #167.

## The smallest case and its nearest counterexample

Both are from the earlier Qwen3-4B run. They illustrate the idea and prove nothing.

- **Case.** "Put a cool pan in the dining table", room 21; pans lie on a stove burner and the dining table. Both retrieved
  walkthroughs took a pan from a stove burner. The agent goes to stove burner 1 first and wins; with the rule it
  opens cabinets and loses. The random same-type pair (lettuce, cup) took its objects from a sink. Our explanation expects
  it to lose, the rival expects it to win.
- **Nearest counterexample.** "Put a clean mug in the coffee machine", room 30; mugs are in the coffee machine, on a counter
  and in the microwave. Both retrieved walkthroughs are about the same goal, but found the mug in a cabinet and on a
  dining table. The agent opens cabinet after cabinet and loses; with the rule it wins. A goal can match perfectly while
  the place hint is wrong. So similarity of the goal and the right place must be counted separately.

## Design

Model, prompt and games are those of the earlier run: `Qwen/Qwen3-4B-Instruct-2507-FP8` (revision `8591804…`), vLLM
0.33.0, `--prompt v6`, the 300 RULE-V2 games, at most 50 steps. Main measure: won within 20 steps. Four arms, 1,200
episodes, one sample each:

| Arm | What is shown |
|---|---|
| `placebo` | neutral filler |
| `random_other_type` | 2 random walkthroughs of the other five task types |
| `random_same_type` | 2 random walkthroughs of the game's task type |
| `retrieved_task` | the 2 walkthroughs with the most similar goals |

All four arms of a game are played next to each other, in random order, and the games are in random order. Nothing is
compared with an earlier run except for the repeat check below.

**Where the pairs come from.** The two samplers are used unchanged: 400 seeded pairs, the 8 closest in length measured
in tokens, the closest one shown. They never get the tested game, its family, or the two retrieved walkthroughs of that
game. All pairs were drawn before the run and are in [`data/relevance_blocks.csv`](data/relevance_blocks.csv); the
runner shows these pairs and no others.

**Change to the second control.** On the whole bank, the length match favours walkthroughs of the game's own type,
because length depends on the type: 166 of 300 games would show at least one same-type walkthrough, and 49 would show
two. "Any example" would then partly be "an example of the right type", and both comparisons with this arm would be
blurred. So the same sampler gets the bank without the game's own type. `random_bank` itself stays available as an
option (`--arms`), and its pairs are in the table.

**Length.** The shown pairs are real walkthroughs and are not padded. 34 same-type and 26 other-type blocks (57 games) are more
than 3% off the length of the retrieved block, mostly two-object games. These games stay in; an analysis without them is
fixed below.

**What each arm shows, known before the run** (games out of 300):

| | `random_other_type` | `random_same_type` | `retrieved_task` |
|---|---:|---:|---:|
| at least one walkthrough names a kind of place that holds the object | 110 | 163 | 198 |
| at least one is about the same object | 12 | 50 | 259 |
| at least one has the same object and destination | 3 | 23 | 198 |

A random pair can name a right kind of place by chance, because counters and tables hold many things. In 67 games no walkthrough
in the bank has the game's object and destination together.

## Comparisons

1. `retrieved_task` − `random_same_type`: relevance beyond the task type.
2. `random_same_type` − `random_other_type`: the task type.
3. `random_other_type` − `placebo`: any example, for syntax and format.

They add up exactly to `retrieved_task` − `placebo`. Each gets a paired Newcombe interval and an interval clustered by
floor plan, both widened for three comparisons (Bonferroni). The wider limit on each side counts. Exact McNemar tests
with Holm's correction are reported too. Readings: *positive* or *negative* if the interval excludes 0, *equivalent* if it
includes 0 and lies within ±0.12, otherwise *inconclusive*. "Equivalent" here still allows a difference of up to 0.12, half of the whole gain.

**Two registered secondary measures for the explanation:**
- the first attempt to take the right object comes by step 5;
- the place hint test: comparison 1 in the 198 games where a retrieved walkthrough names a right kind of place, minus
  comparison 1 in the other 102.

**Also fixed now, descriptive:** all of it by task type; every arm by the hint in *its own* walkthroughs; every
comparison in four cells (right place shown by both arms, only the first, only the second, neither); by whether the
bank has the object and destination together; 50 steps; object picked up within 20 steps and wins given that; games won or lost by one
arm only. And the main comparisons without: the 57 games with a length gap; the 41 games where `retrieved_task` itself
shows another task type; the 37 games where a shown walkthrough comes from the game's own room; games with a restarted
episode.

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

**The rule for our explanation.** *Supported* if comparison 1 is positive, the step-5 difference between the same two arms is
above 0 (95%), and the place hint test is at least +0.08. *Rejected* if comparison 1 is equivalent and the step-5
difference is at most +0.05. Otherwise *open*.

**What else would count against us:** `random_same_type` gains as much from a right place as `retrieved_task` does. Then
the place matters, but similarity of the goal is only one way to get it.

## What we do with each result

| Result | What follows |
|---|---|
| Our explanation is supported | Choose walkthroughs by where the object was found, and test that choice against goal similarity |
| 1 positive, but no sign of the place | Relevance matters for another reason. Read the games won only by `retrieved_task` before planning anything |
| 1 equivalent, 2 positive | The type is enough here. Stop tuning goal similarity for this model; test one fixed pair per type |
| 1 and 2 equivalent, 3 positive | Any example helps. Next: an example with format only, no content (the idea of @2018cx in #239) |
| 1 negative | Unexpected. Check the instrument first, then look at wrong place hints |
| 2 and 3 both positive, 1 inconclusive | Report the interval. No claim about relevance |
| All inconclusive | No claim. A second sample only as a new plan |
| `retrieved_task` − `placebo` not positive | The known effect is missing. None of the three comparisons is interpreted |

**Together with #357.** @kangtegong keeps the retrieved walkthrough and changes only the name of the place. That isolates the
place, but only for retrieved walkthroughs. This study swaps the whole walkthrough. It shows whether relevance is needed at all,
but not which part of it. If hiding the place costs wins there and comparison 1 is positive here, the two agree. If
hiding the place costs nothing there but comparison 1 is positive here, relevance works through something else. We add no arm with a
hidden place, since that is the subject of #357.

## Power

`python src/relevance_analysis.py power --sims 4000` prints these numbers. On the same 300 games, with this model, two runs of the
*same* arm differ in 9% (`placebo`) to 20% (`retrieved_task`) of games within 20 steps, and in 18–23% within 50 steps.
Arms with different walkthroughs differ in 19–30%. A single game therefore proves nothing.

| Comparison | Games that differ (assumed) | Power for +0.05 / +0.08 / +0.10 / +0.12 / +0.15 | Chance of "equivalent" if there is no difference |
|---|---:|---|---:|
| 1 | 0.28 | 0.17 / 0.51 / 0.76 / 0.92 / 0.99 | 0.80 |
| 2 | 0.25 | 0.18 / 0.57 / 0.83 / 0.96 / 1.00 | 0.86 |
| 3 | 0.15 | 0.35 / 0.85 / 0.98 / 1.00 / 1.00 | 0.99 |

So 300 games find a difference of about 0.10 four times out of five, and usually miss one of 0.05. If our predictions are
exactly right, the rule says "supported" in about 77% of simulated runs. If the rival's are, it says "rejected" in about
67% and "supported" in under 1%. If our effect is only half as large, the rule almost always says "open" (8% supported,
4% rejected). The same command simulates this; it draws wins and early takes independently, which is a simplification.
Results by task type (46–53 games) are far too small for conclusions.

## Can the run be trusted? Checked before reading the comparisons

- **Known effect:** `retrieved_task` − `placebo` is positive (95%).
- **Repeat:** `placebo` and `retrieved_task` are compared with the two earlier runs on these games (V6: 0.247 and 0.467;
  RULE-V2: 0.240 and 0.473). A 95% interval that excludes 0 is reported as a changed setup.
- **Two action pairs in one answer.** V6 plays the last pair without a trace (#240). Here each such answer is counted, and
  separately if the pairs differ. The played action stays the last one, so the arms remain comparable with V6.
- **No answer.** V6 can go on with an empty action after a mix of empty answers and server failures (#241). Here any
  answer that is still empty after four attempts ends the episode as an error. Errors are stored apart, are never
  losses, and the job is played again. Their number is reported per arm.
- **Format:** a gap of more than 0.03 in untagged answers per step between two compared arms is reported next to the
  result. Cut-off answers are reported per arm.
- **Replay:** every action sequence is played again on a CPU and must give the same win and step.

## Stopping rule

The run ends when all 1,200 episodes have a record. Nobody looks at wins before that: `status` shows only progress and
format counters, and the analysis refuses an incomplete file. An interruption changes nothing, because the same command
continues. A job that ends in an error is played again, up to three passes. If episodes are still missing then, the affected
games drop out of the comparison, the result is also given with the missing games counted for and against, and more than
2% missing in an arm stops the interpretation. If the run has to be given up, the finished part is published as incomplete. No games or samples are added
after seeing a result.

## How this runner differs from the RULE-V2 runner

The rules of the game, the prompt, the model settings, the memory bank, the filler and the retrieval are the same. They
come from the RULE-V2 and V6 files, which are loaded unchanged and pinned by SHA-256. `src/relevance_agent.py` changes
only what is listed here, in private copies in memory.

| | RULE-V2 | Here |
|---|---|---|
| All four tries for an answer fail, at least one with an empty answer and one with a server error | An empty action is played, and the episode can be counted as a loss | The episode is an error without `solved`, and is played again |
| All four answers are empty | An empty action is played | The same: an error, played again |
| Several `<action>` pairs in one answer | The last one is played, nothing is recorded | The last one is played; `multi_action_answers` and `multi_action_conflicts` are in every record |
| Worker processes | Live until the run ends and keep 34.7 MB per finished episode | Replaced after 20 episodes |
| Order of the episodes | Blocks sorted by task type | Games in random order, all arms of a game together in random order |
| Sampling seeds | unit prefix `rv2~` | unit prefix `rel1~`, so `placebo` and `retrieved_task` are a fresh sample |
| After an interruption | Finished episodes are skipped | The same, and every start, attempt and error is logged |

The second row is a small change of outcome: a model that gives four empty answers in a row lost a step before, and now the
episode is repeated. The number of such errors is reported per arm, because dropping them could favour one arm. `empty_retries`
is recorded as before.

## Choices that limit what the run can say

- The random arms exclude the retrieved walkthroughs, and the second one excludes the game's own type.
- There is no `none` arm. In the six earlier runs with both arms (V3, V4, V5B, V6, V6-W2, RULE-V2), `none` − `placebo`
  within 20 steps was between −0.06 and +0.04. Comparison 3 is therefore "against filler", not "against nothing".
- There is no `type_rule_bare` arm. It would make the run a quarter longer. The runner accepts it (`--arms`).

Any later change goes into this list with its date and reason.

## Limits

One model, one environment, one sample per arm, and expert walkthroughs only. The prompt introduces every block, filler
and wrong types included, as "trajectories on similar tasks". The random pairs are matched in length, so they are not a
uniform sample. Whether a pair names a right place was not assigned at random for `retrieved_task`; for the random arms
it depends on the draw, but also on how many places hold the object.

## Run it

```bash
cd tools/alfworld_ladder/rule_v2/src
python relevance_agent.py batch --out batch.jsonl
python relevance_agent.py run --batch batch.jsonl --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python relevance_agent.py status --batch batch.jsonl --records records.jsonl
python relevance_agent.py replay --records records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python relevance_analysis.py report --records records.jsonl --replay records.jsonl.replay.jsonl
```

On one RTX 3060 the earlier run needed about 37 hours for 1,800 episodes. By its step counts, these 1,200 need about 24.
