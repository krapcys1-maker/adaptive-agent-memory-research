# Addendum: the registered target-clustered intervals of TEXTCRAFT-API-HAIKU-RT-SWAP-V1

Added 2026-12-13. Package: [`autolab-textcraft-api-haiku-rt-swap-v1`](../../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md).
Its published bytes are unchanged.

## What was missing

The package README prints intervals that treat units as independent. It does not print the registered binding analysis
and does not say which units share a target, so readers could not compute it.

Every unit asks for two target items, and a target is used in up to 10 units, so the units are not independent. The
program registered a bootstrap clustered by target as binding for every label (`knowledge.jsonl`, program object,
`provenance.analysis.dependence`): 2000 resamples of the targets, unit weight = product of the draw counts of its two
targets, 95% percentile interval, seed 20261208. `practical` needs a lower bound of at least 0.12 for
`retrieved_task` − `placebo`, above 0 for `retrieved_task` − `mismatched_target` and above −0.05 for
`retrieved_task` − `none`.

## The binding analysis

240 units, 51 targets, 9 or 10 units per target.

| Comparison | Difference | Registered interval, clustered by target | 95% Wald, units as independent |
|---|---:|---|---|
| `retrieved_task` − `placebo` | +0.250 | [+0.121, +0.381] | [+0.180, +0.320] |
| `retrieved_task` − `none` | +0.233 | [+0.100, +0.360] | [+0.162, +0.305] |
| `retrieved_task` − `mismatched_target` | +0.221 | [+0.100, +0.343] | [+0.153, +0.289] |
| `mismatched_target` − `placebo` | +0.029 | [−0.114, +0.171] | [−0.041, +0.100] |
| `placebo` − `none` | −0.017 | [−0.144, +0.113] | [−0.089, +0.055] |

The binding label is `practical`, the same as the automatic one, but the lower bound is only just above 0.12. With 60
other random seeds it lies between +0.116 and +0.131 and reaches 0.12 in 52 of them.

**Two readings change.** `mismatched_target` − `placebo` and `placebo` − `none` were labelled `equivalent` from intervals
that treat units as independent. Clustered by target, both intervals extend beyond the margin of ±0.12, so equivalence
is not established. H4 (`mismatched_target` equivalent to the placebo) is therefore inconclusive, not supported.

## Without the units that show a full solution

In 16 units a shown walkthrough contains the full solution of a target. The program registered that its verdict falls to
inconclusive if, without them, the lower bound against the placebo or the wrong-target walkthroughs is not above zero.
Both stay above zero (224 units):

| Comparison | Difference | Registered interval, clustered by target |
|---|---:|---|
| `retrieved_task` − `placebo` | +0.232 | [+0.110, +0.351] |
| `retrieved_task` − `none` | +0.214 | [+0.082, +0.344] |
| `retrieved_task` − `mismatched_target` | +0.192 | [+0.080, +0.301] |

On these units the label would be `positive`, not `practical`.

## Recompute it

The map from units to anonymous target ids and the script (standard library only) are part of the preprint draft in
[#342](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/342): `paper/preprint-1/data/textcraft_unit_targets.csv`
and `paper/preprint-1/scripts/textcraft_cluster.py`. The map was made from the unit file that the package pins by
SHA-256 in `knowledge.jsonl`:

`e9730a1aa274aca83f0ff8f12244efb0bc1241fb2c31e37a6a794b086e08f8fc`

That file is not public, so the step from it to the anonymous map cannot be checked from public data.

## For the results table

The generator of the main README reads these lines (comparison, difference, interval, state, direction status):

```text
Binding: `retrieved_task` − `placebo` | +0.250 | [+0.121, +0.381] | practical | open
Binding: `mismatched_target` − `placebo` | +0.029 | [−0.114, +0.171] | inconclusive | open
Binding: `placebo` − `none` | −0.017 | [−0.144, +0.113] | inconclusive | open
```
