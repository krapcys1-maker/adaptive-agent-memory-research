**Status:** completed

# Lab program SYN-AUDIT

**Question (owner):** Czy treść pamięci epizodów poprawia agenta ponad samą obecność bloku?

Domain: `synthetic-memory` — synthetic world with a known truth (a lab test, not a scientific result)
Cycles: 1; role calls: 9; units: 150.

## Results (cycle 1, n = 150 units, 5 arms)

| arm | solved |
|---|---|
| none | 0.41 |
| placebo | 0.53 |
| trace_abstract | 0.55 |
| trace_full | 0.63 |
| trace_shuffled | 0.55 |

| comparison | difference | 98.3% interval (z = 2.394) | gains / losses | state |
|---|---|---|---|---|
| trace_abstract − placebo (primary) | +0.027 | [-0.072, +0.125] | 21 / 17 | equivalent |
| trace_full − placebo (primary) | +0.100 | [-0.012, +0.212] | 33 / 18 | equivalent |
| trace_shuffled − placebo (primary) | +0.027 | [-0.069, +0.122] | 20 / 16 | equivalent |
| placebo-none | +0.120 | [+0.012, +0.228] | 33 / 15 | positive |
| trace_abstract-none | +0.147 | [+0.042, +0.251] | 34 / 12 | positive |
| trace_full-none | +0.220 | [+0.110, +0.330] | 44 / 11 | positive |
| trace_shuffled-none | +0.147 | [+0.047, +0.246] | 32 / 10 | positive |

Each interval is the difference ± 2.394 standard errors, which is 98.3% for one comparison. The cutoff is wider than 1.96 so that the program's 3 primary comparisons together keep a 5% error rate; secondary comparisons use the same cutoff but are not part of that family.

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| trace_full | H1 (predicted positive) | 1 | equivalent | inconclusive | developmental | +0.100 | [-0.012, +0.212] | `finding:6af1406b2fafc966` |
| trace_abstract | H2 (predicted positive) | 1 | equivalent | refuted | developmental | +0.027 | [-0.072, +0.125] | `finding:6a7b2214314931b1` |
| trace_shuffled | H3 (predicted null) | 1 | equivalent | supported | developmental | +0.027 | [-0.069, +0.122] | `finding:e09a56f559828247` |

## Caveats

- no positive control was run and no arm showed an effect, so this study does not show that the instrument would detect one
- Independent audit: 18 of 34 gains came without the intervention being triggered at all.
- Independent audit, most likely cause: The memory block teaches the action syntax rather than task knowledge.
- Independent audit, where it helped and where it failed: The gain is concentrated in the short tasks, and long tasks show no difference.
- Measurement problem: process: format counter empty_retries reported only sometimes — 100/150 pairs with a reading in both arms (arm 100/150, placebo 150/150) — the missing readings may hide a decoding artefact

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_no_action_tag | tag_variant_spanish | untagged_not_truncated |
|---|---|---|---|---|
| none | 0.028 | 0.056 | 0.000 | 0.056 |
| placebo | 0.019 | 0.038 | 0.000 | 0.038 |
| trace_abstract | 0.028 | 0.056 | 0.000 | 0.056 |
| trace_full | 0.027 | 0.056 | 0.000 | 0.056 |
| trace_shuffled | 0.028 | 0.056 | 0.000 | 0.056 |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | loop_escapes | matched_block_tokens | memory_tokens | steps |
|---|---|---|---|---|
| none | — | 488.000 | 0.000 | 17.980 |
| placebo | 1.473 | 488.000 | 486.000 | 25.980 |
| trace_abstract | 1.473 | 488.000 | 486.000 | 17.980 |
| trace_full | 1.473 | 487.880 | 486.000 | 17.980 |
| trace_shuffled | 1.473 | 488.000 | 486.000 | 17.980 |

## Decisions

- `decision:f5d1697bf21ee2dc` (cycle 1): rules applied to the results
- `decision:164d3c9f465df30a` (cycle 1): program finished

## Status of each direction

- trace_abstract: closed
- trace_full: measurement_problem — measurement problem, so neither established nor closed
- trace_shuffled: closed

## Scope of the conclusions

The conclusions apply only to the task population `synthetic-memory`, the arms `trace_abstract`, `trace_full`, `trace_shuffled` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 150 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 4 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
