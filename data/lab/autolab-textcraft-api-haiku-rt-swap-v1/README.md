**Status:** completed

# Lab program TEXTCRAFT-API-HAIKU-RT-SWAP-V1

**Question (owner):** Does retrieved_task (two goal-similar expert TextCraft solutions inserted by the instrument, the package rule of experience_memory 0.1.0, k = 2) raise the solve rate of Claude Haiku 5.5 on COMPOUND TextCraft units (2 depth-3/4 targets at once, >= 30 distractor recipes, solved = both targets by step ceil(1.25 x the expert path)) over the token-matched placebo (lower 95% bound > 0), not being worse than none by more than 0.05, with the roles of bank and test SWAPPED against study B (targets = the former bank side, bank = solutions of the former test side), and is it the content of the retrieved solutions (retrieved_task - mismatched_target lower bound > 0, TEXTCRAFT-CONTENT-R)?

Domain: `command-run`
Cycles: 1; role calls: 12; units: 240.

## Results (cycle 1, n = 240 units, 4 arms)

| arm | solved |
|---|---|
| mismatched_target | 0.57 |
| none | 0.56 |
| placebo | 0.54 |
| retrieved_task | 0.79 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| mismatched_target − placebo (primary) | +0.029 | [-0.052, +0.110] | 41 / 34 | equivalent |
| retrieved_task − placebo (primary) | +0.250 | [+0.170, +0.330] | 74 / 14 | practical |
| mismatched_target-none | +0.013 | [-0.073, +0.098] | 43 / 40 | equivalent |
| placebo-none | -0.017 | [-0.099, +0.066] | 37 / 41 | equivalent |
| retrieved_task-none | +0.233 | [+0.151, +0.315] | 73 / 17 | practical |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| retrieved_task | H1 (predicted positive) | 1 | practical | supported | developmental | +0.250 | [+0.170, +0.330] | `finding:7ea6f84a01ea4c8a` |
| retrieved_task | H2 (predicted positive) | 1 | practical | refuted | developmental | +0.250 | [+0.170, +0.330] | `finding:07f5efe96c4de720` |
| mismatched_target | H3 (predicted positive) | 1 | equivalent | inconclusive | developmental | +0.029 | [-0.052, +0.110] | `finding:1db7b2adef54f4b9` |
| mismatched_target | H4 (predicted null) | 1 | equivalent | supported | developmental | +0.029 | [-0.052, +0.110] | `finding:628887153b41389b` |

## Caveats

- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | invalid_responses_dropped | tag_variant_canonical | tag_variant_case | tag_variant_half | tag_variant_lookalike | tag_variant_none | tag_variant_other_tag | tag_variant_prefixed | tag_variant_spanish | truncated | untagged_not_truncated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mismatched_target | 0.003 | 0.097 | 0.002 | 0.000 | 0.095 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 |
| none | 0.001 | 0.111 | 0.001 | 0.000 | 0.110 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 |
| placebo | 0.000 | 0.105 | 0.002 | 0.000 | 0.103 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 | 0.000 | 0.000 | 0.002 | 0.000 |
| retrieved_task | 0.002 | 0.060 | 0.001 | 0.000 | 0.059 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 | 0.000 | 0.000 | 0.001 | 0.000 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| mismatched_target | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.003 | [+0.001, +0.004] | balanced |
| mismatched_target | `invalid_no_action_tag` | behaviour | 0.03 | +0.001 | [-0.001, +0.003] | balanced |
| mismatched_target | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| retrieved_task | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.002 | [+0.001, +0.004] | balanced |
| retrieved_task | `invalid_no_action_tag` | behaviour | 0.03 | -0.000 | [-0.003, +0.002] | balanced |
| retrieved_task | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | api_answers | api_attempts | api_http_429 | api_input_tokens | api_output_tokens | api_refusals | api_step0_input_tokens | api_usd | block_length_diff | budget | content_tokens | depth | expert_steps | horizon | ingredient_overlap | invalid_responses_saved | k | matched_block_tokens | max_steps | memory_similarity | memory_tokens | mismatched_candidates | mismatched_length_diff | n_targets | no_think_answers | overlap_with_retrieved | prompt_parity_failures | prompt_parity_steps | step_cap | steps | strict_rejected_steps | target_in_shown_tree | targets_done | targets_done_at_budget | tokens | tolerant_recovered | top1_similarity | twin_recipe | won_step |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| mismatched_target | 16.258 | 16.258 | 0.000 | 39484.233 | 10396.263 | 0.042 | 1965.300 | 0.009 | -0.002 | 15.637 | 571.392 | 3.150 | 12.242 | 24.483 | 0.000 | 1.571 | 2.000 | 572.496 | 24.483 | 0.136 | 571.392 | 258.217 | -0.002 | 2.000 | 16.217 | 0.000 | 0.000 | 16.217 | 80.000 | 16.217 | 1.571 | 0.000 | 1.958 | 1.554 | 49773.696 | 0.000 | 0.489 | 0.046 | 15.852 |
| none | 16.413 | 16.413 | 0.000 | 26224.967 | 9915.646 | 0.017 | 1159.679 | 0.008 | — | 15.637 | — | 3.150 | 12.242 | 24.483 | — | 1.817 | 2.000 | — | 24.483 | — | 0.000 | — | — | 2.000 | 16.396 | — | 0.000 | 16.396 | 80.000 | 16.396 | 1.817 | — | 1.967 | 1.538 | 36102.183 | 0.000 | — | — | 16.134 |
| placebo | 16.604 | 16.608 | 0.000 | 40754.196 | 10683.846 | 0.000 | 1991.562 | 0.009 | 0.000 | 15.637 | 0.000 | 3.150 | 12.242 | 24.483 | — | 1.738 | 2.000 | 572.496 | 24.483 | — | 572.758 | — | — | 2.000 | 16.604 | — | 0.000 | 16.604 | 80.000 | 16.604 | 1.738 | — | 1.946 | 1.525 | 51438.042 | 0.000 | 0.489 | — | 16.198 |
| retrieved_task | 14.387 | 14.387 | 0.000 | 34087.108 | 8831.233 | 0.033 | 1967.862 | 0.008 | 0.000 | 15.637 | 572.496 | 3.150 | 12.242 | 24.483 | 4.646 | 0.863 | 2.000 | 572.496 | 24.483 | 0.456 | 572.496 | — | — | 2.000 | 14.354 | — | 0.000 | 14.354 | 80.000 | 14.354 | 0.863 | 0.067 | 1.992 | 1.788 | 42831.142 | 0.000 | 0.489 | 0.362 | 14.265 |

## Decisions

- `decision:95f8ad6b1fdde22a` (cycle 1): measurement blocked: designer stated change contradicts recorded protocol — automatic extra revision
- `decision:cff7733d30cefd35` (cycle 1): rules applied to the results
- `decision:20b2d54ed5346a5a` (cycle 1): program finished

## Status of each direction

- mismatched_target: closed
- retrieved_task: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:textcraft-api-haiku-rt-swap-v1`, the arms `mismatched_target`, `retrieved_task` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 240 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 30 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
