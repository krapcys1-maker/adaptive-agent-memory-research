# Reproducing preprint 1

The tables, figures and `\ev{...}` numbers of the manuscript can be rebuilt from public files in this repository, using
the CPU only. A few numbers are quoted from package READMEs and are listed as warnings by step 2; see also the known
limits below. No model
calls, network access, GPU, private data or sealed data are needed.

## Requirements

- Python 3.12 (the build was run with 3.12.10; other versions may differ in the last digit of float sums), with
  `matplotlib==3.10.8` for the figures (the version named in the committed figure PDFs; other versions write
  different figure files). Everything else is the standard library. `git` must be on the path (the instrument
  table hashes the tracked files).
- A LaTeX distribution with `pdflatex` and `bibtex`, to typeset the PDF. The packages used are listed in
  `manuscript/main.tex`: geometry, fontenc, inputenc, lmodern, microtype, amsmath, amssymb, booktabs, array, float, caption, graphicx,
  xcolor, adjustbox (which also needs collectbox), natbib, hyperref, enumitem. Tectonic also builds the PDF from the manuscript directory. The script `check_manuscript.py` catches undefined keys, citations, references and unescaped underscores.

## Steps

Run from the repository root.

```bash
# 1. Recompute every number, table and figure from the published packages, and cross-check them against the
#    laboratory's own result objects. Takes about 40 s on an idle machine.
python paper/preprint-1/scripts/build_evidence.py
#    Expected last line: "331/331 checks passed; outputs in paper/preprint-1"

# 2. Static checks on the LaTeX sources: undefined evidence keys, missing citations, unbalanced braces, stray
#    control characters, unescaped underscores, references to undefined labels, and decimals typed by hand
#    (warnings only; the remaining warnings are quoted design constants and values quoted from package READMEs).
python paper/preprint-1/scripts/check_manuscript.py
#    Expected last line: "OK"

# 3. Typeset.
cd paper/preprint-1/manuscript
pdflatex main && bibtex main && pdflatex main && pdflatex main
```

## Where the numbers come from

