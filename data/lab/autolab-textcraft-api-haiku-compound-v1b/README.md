**Status:** completed

# Lab program TEXTCRAFT-API-HAIKU-COMPOUND-V1B

**Question (owner):** Does experience_memory (the package through its API, k = 2, goal Jaccard on the compound goal text, bank of EM7 expert TextCraft walkthroughs disjoint from every target) raise the solve rate of Claude Haiku 5.5 on COMPOUND TextCraft units (2 depth-3/4 targets at once, >= 30 distractor recipes, step budget ceil(1.25 x the expert path)) over the token-matched placebo (lower 95% bound > 0), not being worse than none by more than 0.05, and is it the CONTENT of the retrieved experience (lower bound of experience_memory - mismatched_target > 0)? Difficulty calibrated by pilot P-B so that none is near 0.5 (EM7's depth is at the ceiling for Haiku).

Domain: `command-run`
Cycles: 1; role calls: 9; units: 300.

## Results (cycle 1, n = 300 units, 4 arms)

| arm | solved |
|---|---|
| experience_memory | 0.75 |
| mismatched_target | 0.55 |
| none | 0.49 |
| placebo | 0.49 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| experience_memory − placebo (primary) | +0.260 | [+0.187, +0.333] | 97 / 19 | practical |
| mismatched_target − placebo (primary) | +0.060 | [-0.017, +0.137] | 62 / 44 | inconclusive |
| experience_memory-none | +0.263 | [+0.188, +0.339] | 101 / 22 | practical |
| mismatched_target-none | +0.063 | [-0.014, +0.141] | 64 / 45 | inconclusive |
| placebo-none | +0.003 | [-0.071, +0.078] | 50 / 49 | equivalent |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| experience_memory | H1 (predicted positive) | 1 | practical | supported | developmental | +0.260 | [+0.187, +0.333] | `finding:3bd063252faa906b` |
| experience_memory | H2 (predicted null) | 1 | practical | refuted | developmental | +0.260 | [+0.187, +0.333] | `finding:daa2e838c25adf14` |
| mismatched_target | H3 (predicted positive) | 1 | inconclusive | inconclusive | developmental | +0.060 | [-0.017, +0.137] | `finding:18377e3710cc3b44` |
| mismatched_target | H4 (predicted null) | 1 | inconclusive | inconclusive | developmental | +0.060 | [-0.017, +0.137] | `finding:c0348725dd05a6e1` |

## Caveats

- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | invalid_responses_dropped | tag_variant_canonical | tag_variant_case | tag_variant_half | tag_variant_lookalike | tag_variant_none | tag_variant_other_tag | tag_variant_prefixed | tag_variant_spanish | truncated | untagged_not_truncated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| experience_memory | 0.003 | 0.057 | 0.002 | 0.000 | 0.055 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 |
| mismatched_target | 0.003 | 0.095 | 0.002 | 0.000 | 0.093 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 |
| none | 0.001 | 0.112 | 0.001 | 0.000 | 0.111 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 |
| placebo | 0.001 | 0.107 | 0.001 | 0.000 | 0.106 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| experience_memory | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.002 | [+0.001, +0.004] | balanced |
| experience_memory | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [-0.001, +0.002] | balanced |
| experience_memory | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| mismatched_target | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.002 | [+0.000, +0.003] | balanced |
| mismatched_target | `invalid_no_action_tag` | behaviour | 0.03 | +0.000 | [-0.002, +0.003] | balanced |
| mismatched_target | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | api_answers | api_attempts | api_http_429 | api_input_tokens | api_output_tokens | api_refusals | api_step0_input_tokens | api_usd | block_length_diff | budget | content_tokens | depth | expert_steps | ingredient_overlap | invalid_responses_saved | k | matched_block_tokens | max_steps | memory_similarity | memory_tokens | mismatched_candidates | mismatched_length_diff | n_targets | no_think_answers | overlap_with_retrieved | prompt_parity_failures | prompt_parity_steps | step_cap | steps | strict_rejected_steps | target_in_shown_tree | targets_done | tokens | tolerant_recovered | top1_similarity | twin_recipe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| experience_memory | 15.413 | 15.413 | 0.000 | 36562.593 | 10234.857 | 0.050 | 1957.810 | 0.009 | 0.000 | 17.193 | 559.137 | 3.153 | 13.467 | 4.193 | 0.877 | 2.000 | 559.137 | 17.193 | 0.430 | 559.137 | — | — | 2.000 | 15.363 | — | 0.000 | 15.363 | 80.000 | 15.363 | 0.877 | 0.000 | 1.740 | 46667.047 | 0.000 | 0.453 | 0.470 |
| mismatched_target | 15.990 | 15.990 | 0.000 | 38093.583 | 10787.037 | 0.040 | 1959.117 | 0.009 | -0.002 | 17.193 | 558.050 | 3.153 | 13.467 | 0.000 | 1.517 | 2.000 | 559.137 | 17.193 | 0.137 | 558.050 | 155.057 | -0.002 | 2.000 | 15.950 | 0.000 | 0.000 | 15.950 | 80.000 | 15.950 | 1.517 | 0.000 | 1.523 | 48769.307 | 0.000 | 0.453 | 0.063 |
| none | 16.183 | 16.183 | 0.000 | 25677.037 | 10292.950 | 0.023 | 1171.570 | 0.008 | — | 17.193 | — | 3.153 | 13.467 | — | 1.817 | 2.000 | — | 17.193 | — | 0.000 | — | — | 2.000 | 16.160 | — | 0.000 | 16.160 | 80.000 | 16.160 | 1.817 | — | 1.467 | 35922.937 | 0.000 | — | — |
| placebo | 16.237 | 16.237 | 0.000 | 39097.107 | 10689.573 | 0.013 | 1981.937 | 0.009 | 0.000 | 17.193 | 0.000 | 3.153 | 13.467 | — | 1.737 | 2.000 | 559.137 | 17.193 | — | 559.360 | — | — | 2.000 | 16.223 | — | 0.000 | 16.223 | 80.000 | 16.223 | 1.737 | — | 1.467 | 49747.417 | 0.000 | 0.453 | — |

## Decisions

- `decision:5189e6f2c3ad9c40` (cycle 1): rules applied to the results
- `decision:a9d492a2c758b6ca` (cycle 1): program finished

## Status of each direction

- experience_memory: open
- mismatched_target: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:textcraft-api-haiku-compound-v1b`, the arms `experience_memory`, `mismatched_target` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 300 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 22 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
