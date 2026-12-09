# Reproducing preprint 1

Everything in the manuscript can be rebuilt from public files in this repository, using the CPU only. No model
calls, network access, GPU, private data or sealed data are needed.

## Requirements

- Python 3.10 or later, with `numpy` and `matplotlib` (used only for the figures).
- A LaTeX distribution with `pdflatex` and `bibtex`, to typeset the PDF. The packages used are listed in
  `manuscript/main.tex`: natbib, booktabs, adjustbox, hyperref, xcolor, graphicx, amsmath.

## Steps

Run from the repository root.

```bash
# 1. Recompute every number, table and figure from the published packages, and cross-check them against the
#    laboratory's own result objects. Takes about 25 s.
python paper/preprint-1/scripts/build_evidence.py
#    Expected last line: "50/50 checks passed; outputs in paper/preprint-1"

# 2. Static checks on the LaTeX sources: undefined evidence keys, missing citations, unbalanced braces, stray
#    control characters, and decimals typed by hand.
python paper/preprint-1/scripts/check_manuscript.py
#    Expected last line: "OK"

# 3. Typeset.
cd paper/preprint-1/manuscript
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

## Where the numbers come from

| Output | Built by | From |
|---|---|---|
| `manuscript/generated/macros.tex` (every `\ev{...}` number in the text) | `build_evidence.py` | `data/lab/<package>/per_unit.csv`, `result.json`, `README.md` |
| `manuscript/generated/tab_*.tex` | `build_evidence.py` | same |
| `manuscript/figures/fig_*.pdf` | `build_evidence.py` | same |
| `derived/evidence.json` | `build_evidence.py` | same; all intervals, including those not printed |
| `derived/CHECKS.md` | `build_evidence.py` | our estimates compared with the laboratory's frozen result objects |

`scripts/programs.py` is the inventory of programs and their package paths:

- A program whose package is not public yet has `status: PENDING`.
- Every macro for such a program prints `PENDING`.
- Once the package is exported to `data/lab/`, re-running step 1 fills the numbers in. No text edit is needed.

## Statistics in brief

Full definitions are in Appendix A of the manuscript.

Primary intervals:

- Paired Wald intervals at 95% (z = 1.959964), with the standard error from the variance of the per-game paired
  differences, dividing by n.
- The laboratory's own intervals use its sequential or Bonferroni critical values. They are printed separately and
  labelled.

Sensitivity checks:

- The floor-plan-clustered standard error, with the small-sample factor sqrt(G/(G−1)).
- The paired Newcombe score interval (method 10).
- The exact McNemar test.
- A unit bootstrap: 10,000 resamples, seed 20261209.

## Known limits of reproduction

- **TEXTCRAFT-API-HAIKU-COMPOUND-V1B.** Its binding interval is clustered by target item. The public package does
  not include the unit-to-target map, so that interval is quoted from the laboratory rather than recomputed
  (`registers/missing_experiments.md`, M4). The unit-level interval is recomputed.
- **Raw episode logs.** Some packages publish them only as SHA-256 digests. The per-game tables are public; the
  episode transcripts are not always.
