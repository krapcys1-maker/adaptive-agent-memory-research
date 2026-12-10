**Status:** completed

# Lab program ALFWORLD-API-HAIKU-RULE-V2

**Question (owner):** Rule, demonstration or own experience: is the gain from experience memory for Claude Haiku 5.5 in ALFWorld (HARD mode, solved = won within T* = 20 steps) more than a short symbolic procedure of the task type? Six arms on the 300 games of studies A and C (ALFWORLD-API-HAIKU-HARD-V1, ALFWORLD-API-HAIKU-SELFBANK-V1), fresh sample of every arm: none, placebo, retrieved_task (two expert walkthroughs), retrieved_self (two of Haiku's own successful trajectories, as in C), type_rule (the steps present in at least 80% of the expert walkthroughs of the goal's task type, symbols for the object and the game-dependent places, the type's fixed appliance by name, derived mechanically and frozen before any episode, padded with the V6 filler to the retrieved_task block length) and type_rule_bare (the same rule text without filler). The lab's comparison family is the three treatments retrieved_task, retrieved_self and type_rule against placebo; type_rule_bare is measured as a descriptive arm outside the lab's hypotheses and comparisons (its contrast with placebo would mix the rule with the absence of the filler). Known limitation, accepted before the data: the equivalence power is below 0.80 at n = 300 and no retry is possible (300 is the whole pool of these games). The primary decision is the coordinator's registered arm - arm analysis (retrieved_task - type_rule with the conditioning contrast retrieved_task - type_rule_bare, the secondary family and the retention of the gain), computed by alfworld_api/rule_contrasts.py, frozen by sha256 in the B122 plan alfworld-api-haiku-rule-v2.plan.json; the lab's arm - placebo verdicts are secondary. Successor of ALFWORLD-API-HAIKU-RULE-V1, stopped by the lab's review before any measurement (0 units).

Domain: `command-run`
Cycles: 1; role calls: 9; units: 300.

## Results (cycle 1, n = 300 units, 6 arms)

| arm | solved |
|---|---|
| none | 0.67 |
| placebo | 0.57 |
| retrieved_self | 0.78 |
| retrieved_task | 0.79 |
| type_rule | 0.64 |
| type_rule_bare | 0.67 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| retrieved_self − placebo (primary) | +0.213 | [+0.140, +0.287] | 81 / 17 | practical |
| retrieved_task − placebo (primary) | +0.223 | [+0.155, +0.292] | 78 / 11 | practical |
| type_rule − placebo (primary) | +0.067 | [-0.000, +0.134] | 46 / 26 | inconclusive |
| placebo-none | -0.100 | [-0.162, -0.038] | 17 / 47 | negative |
| retrieved_self-none | +0.113 | [+0.044, +0.183] | 57 / 23 | positive |
| retrieved_task-none | +0.123 | [+0.056, +0.190] | 56 / 19 | positive |
| type_rule-none | -0.033 | [-0.096, +0.029] | 26 / 36 | equivalent |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| retrieved_task | H1 (predicted positive) | 1 | practical | supported | developmental | +0.223 | [+0.155, +0.292] | `finding:dadb975f33945298` |
| type_rule | H2 (predicted positive) | 1 | inconclusive | inconclusive | developmental | +0.067 | [-0.000, +0.134] | `finding:8a4df97b47c406da` |
| type_rule | H3 (predicted null) | 1 | inconclusive | inconclusive | developmental | +0.067 | [-0.000, +0.134] | `finding:cc1a654bd8e86925` |
| retrieved_self | H4 (predicted positive) | 1 | practical | supported | developmental | +0.213 | [+0.140, +0.287] | `finding:fb9953fe8eaa9128` |

## Caveats

- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | truncated | untagged_not_truncated |
|---|---|---|---|---|---|
| none | 0.000 | 0.170 | 0.000 | 0.000 | 0.000 |
| placebo | 0.000 | 0.190 | 0.000 | 0.000 | 0.000 |
| retrieved_self | 0.000 | 0.120 | 0.000 | 0.000 | 0.000 |
| retrieved_task | 0.000 | 0.116 | 0.000 | 0.000 | 0.000 |
| type_rule | 0.000 | 0.157 | 0.000 | 0.000 | 0.000 |
| type_rule_bare | 0.000 | 0.142 | 0.000 | 0.000 | 0.000 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| retrieved_self | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_self | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_self | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| type_rule | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.001] | balanced |
| type_rule | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| type_rule | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | api_answers | api_attempts | api_http_429 | api_input_tokens | api_output_tokens | api_refusals | api_step0_input_tokens | api_usd | block_length_diff | content_tokens | history_length | matched_block_tokens | memory_similarity | memory_tokens | prompt_parity_mismatch_steps | prompt_parity_steps | rule_filler_items | rule_tokens | rule_type_matches_task | self_filler_items | self_first_pickup_shown | self_items_cut | self_noop_dropped | self_steps_shown | self_steps_total | steps | t_star | tokens | top1_similarity | won_step |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 20.350 | 20.350 | 0.000 | 28335.940 | 2145.060 | 0.000 | 458.867 | 0.004 | — | — | 50.000 | — | — | 0.000 | 0.000 | 20.350 | — | — | — | — | — | — | — | — | — | 20.350 | 20.000 | 30481.000 | 0.771 | 15.118 |
| placebo | 22.950 | 22.950 | 0.000 | 60846.973 | 2784.943 | 0.000 | 1659.270 | 0.007 | 0.000 | 0.000 | 50.000 | 758.860 | — | 759.083 | 0.000 | 22.950 | — | — | — | — | — | — | — | — | — | 22.950 | 20.000 | 63631.917 | 0.771 | 15.903 |
| retrieved_self | 15.020 | 15.020 | 0.000 | 35330.747 | 1764.313 | 0.000 | 1502.480 | 0.004 | 0.000 | 682.637 | 50.000 | 758.860 | 0.676 | 759.120 | 0.000 | 15.020 | — | — | — | 1.490 | 1.560 | 1.800 | 3.957 | 12.880 | 29.797 | 15.020 | 20.000 | 37095.060 | 0.771 | 11.560 |
| retrieved_task | 15.017 | 15.017 | 0.000 | 35816.777 | 1792.417 | 0.000 | 1507.823 | 0.004 | 0.000 | 719.860 | 50.000 | 758.860 | 0.693 | 758.860 | 0.000 | 15.017 | — | — | — | — | — | — | — | — | — | 15.017 | 20.000 | 37609.193 | 0.771 | 11.557 |
| type_rule | 20.217 | 20.217 | 0.000 | 53075.703 | 2460.340 | 0.007 | 1622.233 | 0.007 | 0.002 | 95.673 | 50.000 | 758.860 | — | 759.983 | 0.000 | 20.210 | 2.000 | 89.673 | 1.000 | — | — | — | — | — | — | 20.210 | 20.000 | 55536.043 | 0.771 | 14.394 |
| type_rule_bare | 19.187 | 19.187 | 0.000 | 29152.933 | 2171.000 | 0.000 | 606.917 | 0.004 | — | 95.673 | 50.000 | 758.860 | — | 135.673 | 0.000 | 19.187 | 0.000 | 89.673 | 1.000 | — | — | — | — | — | — | 19.187 | 20.000 | 31323.933 | 0.771 | 14.031 |

## Decisions

- `decision:b82ecf7b4ca959e8` (cycle 1): rules applied to the results
- `decision:cc8b27f0d49f52c0` (cycle 1): program finished

## Status of each direction

- retrieved_self: open
- retrieved_task: open
- type_rule: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:alfworld-api-haiku-rule-v2`, the arms `retrieved_self`, `retrieved_task`, `type_rule` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 300 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 18 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
