# EnterpriseOps-Gym workflow memory

The first procedure representation stopped at its coverage gate. The separately
registered second representation has completed.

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

The primary estimate was +3.19 percentage points. The preregistered cluster interval lay inside the +/-10-point small-effect band, while the paired sensitivity interval extended above +10 points. Given the limited number of distinct databases within several domains, the trial is inconclusive about a gain of at least 10 points.

Claude Haiku 5.5 attempted 285 episodes on 95 held-apart tasks across 13 starting databases. There were 94 complete paired triples. The CPU replay rechecked all 282 scored final SQLite databases. In 24 snapshots, time-window predicates use the archived episode timestamp.

| Condition | Solved on complete triples | Missing among all attempts |
|---|---:|---:|
| No note | 39/94 | 1/95 |
| Retrieved procedure | 42/94 | 1/95 |
| Less similar procedure | 39/94 | 1/95 |

| Paired comparison | Gains / losses | Difference | Registered 95% clustered interval | Lab 95% paired interval |
|---|---:|---:|---:|---:|
| Retrieved vs less similar | 8 / 5 | +3.191 pp | [-1.562, +7.692] pp | [-4.492, +10.788] pp |
| Retrieved vs none | 9 / 6 | +3.191 pp | [-2.632, +8.642] pp | [-5.024, +11.313] pp |
| Less similar vs none | 7 / 7 | +0.000 pp | [-3.191, +2.913] pp | [-7.943, +7.943] pp |

| Instrument diagnostic | No note | Retrieved | Less similar |
|---|---:|---:|---:|
| Failed tool calls | 32 | 35 | 37 |
| Format errors | 1 | 0 | 0 |
| Truncated observations | 3 | 4 | 3 |
| Turn-limit stops | 0 | 0 | 0 |

SQLite rejected a multi-statement verifier for one Teams task in all three arms. Its outcomes remain missing. Full scoring and the analysis follow the frozen plan. On later archival replay, time-window predicates use the recorded episode timestamp.

The independent reviewer requested evidence for the registered cluster interval. The aggregate domain and database counts are in [cluster-counts.json](cluster-counts.json). Exact enumeration with [cluster_check.py](../../../scripts/enterpriseops/cluster_check.py) gives [-1.493, +7.692] pp for the primary contrast, consistent with the preregistered Monte Carlo estimate. The lab's Newcombe method 10 interval is shown as a sensitivity analysis. The lab's default pair statistics and the registered clustered statistics have different sampling assumptions. Review #617 highlighted that all 20 Email tasks share one initial database and Drive has two initial databases. Resampling within Email therefore contributes zero between-database variance. The exact enumeration validates the implementation of the registered method. The paired interval provides a sensitivity calculation under a task-level pairing assumption.

The frozen client checks that each accepted provider response uses the exact requested Haiku model. The archives store the backend label and usage, so provider model identity cannot be read from archived response metadata.

The noted arms differed by 0.00 percentage points in format-error rate. Their mean absolute first-input token difference was 3.97. Complete triples covered 13 starting databases.
Recorded API usage was USD 9.008645 across both versions, of which USD 7.151296 was from the paired measurement. See the JSON report for recorded usage uncertainties.

The full episode ledger and the sanitized table for paired and cluster checks have separate SHA-256 digests. The notes were selected by request-text overlap from successful runs on different database snapshots. The interval clusters by starting database. These results describe the frozen public sample and the specific note-selection mechanism. Each paired task has one API sample per condition.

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
