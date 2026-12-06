# Erratum: two diagnostic values in the ALFWORLD-LADDER-R4-V6-W2 registry are artefacts of a per-step division

Added 2026-12-01. Package: `data/lab/autolab-alfworld-ladder-r4-v6-w2/` (published bytes unchanged; they are pinned by
`PUBLISHED_FILES.json` and recomputed by `scripts/verify_autolab_packages.py`). This corrects the reading of two
diagnostic values in the package's `knowledge.jsonl` and one auditor note that rests on them. The package README, its
results and process-criteria tables, the primary and secondary comparisons, the findings and the verdicts are not
affected and do not change.

## What is wrong

The code audit's process-balance block (`audit:f6da43feb3ce7e99`, `payload.checks.measurement_sensitivity.process_balance`)
turns every integer metric into a rate per step: the sum over episodes divided by the sum of steps. That is right for
event counters such as `invalid_actions`. It is wrong for values that are constant within an episode, such as the
length of the memory block or a parity flag. Their per-step rate then differs between arms only because the arms take
different numbers of steps (mean 31.675 steps with `experience_memory`, 35.068 with `placebo`).

| value in `knowledge.jsonl` | how it arises | what the per-episode data show (`per_unit.csv`) |
|---|---|---|
| `rates.experience_memory.sources_parity` = 0.0316 | 206 / 6,525 steps = 1 / 31.675 | `sources_parity` = 1 in all 206 `experience_memory` episodes |
| `per_arm.experience_memory.matched_block_tokens`: difference +2.7479 per step, `imbalanced: true` | 899.534 / 31.675 − 899.534 / 35.068 = 28.3991 − 25.6512 | `matched_block_tokens` is the same in both arms in all 206 games (mean 899.534) |

The interval [1.2662, 4.4506] printed with the second value has the same defect.

## The auditor note that rests on it

The auditor's note (`audit:1e89554652b99734`, repeated in the report `report:4fa9f6059c745723`; written in Polish)
reads the +2.75 as the placebo block being "on average about 10% shorter" than the memory block. That is wrong. Per game,
`memory_tokens` of `placebo` minus `memory_tokens` of `experience_memory` lies between −4 and +5 tokens, with a mean of
+0.335; the largest relative difference is 0.8%. The arm means are 899.534 (`experience_memory`) and 899.869
(`placebo`), and the largest `block_length_diff` is 0.008. The placebo block was length-matched as designed.

The same note says that `sources_parity` cannot be computed because only the memory arm records it. That part is
right: the value 1 in every memory episode is a check of the memory arm, not an arm − placebo comparison.

## Addendum 2026-12-06: a third value of the same kind (`min_tokens`)

@kangtegong found a third value of the same kind in an independent re-check of the package
([#289](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/289), merged in
[#311](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/311),
`data/contrib/kangtegong-w2-package-recheck-2026-12/`). We confirmed it by recomputation from `per_unit.csv`.

| value in `knowledge.jsonl` | how it arises | what the per-episode data show (`per_unit.csv`) |
|---|---|---|
| `per_arm.experience_memory.min_tokens`: difference +0.0244 per step [0.0112, 0.0397], state `unresolved` | 8 × 206 / 6,525 − 8 × 206 / 7,224 = 0.2526 − 0.2281 | `min_tokens` = 8 in all 618 rows of all three arms. It is the decoding setting, the same in every episode |

`min_tokens` is not a preregistered process criterion (`preregistered: false`), and the registry does not flag it as
imbalanced. No verdict rests on it. The `unresolved` state is an artefact of the same per-step division and is not a
sign of imbalance between the arms.

## The question of the package, in English

The package README states the owner's question in Polish. In English it reads:

> Does the `experience_memory` arm — the package from the parity certificate, called through its API, with the same bank
> and the same rule of the two most goal-similar walkthroughs — give Qwen3-4B in normal mode a valid
> `experience_memory` − `placebo` result whose 95% interval has a lower bound above 0, on 206 fresh train games from the
> reserved pool, disjoint by family from the bank and from the games of V4–V6?

The measured answer is in the package: `experience_memory` − `placebo` +0.044 [−0.025, +0.113], 31 / 22, state
`equivalent`.

## Reproduce

`tests/test_w2_process_balance_erratum.py` recomputes every number on this page from the package's `per_unit.csv` and
checks the quoted values against `knowledge.jsonl`. It was written by a Claude model, the same family as the lab's
roles: an internal recomputation, not an independent review.

## What does not change

- The package's published bytes, results table, process-criteria table and per-episode table.
- The primary comparison `experience_memory` − `placebo` +0.044 [−0.025, +0.113] (`equivalent`) and the secondary
  comparisons.
- The findings (H1 refuted, H2 and H3 supported), the code audit verdict (valid) and the direction status.
