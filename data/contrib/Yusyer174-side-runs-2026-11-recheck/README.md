# Outside public-table recheck for issue #261 (partial)

Source revision: `b02b69752bd1dd9e1eae83507e0be04d6f550360`. Prepared with OpenAI GPT-6.2 assistance after reading the published tables; not a blind review, independent human review, new model experiment, or replication of agent execution. No original project analysis code was reused. No frozen inputs are modified.

## Reproduce

From the repository root with Node.js 18+:

```sh
node data/contrib/Yusyer174-side-runs-2026-11-recheck/recheck.mjs > recheck-observed.json
diff -u data/contrib/Yusyer174-side-runs-2026-11-recheck/output.json recheck-observed.json
```

The script verifies the Git blob hashes of the 14 input tables and fails on duplicate unit/arm/seed keys, invalid binary outcomes or unmatched two-seed sets. It uses complete pairs and removes the documented length-rule exclusions by unit for Q2/Q3. The sensitivity rows remove all 20 qualification-pilot units. Exact McNemar uses the two-sided binomial tail on discordant pairs, Holm adjusts the two primaries, and Newcombe method 10 combines Wilson bounds with continuity-corrected correlation. The t intervals use fixed 97.5% Student-t quantiles for df 299, 150 and 148 (SciPy quantiles, precomputed); each game, not seed, is the unit. Differences of differences use a normal interval with separate sample variances.

## Results and limitations

- 45 paired comparisons (including the 20 side-study interval rows, 12 seed rows, 11 D8 contrasts and 2 DeepSeek pilots).
- Three V6 two-seed t intervals and five normal difference-of-differences intervals.
- Six pilot/main arm-count summaries, selected exploratory stratum point estimates and DS2 gain shares.
- 2 machine-flagged discrepancies against explicitly encoded published values; see `output.json`. All mismatches are retained rather than suppressed. Line labels L refer to the documents at the pinned revision: side-study labels to `docs/11-research-laboratory/side-studies-2026-11.md`, D8 labels to `docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md`; V5/V6 seed rows correspond to their respective addenda tables.
- The calculation was executed using the connector-fetched table text in a JavaScript runtime. The Node filesystem wrapper and its blob-verification gate have not yet been executed on a full checkout; neither project CI nor an independent human review is claimed. The output is rounded to 10 significant digits for portability.
- This is not completion of #261. The exact original bootstrap stream, remaining descriptive claims and original sequential intervals are not verified here. Side-run step counts, format counters, exact source overlap/exposure, costs, error causes and private run plans cannot be reconstructed from solved-only tables. Published seed-0 package step data do not establish the corresponding side-run steps. The public table checks do not establish causality or generalization.

## Additional checks

The supplemental function recomputes all six seed-agreement correlations, V6 net gains by task type, NEMO-FLOOR and NEMO-1 solve counts by type, and DS-HARD-2 S6 cross-run rates. It also runs an explicitly seeded 20,000-replicate paired percentile bootstrap, stratified by game type for exploratory differences, and jointly resamples all arms for gain shares. Published endpoints are shown alongside the new estimates, not treated as exact matches: original random stream and implementation are not available. These are exploratory checks, not new confirmatory claims. Zero denominators are counted and omitted from the ratio bootstrap. Any flagged disagreement appears in `supplement.mismatches`.
