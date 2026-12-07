**Status:** completed

# Lab program TEXTCRAFT-M5-EM7

**Question (owner):** M5 in a second environment: does experience_memory (the package through its API, k = 2, goal Jaccard, bank of expert TextCraft walkthroughs disjoint from the test by target item) raise the solve rate of Qwen3-4B-Instruct-2507-FP8 on TextCraft (re-implementation A1-A4 on Minecraft 1.16.5 recipes) over a token-matched placebo (lower 95% bound > 0) while not being worse than none by more than 0.05 (co-primary, B189), and is it the CONTENT of the retrieved experience (lower bound of experience_memory - mismatched_target > 0; otherwise: examples help, content unknown)?

Domain: `command-run`
Cycles: 1; role calls: 9; units: 300.

### Registered analysis — binding verdict

The binding verdict of this program is the analysis registered and reviewed before the measurement (`textcraft_m5/analysis.py`, function `decide`, sha256 `9897be5145930135…`, the instrument pin; paired bootstrap over units, 95% percentile, 10000 resamples, seed 20261202). The lab's automatic analysis further below is secondary.

**Registered verdict: `measurement_problem`** — the registered process criterion failed (format failures per step differ between arms by more than the tolerance), so no content result is claimed.

Without the process failure the registered label would be `examples_help_content_unknown` (primary and co-primary met, content contrast not met: examples help, unknown whether their content does); it is not claimed.

The lab's automatic analysis (Wald; automatic, not the registered analysis in this form) reported experience_memory as `positive`, mismatched_target as `positive`. It differs because the lab does not execute the registered script (audit finding A14-C1): see the table of differences below.

Solved (registered analysis, n = 300 units): none 0.63 · placebo 0.71 · experience_memory 0.81 · mismatched_target 0.77.

| contrast | role | difference | 95% interval | wins / losses | registered rule | met |
|---|---|---|---|---|---|---|
| experience_memory − placebo | primary | +0.100 | [+0.050, +0.150] | 46 / 16 | lower bound > 0 | yes |
| experience_memory − none | co-primary (non-inferiority) | +0.180 | [+0.127, +0.233] | 65 / 11 | lower bound > −0.05 | yes |
| experience_memory − mismatched_target | content | +0.040 | [-0.010, +0.093] | 37 / 25 | lower bound > 0 | no |
| mismatched_target − placebo | descriptive | +0.060 | [+0.013, +0.110] | 37 / 19 | — | — |
| placebo − none | descriptive | +0.080 | [+0.030, +0.130] | 41 / 17 | — | — |

Registered process criterion: format failures per step = (untagged_not_truncated + truncated + empty_retries) / steps, pooled; absolute point difference <= 0.03 for each contrast; met: **no**.

| process contrast | difference | 95% interval | met |
|---|---|---|---|
| experience_memory − mismatched_target | -0.0324 | [-0.0592, -0.0078] | no |
| experience_memory − placebo | +0.0017 | [-0.0138, +0.0181] | yes |

| arm | steps | untagged_not_truncated | truncated | empty_retries | format failures per step |
|---|---|---|---|---|---|
| none | 7211 | 3 | 444 | 0 | 0.0620 |
| placebo | 6169 | 61 | 391 | 0 | 0.0733 |
| experience_memory | 4738 | 14 | 341 | 0 | 0.0749 |
| mismatched_target | 5311 | 4 | 566 | 0 | 0.1073 |

The process criterion fails on experience_memory − mismatched_target (-0.0324 against the tolerance 0.03); the difference comes mostly from `truncated` (responses cut at the token limit): -0.0346 per step (other parts: `untagged_not_truncated` +0.0022, `empty_retries` +0.0000).

Leakage breakdown (registered, descriptive; strata by the flags of the experience_memory record):

| stratum | n | experience_memory − placebo | experience_memory − mismatched_target |
|---|---|---|---|
| neither | 176 | +0.074 [+0.006, +0.142] (25 / 12) | +0.034 [-0.034, +0.102] (22 / 16) |
| target_in_shown_tree | 14 | +0.000 [+0.000, +0.000] (0 / 0) | +0.000 [+0.000, +0.000] (0 / 0) |
| twin_recipe | 113 | +0.150 [+0.071, +0.239] (21 / 4) | +0.053 [-0.027, +0.133] (15 / 9) |

Differences between the registered analysis (binding) and the lab's automatic analysis (secondary):

