# B07 display-gate transfer check

Status: complete, exploratory external hardware cell.

B07 provided 20 complete published pairs. One initial task family was already present in the
fit-series tables and was excluded according to the pre-replay protocol. The 19 remaining cases
span 17 floor plans. The ridge fit also excludes each scored floor-plan partition from the
three source series.

| Replay policy | Notes shown | Solved | Inserted note tokens vs always |
|---|---:|---:|---:|
| No memory | 0 | 12 | 100% fewer |
| Always memory | 19 | 14 | reference |
| Perfect goal match | 14 | 14 | 25.3% fewer |
| Mean-match ranking | 14 | 14 | 25.3% fewer |
| Cross-series ridge | 14 | 13 | 25.1% fewer |
| Uniform matched random | 14 | 13.5 expected | comparable |

Only five games belong to matching cells where different choices are possible. The exact match
rule left the recorded success unchanged against always showing memory on all 19 games. The
resulting zero-width replay interval reflects zero observed differences on this small sample.
The aggregate B07 arm counts were public before the check, and the result is exploratory.

The frozen primary screen's qualification decisions are unchanged. Reproduce from the root:

    python scripts/alfworld_memory_gate/b07_probe.py data/lab/alfworld-memory-gate-b07-v1/plan.json

[Protocol](protocol.md) · [Results](results.json) · [B07 reference cell](../../contrib/placebo-v4-B07-r1-mt8-fr0/README.md)
