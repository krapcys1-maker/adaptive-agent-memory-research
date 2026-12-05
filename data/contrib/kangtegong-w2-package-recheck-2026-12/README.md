# Independent CPU re-check of the W2 package (#289)

Status: retrospective verification of the published ALFWORLD-LADDER-R4-V6-W2
package (`data/lab/autolab-alfworld-ladder-r4-v6-w2`). Source revision
`98a48d21d9c80d985f66ad0453809f12375c0e74` (main at the time of the check).
Submitted by @kangtegong for
[#289](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/289),
claimed and approved on the issue. No GPU, no model calls, no frozen file
touched; everything below was computed from the package's published files on
CPU with the Python standard library.

## Reproduction

From a full AAMR checkout, with any recent Python 3 (standard library only;
run under 3.12 and 3.13):

```sh
python scripts/verify_autolab_packages.py --package data/lab/autolab-alfworld-ladder-r4-v6-w2
python data/contrib/kangtegong-w2-package-recheck-2026-12/recheck.py
```

The first command is the project's own verifier; at the revision above it
reports **422 passed, 0 FAILED, 29 not verifiable from the package, 0
warnings** and exit code 0 for W2 (its full output is committed as
[`verifier_output.txt`](verifier_output.txt)). The second is this re-check: a separate
implementation (standard library only, ~390 lines) that reads `per_unit.csv`,
`knowledge.jsonl` and `sensitivity.json`, recomputes every headline number,
and compares each with the published value at the precision the package
stores. Its full output is committed as [`output.txt`](output.txt): **93
comparisons, 93 matched within rounding, 0 differ**, exit code 0.

The lab's constants (bootstrap seed 20261116, 2000 replicates, percentile
interval, process tolerance 0.03, Wald interval for paired proportions,
z = 1.96 for family size 1, SESOI 0.12) are taken from the labelled "lab
default" block of `scripts/verify_autolab_packages.py`; they are not stated
inside the package itself.

## 1. Headline numbers

Unit counts first: the protocol's `n_units` 206 equals the run's unit list,
and `per_unit.csv` holds exactly one row per unit, arm and seed — 618 rows,
206 analysed rows in each of the three arms (matches). The table rows below
are each marked against the published value at its own precision.

| Published (README / registry) | Recomputed | Formula | Verdict |
|---|---|---|---|
| solved `experience_memory` 0.56 | 115/206 = 0.558252 | solved rows / 206 | matches within rounding |
| solved `none` 0.58 | 119/206 = 0.577670 | " | matches within rounding |
| solved `placebo` 0.51 | 106/206 = 0.514563 | " | matches within rounding |
| em − placebo +0.044 [−0.025, +0.113], 31/22, equivalent | +0.043689 [−0.025319, +0.112698], 31 gains / 22 losses, equivalent | d = (G−L)/n; Wald SE = √((G+L)/n − d²)/√n; z = 1.96; states vs SESOI 0.12 | matches within rounding (registry at 6 decimals: exact) |
| em − none −0.019 [−0.093, +0.054], 28/32, equivalent | −0.019417 [−0.093068, +0.054233], 28/32, equivalent | " | matches within rounding (6 decimals exact) |
| placebo − none −0.063 [−0.131, +0.004], 19/32, inconclusive | −0.063107 [−0.130504, +0.004291], 19/32, inconclusive | " | matches within rounding (6 decimals exact) |

The registry's `result` object (diff, interval, gains, losses, n,
discordance, state, all at 6 decimals) matches exactly for all three
contrasts, so H1 refuted / H2, H3 supported follows from the recomputed
intervals as published.

The README's measurement-checks table (per-step rates, sum of the counter
over the arm / sum of steps), recomputed next to the published 3-decimal
values — every cell matches within rounding:

| Counter per step | `experience_memory` pub / recomputed | `none` pub / recomputed | `placebo` pub / recomputed |
|---|---|---|---|
| `empty_retries` | 0.000 / 0.000000 | 0.000 / 0.000000 | 0.000 / 0.000000 |
| `invalid_actions` | 0.358 / 0.358467 | 0.236 / 0.235953 | 0.278 / 0.277824 |
| `invalid_no_action_tag` | 0.166 / 0.165977 | 0.100 / 0.100042 | 0.153 / 0.153239 |
| `truncated` | 0.116 / 0.115556 | 0.090 / 0.089674 | 0.099 / 0.098976 |
| `untagged_not_truncated` | 0.052 / 0.052261 | 0.011 / 0.011209 | 0.056 / 0.055786 |

The same holds for the 36 registry `rates` entries (12 metrics × 3 arms,
stored at 4 decimals; the row-by-row PASS list is in `output.txt`, section
2), and for the README's per-episode means — all 13 match within rounding:

