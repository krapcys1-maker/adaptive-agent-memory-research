# Paired per-unit comparisons (issue #169, part 1)

CPU-only, standard library. Run from the repository root:

```sh
python tools/alfworld_cpu/compare_units.py data/lab/autolab-alfworld-ladder-r4-v6/per_unit.csv --baseline placebo --candidate retrieved_task --seed 0 --cycle 1 --repeat-csv data/lab/side-runs-2026-11/v6-seed1.csv --repeat-seed 1 --output v6-comparison.csv
python -m pytest -q tests/test_alfworld_compare_units.py
```

Choose different arms and a single cycle and seed. Tables require unit, arm, seed and solved columns; solved must be binary. If a cycle column exists, multiple selected cycles are rejected. If an error column exists, selected rows must report zero errors. Exact matching by full unit ID is required; duplicates and unequal selected unit sets are rejected rather than intersected. Equal unit sets cannot establish absolute completeness: a unit omitted from every arm remains undetectable without an expected cohort manifest. Output must be a new path. Original files are read-only. CSV rows are sorted by unit; JSON on stdout includes input-byte SHA-256, arm and seed selectors and descriptive counts. A repeat table must contain the same unit IDs and both arms at a different seed. Each row records whether each arm's outcome differs in the repeat.

## Reference check

Public V6 per_unit.csv (Git blob 44d08d069f9d0fe687fedaaa032793700b805bd4; 1500 rows) and V6 seed-1 CSV (1054a782c9048234ee9fe463fe293e9e37ddc84e; 600 rows): 300 exactly paired units, seed 0 gains 72, losses 33, both solved 110, both unsolved 85, net +0.130. These counts match the V6 package README. Same-arm seed disagreement: placebo 62, retrieved_task 76, either 122. Of the gains/losses, 36/24 have disagreement; 36 gains and 9 losses retain their direction in both seeds.

These reference numbers were independently recalculated in a separate JavaScript routine on the complete public tables via the GitHub connector, after seeing the published results. The Python candidate was tested locally on synthetic fixtures and a binary projection of the paired results; the original full-data test passed as part of upstream CI on the initial head (run 47084382708, 4,250 passed / 76 skipped on each Python 3.11 and 3.12 suite, 13/13 jobs). The strengthened reference test additionally checks Git blob identity, all 1,500 and 600 data rows, arm/seed/cycle counts and uniqueness of full keys. Validation of the strengthened test is tracked separately in the PR. No new agent episodes or model calls. The flags describe observed seed variability, not per-game significance, a calibrated rung-0 noise threshold or causal attribution. Same IDs alone do not prove comparable instruments. Do not equate no observed repeat disagreement with reliability.

Scope: first part of #169 as split in comment 7318362471; no viewer or private trajectories, no changes to frozen evidence, thresholds or production code. Disclosure: OpenAI GPT-6.2 assisted implementation and analysis with prior exposure. Not a blind or independent human review.