| Output | Built by | From |
|---|---|---|
| `manuscript/generated/macros.tex` (every `\ev{...}` number in the text) | `build_evidence.py` | `data/lab/<package>/per_unit.csv`, `knowledge.jsonl` (protocol, run, result and finding objects), `registered_analysis.json` (EM7); `data/lab/side-runs-2026-11/*.csv`; `data/contrib/placebo-v4-*/`; `data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/`; `data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/` |
| `manuscript/generated/tab_*.tex` | `build_evidence.py` | same |
| `manuscript/figures/fig_*.pdf` | `build_evidence.py` | same |
| `derived/evidence.json` | `build_evidence.py` | same; all intervals, including those not printed |
| `derived/textcraft_cluster.json`, `manuscript/generated/tab_cluster.tex` | `scripts/textcraft_cluster.py`, called by `build_evidence.py` | `data/lab/autolab-textcraft-api-haiku-{compound-v1b,rt-swap-v1}/per_unit.csv` and `paper/preprint-1/data/textcraft_unit_targets.csv` |
| the failure numbers of section 6, the split of C20 by goal words and the stricter leakage analysis | `scripts/audit_supplement.py`, called by `build_evidence.py` | `data/contrib/` (episode records of the Qwen3-4B repeat and of B03 and B07), `tools/alfworld_cpu/failure_tags.py`, the TextCraft and REP-T20-V1B tables |
| numbers added after the comparison with the released data (`registers/review_log.md`, rows D) | `scripts/consistency_analyses.py`, called by `build_evidence.py` | same inputs, plus the public banks and goals in `tools/alfworld_ladder/{v5b,v6}/data/` |
| `pooled/gap-without-double/*` and `double/*` (Appendix B2 without 17 games) | `scripts/double_placement.py`, called by `build_evidence.py` | the four Haiku ALFWorld tables and `paper/preprint-1/data/double_placement_games.csv`; `--find` rebuilds this list from ALFWorld's game files |
| `double/all/*` (all ALFWorld programs without 32 games, section 7) | `scripts/double_placement.py`, called by `build_evidence.py` | the ALFWorld packages and `paper/preprint-1/data/double_placement_all_programs.csv`; `--find-all` rebuilds this list |
| `split/*`, `models/*`, `bank/*`, `tab_qwen_rule.tex`, `tab_hint_split.tex` (section 5, RQ6) | `scripts/hint_split.py`, called by `build_evidence.py` | episode records and own banks of the two Qwen repeats, `tools/alfworld_ladder/v6/data/bank.jsonl`, `tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv` |
| `StaleFour/*`, `StaleNine/*`, `RelFour/*`, `RelNine/*`, `models/stale/*`, `models/rel/*`, `tab_stale.tex`, `tab_relevance.tex` (section 5, RQ6) | `scripts/place_tests.py`, called by `build_evidence.py` | `data/contrib/stale357-kangtegong-2026-12/`, `data/contrib/relevance-qwen35-9b-kangtegong/`, `data/lab/alfworld-relevance-v1/per_unit.csv`, `tools/alfworld_ladder/rule_v2/src/relevance_analysis.py`, `tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv` |
| `RuleSeeds/*`, `Masked/*`, `PlacesNine/*`, `PlacesZero/*`, `ShortFour/*` (section 5, RQ6; section 7) | `scripts/seed_places.py`, called by `build_evidence.py` | `data/contrib/rulev2-qwen35-9b-kangtegong-seeds-1-2/`, `data/contrib/masked54-qwen35-9b-kangtegong/`, `data/contrib/places404-qwen35-9b-kangtegong/`, `data/contrib/places404-seed0-qwen35-9b-kangtegong/` (each with its `analysis.py`), `data/lab/alfworld-short-v1/` (with its `check.py`), `tools/alfworld_ladder/rule_v2/src/places_agent.py` |
| `RuleSeedsFour/*`, `models/seeds/*` (section 5, RQ6; section 7) | `scripts/seed_places.py`, called by `build_evidence.py` | `data/contrib/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/` (with its `analysis.py`), seed 0 in `data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/` |
| `ConfFour/*`, `ConfNine/*`, `Conf/*`, `models/conf/*`, `tab_confirm.tex`, `tab_confirm_wins.tex`, `tab_confirm_pairs.tex` (section 5, the confirmation) | `scripts/confirm_games.py`, called by `build_evidence.py` | `data/lab/alfworld-confirm-285-qwen3-4b/`, `data/lab/alfworld-confirm-285-qwen35-9b/` (each with its `check.py`), `tools/alfworld_ladder/rule_v2/data/confirm_blocks.csv` |
| `ConfFour/format/*`, `ConfNine/format/*`, `tab_confirm_format.tex` (section 5, the confirmation) | `scripts/confirm_format.py`, called by `build_evidence.py` | the same two packages and `paper/preprint-1/data/confirm_answer_format.csv` |
| `Clear/*`, `Science/*` and the counts, differences and item-clustered intervals of `Syntax/*` (section 5, RQ5) | `scripts/other_tasks.py`, called by `build_evidence.py` | `data/lab/textcraft-clear-v1/` (with its `check.py`), `data/lab/scienceworld-walkthrough-haiku-v1/`, `data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c1/` to `-c8/`, `data/contrib/textcraft-syntax-qwen35-9b-kangtegong-tune/`; the intervals of `Clear/*` are read from the package README and repeated within 0.6 points |
| `tab_example.tex`, `tab_shares.tex`, `fig_design.pdf`, `fig_main.pdf`, `fig_speed.pdf`, `fig_place.pdf` (sections 4 and 5) | `scripts/readable.py`, called by `build_evidence.py` | the blocks of one game and the bank in `tools/alfworld_ladder/`; the tables and figures use only numbers that the build has already computed for `Conf*`, `Uns*` and the place tests, and the curves of `fig_speed.pdf` are counted from the three `per_episode.csv` files of the first confirmation and checked against its counts of wins |
| `First/*` (section 5, time budget) | `scripts/first_steps.py`, called by `build_evidence.py` | `data/lab/alfworld-first-steps-300-qwen3-4b/` (with its `check.py`) |
| `PP/*` (section 5, RQ3: place or procedure) | `scripts/place_procedure.py`, called by `build_evidence.py`; it also recounts the wins and every contrast it uses from the raw records | `data/lab/alfworld-place-or-procedure-134-luna/` (with its `check.py`) |
| `WordFour/*`, `WordNine/*`, `Word/*` (section 5, which content: the wording of the goal) | `scripts/goal_wording.py`, called by `build_evidence.py`; it also counts the shares again from the table of episodes; its checks are in `derived/CHECKS-goal-wording.md` and come on top of the number in step 1 | `data/lab/alfworld-goal-wording-137/` (with its `check.py`) |
| `Dated/*` (Appendix C, notes that go out of date) | `scripts/dated_notes.py`, called by `build_evidence.py`; it runs the four `check.py` files and counts the shares again; its checks are in `derived/CHECKS-dated-notes.md` and come on top of the number in step 1 | `data/lab/alfworld-dated-notes-217-qwen3-4b/`, `data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/`, `data/lab/alfworld-note-order-180-qwen3-4b/`, `data/lab/alfworld-old-lesson-121-qwen3-4b/` |
| `Fail*/*`, `Lesson/*`, `Story/*`, `Misfit/*`, `Parts/*`, `Cond/*` (section 5, the wording of a short note), `Kone/*` (Appendix H, K1) | `scripts/short_notes.py`, called by `build_evidence.py`; it runs the first six `check.py` files and counts the shares again; the intervals of K1 are computed by `scripts/repeat_intervals.py`; its checks are in `derived/CHECKS-short-notes.md` and come on top of the number in step 1 | `data/lab/alfworld-failure-note-179/`, `data/lab/alfworld-lesson-wording-50-qwen3-4b/`, `data/lab/alfworld-lesson-story-90-qwen3-4b/`, `data/lab/alfworld-lesson-misfit-302-qwen3-4b/`, `data/lab/alfworld-lesson-parts-90-qwen3-4b/` (its games are in the lesson-story package), `data/lab/alfworld-lesson-condition-235-qwen3-4b/` (its games are in the lesson-misfit package), `data/lab/aamr-k1/` |
| `ConfLlama/*` (section 5, the 285 games with Llama-3.1-8B-Instruct, by @Hoyant-Su) | `scripts/confirm_llama.py`, called by `build_evidence.py`; it runs the package's `check.py`, recounts the wins and the truncated answers from `records.jsonl` and recomputes the four claims | `data/contrib/confirm-llama31-8b-hoyant-su/` (with its `check.py`) |
| the registered intervals (`Syntax/*/ci`), answer, groups and needed-step split of `Syntax/*` (#427 on Qwen3-4B) and the share of the Qwen3.5-9B tune run (#459) (section 5, RQ5; sections 6 and 7) | `scripts/textcraft_syntax.py`, called by `build_evidence.py` after `other_tasks.py` | `data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c1/` to `-c8/` and `data/contrib/textcraft-syntax-qwen35-9b-kangtegong-tune/` (`run.json`, `records.jsonl`), `paper/preprint-1/data/textcraft_syntax_groups.csv` and `textcraft_syntax_decide_4b.json`, `tools/textcraft_syntax/src/syntax_agent.py`; with the Minecraft recipes, `--recipes` makes both data files again |
| `Fmt/*`, `Waste/*`, `Copy/*`, `FailRep/*` (section 6) | `scripts/section6.py`, called by `build_evidence.py` | `data/contrib/kangtegong-format-466-2026-12/` (its `counts.py`, `wasted_steps.py`, `copies.py` and the CPU replay `replay_steps.jsonl.gz`), `data/contrib/kangtegong-failure-tags-repeats-2026-12/`, the `failure_analysis.py` of `data/contrib/kangtegong-failure-tags-2026-12/`, and the records of the six RULE-V2 runs; the docstring of `scripts/section6.py` says which numbers are checked against the packages' `output.txt` and which are computed only here |
| `LoopV/*`, `repeat/*`, `tab_repeats.tex` (section 5, RQ5 and RQ6; section 6) | `scripts/repeated_runs.py`, called by `build_evidence.py` | `per_unit.csv` of SELFBANK-V1, RULE-V2, HARD-V1, EM7 and `data/lab/textcraft-loop-v1/` |
| `derived/CHECKS.md` | `build_evidence.py` | our estimates compared with the laboratory's frozen result objects; EM7 bootstrap recomputation; protocol timing; the two Qwen repeats of RULE-V2 compared with their package READMEs |
| `derived/replay_two_object_games.txt` | `scripts/replay_two_object_games.py` (needs `alfworld` and its train games) | the recorded actions of B07 L45 and L57, run again in the environment |
| additional analyses requested by the reviewers (`registers/review_log.md`) | `scripts/review_analyses.py`, called by `build_evidence.py` | same inputs |

`scripts/programs.py` is the inventory of programs and their package paths:

- A program whose package is not public yet has `status: PENDING`.
- Every macro for such a program prints `PENDING`.
- Once the package is exported to `data/lab/`, re-running step 1 fills the numbers in. No text edit is needed.

### Deadline and subgroup supplement

From the repository root run `python scripts/audit_budget_controls.py` for JSON or add `--svg` for
a plot of all 50 steps. The input panels are public HARD, REP, SELFBANK, RULE-V2 on Haiku and Qwen3-4B, and
RT-SWAP. The supplement uses only the original unit records. Run
`python -m pytest -q tests/test_audit_budget_controls.py` for the pairing and endpoint tests.
The evidence builder imports `scripts/budget_supplement.py` in the paper directory.
Its three additional checks reconcile changes and discordant pairs with the marginal counts.

## Statistics in brief

Full definitions are in Appendix C (Statistical details) of the manuscript.

Primary intervals:

- Paired Wald intervals at 95% (z = 1.959964), with the standard error from the variance of the per-game paired
  differences, dividing by n.
- The laboratory's own intervals use its sequential or Bonferroni critical values. They are printed separately and
  labelled.
- The two Qwen repeats of RULE-V2 use the method of their packages' `recheck.py`: intervals clustered by floor plan, with
  a Bonferroni z for their four planned comparisons.

Sensitivity checks:

- The floor-plan-clustered standard error, with the small-sample factor sqrt(G/(G−1)).
- The paired Newcombe score interval (method 10, checked against a published example).
- The exact McNemar test.
- A unit bootstrap: 10,000 resamples, seed 20261209.

## Known limits of reproduction

- **TEXTCRAFT-API-HAIKU-COMPOUND-V1B and TEXTCRAFT-API-HAIKU-RT-SWAP-V1.** Their registered binding analysis is a
  bootstrap clustered by target. It is recomputed here (Python `random.Random(20261208)`, a fresh generator per
  contrast, 2000 resamples, product weights, percentile interval). The frozen packages contain neither the
  unit-to-target map nor the intervals. The map is in `data/textcraft_unit_targets.csv`, with anonymised targets. The
  unit files it was made from are in `tools/api_studies`, and `scripts/check_target_map.py` rebuilds the map from them.
- **TEXTCRAFT-M5-EM7.** The three registered bootstrap intervals for the solve rate are reproduced to 1e-9 (Python
  `random.Random(20261202)`, a fresh generator per contrast, `randrange` draws, 10,000 resamples, linear interpolation
  at the 2.5% and 97.5% points). This check uses the sorted unit identifiers. `scripts/repeat_intervals.py` repeats all 13 intervals of the analysis,
  the format ones included, in the registered order of the games (`tools/api_studies/textcraft/data/units.json`).
- **Instrument code.** The instrument of the six Claude Haiku programs is in `tools/api_studies`. Repeating them costs
  money and needs an API key. Some files of other programs are pinned by SHA-256 without being public
  (`manuscript/generated/tab_instruments.tex`).
- **ALFWORLD-LADDER-R4-V3.** Its `per_unit.csv` was added to the package after the package's
  `PUBLISHED_FILES.json` was written, so it is not covered by that file's hashes.
- **Process-criterion bootstraps.** `scripts/repeat_intervals.py` states the parameters of the laboratory's process (format)
  intervals and repeats 484 of the 487 exactly. The other three concern `min_tokens`, which the public tables leave out.
- **Raw episode logs.** Some packages publish them only as SHA-256 digests. The per-game tables are public; the
  episode transcripts are not always.
