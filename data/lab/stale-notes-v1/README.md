# Stale notes and verification instructions in LLM agents

**Status: published as a preprint, not peer reviewed.** A separate study by the maintainer, run outside the lab pipeline.
This page brings its results into this project, says what they mean for our questions and keeps the files needed to
recheck the numbers on a CPU.

> Teodorowski, K. (2026). *Tested, Empty, Built Anyway: Stale Notes and Verification Instructions in LLM Agents.*
> Zenodo. [doi:10.5281/zenodo.25143782](https://doi.org/10.5281/zenodo.25143782)

Code, frozen protocols, task files, the registry of hypotheses (with the negative and retracted entries) and all
aggregates: [stale-notes-llm-agents](https://github.com/krapcys1-maker/stale-notes-llm-agents). Experiment names that
start with `SCOMP-` are the identifiers used there.

## Question

An agent keeps a note of a procedure that once worked. The world has changed and the note may no longer fit. Does it help
to tell the agent to check the note before it acts?

## Task

In a synthetic workshop the agent has to craft a goal product. Several routes lead to it, and the first craft of any route
spends the only core, so a wrong first choice cannot be undone. The note is a correct command sequence for one route. It is
*valid* when that route still works and *stale* when its decisive item is gone and exactly one other route works. The agent
can test an item before it commits, at the price of one step. The agent is not told whether the note is stale.

| Version | What is added to the task |
| --- | --- |
| no help | nothing |
| generic check | "make sure every raw item your plan needs is available" |
| note + generic check | the same reminder and the stored note |
| targeted check + note | the reminder, an instruction that names the note's decisive item and says to test it first, and the note |
| symmetric check | the reminder and a list of the decisive items of all routes, without the note |

## Results

Completed tasks with ample steps. Gemma 4 12B and Qwen3.5 9B ran the standard tasks (SCOMP-NEWSTRUCT-CONFIRM-LOCAL), Claude
Haiku harder ones (SCOMP-NEWSTRUCT-CONFIRM-V2), so compare versions within a model and not models with each other.

| Version | Gemma 4 12B valid | stale | Qwen3.5 9B valid | stale | Claude Haiku valid | stale |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| no help | 87/96 | 160/192 | 80/96 | 165/192 | 67/78 | 124/156 |
| generic check | 88/96 | 172/192 | 77/96 | 171/192 | 70/78 | 140/156 |
| note + generic check | 96/96 | 81/192 | 88/96 | 149/192 | 78/78 | 37/156 |
| targeted check + note | 95/96 | 133/192 | 90/96 | 131/192 | 78/78 | 152/156 |
| symmetric check | 92/96 | 184/192 | 85/96 | 172/192 | 75/78 | 154/156 |

Registered comparisons on stale tasks at the generous step limit (C4 compares the two limits), in percentage points with
95% intervals over task families:

| Id | Comparison | Gemma 4 12B | Qwen3.5 9B | Claude Haiku |
| --- | --- | --- | --- | --- |
| C1 | Correct first choice: generic check without the note − with the stale note | +47.4 [+38.5, +56.3] support | +11.5 [+4.3, +18.8] support | +66.0 [+57.1, +74.6] support |
| C2 | Completion: targeted check + note − no help, first run | −12.5 [−20.4, −4.6] harm | −16.7 [−24.0, −9.4] harm | – |
| C2 | The same, confirmation on other families | −14.1 [−22.9, −5.3] harm | −17.7 [−26.4, −8.9] † | +17.9 [+11.9, +24.0] support |
| C3 | Completion: symmetric check − targeted check + note | +26.6 [+17.5, +35.6] support | +21.4 [+13.3, +29.4] support | +1.3 [−1.3, +3.8] reject |
| C4 | Lead of targeted check + note over the generic check: tight − generous step limit | +22.4 [+13.5, +31.1] support | +24.0 [+12.5, +35.4] support | +1.0 [−10.7, +12.8] † |
| C5 | Correct first choice: workable product named first − second | +18.8 [+10.1, +27.4] support | +64.6 [+53.4, +75.8] † | not run |

† A validity check failed (the share of episodes with malformed replies differed by more than 5 pp between
the two versions): read the number as a
description. *Reject* means that a gain of 5 pp is excluded, not that the versions are equal. An earlier Haiku run in BUDGET
and the first Haiku confirmation also failed that check and are not counted as evidence. The second Haiku confirmation
repeats the first one on the same 78 families with a larger output limit, so it repairs the measurement and is not a new
sample of tasks.

In words:

1. **A stale note did damage even next to a reminder to check.** This held for all three models (C1).
2. **Pointing at the weak spot of the note repaired the damage in Claude Haiku.** In Gemma 4 12B it repaired part of it
   (exploratory), in Qwen3.5 9B no repair was shown, and both small models still completed fewer stale tasks than with no
   help at all (C2).
3. **A tight step limit can make a harmful memory look useful.** In the small models the note with its check led the generic
   reminder when steps were scarce and fell behind it when they were not (C4). A test at one limit returns one number that
   can have either sign.
4. **Small models acted against their own test (exploratory, C6).** With the targeted check and the note, Gemma
   4 12B in 43 of 192 stale tasks tested the note's item, found it empty, wrote that it was unavailable and then built the
   route that needs it. Qwen3.5 9B did so in 38 of 191, and Claude Haiku never built that route after an empty test (0 of
   156).
5. **The order in a list moved the choice** when the instruction named the products of the other routes (C5).
6. **A larger model was not safer with a bare reminder (exploratory, tight limit only).** With the note and the generic check
   Gemma 4 31B completed 26 of 192 stale tasks, against 189 without the note (preprint, Table 3).

**How often may notes be stale?** The design fixes the share of stale notes at two thirds, so neither column says what is
better in use. Simple arithmetic on the table gives the share at which two versions complete equally many tasks. Showing
the note next to a generic reminder stops paying at about 13% stale notes for Claude Haiku, 15% for Gemma 4 12B and 50% for
Qwen3.5 9B. This is a description of these runs without an interval. It was not a registered result and is not in the
preprint.

## What is not claimed

- That stale memory harms agents in general, or that this is the first result on stale memory.
- That telling an agent to verify a note is useless. It helped Claude Haiku and repaired part of the damage in Gemma 4 12B.
- That the models understood which route needs the missing item.
- That one mechanism explains the failures. Several explanations were described and not tested against each other.
- That the results carry over beyond one synthetic task family and the models tested.

Haiku differs from the small models in size, maker and reasoning mode and ran harder tasks, so the opposite sign in C2 has no
known cause. One episode was run per task and version.

## What it means for this project

- **Our ladder does not yet separate valid from stale memory.** In V4–V6 the retrieved walkthrough comes from another game, so
  some of its steps may not fit the current one. The results here suggest that such a mix can hide a large loss under an
  average gain. Report the two cases separately. Tasks: [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357)
  (when does stale experience hurt?) and [#170](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/170)
  (polluted and stale bank entries).
- **Report a step limit that does not bind.** See the step-economy analysis in
  [#356](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/356).
- **Score the first action that cannot be undone**, beside completion.
- **"Did the agent verify its memory?" is the wrong measure.** The small models did verify. What matters is whether the next
  irreversible action agrees with what the environment has already told the agent.
- **An earlier result here points the same way.** In the [route-choice test](../state-compatibility-v2/README.md) Qwen3.5 9B
  copied a note whose route was visibly impossible in 67 of 72 cases. There the note was a complete answer, so that test
  shows copying and not a cost of memory in general.
- **A note with a generic warning is not a safe default.** [P7](../../../docs/research-map/OPEN_PROBLEMS.md) tests such a line
  on ALFWorld. The result here is a reason to run it, not an answer for ALFWorld.

Two follow-ups are written up as open problems: an objection at the moment of commitment
([P9](../../../docs/research-map/OPEN_PROBLEMS.md)) and the share of stale notes a memory can tolerate
([P10](../../../docs/research-map/OPEN_PROBLEMS.md)).

## Recheck the numbers (CPU, a few seconds)

```bash
python scripts/stale_notes/verify.py --table
```

It checks the digests of the copied files, compares every estimate, interval and count in
[`claims.json`](release/claims.json) with the result file it names, and prints the completion table and the break-even shares.
It starts from the aggregates. The raw episode records hold complete outputs of several providers' models and are not
released, so this is not a replay from the raw data. To rerun the experiments, follow
[REPRODUCE.md](https://github.com/krapcys1-maker/stale-notes-llm-agents/blob/main/REPRODUCE.md) in the source repository. Gemma 4
12B ran there on a 12 GB GPU.

| File | Content |
| --- | --- |
| [`release/claims.json`](release/claims.json) | The claims with estimates, labels, cautions and the place of each number |
| `release/results/analysis/` | The six result files that the claims name |
| `release/docs/audits/` | Counts of what the agents tested, wrote and then built |
| [`SOURCE.json`](SOURCE.json) | Source commit, licence (CC BY 4.0) and SHA-256 of every copied file |
