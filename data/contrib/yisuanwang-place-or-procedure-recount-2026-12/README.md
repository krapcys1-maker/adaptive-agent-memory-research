# Independent recount and stress test of Result C (`alfworld-place-or-procedure-134-luna`)

CPU-only, standard-library-only independent recount, integrity verification, stress test, and preprint wording audit for [issue #518](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518) (Result C: **Place or procedure**, `gpt-6-luna`, 134 ALFWorld `valid_unseen` games).

- **Contributor:** Junhao Chen (`@yisuanwang`), SIGS, Tsinghua University, Shenzhen (`junhao-c24@mails.tsinghua.edu.cn`).
- **Data commit:** `47764bd939d56edb11c2821e69d0cc599ccc1ebd` (`records.jsonl` sha256 `2004b23243604007…`, `skeleton.records.jsonl` sha256 `4bc2be8d97cbd02e…`).
- **Preprint branch audited:** `claude/preprint-1-58b4b6` (`adcb1a3265c0abcef7fc91f33197dbc70cb1c025`).
- **Independence:** `recount.py` was written from `PLACE_PLAN.md` and the raw JSONL files and executed **before** opening `data/lab/alfworld-place-or-procedure-134-luna/check.py`, which was then run and passed (`all numbers match`).

## Run

From the repository root (Python 3 standard library only, no model calls, under 2 seconds):

```bash
python3 data/lab/alfworld-place-or-procedure-134-luna/check.py
python3 data/contrib/yisuanwang-place-or-procedure-recount-2026-12/recount.py
```

## Summary of findings

### 1. Recount and integrity: all primary counts and intervals hold

- **Replay integrity:** 2,412/2,412 main records and 402/402 skeleton records match their replay receipt `record_sha256`, `same == True`, and all per-field replay checks. Zero `prompt_sha256_step0` mismatches across the 3 repeats of all 938 `(game, arm)` pairs.
- **Arm totals (within 20 / within 50 steps, of 402 plays per arm):**
  - `none`: 244 (60.7%) / 375 (93.3%), mean 19.12 steps
  - `placebo`: 251 (62.4%) / 374 (93.0%), mean 18.54 steps
  - `full`: 351 (87.3%) / 392 (97.5%), mean 11.16 steps
  - `masked`: 325 (80.8%) / 390 (97.0%), mean 13.23 steps
  - `stale`: 286 (71.1%) / 390 (97.0%), mean 16.60 steps
  - `places_only`: 309 (76.9%) / 380 (94.5%), mean 15.30 steps
  - `skeleton`: 258 (64.2%) / 378 (94.0%), mean 17.93 steps
- **Primary & gate contrasts (within 20 steps, wider of games-independent and 47-family cluster t-intervals):**
  - Gate `full − none` (95%): `+26.6 [+17.4, +35.8]` (matches README & `macros.tex`)
  - Gate `full − placebo` (95%): `+24.9 [+15.2, +34.5]` (matches)
  - `PROC = full − places_only` (97.5%): `+10.4 [+4.7, +16.2]` (matches; family sign-flip permutation `p = 0.00005`)
  - `PLACE = full − masked` (97.5%): `+6.5 [-1.4, +14.4]` (matches; not shown)
  - `DOM = masked − places_only` (97.5%): `+4.0 [-6.1, +14.1]` (matches; not shown)
  - `masked − placebo` (97.5%): `+18.4 [+8.7, +28.1]`; `places_only − placebo` (97.5%): `+14.4 [+4.5, +24.4]`
  - `stale − masked` (95%): `-9.7 [-17.2, -2.2]`
  - `skeleton − none` (95%): `+3.5 [-1.3, +8.2]`; `skeleton − placebo` (95%): `+1.7 [-2.3, +5.8]`
  - `full − skeleton` (95%): `+23.1 [+13.8, +32.4]` (exact upper bound `+0.324490`; see double-rounding note below)
- **Within 50 steps (ability vs. speed):** `full − none` `+4.2 [+0.9, +7.6]`, `full − placebo` `+4.5 [+0.6, +8.4]`, `PROC` `+3.0 [-0.7, +6.7]`, `PLACE` `+0.5 [-1.7, +2.7]`, `DOM` `+2.5 [-1.2, +6.2]`, `full − skeleton` `+3.5 [+0.2, +6.8]`.
- **Format confounding:** absent for `gpt-6-luna`. Across all 7 arms, `untagged_not_truncated <= 0.0009` per step and `truncated == 0.0000`.

### 2. Stress tests (exploratory)

- **Shared-walkthrough clustering (testing README Limit 3):** 29 of 141 source walkthroughs appear across more than one family, merging the 47 families into 20 connected components. Clustering by those 20 components widens intervals, yet every confirmed contrast stays strictly away from zero: `PROC` `+10.4 [+1.8, +19.1]`, `full − none` `+26.6 [+11.3, +41.9]`, `full − placebo` `+24.9 [+9.0, +40.8]`, `full − skeleton` `+23.1 [+8.7, +37.6]`, `stale − masked` `-9.7 [-16.2, -3.2]`.
- **Kitchen (Room 10) and transform-task concentration:** Room 10 holds 77 of 134 games (including all 23 heat and all 21 cool games).
  - In Room 10 (77 games): `PROC` `+14.7 [+6.0, +23.4]`, `full − skeleton` `+35.5 [+23.2, +47.8]`, `full − none` `+37.7 [+24.9, +50.4]`.
  - Outside Room 10 (other 3 rooms, 57 games): `PROC` drops to `+4.7 [-1.7, +11.1]` (97.5%, crosses 0), `PLACE` drops to `0.0 [-8.5, +8.5]`, `full − placebo` drops to `+9.4 [-2.9, +21.6]`, and `full − skeleton` drops to `+6.4 [-5.0, +17.9]` (95%, crosses 0).
  - Across all 59 non-transform games (`pick_and_place_simple`, `pick_two_obj_and_place`, `look_at_obj_in_light`), `PROC` is `+2.3 [-3.3, +7.8]` (`0.0` on simple and two-object pick-and-place).
  - Clustered by the 4 rooms (`df = 3`), every contrast crosses zero except `stale − masked` (`-9.7 [-15.3, -4.1]`).
- **Carried & edited-runner records:** All 510 carried records (including the 77 played while the runner was edited on disk) sit in repeat `pp1`. Restricting to the two completely uncarried repeats (`pp2 + pp3`) yields `full − none` `+26.9 [+17.9, +35.9]` and `PROC` `+11.6 [+5.0, +18.2]`. Each repeat individually (`pp1`, `pp2`, `pp3`) has `PROC` strictly above 0 (`+8.2`, `+9.7`, `+13.4`).
- **ALFWorld "odd wins" without a final `move` action:** 14 plays within 20 steps (6 in `full`, 8 in `places_only`, 0 in all other arms) across 3 Room 10 `Pan`/`Mug` games win immediately on `clean`/`cool` without putting the object down. Counting them as lost yields `PROC` `+10.9 [+5.1, +16.8]` (and `PLACE` `+5.0 [-1.4, +11.3]`); excluding those 3 games gives `PROC` `+10.7 [+4.8, +16.5]`.

### 3. Preprint & README audit (Step 4 of issue #518)

1. **Kitchen / room concentration missing from Result C prose (`05_results.tex` L136–142, `13_results_in_full.tex` L375–415):** While the preprint highlights kitchen concentration and 4-room clustering for the two Qwen `valid_unseen` runs, neither `05_results.tex` nor `13_results_in_full.tex` notes that for `gpt-6-luna` both `PROC` (`+4.7 [-1.7, +11.1]`) and `full − skeleton` (`+6.4 [-5.0, +17.9]`) cross zero outside the 77 kitchen games, and `PROC` is near zero on the 59 non-transform games (`+2.3 [-3.3, +7.8]`). Adding one qualifying sentence keeps the claim proportional to the data.
2. **Asynchronous skeleton arm (`05_results.tex` L139–141, `13_results_in_full.tex` L382–383, L393–395):** Neither section mentions that `skeleton` was run hours later in a separate batch (not randomized alongside `none`/`placebo`/`full`), unlike the study README's Limits section.
3. **Minor double-rounding discrepancy on `full − skeleton` upper bound:** The exact 95% upper bound is `+0.324490` (`+32.4%`, matching README and `check.py`), whereas `macros.tex` prints `+0.325` because `result.json` rounds to 4 decimals (`0.3245`) before `macros.tex` rounds to 3 decimals.
4. **Unlabeled CI level in study README (line 21):** `masked − placebo` (`+18.4 [8.7, 28.1]`) and `places_only − placebo` (`+14.4 [4.5, 24.4]`) are 97.5% intervals (correctly labeled in `13_results_in_full.tex` L403), but the study README prints them without stating the level.

## Disclosure

An AI assistant assisted in writing and running `recount.py`, inspecting the manuscript references, and drafting this summary. All code was executed locally against the public records and verified by the contributor.
