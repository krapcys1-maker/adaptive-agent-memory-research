**Status:** completed

# Lab program ALFWORLD-LADDER-R4-K0P

**Question (owner):** Step 0 (instrument check): does a neutral natural-prose placebo (placebo_v2: six passages, no repeated line, token-matched) remove the format artefact of the old repeated filler for Qwen3-4B — fewer answers without a valid <action> tag per step than the old placebo and no more than the no-memory baseline within the lab's format tolerance — on 36 fresh train games (families outside the memory bank) stratified by task type? Parser: one tolerant tag rule for every arm (B127 option A), format counters strict. Solve rate is descriptive only.

Domain: `command-run`
Cycles: 1; role calls: 8; units: 36.

## Results (cycle 1, n = 36 units, 3 arms)

| arm | solved |
|---|---|
| none | 0.53 |
| placebo | 0.50 |
| placebo_v2 | 0.53 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| placebo_v2 − placebo (primary) | +0.028 | [-0.116, +0.172] | 4 / 3 | inconclusive |
| placebo-none | -0.028 | [-0.149, +0.094] | 2 / 3 | inconclusive |
| placebo_v2-none | +0.000 | [-0.133, +0.133] | 3 / 3 | inconclusive |

## Instrument check (cycle 1, primary measure)

Pre-registered counters per step (sum of the counter / sum of steps), contrasts a − b over the units with both arms, 95% percentile bootstrap over units (n_boot 10000, seed 20261201); the decision comes from the rule table frozen in the protocol (the first rule met wins).

| contrast | counter | pairs | difference | 95% interval |
|---|---|---|---|---|
| placebo − none | `empty_retries` | 36 | +0.0000 | [+0.0000, +0.0000] |
| placebo − none | `invalid_no_action_tag` | 36 | +0.0250 | [-0.0025, +0.0542] |
| placebo − none | `no_think_answers` | 36 | +0.0000 | [+0.0000, +0.0000] |
| placebo − none | `strict_invalid_actions` | 36 | +0.0304 | [-0.0371, +0.0928] |
| placebo − none | `tag_variant_spanish` | 36 | +0.0262 | [+0.0121, +0.0414] |
| placebo − none | `tolerant_recovered` | 36 | +0.0254 | [+0.0115, +0.0405] |
| placebo − none | `truncated` | 36 | -0.0046 | [-0.0292, +0.0208] |
| placebo − none | `untagged_not_truncated` | 36 | +0.0516 | [+0.0300, +0.0755] |
| placebo_v2 − none | `empty_retries` | 36 | +0.0000 | [+0.0000, +0.0000] |
| placebo_v2 − none | `invalid_no_action_tag` | 36 | +0.0366 | [+0.0134, +0.0587] |
| placebo_v2 − none | `no_think_answers` | 36 | +0.0000 | [+0.0000, +0.0000] |
| placebo_v2 − none | `strict_invalid_actions` | 36 | +0.0808 | [+0.0223, +0.1379] |
| placebo_v2 − none | `tag_variant_spanish` | 36 | +0.0593 | [+0.0472, +0.0721] |
| placebo_v2 − none | `tolerant_recovered` | 36 | +0.0503 | [+0.0384, +0.0635] |
| placebo_v2 − none | `truncated` | 36 | -0.0215 | [-0.0383, -0.0071] |
| placebo_v2 − none | `untagged_not_truncated` | 36 | +0.1067 | [+0.0871, +0.1275] |
| placebo_v2 − placebo | `empty_retries` | 36 | +0.0000 | [+0.0000, +0.0000] |
| placebo_v2 − placebo | `invalid_no_action_tag` | 36 | +0.0116 | [-0.0233, +0.0459] |
| placebo_v2 − placebo | `no_think_answers` | 36 | +0.0000 | [+0.0000, +0.0000] |
| placebo_v2 − placebo | `strict_invalid_actions` | 36 | +0.0504 | [-0.0038, +0.1051] |
| placebo_v2 − placebo | `tag_variant_spanish` | 36 | +0.0331 | [+0.0156, +0.0514] |
| placebo_v2 − placebo | `tolerant_recovered` | 36 | +0.0249 | [+0.0085, +0.0422] |
| placebo_v2 − placebo | `truncated` | 36 | -0.0169 | [-0.0428, +0.0075] |
| placebo_v2 − placebo | `untagged_not_truncated` | 36 | +0.0551 | [+0.0220, +0.0890] |

Rules (in order):

