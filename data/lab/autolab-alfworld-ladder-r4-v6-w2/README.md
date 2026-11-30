**Status:** completed — Started automatically from accepted lab work order WO-1bdd19c79e (planner proposal replan:55365f1c8fdd0c8c of ALFWORLD-LADDER-R4-V6): private instrument copy with 17 changed file(s); changed: goal, instrument, max_treatments, max_units_per_cycle, max_units_total, package, domain_params.arm_contracts, domain_params.arms, domain_params.families_file, domain_params.positive_control, domain_params.runner, domain_params.units_file.

# Lab program ALFWORLD-LADDER-R4-V6-W2

> Envelope built by code and checked by autostart.check_change with the work-order declaration: only pins, the milestone's goal tag, arms named in the order and the code-written instrument notes may differ; the positive-control placebo reference follows the only treatment arm; package is pinned from the parity certificate.
> 2026-11-29 (koordynator): W2 = ponowny start W1 (W1 zakończony bez pomiaru: materiały recenzenta instrumentu przekroczyły limit kontekstu, naprawa B77). Bez planu sekwencyjnego: jeden odczyt przy pełnym n = 206, zgodnie z rejestracją M5 (m5_acceptance.md); poprzednie looks [0,34; 0,67] były odziedziczone z V6 (B72).

**Question (owner):** Czy ramię experience_memory, czyli pakiet z certyfikatu parytetu wywoływany przez API z tym samym bankiem i tą samą regułą dwóch przejść najbardziej podobnych celem, ma u Qwen3-4B w trybie normalnym ważny wynik experience_memory − placebo z dolną granicą 95% CI > 0 na 206 świeżych grach train z zarezerwowanej puli, rozłącznych po rodzinach z bankiem i z grami V4–V6?

Domain: `command-run`
Cycles: 1; role calls: 9; units: 206.

## Results (cycle 1, n = 206 units, 3 arms)

| arm | solved |
|---|---|
| experience_memory | 0.56 |
| none | 0.58 |
| placebo | 0.51 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| experience_memory − placebo (primary) | +0.044 | [-0.025, +0.113] | 31 / 22 | equivalent |
| experience_memory-none | -0.019 | [-0.093, +0.054] | 28 / 32 | equivalent |
| placebo-none | -0.063 | [-0.131, +0.004] | 19 / 32 | inconclusive |

## Findings (negative ones included)

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| experience_memory | H1 (predicted positive) | 1 | equivalent | refuted | developmental | +0.044 | [-0.025, +0.113] | `finding:aa65f6eb338f2b78` |
| experience_memory | H2 (predicted null) | 1 | equivalent | supported | developmental | +0.044 | [-0.025, +0.113] | `finding:60740b2058b34ac3` |
| experience_memory | H3 (predicted null) | 1 | equivalent | supported | developmental | +0.044 | [-0.025, +0.113] | `finding:27fd29c163bc044a` |

## Caveats

- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | truncated | untagged_not_truncated |
|---|---|---|---|---|---|
| experience_memory | 0.000 | 0.358 | 0.166 | 0.116 | 0.052 |
| none | 0.000 | 0.236 | 0.100 | 0.090 | 0.011 |
| placebo | 0.000 | 0.278 | 0.153 | 0.099 | 0.056 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| experience_memory | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| experience_memory | `invalid_no_action_tag` | behaviour | 0.03 | +0.013 | [-0.007, +0.032] | unresolved |
| experience_memory | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | -0.004 | [-0.015, +0.008] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

Instrument sensitivity: oracle − placebo = +0.367, n = 30 (passed) — a positive control of the instrument, not a finding (details: `sensitivity.json`).

## Per-episode metrics (mean by arm)

| arm | block_length_diff | content_tokens | matched_block_tokens | memory_similarity | memory_tokens | package_excluded_items | prompt_parity_mismatch_steps | prompt_parity_steps | sources_parity | steps | tokens | top1_similarity |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| experience_memory | 0.000 | 819.534 | 899.534 | 0.618 | 899.534 | 0.000 | 0.000 | 31.675 | 1.000 | 31.675 | 90637.699 | 0.698 |
| none | — | — | — | — | 0.000 | — | 0.000 | 34.646 | — | 34.646 | 68639.490 | 0.698 |
| placebo | 0.000 | 0.000 | 899.534 | — | 899.869 | — | 0.000 | 35.068 | — | 35.068 | 100131.432 | 0.698 |

## Decisions

- `decision:72a046a55a2a80c1` (cycle 1): positive control of the instrument failed — halted before the measurement
- `decision:9138dada1850812c` (cycle 1): halted
- `decision:2e8b949624e3c55c` (cycle 1): resume_after_transient_halt
- `decision:62fca4ffb46a5c91` (cycle 1): rules applied to the results
- `decision:4830429d144ffedb` (cycle 1): program finished

## Status of each direction

- experience_memory: closed

## Scope of the conclusions

The conclusions apply only to the task population `command-run:alfworld-ladder-r4-v6`, the arms ['experience_memory'] against the placebo `placebo`, the measurement conditions of the envelope and the scale of 206 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 16 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
