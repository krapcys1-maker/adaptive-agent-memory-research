# EnterpriseOps-Gym workflow memory

The first procedure representation stopped at its coverage gate. The separately
registered second representation is in measurement.

This study asks whether a relevant procedure from a successful run on a different
database helps an agent complete a new request. The paired comparison includes
one similarly sized note from a less similar task and one run without a note.
The benchmark is evaluated by the official SQL predicates and a local SQLite replay.

## ENTOPS-MEM-1 feasibility and bank

| Phase | Planned | Scored | Successful | Recorded API usage |
|---|---:|---:|---:|---:|
| Haiku 5.5 Calendar baseline | 12 | 12 | 4 | USD 0.3384316 |
| Haiku 5.5 source workflows | 78 | 71 | 25 | USD 1.5189167 |
| Qwen3.5 9B Calendar feasibility | 12 | 5 | 1 | USD 0 |

All 88 scored final databases replayed to the same score. Five source runs failed
Anthropic's root tool-schema validation, one had a SQL-comment parsing error, and
one failed snapshot/verifier parity. Seven local Qwen episodes exceeded the chosen
16,384-token prompt context. The Qwen figure describes five scored episodes,
with seven missing. The pilot measures baseline feasibility.

The original note representation found 45 matched units across 11 starting
databases. Its fixed minimum was 80, so the first paired run did not start.
The lab registered the plan roughly 49 seconds before the pilot started, below
its 60-second threshold for strong ordering evidence. The 12 scored observations
are descriptive.

## ENTOPS-MEM-2 paired trial

The revised representation abstracts successful tool sequences into procedures.
It retains the original held-apart candidate databases and quality and spend gates.
Allocation before generation yielded 95 candidates from 13 seed snapshots across
four domains. The lab registered this protocol separately.

- [First protocol](protocol.md)
- [Second protocol](protocol-v2.md)
- [Frozen data, model and episode plan](plan.json)
- [First freeze](freeze.json) and [second freeze](freeze-v2.json)
- [Decision and discussion](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/307)

The runner and analysis are in [scripts/enterpriseops](../../../scripts/enterpriseops).
Run them with Python 3.11+ and the local requirements httpx and pyarrow. The runner
requires a four-domain map of loopback servers for the pinned images and a local
data directory with the pinned benchmark archive and the plus_10_tools Parquet
for each domain. Its offline stage exercises a clean database per configured gym.
The paid stages require a registered plan and provider approval. The operating
traces, database snapshots and credentials stay local.
