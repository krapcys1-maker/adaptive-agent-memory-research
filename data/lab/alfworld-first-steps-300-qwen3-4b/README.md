# First steps: are two worked examples still needed after the first five steps? (Qwen3-4B, 300 ALFWorld games)

Plan, fixed before any measured episode: [`FIRST_STEPS_PLAN.md`](../../../tools/alfworld_ladder/rule_v2/FIRST_STEPS_PLAN.md) (program
`first-steps-v1`). Code: `first_steps_agent.py` (runner `a362940e305d`, named in `card.json`) and `first_steps_analysis.py`, both unchanged.
Status: after an audit by a model of another family (see the audit notes at the end).

## Short answer

The plan's reading for this row is **"the first steps help; enough or not is open"** (logged in `result.json` as "five steps with the examples help; whether that is enough is open"). Showing the two examples in the first
five steps only, and removing them from step 6 on, gave an estimate of **−3.0 points [−9.6, +3.6]** against showing them in every step
(test 1) and raised wins within 50 steps over no memory by **+9.7 points [+2.9, +16.4]** (test 2); both intervals are 97.5%. The test 1 interval
reaches below the plan's limit of −8 points, so "enough" was not shown, and it reaches above 0, so "worse" was not shown either. The plan's action for
this row is: keep the examples in every step and report the estimate. This run neither shows that the examples are needed after step five nor that
dropping them is safe.

Qwen3-4B-Instruct-2507-FP8, the 300 RULE-V2 games of the `train` split (none of them, nor its family, is in the example bank), 50 steps, two
solved examples of the most similar goal. Round 1 is complete: every game once in each of the three conditions (900 episodes).

| Condition | Steps 1 to 5 | From step 6 | Won within 20 steps | Won within 50 steps |
|---|---|---|---:|---:|
| `none` | no examples | no examples | 76 (25.3%) | 151 (50.3%) |
| `retrieved_first5` | two examples | no examples | 130 (43.3%) | 180 (60.0%) |
| `retrieved_task` | two examples | two examples | 141 (47.0%) | 189 (63.0%) |

## The two planned tests (round 1, 300 games, games won within 50 steps)

Both share a 5% error, so each interval is 97.5%; the interval is the wider of games independent and games grouped by floor plan.

| Test | Difference | Interval | Rule of the plan | Reading |
|---|---:|---:|---|---|
| 1. first five steps − every step | **−3.0** | −9.6 to +3.6 | enough if all above −8; worse if not enough and all below 0 | **open** |
| 2. first five steps − no memory | **+9.7** | +2.9 to +16.4 | yes if above 0 | **yes** |

The run is read only if three conditions hold, and they do: every step with the examples − no memory within 20 steps is **+21.7 points
[+15.8, +27.5]** (95%), above 0; all 1,324 episodes were replayed on the CPU and all 1,324 gave the recorded result; round 1 is complete.

## Round 2: what the plan says, and what came in

The plan says that round 2 plays the two conditions with examples once more, "as far as the rented time allows", that nobody looks at wins
before the end, and that it "adds one more estimate and no verdict". It gives the reason: how far round 2 gets depends on how long the games of
round 1 took, and won games are shorter. So an incomplete round 2 is a case the plan foresees.

The machine stopped when its balance ran out. Planned: 900 episodes of round 1 and 600 of round 2, 1,500 in all. Played to the end: 900 + 424.
39 episodes of round 2 ended with a connection error in the 50 seconds in which the server went down (20 `retrieved_first5`, 19 `retrieved_task`;
`records.jsonl.errors.jsonl`), all of them infrastructure errors and none in round 1; 137 episodes never started. Round 2 holds 212 games in
each of the two conditions, 209 of them with both, in the same seeded order as round 1. Games that were still running when the server stopped tend to be long (and more often losing) ones, so the 209 paired games may lean towards shorter games, and the
censoring can differ between the conditions: the 3 episodes of `retrieved_task` that lost their partner were all won within 50 steps (2 within 20),
the 3 of `retrieved_first5` were won within 50 steps in 2 cases and within 20 in none; with all 212 episodes of each condition the difference is +3.8 at 50 steps and −6.1 at 20 steps,
against +4.3 and −5.3 on the 209 pairs. All of it is in the data and none of it changes the answer:

