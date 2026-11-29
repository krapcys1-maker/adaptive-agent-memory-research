# Erratum: the "95% interval" column of ALFWORLD-LADDER-R4-V5B uses the sequential cutoff z = 2.7777

Added 2026-11-30. Package: `data/lab/autolab-alfworld-ladder-r4-v5b/` (published bytes unchanged; they are pinned by `PUBLISHED_FILES.json` and recomputed by `scripts/verify_autolab_packages.py`). This corrects a label, not a number or a verdict. Reported in the [external audit on issue #231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231#issuecomment-7260225054); our [reply](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231#issuecomment-7261541301) committed to this erratum and to the floor-plan check below.

Every number on this page is computed by `scripts/interval_cutoff_erratum.py` from the package's `per_unit.csv` (seed 0, 201 games) and checked there against the result record `result:bf55eec13b3efc05` in `knowledge.jsonl` and against the package README; `tests/test_interval_cutoff_erratum.py` regenerates this page and fails if it differs. The computation was written by a Claude model, the same family as the auditor: an internal recomputation, not an independent review.

## What is wrong

The results table of the package README (and the findings table, and the rows copied into the repository README) heads its intervals "95% interval". They are `difference ± z · SE` (paired Wald, the lab's `paired_ci`) with **z = 2.7777**, the cutoff of look 2 of 3 of the pre-registered sequential rule (cutoffs 3.8992, 2.7777, 2.2736), at which the measurement stopped. Taken one at a time, under the normal approximation and ignoring the interim looks, z = 2.7777 corresponds to 99.45% two-sided coverage, so the label understates their width.

The registered decisions were meant to use the sequential cutoff, and they did: no state, verdict or direction status changes. The 1.96 intervals below are given only so that the numbers can be read in the usual way; they are not a re-analysis and do not carry a state.

## Every interval row of the package README

Results table (each row recomputed; the published interval reproduces exactly at the stated cutoff):

| comparison | n | gains / losses | difference | published interval | cutoff used | interval at z = 1.96 | published state | excludes 0 at z = 2.7777 | excludes 0 at 1.96 |
|---|---:|---:|---:|---|---|---|---|---|---|
| `mismatched_type` − `placebo` (primary) | 201 | 19 / 16 | +0.015 | [-0.067, +0.097] | z = 2.7777 (sequential, look 2) | [-0.043, +0.073] | equivalent | no | no |
| `retrieved_task` − `placebo` (primary) | 201 | 55 / 21 | +0.169 | [+0.053, +0.285] | z = 2.7777 (sequential, look 2) | [+0.087, +0.251] | positive | yes | yes |
| `mismatched_type` − `none` | 201 | 17 / 26 | -0.045 | [-0.135, +0.045] | z = 2.7777 (sequential, look 2) | [-0.108, +0.019] | inconclusive | no | no |
| `placebo` − `none` | 201 | 19 / 31 | -0.060 | [-0.157, +0.037] | z = 2.7777 (sequential, look 2) | [-0.128, +0.009] | inconclusive | no | no |
| `retrieved_task` − `none` | 201 | 48 / 26 | +0.109 | [-0.007, +0.226] | z = 2.7777 (sequential, look 2) | [+0.027, +0.192] | inconclusive | no | yes |

At z = 1.96 the interval would exclude 0, while the published one includes it, for: `retrieved_task` − `none`. This does not change their published state.

Findings table: every row repeats the interval of a primary comparison above, at the same cutoff z = 2.7777:

| arm | hypothesis | interval | cutoff used | same as |
|---|---|---|---|---|
| retrieved_task | H1 (predicted positive) | [+0.053, +0.285] | z = 2.7777 (sequential, look 2) | `retrieved_task` − `placebo` |
| retrieved_task | H2 (predicted null) | [+0.053, +0.285] | z = 2.7777 (sequential, look 2) | `retrieved_task` − `placebo` |
| mismatched_type | H3 (predicted null) | [-0.067, +0.097] | z = 2.7777 (sequential, look 2) | `mismatched_type` − `placebo` |
| mismatched_type | H4 (predicted positive) | [-0.067, +0.097] | z = 2.7777 (sequential, look 2) | `mismatched_type` − `placebo` |

Process criteria table (arm − placebo, per step): these intervals are not z-based. They are the lab's bootstrap percentile interval (2.5th and 97.5th of 2000 resamples of games, seed 20261116), so they are 95% intervals and their label is correct. `scripts/verify_autolab_packages.py` recomputes them; this page does not repeat that.

| arm | counter | difference | published interval | method |
|---|---|---:|---|---|
| mismatched_type | `empty_retries` | +0.000 | [+0.000, +0.000] | bootstrap 95% (percentile) |
| mismatched_type | `invalid_no_action_tag` | -0.002 | [-0.018, +0.014] | bootstrap 95% (percentile) |
| mismatched_type | `untagged_not_truncated` | -0.012 | [-0.024, -0.001] | bootstrap 95% (percentile) |
| retrieved_task | `empty_retries` | +0.000 | [+0.000, +0.000] | bootstrap 95% (percentile) |
| retrieved_task | `invalid_no_action_tag` | +0.015 | [-0.004, +0.033] | bootstrap 95% (percentile) |
| retrieved_task | `untagged_not_truncated` | -0.013 | [-0.025, -0.001] | bootstrap 95% (percentile) |

Intervals quoted in the Caveats section are of the same bootstrap kind: the "Early check after the first chunk" figure comes from the same process-balance procedure applied to the first chunk of records (per_unit.csv does not record the chunks, so it is not recomputed here), and a "Measurement problem: process" figure, where present, repeats a row of the process criteria table.

## Sensitivity: standard error grouped by floor plan

Games that share an ALFWorld floor plan (the same room) may not be independent. As a sensitivity check chosen after the results were seen, the standard error is recomputed with the games grouped by floor plan (cluster-robust, factor G/(G−1)); the difference is unchanged. Floor plan = the last `-<n>` token of the scene folder in the unit id, e.g. `...~train/look_at_obj_in_light-CD-None-DeskLamp-305/trial_...` is floor plan 305 (ALFRED's scene number, `FloorPlan305`). Checked against the unit ids: all 201 ids have the five-field scene shape `<task>-<object>-<movable receptacle>-<receptacle>-<n>`, so the token is unambiguous; there are 77 floor plans.

| comparison | SE | SE by floor plan | ratio | interval at z = 2.7777, by floor plan | excludes 0 (published) | excludes 0 (by floor plan) | interval at 1.96, by floor plan |
|---|---:|---:|---:|---|---|---|---|
| `mismatched_type` − `placebo` | 0.0294 | 0.0287 | 0.98 | [-0.065, +0.095] | no | no | [-0.041, +0.071] |
| `retrieved_task` − `placebo` | 0.0417 | 0.0428 | 1.03 | [+0.050, +0.288] | yes | yes | [+0.085, +0.253] |
| `mismatched_type` − `none` | 0.0325 | 0.0325 | 1.00 | [-0.135, +0.046] | no | no | [-0.109, +0.019] |
| `placebo` − `none` | 0.0349 | 0.0362 | 1.04 | [-0.160, +0.041] | no | no | [-0.131, +0.011] |
| `retrieved_task` − `none` | 0.0421 | 0.0435 | 1.03 | [-0.011, +0.230] | no | no | [+0.024, +0.195] |

Grouping multiplies the standard error by 0.98 to 1.04.

At the published cutoff, no comparison changes whether its interval includes 0 when the standard error is grouped by floor plan.

The primary comparisons: `mismatched_type` − `placebo` [-0.065, +0.095] by floor plan (includes 0); `retrieved_task` − `placebo` [+0.050, +0.288] by floor plan (excludes 0).

## What does not change

The package files, its results, findings and their verdicts, the code audit verdict and the direction status. New packages should name the cutoff in the column header instead of "95% interval"; the README generator lives in the lab's private coordinator code, not in this repository, so that change is made there.

Reproduce: `python scripts/interval_cutoff_erratum.py` (standard library only).
