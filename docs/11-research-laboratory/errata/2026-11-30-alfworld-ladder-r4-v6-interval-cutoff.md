# Erratum: the "95% interval" column of ALFWORLD-LADDER-R4-V6 uses the sequential cutoff z = 2.4166

Added 2026-11-30. Package: `data/lab/autolab-alfworld-ladder-r4-v6/` (published bytes unchanged; they are pinned by `PUBLISHED_FILES.json` and recomputed by `scripts/verify_autolab_packages.py`). This corrects a label, not a number or a verdict. Reported in the [external audit on issue #231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231#issuecomment-7260225054); our [reply](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231#issuecomment-7261541301) committed to this erratum and to the floor-plan check below.

Every number on this page is computed by `scripts/interval_cutoff_erratum.py` from the package's `per_unit.csv` (seed 0, 300 games) and checked there against the result record `result:94ed097d4ff7b15e` in `knowledge.jsonl` and against the package README; `tests/test_interval_cutoff_erratum.py` regenerates this page and fails if it differs. The computation was written by a Claude model, the same family as the auditor: an internal recomputation, not an independent review.

## What is wrong

The results table of the package README (and the findings table, and the rows copied into the repository README) heads its intervals "95% interval". They are `difference ± z · SE` (paired Wald, the lab's `paired_ci`) with **z = 2.4166**, the cutoff of look 3 of 3 of the pre-registered sequential rule (cutoffs 4.1445, 2.9524, 2.4166), at which the measurement stopped. Taken one at a time, under the normal approximation and ignoring the interim looks, z = 2.4166 corresponds to 98.43% two-sided coverage, so the label understates their width.

The registered decisions were meant to use the sequential cutoff, and they did: no state, verdict or direction status changes. The 1.96 intervals below are given only so that the numbers can be read in the usual way; they are not a re-analysis and do not carry a state.

## Every interval row of the package README

Results table (each row recomputed; the published interval reproduces exactly at the stated cutoff):

| comparison | n | gains / losses | difference | published interval | cutoff used | interval at z = 1.96 | published state | excludes 0 at z = 2.4166 | excludes 0 at 1.96 |
|---|---:|---:|---:|---|---|---|---|---|---|
| `retrieved_plan` − `placebo` (primary) | 300 | 60 / 21 | +0.130 | [+0.060, +0.200] | z = 2.4166 (sequential, look 3) | [+0.073, +0.187] | positive | yes | yes |
| `retrieved_steps` − `placebo` (primary) | 300 | 75 / 34 | +0.137 | [+0.055, +0.219] | z = 2.4166 (sequential, look 3) | [+0.070, +0.203] | positive | yes | yes |
| `retrieved_task` − `placebo` (primary) | 300 | 72 / 33 | +0.130 | [+0.049, +0.211] | z = 2.4166 (sequential, look 3) | [+0.065, +0.195] | positive | yes | yes |
| `placebo` − `none` | 300 | 25 / 42 | -0.057 | [-0.122, +0.009] | z = 2.4166 (sequential, look 3) | [-0.110, -0.004] | inconclusive | no | yes |
| `retrieved_plan` − `none` | 300 | 51 / 29 | +0.073 | [+0.002, +0.145] | z = 2.4166 (sequential, look 3) | [+0.015, +0.131] | positive | yes | yes |
| `retrieved_steps` − `none` | 300 | 62 / 38 | +0.080 | [+0.000, +0.160] | z = 2.4166 (sequential, look 3) | [+0.015, +0.145] | positive | yes | yes |
| `retrieved_task` − `none` | 300 | 64 / 42 | +0.073 | [-0.009, +0.156] | z = 2.4166 (sequential, look 3) | [+0.007, +0.140] | inconclusive | no | yes |

At z = 1.96 the interval would exclude 0, while the published one includes it, for: `placebo` − `none`, `retrieved_task` − `none`. This does not change their published state.

`retrieved_steps` − `none`: the published bound prints as +0.000 but is +0.000224, so the interval excludes 0 by less than the printed precision.

Findings table: every row repeats the interval of a primary comparison above, at the same cutoff z = 2.4166:

| arm | hypothesis | interval | cutoff used | same as |
|---|---|---|---|---|
| retrieved_task | H1 (predicted positive) | [+0.049, +0.211] | z = 2.4166 (sequential, look 3) | `retrieved_task` − `placebo` |
| retrieved_steps | H2 (predicted positive) | [+0.055, +0.219] | z = 2.4166 (sequential, look 3) | `retrieved_steps` − `placebo` |
| retrieved_plan | H3 (predicted null) | [+0.060, +0.200] | z = 2.4166 (sequential, look 3) | `retrieved_plan` − `placebo` |

Process criteria table (arm − placebo, per step): these intervals are not z-based. They are the lab's bootstrap percentile interval (2.5th and 97.5th of 2000 resamples of games, seed 20261116), so they are 95% intervals and their label is correct. `scripts/verify_autolab_packages.py` recomputes them; this page does not repeat that.

| arm | counter | difference | published interval | method |
|---|---|---:|---|---|
| retrieved_plan | `empty_retries` | +0.000 | [+0.000, +0.000] | bootstrap 95% (percentile) |
| retrieved_plan | `invalid_no_action_tag` | +0.047 | [+0.033, +0.061] | bootstrap 95% (percentile) |
| retrieved_plan | `untagged_not_truncated` | +0.042 | [+0.032, +0.052] | bootstrap 95% (percentile) |
| retrieved_steps | `empty_retries` | +0.000 | [+0.000, +0.000] | bootstrap 95% (percentile) |
| retrieved_steps | `invalid_no_action_tag` | +0.032 | [+0.015, +0.047] | bootstrap 95% (percentile) |
| retrieved_steps | `untagged_not_truncated` | -0.003 | [-0.013, +0.006] | bootstrap 95% (percentile) |
| retrieved_task | `empty_retries` | +0.000 | [+0.000, +0.000] | bootstrap 95% (percentile) |
| retrieved_task | `invalid_no_action_tag` | +0.025 | [+0.011, +0.039] | bootstrap 95% (percentile) |
| retrieved_task | `untagged_not_truncated` | -0.003 | [-0.014, +0.007] | bootstrap 95% (percentile) |

Intervals quoted in the Caveats section are of the same bootstrap kind: the "Early check after the first chunk" figure comes from the same process-balance procedure applied to the first chunk of records (per_unit.csv does not record the chunks, so it is not recomputed here), and a "Measurement problem: process" figure, where present, repeats a row of the process criteria table.

## Sensitivity: standard error grouped by floor plan

Games that share an ALFWorld floor plan (the same room) may not be independent. As a sensitivity check chosen after the results were seen, the standard error is recomputed with the games grouped by floor plan (cluster-robust, factor G/(G−1)); the difference is unchanged. Floor plan = the last `-<n>` token of the scene folder in the unit id, e.g. `...~train/look_at_obj_in_light-CD-None-DeskLamp-305/trial_...` is floor plan 305 (ALFRED's scene number, `FloorPlan305`). Checked against the unit ids: all 300 ids have the five-field scene shape `<task>-<object>-<movable receptacle>-<receptacle>-<n>`, so the token is unambiguous; there are 94 floor plans.

| comparison | SE | SE by floor plan | ratio | interval at z = 2.4166, by floor plan | excludes 0 (published) | excludes 0 (by floor plan) | interval at 1.96, by floor plan |
|---|---:|---:|---:|---|---|---|---|
| `retrieved_plan` − `placebo` | 0.0290 | 0.0324 | 1.12 | [+0.052, +0.208] | yes | yes | [+0.066, +0.194] |
| `retrieved_steps` − `placebo` | 0.0339 | 0.0327 | 0.96 | [+0.058, +0.216] | yes | yes | [+0.073, +0.201] |
| `retrieved_task` − `placebo` | 0.0333 | 0.0345 | 1.04 | [+0.047, +0.213] | yes | yes | [+0.062, +0.198] |
| `placebo` − `none` | 0.0271 | 0.0278 | 1.03 | [-0.124, +0.011] | no | no | [-0.111, -0.002] |
| `retrieved_plan` − `none` | 0.0295 | 0.0371 | 1.26 | [-0.016, +0.163] | yes | no | [+0.001, +0.146] |
| `retrieved_steps` − `none` | 0.0330 | 0.0368 | 1.12 | [-0.009, +0.169] | yes | no | [+0.008, +0.152] |
| `retrieved_task` − `none` | 0.0341 | 0.0369 | 1.08 | [-0.016, +0.162] | no | no | [+0.001, +0.146] |

Grouping multiplies the standard error by 0.96 to 1.26.

At the published cutoff, grouping by floor plan changes whether the interval includes 0 for: `retrieved_plan` − `none` ([+0.002, +0.145] → [-0.016, +0.163]), `retrieved_steps` − `none` ([+0.000, +0.160] → [-0.009, +0.169]). Their published state stays as registered (the registered analysis treats games as independent); we read them as sensitive to this grouping, not as wrong. None of them is a primary comparison.

The primary comparisons: `retrieved_plan` − `placebo` [+0.052, +0.208] by floor plan (excludes 0); `retrieved_steps` − `placebo` [+0.058, +0.216] by floor plan (excludes 0); `retrieved_task` − `placebo` [+0.047, +0.213] by floor plan (excludes 0).

## What does not change

The package files, its results, findings and their verdicts, the code audit verdict and the direction status. New packages should name the cutoff in the column header instead of "95% interval"; the README generator lives in the lab's private coordinator code, not in this repository, so that change is made there.

Reproduce: `python scripts/interval_cutoff_erratum.py` (standard library only).
