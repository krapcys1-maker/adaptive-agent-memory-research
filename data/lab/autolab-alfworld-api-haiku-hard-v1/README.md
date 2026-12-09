**Status:** completed

# Lab program ALFWORLD-API-HAIKU-HARD-V1

**Question (owner):** Milestone M6 (same contrast, same environment, another model family): do two retrieved expert walkthroughs (retrieved_task, V5B/V6 rule, bank disjoint by family) raise the share of ALFWorld games Claude Haiku 5.5 solves within T* = 20 steps in HARD mode (command grammar, no action list) over a token-matched placebo? Also measured: experience_memory (package 0.1.0, the same blocks as retrieved_task: product evidence on a second model, M5) and mismatched_type (2 walkthroughs of another task type, length-matched: content control). 300 V6 main games (200 of them = DS-HARD-1's games). Plan: [machine-local path omitted]/PLAN-BADAN-HAIKU-2026-12-08.md 4.1.

Domain: `command-run`
Cycles: 1; role calls: 9; units: 300.

## Results (cycle 1, n = 300 units, 5 arms)

| arm | solved |
|---|---|
| experience_memory | 0.76 |
| mismatched_type | 0.70 |
| none | 0.64 |
| placebo | 0.61 |
| retrieved_task | 0.75 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| experience_memory − placebo (primary) | +0.150 | [+0.080, +0.220] | 64 / 19 | positive |
| mismatched_type − placebo (primary) | +0.083 | [+0.017, +0.150] | 48 / 23 | positive |
| retrieved_task − placebo (primary) | +0.133 | [+0.067, +0.199] | 57 / 17 | positive |
| experience_memory-none | +0.120 | [+0.051, +0.189] | 58 / 22 | positive |
| mismatched_type-none | +0.053 | [-0.015, +0.122] | 45 / 29 | inconclusive |
| placebo-none | -0.030 | [-0.097, +0.037] | 31 / 40 | equivalent |
| retrieved_task-none | +0.103 | [+0.031, +0.176] | 58 / 27 | positive |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| retrieved_task | H1 (predicted positive) | 1 | positive | inconclusive | developmental | +0.133 | [+0.067, +0.199] | `finding:9411ce45bf147a16` |
| retrieved_task | H2 (predicted positive) | 1 | positive | inconclusive | developmental | +0.133 | [+0.067, +0.199] | `finding:1fc18a6aaa10183f` |
| mismatched_type | H3 (predicted null) | 1 | positive | refuted | developmental | +0.083 | [+0.017, +0.150] | `finding:de634bb6ea1c751a` |
| experience_memory | H4 (predicted positive) | 1 | positive | supported | developmental | +0.150 | [+0.080, +0.220] | `finding:14155c84144484a4` |

## Caveats

- Measured although the reviewers' only remaining objection was statistical power (risk of an inconclusive result).
- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | truncated | untagged_not_truncated |
|---|---|---|---|---|---|
| experience_memory | 0.000 | 0.123 | 0.000 | 0.000 | 0.000 |
| mismatched_type | 0.000 | 0.162 | 0.000 | 0.000 | 0.000 |
| none | 0.000 | 0.165 | 0.000 | 0.000 | 0.000 |
| placebo | 0.000 | 0.174 | 0.000 | 0.000 | 0.000 |
| retrieved_task | 0.000 | 0.117 | 0.000 | 0.000 | 0.000 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| experience_memory | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| experience_memory | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| experience_memory | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| mismatched_type | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| mismatched_type | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| mismatched_type | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.001] | balanced |
| retrieved_task | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | api_answers | api_attempts | api_http_429 | api_input_tokens | api_output_tokens | api_refusals | api_step0_input_tokens | api_usd | block_length_diff | content_tokens | history_length | matched_block_tokens | memory_similarity | memory_tokens | mismatched_length_diff | overlap_with_retrieved | package_excluded_items | prompt_parity_mismatch_steps | prompt_parity_steps | sources_parity | steps | t_star | tokens | top1_similarity | won_step |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| experience_memory | 15.623 | 15.623 | 0.000 | 37113.257 | 1892.187 | 0.000 | 1507.823 | 0.005 | 0.000 | 719.860 | 50.000 | 758.860 | 0.693 | 758.860 | — | — | 0.000 | 0.000 | 15.623 | 1.000 | 15.623 | 20.000 | 39005.443 | 0.771 | 12.223 |
| mismatched_type | 18.693 | 18.693 | 0.000 | 45577.747 | 2521.550 | 0.000 | 1495.663 | 0.006 | -0.005 | 714.787 | 50.000 | 758.860 | 0.000 | 753.787 | -0.005 | 0.000 | — | 0.000 | 18.693 | — | 18.693 | 20.000 | 48099.297 | 0.771 | 13.455 |
| none | 21.013 | 21.013 | 0.000 | 29833.813 | 2222.447 | 0.000 | 458.867 | 0.004 | — | — | 50.000 | — | — | 0.000 | — | — | — | 0.000 | 21.013 | — | 21.013 | 20.000 | 32056.260 | 0.771 | 15.076 |
| placebo | 21.980 | 21.980 | 0.000 | 58591.093 | 2678.457 | 0.000 | 1659.270 | 0.007 | 0.000 | 0.000 | 50.000 | 758.860 | — | 759.083 | — | — | — | 0.000 | 21.980 | — | 21.980 | 20.000 | 61269.550 | 0.771 | 15.120 |
| retrieved_task | 16.260 | 16.260 | 0.000 | 39665.287 | 2008.747 | 0.003 | 1507.823 | 0.005 | 0.000 | 719.860 | 50.000 | 758.860 | 0.693 | 758.860 | — | — | — | 0.000 | 16.257 | — | 16.257 | 20.000 | 41674.033 | 0.771 | 12.368 |

## Decisions

- `decision:258d802b7f20a510` (cycle 1): measured despite a power-only objection
- `decision:dff4e4b272c36fcd` (cycle 1): rules applied to the results
- `decision:b1223621120917f2` (cycle 1): program finished

## Status of each direction

- experience_memory: open
- mismatched_type: open
- retrieved_task: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:alfworld-api-haiku-hard-v1`, the arms `experience_memory`, `mismatched_type`, `retrieved_task` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 300 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 20 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