| Per-episode mean | Published | Recomputed |
|---|---|---|
| em steps / memory_tokens / content_tokens | 31.675 / 899.534 / 819.534 | 31.674757 / 899.533981 / 819.533981 |
| em matched_block_tokens / sources_parity | 899.534 / 1.000 | 899.533981 / 1.000000 |
| em top1_similarity / memory_similarity / tokens | 0.698 / 0.618 / 90637.699 | 0.697719 / 0.618496 / 90637.699029 |
| placebo steps / memory_tokens / tokens | 35.068 / 899.869 / 100131.432 | 35.067961 / 899.868932 / 100131.432039 |
| none steps / tokens | 34.646 / 68639.490 | 34.645631 / 68639.490291 |

## 2. Format counters and process balance (all matched, bootstrap exact)

Reproducing the seeded bootstrap (seed 20261116, one shared sample list of
2000 resamples of the 206 paired units, ratio-of-sums rates, percentile
interval, tolerance 0.03) gives, for every one of the 12 registry metrics,
the published difference, interval and state to the stored 4 decimals:

| Counter | Class | diff/step (recomputed) | 95% bootstrap CI | State (= published) |
|---|---|---:|---|---|
| `empty_retries` | pre-registered criterion | +0.000000 | [0, 0] | balanced |
| `untagged_not_truncated` | pre-registered criterion | −0.003526 | [−0.015266, +0.008329] | balanced |
| `invalid_no_action_tag` | behaviour counter | +0.012738 | [−0.007009, +0.031988] | unresolved |
| `truncated` | step counter | +0.016580 | [−0.004114, +0.037532] | unresolved |
| `invalid_actions` | step counter | +0.080644 | [+0.051007, +0.111209] | imbalanced |
| `prompt_parity_mismatch_steps` | step counter | +0.000000 | [0, 0] | balanced |
| `prompt_parity_steps` | step counter (= steps) | +0.000000 | [0, 0] | balanced |
| `min_tokens` | episode-level value | +0.024439 | [+0.011221, +0.039723] | unresolved |
| `content_tokens` | episode-level value | +25.873410 | [+24.168298, +27.837980] | imbalanced |
| `matched_block_tokens` | episode-level value | +2.747918 | [+1.266166, +4.450593] | imbalanced |
| `sources_parity` | episode-level value | — (one-sided: placebo empty) | — | not_computable |
| `package_excluded_items` | episode-level value | — (one-sided: placebo empty) | — | not_computable |

Classification under the pre-registered `imbalance_only` format rule (a
criterion fails only if |difference| exceeds its tolerance 0.03 AND the 95%
interval excludes 0): `empty_retries` (+0.000000, interval [0, 0] containing
0) and `untagged_not_truncated` (−0.003526, within tolerance, interval
containing 0) each fail neither condition — both **balanced**, as published,
so no format criterion fails and no format erratum is triggered. The behaviour counter
`invalid_no_action_tag` is **unresolved**, which under `imbalance_only` does
not flag a measurement problem. This reproduces the README's process-criteria
lines (+0.000 [0, 0]; +0.013 [−0.007, +0.032]; −0.004 [−0.015, +0.008]).

What additional data would settle each counter the registry leaves
`unresolved` (point estimates taken as they stand, intervals shrinking with
√pairs):

- `invalid_no_action_tag` (+0.0127, hi +0.0320 just above tol 0.03): roughly
  1.3× the pairs (~270 paired episodes), e.g. one further seed on a subset,
  would be expected to bring the upper end inside ±0.03 — or exclude zero.
  Worth noting: per episode the direction reverses (em 5.26 vs placebo 5.37
  untagged answers per episode, −0.12), so part of the per-step excess is the
  denominator (em takes 3.4 fewer steps per episode), not more events.
- `truncated` (+0.0166 [−0.0041, +0.0375]): about 2.4× the pairs (~500
  paired episodes) for an interval inside ±0.03 at the same point estimate.
  Here the per-episode direction agrees (em +0.19 truncations per episode),
  so more data could equally resolve it to a real behaviour difference.
- `min_tokens` (+0.0244 [+0.0112, +0.0397]): **no additional data is needed**
  — see the next section; the package itself shows the difference is an
  arithmetic artefact of the step denominator.

## 3. The process-balance erratum (PR #285), per step and per episode

The erratum of 2026-12-01 says the registry's `process_balance` block divides
per-episode-constant values by steps, so two entries are artefacts of the
arms' different step counts (em 31.675 vs placebo 35.068 steps per episode;
totals 6525 vs 7224). Both reproduce exactly, side by side:

| Value | Per step (as in the registry) | Per episode (same rows) |
|---|---|---|
| `sources_parity`, em | 206 × 1.0 / 6525 steps = **0.031571 → 0.0316** | **1.0 in every one of the 206 episodes** (placebo: not reported) |
| `matched_block_tokens`, em vs placebo | **28.3991 vs 25.6512, diff +2.7479 [+1.2662, +4.4506], "imbalanced"** | **identical in both arms in every episode** (per-game difference 0 everywhere; mean 899.534) |

