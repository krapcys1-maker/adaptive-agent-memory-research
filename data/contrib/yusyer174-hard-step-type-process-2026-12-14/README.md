# HARD-V1 follow-up: step curves, task types and process checks

**Issue:** [#343](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/343)  
**Scope:** items 2–4 only. [PR #375](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/375) covers TextCraft item 5 and the unit-level part of item 1; the HARD-V1 floor-plan-clustered intervals for all seven registered comparisons are documented separately in [PR #439](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/439).

## Reproducibility

Independent CPU-only recheck of the public
`data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv` (1,500 rows:
300 games × 5 arms). No AAMR analysis code, model/API calls, private logs or GPU.

Run from repository root:

```bash
python data/contrib/yusyer174-hard-step-type-process-2026-12-14/recheck.py
```

The standard-library script writes `output.json`, `step_limit_curves.csv`
and `task_type_breakdown.csv` beside itself. Input SHA-256:
`5e7fd0c9e738f6d797a4806130a2fa426a0e4d891141864547a92c86fdbc4dd9`.

## 2. HARD-V1 success by step limit

Success means `won_step <= limit`. Differences are paired by game:
gains = first arm succeeds and second does not; losses = reverse; ties =
both same. Intervals are percentile 95% bootstrap over 94 floor-plan scene
clusters, 3,000 replicates, seed `20261214`.

| Limit | Retrieved | Placebo | Retrieved − placebo | 95% cluster interval |
|---:|---:|---:|---:|---:|
| 10 | 175/300 (58.3%) | 104/300 (34.7%) | +23.7 pp | [+17.5, +30.4] pp |
| 20 | 224/300 (74.7%) | 184/300 (61.3%) | +13.3 pp | [+7.9, +19.0] pp |
| 30 | 249/300 (83.0%) | 212/300 (70.7%) | +12.3 pp | [+7.0, +18.0] pp |
| 50 | 269/300 (89.7%) | 241/300 (80.3%) | +9.3 pp | [+5.7, +13.5] pp |

| Limit | Retrieved | None | Retrieved − none | 95% cluster interval |
|---:|---:|---:|---:|---:|
| 10 | 175/300 (58.3%) | 123/300 (41.0%) | +17.3 pp | [+11.2, +24.2] pp |
| 20 | 224/300 (74.7%) | 193/300 (64.3%) | +10.3 pp | [+4.3, +16.2] pp |
| 30 | 249/300 (83.0%) | 216/300 (72.0%) | +11.0 pp | [+5.6, +16.4] pp |
| 50 | 269/300 (89.7%) | 249/300 (83.0%) | +6.7 pp | [+2.5, +11.0] pp |

At the registered 20-step limit this reproduces the package README. The
advantage remains positive at 50 steps, so it is not only a speed-up.
The 50-step comparison is secondary, not the registered primary endpoint.


## Cross-check against nearby analyses

The registered 20-step HARD-V1 contrasts reproduce the independent per-series HARD
rows in [#391](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/391):
- Retrieved − placebo: +13.3 pp, 57 gains / 17 losses.
- Retrieved − none: +10.3 pp, 58 gains / 27 losses.
- On the 49 heating games, placebo − none is −18.4 pp (5 / 14), retrieved − placebo
  is +24.5 pp (14 / 2), and retrieved − none is +6.1 pp (14 / 11).
No discrepancy was found in the overlapping HARD-V1 results.

The deadline analysis in [#381](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/381)
and its preprint appendix in [#378](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/378)
use the Haiku **RULE-V2** series, including a 137-game common-success subset. They are
methodologically related but are not the HARD-V1 rows analysed here. This PR adds
HARD-V1-specific deadline curves and the six-type paired breakdown rather than
repeating the RULE-V2 analysis. The four-series heating synthesis in #391 is the
pooled baseline context; this PR's heating line is only the HARD component.

## 3. Task-type paired gains/losses

The CSV includes all seven registered arm contrasts for each of the six
task types. Highlights:

| Task type | n | Retrieved − placebo (gains/losses/ties) | Difference | Placebo − none (gains/losses/ties) | Difference |
|---|---:|---:|---:|---:|---:|
| Look at object in light | 50 | 16 / 0 / 34 | +32.0 pp | 4 / 5 / 41 | −2.0 pp |
| Simple pick and place | 46 | 3 / 0 / 43 | +6.5 pp | 1 / 2 / 43 | −2.2 pp |
| Clean then place | 53 | 6 / 4 / 43 | +3.8 pp | 6 / 6 / 41 | 0.0 pp |
| Cool then place | 49 | 8 / 6 / 35 | +4.1 pp | 8 / 5 / 36 | +6.1 pp |
| Heat then place | 49 | 14 / 2 / 33 | +24.5 pp | 5 / 14 / 30 | −18.4 pp |
| Place two objects | 53 | 10 / 5 / 38 | +9.4 pp | 7 / 8 / 38 | −1.9 pp |

In 49 heating games, placebo beats none in 5, loses in 14 and ties in 30:
net −18.4 pp. This is descriptive, not a pre-registered standalone
hypothesis; no multiple-comparison correction was registered for the
six task-type slices.

## 4. Process checks and balance

Across five arms (300 episodes each): prompt-parity mismatches **0**;
truncated episodes **0**; untagged-not-truncated **0**; HTTP 429 **0**.
There was one API refusal and one empty retry, both in `retrieved_task`
(1 / 4,878 answers for the refusal). `invalid_no_action_tag` was 0 in
every arm. `sources_parity` matched 300/300 for `experience_memory`.

`invalid_actions` per API answer: experience_memory 12.27%;
mismatched_type 16.24%; none 16.53%; placebo 17.44%; retrieved_task 11.69%.
This is a descriptive behaviour counter, not the registered
`invalid_no_action_tag` format criterion.

Length matching: experience_memory and retrieved_task have exact zero
block-length difference; placebo maximum absolute difference is 0.0093
(within ±0.03). For mismatched_type, 11/300 (3.67%) exceed ±0.05; its
contract allows up to a 5% share (15/300). The maximum absolute difference
is 0.1578, so the deviations remain visible. No mismatched item overlaps
the retrieved pair.

## Limits and disclosure

Task-type slices are descriptive, have smaller n, and lack multiplicity
correction. This is one 300-game run under Claude Haiku 5.5 in HARD mode;
do not generalise to other models, prompts or environments. Raw episode
logs remain private and were not used.

AI assistance was used; the contributor has prior familiarity with AAMR.
This is an independent recomputation from public per-unit files, not a
blind review or a new model experiment.
