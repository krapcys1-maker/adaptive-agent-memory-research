**Status:** completed

# Lab program ALFWORLD-API-HAIKU-REP-T20-V1B

**Question (owner):** Replication of study A (ALFWORLD-API-HAIKU-HARD-V1) on game families disjoint from A's: do two goal-similar expert walkthroughs (retrieved_task, V5B rule, V5B bank disjoint by family) raise the share of ALFWorld games Claude Haiku 5.5 solves within T* = 20 steps in HARD mode over a token-matched placebo? And the open V5B question 'procedure or entities?': type_only (2 same-type walkthroughs sharing no entity with the goal) vs entity_only (2 other-type walkthroughs with maximal entity overlap), both length-matched to retrieved_task. 300 of the 350 SELFBANK-BUILD games, 50 per type. Plan: [machine-local path omitted]/PLAN-BADAN-HAIKU-FALA2-2026-12-08.md section 2 F2-1.

Domain: `command-run`
Cycles: 1; role calls: 9; units: 300.

## Results (cycle 1, n = 300 units, 5 arms)

| arm | solved |
|---|---|
| entity_only | 0.66 |
| none | 0.62 |
| placebo | 0.59 |
| retrieved_task | 0.73 |
| type_only | 0.72 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| entity_only − placebo (primary) | +0.070 | [+0.003, +0.137] | 47 / 26 | positive |
| retrieved_task − placebo (primary) | +0.140 | [+0.067, +0.213] | 66 / 24 | positive |
| type_only − placebo (primary) | +0.137 | [+0.068, +0.205] | 60 / 19 | positive |
| entity_only-none | +0.037 | [-0.036, +0.109] | 47 / 36 | equivalent |
| placebo-none | -0.033 | [-0.101, +0.034] | 31 / 41 | equivalent |
| retrieved_task-none | +0.107 | [+0.038, +0.176] | 55 / 23 | positive |
| type_only-none | +0.103 | [+0.031, +0.176] | 58 / 27 | positive |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| retrieved_task | H1 (predicted positive) | 1 | positive | supported | developmental | +0.140 | [+0.067, +0.213] | `finding:b838a1a9376ce874` |
| entity_only | H2 (predicted positive) | 1 | positive | supported | developmental | +0.070 | [+0.003, +0.137] | `finding:8a4d9237d922ba54` |
| type_only | H3 (predicted positive) | 1 | positive | supported | developmental | +0.137 | [+0.068, +0.205] | `finding:59eef94362bf8067` |
| entity_only | H4 (predicted null) | 1 | positive | refuted | developmental | +0.070 | [+0.003, +0.137] | `finding:b7676efb4209cc57` |

## Caveats

- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | truncated | untagged_not_truncated |
|---|---|---|---|---|---|
| entity_only | 0.000 | 0.151 | 0.000 | 0.000 | 0.000 |
| none | 0.000 | 0.145 | 0.000 | 0.000 | 0.000 |
| placebo | 0.000 | 0.169 | 0.000 | 0.000 | 0.000 |
| retrieved_task | 0.000 | 0.106 | 0.000 | 0.000 | 0.000 |
| type_only | 0.000 | 0.124 | 0.000 | 0.000 | 0.000 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| entity_only | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| entity_only | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| entity_only | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.001] | balanced |
| retrieved_task | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| type_only | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| type_only | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| type_only | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | api_answers | api_attempts | api_http_429 | api_input_tokens | api_output_tokens | api_refusals | api_step0_input_tokens | api_usd | block_length_diff | content_tokens | entity_words_in_block | filler_items | goal_entity_overlap | history_length | match_pool | matched_block_tokens | memory_similarity | memory_tokens | overlap_with_retrieved | pick_rank_sum | prompt_parity_mismatch_steps | prompt_parity_steps | related_type_items | same_scene_items | same_type_items | steps | t_star | tokens | top1_similarity | won_step |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| entity_only | 16.290 | 16.290 | 0.000 | 36263.647 | 2052.237 | 0.000 | 1546.557 | 0.005 | 0.006 | 725.140 | 1.480 | 0.233 | 1.270 | 50.000 | 86.060 | 776.947 | 0.196 | 779.707 | 0.000 | 41.763 | 0.000 | 16.290 | 0.413 | 0.147 | 0.000 | 16.290 | 20.000 | 38315.883 | 0.765 | 11.473 |
| none | 16.870 | 16.870 | 0.000 | 19258.273 | 1568.307 | 0.000 | 463.543 | 0.003 | — | — | — | — | — | 50.000 | — | — | — | 0.000 | — | — | 0.000 | 16.870 | — | — | — | 16.870 | 20.000 | 20826.580 | 0.765 | 12.336 |
| placebo | 17.627 | 17.627 | 0.000 | 41964.513 | 1934.770 | 0.000 | 1693.633 | 0.005 | 0.001 | 0.000 | — | — | — | 50.000 | — | 776.947 | — | 777.390 | — | — | 0.000 | 17.627 | — | — | — | 17.627 | 20.000 | 43899.283 | 0.765 | 11.893 |
| retrieved_task | 14.053 | 14.053 | 0.000 | 31181.503 | 1563.867 | 0.003 | 1538.520 | 0.004 | 0.000 | 737.947 | — | — | — | 50.000 | — | 776.947 | 0.694 | 776.947 | — | — | 0.000 | 14.050 | — | — | — | 14.050 | 20.000 | 32745.370 | 0.765 | 9.979 |
| type_only | 14.543 | 14.543 | 0.000 | 32248.113 | 1664.347 | 0.000 | 1545.047 | 0.004 | 0.004 | 728.923 | 0.687 | 0.173 | 0.000 | 50.000 | 24.943 | 776.947 | 0.247 | 779.710 | 0.000 | 11.100 | 0.000 | 14.543 | 1.000 | 0.027 | 2.000 | 14.543 | 20.000 | 33912.460 | 0.765 | 10.759 |

## Decisions

- `decision:6bed9b86b3c57180` (cycle 1): rules applied to the results
- `decision:38926f4c0d55018b` (cycle 1): program finished

## Status of each direction

- entity_only: open
- retrieved_task: open
- type_only: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:alfworld-api-haiku-rep-t20-v1`, the arms `entity_only`, `retrieved_task`, `type_only` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 300 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 24 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