| First five − every step | Games | Within 20 steps (95%) | Within 50 steps (95%) |
|---|---:|---:|---:|
| round 1 (95% descriptive; test 1 above uses 97.5%) | 300 | −3.7 [−9.1, +1.8] | −3.0 [−8.7, +2.7] |
| round 2 alone | 209 | −5.3 [−11.5, +1.0]* | +4.3 [−2.8, +11.4] |
| both rounds, mean per game (round 1 alone for the 91 games without a pair) | 300 | not computed | −0.5 [−5.5, +4.5] |

\* computed from `records.jsonl` after the audit; not in `result.json` and not in `check.py`, which cover the 50-step round-2 numbers.
Over all 212 episodes of each condition in round 2, wins within 20 steps are 92 and 105, within 50 steps 139 and 131. Round 2 points the other way
at 50 steps (+4.3 over 209 games against −3.0 over all 300 in round 1) and the same way at 20. The plan did not foresee a test of the difference between the rounds, round 2 covers
an incomplete subset, and the two rounds share those 209 games, so no such test is run here. These
are descriptive estimates as the plan says, not a second verdict, and the 95% intervals are not comparable with the plan's limit of −8 points,
which belongs to the 97.5% interval of round 1.

## What the plan reports in any case (descriptive, 95%, round 1)

| Pair | 20 steps | 50 steps |
|---|---:|---:|
| first five − every step | −3.7 [−9.1, +1.8] | −3.0 [−8.7, +2.7] |
| first five − no memory | +18.0 [+12.4, +23.6] | +9.7 [+3.8, +15.6] |
| every step − no memory | +21.7 [+15.8, +27.5] | +12.7 [+5.2, +20.1] |

**Tokens and format** (round 1, per game): no memory 72,829 tokens and 36.1 steps; first five 62,454 tokens and 29.5 steps; every step 77,178
tokens and 28.1 steps. So the first-five games cost **19.1% fewer tokens than every step** (the plan hoped for up to 24%, assuming games of equal
length; the first-five games were 1.4 steps longer) and 14.2% fewer than no memory. Per won game: 104,091 (first five) against 122,504 (every step) and 144,694
(no memory), point ratios without an interval. Per step, with the examples in every step: answers without a valid `<action>` tag and not cut off
0.061 (first five 0.017, no memory 0.012), cut-off answers 0.075 (0.043, 0.042), invalid actions 0.31 (0.16, 0.14). The counts are the `tokens` of the records, prompt and
answer together; they were not split, and cost in money or time was not measured. As the plan says, cheaper in tokens is not always cheaper in money:
it depends on how the server reuses the start of a prompt and on what input and output tokens cost, and the saving can be smaller or nothing.

