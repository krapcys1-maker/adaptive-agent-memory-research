# ALFWorld memory display gate CPU screen

Status: complete. Neither of the two frozen GPU-pilot criteria was met.

Issue #201 asks whether a prospective relevance signal can help decide when to show retrieved
experience. This screen replays 707 published pairs from V5B, V6 and W2 on 106 distinct floor
plans. The ridge fit excludes the scored series and floor plans. The comparison fixes display
counts within series, task type and 128-token note bands. It uses the uniform random expectation
as its reference.

| Source series | Pairs | Ridge vs matched random | Averaged note-token difference vs matched random |
|---|---:|---:|---:|
| V5B | 201 | +2.90 pp | -0.97% |
| V6 | 300 | -0.39 pp | -0.60% |
| W2 | 206 | +1.64 pp | +0.14% |
| Pooled | 707 | +1.14 pp | -0.55% |

The grouped 95% interval for the pooled primary comparison was [-0.70, +2.87] pp.
The note budgets matched within the frozen tolerance. The effect failed the all-series,
minimum-gain and grouped lower-bound criteria. Ranking by the average match alone produced
+0.43 pp pooled in the descriptive comparison.

The previously examined exact-goal rule solved 421/707, the same count as always showing a note.
It used 57.2% fewer inserted note tokens. The grouped 95% interval for its difference from
always showing a note was [-3.38, +3.65] pp. The lower bound crossed the frozen -3 pp efficiency
margin. As a follow-up, the [B07 retrospective check](../alfworld-memory-gate-b07-v1/README.md)
had 19 eligible games and 25.3% note-token savings at the same observed solve count under the
exact rule. The fitted rule lost one solve on this small external hardware cell.

An independent paired test with an 80% power target, 95% two-sided interval, equal true outcomes,
the observed discordance of 120/707 and a three-point noninferiority margin would need about
1,481 pairs under a normal approximation, before accounting for common floor plans. This is
planning sensitivity. The registered thresholds still govern the observed screen.

## Outcome

No additional GPU measurement or API inference was started. The observation worth retaining is
the potential to spend fewer inserted note tokens. Evaluating that mechanism requires an
independent cohort large enough to estimate the solve-rate loss with useful precision. The
current treatment outcomes come from already collected paired episodes with a single seed per
series. The treatment is displaying a given retrieved note. The token savings cover the inserted memory block.

## Reproduction

Run from the root with Python and NumPy. The tool verifies each public input digest.

    python scripts/alfworld_memory_gate/replay.py --plan data/lab/alfworld-memory-gate-cpu-v1/plan.json --verify data/lab/alfworld-memory-gate-cpu-v1/results.json

[Protocol](protocol.md) · [Frozen source and thresholds](plan.json) · [Detailed results](results.json) · [Issue #201](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/201)
