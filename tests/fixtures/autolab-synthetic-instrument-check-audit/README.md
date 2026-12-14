**Status:** completed

# Lab program SYN-IC

**Question (owner):** Czy treść pamięci epizodów poprawia agenta ponad samą obecność bloku?

Domain: `synthetic-memory` — synthetic world with a known truth (a lab test, not a scientific result)
Cycles: 1; role calls: 8; units: 40.

## Results (cycle 1, n = 40 units, 5 arms)

| arm | solved |
|---|---|
| none | 0.50 |
| placebo | 0.60 |
| trace_abstract | 0.55 |
| trace_full | 0.65 |
| trace_shuffled | 0.57 |

| comparison | difference | 98.3% interval (z = 2.394) | gains / losses | state |
|---|---|---|---|---|
| trace_abstract − placebo (primary) | -0.050 | [-0.218, +0.118] | 3 / 5 | inconclusive |
| trace_full − placebo (primary) | +0.050 | [-0.156, +0.256] | 7 / 5 | inconclusive |
| trace_shuffled − placebo (primary) | -0.025 | [-0.204, +0.154] | 4 / 5 | inconclusive |
| placebo-none | +0.100 | [-0.065, +0.265] | 6 / 2 | inconclusive |
| trace_abstract-none | +0.050 | [-0.156, +0.256] | 7 / 5 | inconclusive |
| trace_full-none | +0.150 | [-0.049, +0.349] | 9 / 3 | inconclusive |
| trace_shuffled-none | +0.075 | [-0.121, +0.271] | 7 / 4 | inconclusive |

Each interval is the difference ± 2.394 standard errors, which is 98.3% for one comparison. The cutoff is wider than 1.96 so that the program's 3 primary comparisons together keep a 5% error rate; secondary comparisons use the same cutoff but are not part of that family.

## Instrument check (cycle 1, primary measure)

Pre-registered counters per step (sum of the counter / sum of steps), contrasts a − b over the units with both arms, 95% percentile bootstrap over units (n_boot 2000, seed 7); the decision comes from the rule table frozen in the protocol (the first rule met wins).

| contrast | counter | pairs | difference | 95% interval |
|---|---|---|---|---|
| placebo − none | `tag_variant_spanish` | 40 | +0.0000 | [+0.0000, +0.0000] |
| placebo − none | `untagged_not_truncated` | 40 | +0.0213 | [+0.0212, +0.0214] |
| trace_full − placebo | `tag_variant_spanish` | 40 | +0.0000 | [+0.0000, +0.0000] |
| trace_full − placebo | `untagged_not_truncated` | 40 | -0.0774 | [-0.0798, -0.0751] |

Rules (in order):

- rule 0 `accept`: trace_full − placebo `untagged_not_truncated` hi -0.0751 < 0 — met

**Decision: `accept`** — nowe placebo do kroku 1

Audit of this check: valid (a decision binds only after a valid code audit and an identical recomputation).

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| trace_full | H1 (predicted positive) | 1 | inconclusive | inconclusive | descriptive (instrument check) | +0.050 | [-0.156, +0.256] | `finding:09916bc157717500` |
| trace_abstract | H2 (predicted positive) | 1 | inconclusive | inconclusive | descriptive (instrument check) | -0.050 | [-0.218, +0.118] | `finding:a4c358d609a464c8` |
| trace_shuffled | H3 (predicted null) | 1 | inconclusive | inconclusive | descriptive (instrument check) | -0.025 | [-0.204, +0.154] | `finding:8abcb08f56a6e7e7` |

## Caveats

- instrument check: the success contrast is descriptive (registered n, low power waived)
- Independent audit: 18 of 34 gains came without the intervention being triggered at all.
- Independent audit, most likely cause: The memory block teaches the action syntax rather than task knowledge.
- Independent audit, where it helped and where it failed: The gain is concentrated in the short tasks, and long tasks show no difference.
- Measurement problem: process: invalid_no_action_tag per step, arm − placebo -0.077 [-0.080, -0.075] > 0.03 — content and format/process effects are not separated
- Measurement problem: process: untagged_not_truncated per step, arm − placebo -0.077 [-0.080, -0.075] > 0.03 — content and format/process effects are not separated

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_no_action_tag | tag_variant_spanish | untagged_not_truncated |
|---|---|---|---|---|
| none | 0.028 | 0.056 | 0.000 | 0.056 |
| placebo | 0.019 | 0.077 | 0.000 | 0.077 |
| trace_abstract | 0.028 | 0.056 | 0.000 | 0.056 |
| trace_full | 0.028 | 0.000 | 0.000 | 0.000 |
| trace_shuffled | 0.028 | 0.056 | 0.000 | 0.056 |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | loop_escapes | matched_block_tokens | memory_tokens | steps |
|---|---|---|---|---|
| none | — | 488.000 | 0.000 | 17.850 |
| placebo | 1.500 | 488.000 | 486.000 | 25.850 |
| trace_abstract | 1.500 | 488.000 | 486.000 | 17.850 |
| trace_full | 1.500 | 488.000 | 486.000 | 17.850 |
| trace_shuffled | 1.500 | 488.000 | 486.000 | 17.850 |

## Decisions

- `decision:28c48ada16784746` (cycle 1): rules applied to the results
- `decision:6e2b9ba173f3c4e1` (cycle 1): program finished

## Status of each direction

- trace_abstract: open
- trace_full: open
- trace_shuffled: open

## Scope of the conclusions

The conclusions apply only to the task population `synthetic-memory`, the arms `trace_abstract`, `trace_full`, `trace_shuffled` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 40 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 3 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