The placebo length-matching that the erratum cites also reproduces: per game,
`memory_tokens` placebo − em ranges −4 to +5 tokens, mean +0.335, maximum
relative gap 0.008 (0.8%); `block_length_diff` ≤ 0.008 in every row; means
899.534 (em) vs 899.869 (placebo). So the auditor-note reading corrected by
the erratum (the placebo block "on average about 10% shorter") is indeed
wrong, and the two listed registry values say nothing about delivery: the
erratum's explanation holds.

### Other registry values that mix units in the same way

Scanning all 12 metrics for per-episode quantities divided by steps
(`output.txt`, section 5 table):

- **`min_tokens` is a third entry of the same artefact class, not listed in
  the erratum.** It is the sampler setting, constant 8 in every row of every
  arm; the per-episode difference is exactly 0. The registry still publishes
  diff +0.0244 [+0.0112, +0.0397], state "unresolved" — that is
  8·206/6525 − 8·206/7224, purely the step denominator, and the bootstrap
  interval excludes 0 because the step totals differ stably. Unlike the two
  erratum entries it carries an affirmative (if mild) "unresolved" state, so
  it may be worth adding to the erratum's list for completeness.
- `content_tokens` (diff +25.87/step, "imbalanced") is also an episode-level
  quantity (em mean 819.534 tokens of memory content; placebo reports 0)
  divided by steps. Here the imbalance is real on the episode scale — the
  placebo arm has no memory content by design — but the per-step magnitude is
  not an interpretable rate either.
- `package_excluded_items` (em all 0, placebo not reported) and
  `sources_parity` are one-sided and published as `not_computable` with no
  number, so nothing further to correct.
- `prompt_parity_steps` equals `steps` in every row (rate 1.0 = steps/steps),
  which is consistent, not an artefact.

No other registry value mixing per-episode and per-step units was found.

## 4. Instrument sensitivity (positive control)

The README's "oracle − placebo = +0.367, n = 30 (passed)" is free text the
project verifier does not check; `sensitivity.json` allows a consistency
check of the aggregates: diff 0.366667 = (12 gains − 1 loss)/30; solve rates
0.8333 = 25/30 and 0.4667 = 14/30 with 25 − 14 = gains − losses; p_sign
0.00170898 = one-sided sign test P(X ≥ 12 | 13, ½); verdict "pass" since
0.3667 ≥ min_diff 0.24 at the first look (n_first 30). All matched. The
package also contains an earlier certificate with verdict "fail": its
reason_code is `not_evaluated` (an environment failure before the oracle
rung, quoted in the certificate), not a measurement failure; the passing
certificate is a complete rerun.

## 5. What could not be recomputed

Measured by me (this folder): everything in sections 1–4 above, from
`per_unit.csv`, `knowledge.jsonl` and `sensitivity.json`. Cited from the
package without independent verification:

- the raw episode logs (`private/…/raw/c1/raw.jsonl`), the 5 withheld private
  files, and the original hashes of the 9 path-redacted objects — private by
  design, so the audit's `raw_integrity`, `recompute`, `fresh_units` and
  `leakage` checks are taken on trust (my recomputation from `per_unit.csv`
  is the public counterpart of `recompute`);
- the per-unit outcomes behind the sensitivity certificate (only its
  aggregates are published, so section 4 is consistency, not recomputation);
- the design calibration (`calibration:…`, power 0.8225 at the SESOI) and the
  `rule_null_calibration` simulation — their specifications are not in the
  package;
- the findings' "rozwojowy" level, the arm status "closed", role/model call
  counts and role notes — rules over the lab's program history, not over this
  package;
- the three unused per-unit columns (`mismatched_length_diff`,
  `overlap_with_retrieved`, `n_memory_sources`) — no published number derives
  from them.

This matches the verifier's 29 N/V items; nothing not on that list turned out
to be unverifiable.

## Scope, limits and credit

- Summary: **every number recomputable from the published package matches
  within rounding — 93/93 in this re-check, 422 PASS / 0 FAIL in the project
  verifier — including an exact reproduction of all seeded bootstrap
  intervals; the #285 erratum is verified; one additional registry value
  (`min_tokens`) shows the same per-step artefact and could be added to it.**
- This is a separately implemented recomputation, written after exposure to
  the published values, of the published algorithms — not a blind reanalysis,
  a re-run of the agents, or a check of the private raw logs. No frozen file
  or prior PR is modified; no new experimental claim is made.
- Credit for identifying the process-balance artefact remains with the
  erratum and PR #285; this folder only verifies it and extends its list by
  one entry.

Per [`AUTHORSHIP.md`](../../../AUTHORSHIP.md), please credit this re-check to
**Minchul Kang** (Korea University; GitHub
[@kangtegong](https://github.com/kangtegong); mckang@os.korea.ac.kr).
