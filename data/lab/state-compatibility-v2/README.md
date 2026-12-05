# SCOMP-2 State compatibility at route selection

**Status: completed, practical signal in a synthetic mechanism test.** On 72 paired states from 36 fresh graphs, local Qwen3.5 9B solved 72 with an executable prior procedure, 63 without a note and 3 with a procedure that required an unavailable fixture. The second version passed its frozen decision rule.

## Results

| Arm | Solved | Solve rate | Missing-fixture failures |
| --- | ---: | ---: | ---: |
| Compatible note | 72/72 | 100.00% | 0 |
| No note | 63/72 | 87.50% | 9 |
| Incompatible note | 3/72 | 4.17% | 69 |

| Paired contrast | Difference | 95% family-stratified bootstrap interval | Gains / losses |
| --- | ---: | ---: | ---: |
| Compatible − incompatible (primary) | +95.83 pp | [+91.67, +100.00] pp | 69 / 0 |
| Compatible − no note | +12.50 pp | [+4.17, +22.22] pp | 9 / 0 |
| Incompatible − no note | −83.33 pp | [−91.67, −73.61] pp | 0 / 60 |

The primary contrast was +87.50, +100 and +100 pp at 3, 5 and 7 offered routes, respectively. All 216 completed responses parsed. The 72 pairs of memory prompts matched in prompt token count within world, at 294, 374 or 454 tokens depending on route count. All model responses stopped normally and each arm generated 1,008 output tokens. The model selected the shown route in 72/72 compatible cases and 67/72 incompatible cases. The other five incompatible-note cases selected the correct route three times and another unavailable route twice.

The no-note pilot for this version solved 12/12 on separate families. [SCOMP-1](../state-compatibility-v1/) stopped at 0/12. Its task required stitching five action IDs together from shuffled action rows. Here the model picks a complete route from a visible catalog, and the simulator replays its actions. The full second-version run used 216 local requests, with another 12 for its pilot. The first pilot used 12 local requests. Local inference cost was zero in paid API charges.

## Interpretation

The crossed notes have the same goal and form, and each individual note appears in both source-compatible and swapped states. The observed selection counts show the agent followed most inapplicable notes even though the required fixtures and available inventory were visible. For the predeclared single-candidate simulation, selecting one of the two notes uniformly and showing it only when executable gives expected success of 93.75%. Showing it at random at the same 50% display rate gives 69.79%. The derived difference is +23.96 pp (95% interval [+22.92, +25.00] pp) under that candidate distribution.

The note provides a complete answer in a single-model, fully observable route-choice task. The gate can infer feasibility because the catalog and inventory expose all relevant preconditions. The policy estimate is a mixture of measured arms. Transfer to partial memory, uncertain state, and agents that can recover after a failed action remains untested. A follow-up should hold the goal and prior note fixed in an existing interactive benchmark, vary a real prerequisite, and keep the no-note control and recovery budget.

## AutoLab check

AutoLab recomputed the primary arithmetic from the 216 main episodes and matched 72 pairs, 69 gains, zero losses and +95.83 pp. Its state-level Newcombe interval [+86.88, +98.57] pp has a different sampling assumption. The table above gives the frozen family-level interval. The preregistration is recorded as `external_run:9c6ebd19d5196124` and the result as `external_run:5b072f6f85165801`. Separate scientific review #619 was queued at ingest.

## Reproduction

The [frozen protocol](protocol.md) defines the groups, paired estimands and decision rule. The [episode table](per_episode.csv) records the returned route and simulator outcome. The [machine result](result.json) stores all aggregates and the [run receipt](run-receipt.json) pins the raw ledger hashes, model digest, runtime dates and frozen program bytes.

```bash
python scripts/state_compatibility/route_choice.py verify
python scripts/state_compatibility/route_choice.py replay
```

These commands check the design witnesses, re-execute each public chosen route against its generated state and recompute the decisions without model calls.
