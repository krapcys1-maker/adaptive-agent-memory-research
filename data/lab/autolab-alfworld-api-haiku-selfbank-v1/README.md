**Status:** completed

# Lab program ALFWORLD-API-HAIKU-SELFBANK-V1

**Question (owner):** Study C (memory from the model's own experience): do two of Claude Haiku 5.5's OWN successful trajectories (retrieved_self: the self bank built by stage 1 from Haiku's replayed successes on the 350 V6 bank games, same V6 retrieval rule k = 2, fitted and padded to the retrieved_task block length) raise the share of ALFWorld games solved within T* = 20 steps in HARD mode over a token-matched placebo, and how do they compare with two expert walkthroughs (retrieved_task)? Same games and T* as study A (ALFWORLD-API-HAIKU-HARD-V1). Plan: [machine-local path omitted]/PLAN-BADAN-HAIKU-2026-12-08.md 4.3.

Domain: `command-run`
Cycles: 1; role calls: 9; units: 300.

## Results (cycle 1, n = 300 units, 4 arms)

| arm | solved |
|---|---|
| none | 0.61 |
| placebo | 0.62 |
| retrieved_self | 0.79 |
| retrieved_task | 0.76 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| retrieved_self − placebo (primary) | +0.177 | [+0.111, +0.242] | 70 / 17 | positive |
| retrieved_task − placebo (primary) | +0.143 | [+0.079, +0.208] | 62 / 19 | positive |
| placebo-none | +0.007 | [-0.057, +0.070] | 37 / 35 | equivalent |
| retrieved_self-none | +0.183 | [+0.121, +0.245] | 67 / 12 | practical |
| retrieved_task-none | +0.150 | [+0.081, +0.219] | 68 / 23 | positive |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| retrieved_self | H1 (predicted positive) | 1 | positive | supported | developmental | +0.177 | [+0.111, +0.242] | `finding:42500f722bd28939` |
| retrieved_self | H2 (predicted null) | 1 | positive | refuted | developmental | +0.177 | [+0.111, +0.242] | `finding:75fa0f989fb7ccf8` |
| retrieved_self | H3 (predicted positive) | 1 | positive | inconclusive | developmental | +0.177 | [+0.111, +0.242] | `finding:d052cb5e4da99447` |
| retrieved_task | H4 (predicted positive) | 1 | positive | supported | developmental | +0.143 | [+0.079, +0.208] | `finding:4969451388c0854f` |

## Caveats

- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | truncated | untagged_not_truncated |
|---|---|---|---|---|---|
| none | 0.000 | 0.166 | 0.000 | 0.000 | 0.000 |
| placebo | 0.000 | 0.163 | 0.000 | 0.000 | 0.000 |
| retrieved_self | 0.000 | 0.112 | 0.000 | 0.000 | 0.000 |
| retrieved_task | 0.000 | 0.123 | 0.000 | 0.000 | 0.000 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| retrieved_self | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_self | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_self | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | api_answers | api_attempts | api_http_429 | api_input_tokens | api_output_tokens | api_refusals | api_step0_input_tokens | api_usd | block_length_diff | content_tokens | history_length | matched_block_tokens | memory_similarity | memory_tokens | prompt_parity_mismatch_steps | prompt_parity_steps | self_filler_items | self_first_pickup_shown | self_items_cut | self_noop_dropped | self_steps_shown | self_steps_total | steps | t_star | tokens | top1_similarity | won_step |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 21.170 | 21.170 | 0.000 | 29840.487 | 2233.623 | 0.003 | 458.867 | 0.004 | — | — | 50.000 | — | — | 0.000 | 0.000 | 21.167 | — | — | — | — | — | — | 21.167 | 20.000 | 32074.110 | 0.771 | 15.675 |
| placebo | 21.897 | 21.897 | 0.000 | 58660.133 | 2604.280 | 0.000 | 1659.270 | 0.007 | 0.000 | 0.000 | 50.000 | 758.860 | — | 759.083 | 0.000 | 21.897 | — | — | — | — | — | — | 21.897 | 20.000 | 61264.413 | 0.771 | 15.017 |
| retrieved_self | 14.943 | 14.943 | 0.000 | 35167.603 | 1755.443 | 0.000 | 1502.480 | 0.004 | 0.000 | 682.637 | 50.000 | 758.860 | 0.676 | 759.120 | 0.000 | 14.943 | 1.490 | 1.560 | 1.800 | 3.957 | 12.880 | 29.797 | 14.943 | 20.000 | 36923.047 | 0.771 | 11.756 |
| retrieved_task | 15.747 | 15.747 | 0.000 | 38104.533 | 1956.483 | 0.000 | 1507.823 | 0.005 | 0.000 | 719.860 | 50.000 | 758.860 | 0.693 | 758.860 | 0.000 | 15.747 | — | — | — | — | — | — | 15.747 | 20.000 | 40061.017 | 0.771 | 11.513 |

## Decisions

- `decision:fbe99cf815ac48b4` (cycle 1): rules applied to the results
- `decision:12cf97b6500854b4` (cycle 1): program finished

## Status of each direction

- retrieved_self: open
- retrieved_task: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:alfworld-api-haiku-selfbank-v1`, the arms `retrieved_self`, `retrieved_task` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 300 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 21 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