| element | registered analysis (binding) | lab's automatic analysis (secondary) |
|---|---|---|
| interval | paired bootstrap over units, 95% percentile interval, no multiplicity correction | Wald interval from paired wins / losses, family of 2 contrasts vs placebo, z = 2.241 (Bonferroni) |
| primary contrast | experience_memory − placebo | experience_memory − placebo and mismatched_target − placebo, each as a primary |
| non-inferiority experience_memory − none | decision condition (lower bound > −0.05) | descriptive only |
| content contrast experience_memory − mismatched_target | required for the label positive_experience_memory | not computed |
| process criterion | format failures per step = (untagged_not_truncated + truncated + empty_retries) / steps, pooled per arm; experience_memory − placebo and experience_memory − mismatched_target; absolute point difference <= 0.03; failure = measurement_problem | each counter separately, arm − placebo only, rule imbalance_only; truncated is not a format criterion |
| hypothesis verdicts | registered refutation texts (pre-result annotation) | executed rule (Findings table) |

**Unit-id adapter applied after data, substantively neutral.** The lab's records carry unit ids `<10 hex>~<task>` (the prefix is sha256("<experiment>|<task>")[:10] with the envelope's experiment string `textcraft-m5-em2`), while the registered analysis plans the plain task ids of `instrument/measured_units.json`; without a mapping it returns `incomplete` for every record (audit finding A14-I1). The coordinator replaces a record's unit id by the planned task id only when it equals the lab id of that task; no record is dropped, added, reordered or otherwise changed, and the pinned analysis code is unchanged (its sha256 equals the instrument pin). Records mapped: 1200 / 1200.

**Pre-result H2/H3 annotation** (written 2026-12-03T14:28:40Z, before the end of the measurement at 2026-12-03T16:03:04Z; sha256 `6bbc9325e50410a1…`): it fixed, during the measurement and before any result was seen, that (1) the H2/H3 verdicts are the refutation texts registered before the data (state by the lower bound of the interval), with the lab's executed rule shown next to them; (2) the program decision is `textcraft_m5/analysis.py` `decide`.

Under the registered primary interval the primary contrast is in state `positive_below_sesoi` (SESOI 0.12). By the registered texts: H2 (expected practical) refuted; H3 (expected positive_below_sesoi) supported. The Findings table below shows the verdicts of the lab's executed rule.

H1 and H4 are not in the pre-result annotation; their states follow their refutation texts registered before the data (the `hypothesis` records in `knowledge.jsonl`), applied to the registered intervals: H1 (expected null on experience_memory − placebo) state `positive`, refuted; H4 (expected positive on mismatched_target − placebo) state `positive`, supported.

Descriptively, the H3 mechanism (harm from the placebo rather than the content of the memory) is not supported by these data: placebo − none = +0.080 [+0.030, +0.130], so the placebo arm solved more units than no memory, not fewer, and experience_memory − none = +0.180 [+0.127, +0.233], not about 0 as the mechanism predicts. These are descriptive contrasts under the `measurement_problem` label, not a registered test.

Because the binding verdict is `measurement_problem`, these hypothesis states are conditional and are not a content result; the registry does not say whether a measurement problem suspends the hypothesis verdicts (audit finding A14-I6).

Full output of the registered analysis, its inputs and the adapter: `registered_analysis.json`.

## Results (cycle 1, n = 300 units, 4 arms)

Secondary analysis: the lab's automatic analysis (Wald intervals for the contrasts against placebo). It is not the registered analysis; the binding verdict is the registered analysis at the top of this README.

| arm | solved |
|---|---|
| experience_memory | 0.81 |
| mismatched_target | 0.77 |
| none | 0.63 |
| placebo | 0.71 |

| comparison | difference | 95% interval | gains / losses | state |
|---|---|---|---|---|
| experience_memory − placebo (primary) | +0.100 | [+0.043, +0.157] | 46 / 16 | positive |
| mismatched_target − placebo (primary) | +0.060 | [+0.005, +0.115] | 37 / 19 | positive |
| experience_memory-none | +0.180 | [+0.119, +0.241] | 65 / 11 | positive |
| mismatched_target-none | +0.140 | [+0.077, +0.203] | 59 / 17 | positive |
| placebo-none | +0.080 | [+0.024, +0.136] | 41 / 17 | positive |

## Findings (negative ones included)

Hypothesis verdicts of the lab's executed rule (secondary; the registered texts and the binding verdict are at the top of this README).

| arm | hypothesis | cycle | state | verdict | level | difference | interval | id |
|---|---|---|---|---|---|---|---|---|
| experience_memory | H1 (predicted null) | 1 | positive | refuted | developmental | +0.100 | [+0.043, +0.157] | `finding:a53967b1bf0b0183` |
| experience_memory | H2 (predicted positive) | 1 | positive | inconclusive | developmental | +0.100 | [+0.043, +0.157] | `finding:2e22c6eb0482be72` |
| experience_memory | H3 (predicted positive) | 1 | positive | inconclusive | developmental | +0.100 | [+0.043, +0.157] | `finding:f8ef018385066c82` |
| mismatched_target | H4 (predicted positive) | 1 | positive | supported | developmental | +0.060 | [+0.005, +0.115] | `finding:cbae39eef37e8862` |

## Caveats