- rule 0 `bridge_failed`: placebo − none `untagged_not_truncated` lo +0.0300 <= 0 — not met
- rule 1 `accept`: placebo_v2 − none `untagged_not_truncated` hi +0.1275 <= 0.03; placebo_v2 − placebo `untagged_not_truncated` hi +0.0890 < 0 — not met
- rule 2 `better_not_neutral`: placebo_v2 − placebo `untagged_not_truncated` hi +0.0890 < 0 — not met
- rule 3 `not_better`: default (no condition) — met

**Decision: `not_better`** — placebo_v2 is not shown better than the old placebo at n = 36 (a partial improvement of about half the excess lands here in 57% of simulated cases, instrument/decision_oc.json): the evidence points to the block itself (wrapper + reminder), not the filler wording, as the driver of the short-answer / <acción> mode — step 1 changes the parser rule (B127 option A, tolerant tag, decided before data) or the wrapper instead of the filler; version 3 of the filler is not built

Audit of this check: valid (a decision binds only after a valid code audit and an identical recomputation).

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| placebo_v2 | H1 (predicted positive) | 1 | inconclusive | inconclusive | descriptive (instrument check) | +0.028 | [-0.116, +0.172] | `finding:f79c353312187624` |
| placebo_v2 | H2 (predicted null) | 1 | inconclusive | inconclusive | descriptive (instrument check) | +0.028 | [-0.116, +0.172] | `finding:12a5ae3460e9fa81` |
| placebo_v2 | H3 (predicted null) | 1 | inconclusive | inconclusive | descriptive (instrument check) | +0.028 | [-0.116, +0.172] | `finding:c001dea4b06dea98` |
| placebo_v2 | H4 (predicted null) | 1 | inconclusive | inconclusive | descriptive (instrument check) | +0.028 | [-0.116, +0.172] | `finding:93d08a1a4a98c7b8` |

## Caveats

- instrument check: the success contrast is descriptive (registered n, low power waived)
- Early check after the first chunk flagged: placebo_v2: untagged_not_truncated per step, arm − placebo +0.050 [+0.018, +0.085]
- Measurement problem: process: untagged_not_truncated per step, arm − placebo +0.055 [+0.023, +0.089] > 0.03 (pre-registered criterion) — content and format/process effects are not separated
- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | invalid_responses_dropped | tag_variant_canonical | tag_variant_case | tag_variant_half | tag_variant_lookalike | tag_variant_none | tag_variant_other_tag | tag_variant_prefixed | tag_variant_spanish | truncated | untagged_not_truncated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | 0.000 | 0.189 | 0.057 | 0.058 | 0.129 | 0.000 | 0.013 | 0.000 | 0.044 | 0.002 | 0.000 | 0.000 | 0.045 | 0.015 |
| placebo | 0.000 | 0.194 | 0.082 | 0.041 | 0.112 | 0.001 | 0.037 | 0.000 | 0.041 | 0.002 | 0.000 | 0.026 | 0.041 | 0.067 |
| placebo_v2 | 0.000 | 0.219 | 0.093 | 0.042 | 0.125 | 0.000 | 0.048 | 0.000 | 0.023 | 0.015 | 0.000 | 0.059 | 0.024 | 0.122 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| placebo_v2 | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| placebo_v2 | `invalid_no_action_tag` | behaviour | 0.03 | +0.012 | [-0.023, +0.046] | unresolved |
| placebo_v2 | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | +0.055 | [+0.023, +0.089] | imbalanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | block_length_diff | content_tokens | filler_lines | filler_repeated_lines | invalid_responses_saved | matched_block_tokens | memory_tokens | no_think_answers | steps | strict_invalid_actions | tokens | tolerant_recovered | top1_similarity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| none | — | — | — | — | 4.361 | — | 0.000 | 33.278 | 33.278 | 6.278 | 66783.278 | 0.000 | 0.755 |
| placebo | -0.000 | 0.000 | 84.306 | 76.306 | 6.250 | 789.250 | 788.889 | 35.000 | 35.000 | 7.667 | 95444.500 | 0.889 | 0.755 |
| placebo_v2 | 0.002 | 0.000 | 44.278 | 0.000 | 7.778 | 789.250 | 790.389 | 34.222 | 34.222 | 9.222 | 88596.889 | 1.722 | 0.755 |

## Decisions

- `decision:0b6e18f51ef2d995` (cycle 1): rules applied to the results
- `decision:b847a57b610bb353` (cycle 1): program finished

## Status of each direction

- placebo_v2: open

## Scope of the conclusions

The conclusions apply only to the task population `command-run:alfworld-ladder-r4-k0p`, the arms ['placebo_v2'] against the placebo `placebo`, the measurement conditions of the envelope and the scale of 36 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 16 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
