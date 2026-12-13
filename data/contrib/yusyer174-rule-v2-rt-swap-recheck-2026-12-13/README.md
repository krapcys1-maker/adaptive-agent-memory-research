# Independent RULE-V2 and RT-SWAP re-check

CPU-only, public-package-only contribution for [AAMR issue #355](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/355).

## Scope

- Recompute per-arm solve rates from each public `per_unit.csv`.
- Recompute every comparison row in both package READMEs: 7/7 for RULE-V2 and 5/5 for RT-SWAP.
- Recompute the six additional paired contrasts accepted in the issue comment and label registered versus exploratory/descriptive contrasts.
- Verify all published-file manifest digests, the package knowledge digest, and the canonical-object SHA-256 / parent-order checks.

## Method

The paired unit is the package's `unit` key. The first protocol seed and the single audited cycle are used. For ordered contrast A − B, gains are A solved / B unsolved; losses are A unsolved / B solved; the difference is `(gains − losses) / n`.

The interval is the package's paired Wald interval using the `z` value exported in the package result. This preserves the family adjustment used in the published README, rather than substituting an unadjusted 1.96. Zero variance uses the package rule `SE = 1/n`. README differences and interval endpoints are compared at the published three-decimal precision; gains and losses must match exactly.

Two RULE-V2 contrasts are identified in its protocol rationale as coordinator analyses outside the lab's registered family. The type_rule_bare and retrieved_self comparisons are descriptive. The RT-SWAP `retrieved_task − mismatched_target` content contrast is explicitly described by its protocol as outside the registered variant-versus-placebo hypothesis family. For these additional contrasts, the package's `z` is reused for numerical comparability; this does not register them or establish a new multiplicity correction.

## Run

From the repository root:

```bash
python data/contrib/yusyer174-rule-v2-rt-swap-recheck-2026-12-13/recheck.py
```

The script uses only the Python standard library, reads only the two public package folders, and invokes each package's own `verify_provenance.py`. It makes no model/API calls and needs no GPU.

## Current independent result

- RULE-V2: 300 paired units, seed 0, family size 3; all 7 README contrasts reproduce.
- RT-SWAP: 240 paired units, seed 0, family size 2; all 5 README contrasts reproduce.
- The six requested contrasts and the full recomputed README tables are recorded in `output.json`.
- The script checks every published manifest file digest and the `knowledge.jsonl` digest, then invokes each package's own `verify_provenance.py`. It does not independently reconstruct the provenance-object hash chain or parent ordering; those checks belong to the package verifier.

AI assistance was used and is disclosed. This is a package-level independent recomputation, not a blind review of the study design.