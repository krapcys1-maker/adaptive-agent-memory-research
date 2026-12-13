# Independent HARD-V1 and COMPOUND-V1B interval re-check

CPU-only first review slice for [AAMR issue #343](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/343): item 1 (all registered package contrasts) and item 5 (TextCraft unit-level interval and cluster limitation). Items 2–4 are deliberately not claimed.

## Scope and method

The script reads only the two public package directories and independently recomputes all comparison rows in each README from `per_unit.csv`: 7/7 HARD-V1 and 5/5 COMPOUND-V1B. It recomputes the three-/two-arm primary contrasts against placebo, checks the exported result object, and reconciles each README difference, gains/losses and paired interval.

The paired unit is the package's `unit` key. The first protocol seed and the single audited cycle are used. Differences use gains (A solved, B unsolved) minus losses (A unsolved, B solved), divided by paired n. The paired Wald interval uses the package's exported family-adjusted z and the same zero-variance fallback (`SE = 1/n`) as the project verifier. README values are checked at their published three-decimal precision; gains and losses must agree exactly.

## TextCraft interval and clustering limitation

At unit level, COMPOUND-V1B's primary `experience_memory − placebo` contrast is +0.260000 (97 gains, 19 losses, n=300), with family-adjusted paired interval [+0.186903, +0.333097]. The other registered primary `mismatched_target − placebo` contrast is +0.060000 (62 gains, 44 losses), interval [−0.016529, +0.136529].

A target-clustered interval is **not reproducible from the public package**: the published manifest contains no file whose path is named as a unit-to-target map, and `per_unit.csv` supplies unit identifiers and outcomes but no verified mapping used by this rechecker. This is a filename-based manifest check, not a claim that arbitrary payload content was exhaustively searched for target identifiers. Without a verified unit-to-target mapping, cluster resampling would require inventing assignments. The contribution therefore reports the unit-level result and explicitly withholds a target-clustered estimate.

## Reproduction

From the repository root:

```bash
python data/contrib/yusyer174-hard-compound-interval-recheck-2026-12-13/recheck.py
```

The script uses only the Python standard library, verifies published manifest digests, invokes each package's own `verify_provenance.py`, and checks that the primary result objects agree with the recomputation. No private raw logs, project analysis module, GPU or model/API calls are used.

## Result

All 12 published README contrasts reproduce at their declared precision. The complete results and the missing-map note are in `output.json`; a pytest executes the script and package provenance verifiers in CI.

AI assistance was used and is disclosed. This is a package-level independent recomputation, not a blind review of the study design; I already know the AAMR methodology and have seen surrounding draft context.