- Measured although the reviewers' only remaining objection was statistical power (risk of an inconclusive result).
- Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm − placebo difference exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality was not shown, only not refuted.
- Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): `invalid_no_action_tag`; see the process criteria table below.

## Measurement checks (per step, by arm)

| arm | empty_retries | invalid_actions | invalid_no_action_tag | invalid_responses_dropped | tag_variant_canonical | tag_variant_case | tag_variant_half | tag_variant_lookalike | tag_variant_none | tag_variant_other_tag | tag_variant_prefixed | tag_variant_spanish | truncated | untagged_not_truncated |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| experience_memory | 0.000 | 0.585 | 0.072 | 0.367 | 0.513 | 0.000 | 0.002 | 0.000 | 0.069 | 0.000 | 0.000 | 0.001 | 0.072 | 0.003 |
| mismatched_target | 0.000 | 0.630 | 0.103 | 0.387 | 0.527 | 0.000 | 0.002 | 0.000 | 0.102 | 0.000 | 0.000 | 0.000 | 0.107 | 0.001 |
| none | 0.000 | 0.645 | 0.060 | 0.401 | 0.585 | 0.000 | 0.002 | 0.000 | 0.059 | 0.000 | 0.000 | 0.000 | 0.062 | 0.000 |
| placebo | 0.000 | 0.614 | 0.070 | 0.371 | 0.543 | 0.000 | 0.011 | 0.000 | 0.060 | 0.000 | 0.000 | 0.000 | 0.063 | 0.010 |

### Process criteria (arm − placebo, per step)

| arm | counter | kind | tolerance | difference | 95% interval | state |
|---|---|---|---|---|---|---|
| experience_memory | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| experience_memory | `invalid_no_action_tag` | behaviour | 0.03 | +0.002 | [-0.014, +0.019] | balanced |
| experience_memory | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | -0.007 | [-0.011, -0.003] | balanced |
| mismatched_target | `empty_retries` | criterion (imbalance_only) | 0.03 | +0.000 | [+0.000, +0.000] | balanced |
| mismatched_target | `invalid_no_action_tag` | behaviour | 0.03 | +0.033 | [+0.010, +0.055] | imbalanced |
| mismatched_target | `untagged_not_truncated` | criterion (imbalance_only) | 0.03 | -0.009 | [-0.012, -0.007] | balanced |

Code audit verdict: **valid** (completeness, recomputation, leakage, raw-data integrity).

## Per-episode metrics (mean by arm)

| arm | block_length_diff | content_tokens | depth | ingredient_overlap | invalid_responses_saved | k | matched_block_tokens | memory_similarity | memory_tokens | mismatched_candidates | mismatched_length_diff | no_think_answers | overlap_with_retrieved | prompt_parity_failures | prompt_parity_steps | steps | strict_rejected_steps | target_in_shown_tree | tokens | tolerant_recovered | top1_similarity | twin_recipe |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| experience_memory | 0.000 | 486.333 | 2.033 | 1.927 | 3.437 | 2.000 | 486.333 | 0.511 | 486.333 | — | — | 15.793 | — | 0.000 | 15.793 | 15.793 | 9.237 | 0.053 | 34767.527 | 0.017 | 0.535 | 0.463 |
| mismatched_target | -0.002 | 485.347 | 2.033 | 0.000 | 4.310 | 2.000 | 486.333 | 0.196 | 485.347 | 184.383 | -0.002 | 17.703 | 0.000 | 0.000 | 17.703 | 17.703 | 11.153 | 0.000 | 40013.893 | 0.000 | 0.535 | 0.053 |
| none | — | — | 2.033 | — | 5.853 | 2.000 | — | — | 0.000 | — | — | 24.037 | — | 0.000 | 24.037 | 24.037 | 15.500 | — | 43867.010 | 0.000 | — | — |
| placebo | 0.001 | 0.000 | 2.033 | — | 5.000 | 2.000 | 486.333 | — | 486.863 | — | — | 20.563 | — | 0.000 | 20.563 | 20.563 | 12.623 | — | 45339.987 | 0.000 | 0.535 | — |

## Decisions

- `decision:cf8dbbd862a1610d` (cycle 1): measured despite a power-only objection
- `decision:da9f029744e60cac` (cycle 1): rules applied to the results
- `decision:46c5af3e92db20ee` (cycle 1): program finished

## Status of each direction

- experience_memory: open
- mismatched_target: positive_below_sesoi

## Scope of the conclusions

The conclusions apply only to the task population `command-run:textcraft-m5-em2`, the arms `experience_memory`, `mismatched_target` against the placebo `placebo`, the measurement conditions of the envelope and the scale of 300 units in 1 run(s). Do not generalise to other tasks, models, prompts or scales.

Reviewer and auditor notes that did not change the protocol: 14 (in `knowledge.jsonl`, kind `discussion`).

Per-task records (one row per task × arm × seed: solved, steps, empty and untagged answers, memory tokens, the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode logs stay private.

All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.
Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.
