# Addendum: the registered target-clustered intervals of TEXTCRAFT-API-HAIKU-COMPOUND-V1B

Added 2026-12-13. Package: [`autolab-textcraft-api-haiku-compound-v1b`](../../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md).
Its published bytes are unchanged.

## What was missing

The package README prints intervals that treat units as independent. It does not print the registered binding analysis
and does not say which units share a target, so readers could not compute it.

Every unit asks for two target items, and a target is used in up to 10 units, so the units are not independent. The
program registered a bootstrap clustered by target as binding for every label (`knowledge.jsonl`, program object,
`provenance.analysis.dependence`): 2000 resamples of the targets, unit weight = product of the draw counts of its two
targets, 95% percentile interval, seed 20261208. `practical` needs a lower bound of at least 0.12 for
`experience_memory` − `placebo`, above 0 for `experience_memory` − `mismatched_target` and above −0.05 for
`experience_memory` − `none`.

## The binding analysis

300 units, 60 targets, 10 units per target.

| Comparison | Difference | Registered interval, clustered by target | 95% Wald, units as independent |
|---|---:|---|---|
| `experience_memory` − `placebo` | +0.260 | [+0.155, +0.366] | [+0.196, +0.324] |
| `experience_memory` − `none` | +0.263 | [+0.148, +0.385] | [+0.197, +0.329] |
| `experience_memory` − `mismatched_target` | +0.200 | [+0.091, +0.308] | [+0.136, +0.264] |
| `mismatched_target` − `placebo` | +0.060 | [−0.050, +0.173] | [−0.007, +0.127] |
| `placebo` − `none` | +0.003 | [−0.101, +0.103] | [−0.062, +0.068] |

The binding label is `practical`, the same as the automatic one. The intervals are wider.

## Recompute it

The map from units to anonymous target ids and the script (standard library only) are part of the preprint draft in
[#342](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/342): `paper/preprint-1/data/textcraft_unit_targets.csv`
and `paper/preprint-1/scripts/textcraft_cluster.py`. The map was made from the unit file that the package pins by
SHA-256 in `knowledge.jsonl`:

`618050ac8f5321d1600b4d34b590473a9e616e5a7481f6e2246d51f95efbe585`

That file is not public, so the step from it to the anonymous map cannot be checked from public data.

## For the results table

The generator of the main README reads these lines (comparison, difference, interval, state, direction status):

```text
Binding: `experience_memory` − `placebo` | +0.260 | [+0.155, +0.366] | practical | open
Binding: `mismatched_target` − `placebo` | +0.060 | [−0.050, +0.173] | inconclusive | open
Binding: `placebo` − `none` | +0.003 | [−0.101, +0.103] | equivalent | open
```