Added 27 December 2026: within the first five steps, where first five still sees the examples, the recorded action is "None" in 5.2% of its answers (76 of 1,475), against 0.8% with no memory (12 of 1,493) and 5.8%
with the examples in every step (86 of 1,473). Our parser writes "None" when it finds no action, cut off or not, and also when the answer itself says "None", so this is not the count of answers without a tag above. From step six on it is 6.3%, 6.1% and 15.6%. Over whole games the difference in answers without a tag between
first five and no memory (0.017 against 0.012) stays within the limit of 0.03 that our first report uses, as @utjiachenli2001 pointed out in their
[recount](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518#issuecomment-8115624178).

**By task type, games won within 50 steps** (first five / every step / no memory; 46 to 53 games each; descriptive, as the plan fixes):

| Type | Games | First five | Every step | No memory |
|---|---:|---:|---:|---:|
| cooling | 49 | 30 | 37 | 19 |
| heating | 49 | 29 | 37 | 26 |
| cleaning | 53 | 25 | 26 | 15 |
| look under a lamp | 50 | 29 | 31 | 27 |
| place an object | 46 | 44 | 40 | 42 |
| place two objects | 53 | 23 | 18 | 22 |

The plan's first rival put the loss in cooling, heating and cleaning. In round 1, in these three types together first five is behind every step by 16 of 151 games
(−10.6 points) within 50 steps and by 14 of 151 (−9.3) within 20 steps; in the other three types it is ahead by 7 of 149 (+4.7) and by 3 of 149 (+2.0). Almost all
of the 50-step deficit is in cooling and heating (−15 of 98, −15.3 points); cleaning is nearly flat there (−1 of 53) and behind within 20 steps (−5 of 53);
look under a lamp is behind by 2 of 50 (4 of 50 within 20 steps). This does **not** hold up in round 2: on the same games in round 2, first five leads in cooling
by 5 of 31 paired games within 50 steps (round 1 on those games: −6), in cleaning by 1 of 40, and trails in heating (−3 of 39) and look under a lamp (−2 of 32); over the
three types together round 2 gives +3 of 110. These are small groups, nothing was planned as a test, and the grouping of two types out of three was made
after seeing the table. The breakdown cannot tell the plan's views apart; it only shows where to look in a next run.

**Object picked up by step 5** (from the replay; once picked up, it may have been put down again; games won within the first five steps are in the
"picked up" group). Won within 50 steps, first five / every step / no memory: picked up 112 of 135 / 107 of 131 / 45 of 59; not picked up 68 of 165 /
82 of 169 / 106 of 241. Where the object had been picked up by step five the two example conditions are close (83.0% against 81.7%, +1.3 points);
where it had not, first five is 7.3 points behind (41.2% against 48.5%), which is within the noise of these groups (about ±11 points at 95%).
Descriptive only and not a planned test. Note that the two exploratory splits do not agree on where a loss would sit: this one puts all of it before the pick-up, the by-type split in round 1 puts it in cooling and heating. The split is fair between the two conditions with examples, which build the prompt in the same way until step five, and it is not fair
against no memory.

## The predictions, written before the run

| | Prediction | Where | Observed (round 1, 300 games, test 1: −3.0 [−9.6, +3.6], 97.5%) |
|---|---|---|---|
| our view: examples show where to look, which is half over by step five | −4 points | small losses everywhere | −3.0 inside the interval |
| rival 1: examples also teach the cool, heat or clean command after step five | −8 to −12 | cooling, heating and cleaning | −8 to −9.6 inside the interval, below −9.6 excluded |
| rival 2: the agent copies the style of the first steps | 0 | no loss | 0 inside the interval |

The by-type breakdown above is too small and too unstable between the rounds to decide the "where" column.

The test could not tell the three views apart; the plan said it would often stay open at −4. The run shows neither that five steps are
sufficient (losses up to −9.6 points remain compatible with the 97.5% interval) nor that keeping the examples in every step gives a certain gain.

## Checks

- **Replay:** 1,324 of 1,324 episodes reproduced from their actions without the model, one replay line per record, each naming the record
  by its SHA-256 (`records.jsonl.replay.jsonl`).
- **Independent recount** from `records.jsonl` with separate code (the same intervals to four digits): wins, both tests, all described pairs, round 2 at 50 steps.
  `check.py` repeats it and stops on a difference; a changed record makes it fail.
- **The shown examples:** in 1,024 of 1,024 episodes with examples, `memory_sources` is the frozen pair of the game
  (`rule_v2/data/relevance_blocks.csv`), none is the tested game, all are in the bank; `retrieved_first5` and `retrieved_task` have the same
  pair, the same token count of the block and the same hash of the first prompt in every game; `none` has no examples.
- **The cut shows in the answers** (indirect, round 1 only: the 900 round-1 sets of model answers are kept outside the repository (part of an archive of 104 MB for all 1,324), so this is not
  reproducible from here): the share of answers that mention the retrieved experiences or examples (a keyword search with a 8% to 9% baseline in `none`) is
  79.6% in steps 1 to 5 and 9.9% from step 6 on for `retrieved_first5`, against 80.2% and 68.4% for `retrieved_task` and 8.1% and 9.4% for `none`. The record's `memory_steps`
  equals min(steps, 5) for `retrieved_first5`, the number of steps for `retrieved_task` and 0 for `none` in 1,324 of 1,324 episodes. The prompts of step 6 on were not stored.
- **Eight episodes by hand** (3 `none`, 3 `retrieved_first5`, 2 `retrieved_task`, drawn at random from round 1; 5 won, 3 lost): replayed in the game
  engine with separate code, the first win step and the number of steps equal the record in 8 of 8, and the action of every step equals the
  `<action>` of the saved answer (a step without a valid tag is recorded as the text `None`).
- **Audit** by a model of another family: see the audit notes at the end of this file.

## What this cannot show

One model, one environment, one cut point (five), 300 games of the `train` split that the lab had used before; no `valid_unseen` game was played. The cut
point was chosen from earlier runs on these same games, not from this test. The examples come from an expert program, not from the agent's own
games. From step 6 the prompt becomes shorter at once, so a loss could come from the switch and not from the missing content; there is no filler
condition, so content and length are not separated. Round 2 is incomplete. The by-type and picked-up splits were not planned as tests.
This run stayed "open", so the plan's action is to keep the examples in every step; turning a five-step cut into advice would need a larger test
that decides, and a repeat on another model and on other games.

## Files

| File | Content |
|---|---|
| `result.json` | output of `first_steps_analysis.py report` on the files below |
| `records.jsonl` | 1,324 episodes (round 1: 900; round 2: 424): actions, metrics, memory sources, evidence line |
| `records.jsonl.replay.jsonl` | the replay of each record |
| `records.jsonl.errors.jsonl` | the 39 infrastructure errors of round 2 |
| `card.json` | the card of the run: settings, runner, hashes of the instrument, server, GPU |
| `check.py` | the recount; standard library only |

SHA-256: `records.jsonl` 0ccf9add098601d9…, `records.jsonl.replay.jsonl` 56a7ffedb57bd6b0…, `card.json` 4cde9a6c2216184a…, `result.json` c89469fa9cb65114….
Repeat the analysis: `python tools/alfworld_ladder/rule_v2/src/first_steps_analysis.py report --card card.json --records records.jsonl --replay records.jsonl.replay.jsonl`
(run from this folder); the recount alone: `python data/lab/alfworld-first-steps-300-qwen3-4b/check.py`.

## Audit notes

The text was audited in two rounds by a model of another family (Gemini), which saw the plan, `result.json`, the per-game tables, the checks above and the draft; no tools, no new measurements.
Round 1 found 1 critical, 7 important and 3 minor points; round 2 found 0 critical, 5 important and 3 minor. The authors recomputed every number the auditor
named from `records.jsonl` before changing the text, and agreed with all of them except one technical explanation about prompt caching, which they left out because it depends on the
server and was not measured. What changed because of the audit: the answer-keyword check is stated as round 1 only and indirect; the treatment of round 2 gives the plan's reason, the
20-step numbers and the possible unequal censoring; a wrong "standard errors" remark was removed; the by-type reading was widened to the plan's three types and its round-2 reversal is shown;
the picked-up split and the prediction table are marked descriptive; the token paragraph says that input and output tokens were not split and that no money was measured; the limits now name the
cut point chosen from earlier runs and the `train` split. No analysis code, plan or record was changed.
