# Review log: preprint 1 (six reviewer roles)

Round 1, 2026-12-09. Six independent reviewer roles read the draft at commit `0237d3d` together with the public
repository: statistics (S), novelty and literature (N), methodology (M), a reviewer instructed to argue for
rejection (X), authorship and credit (A), and reproducibility (R). Each role was an instance of Claude Opus 5.5 given
only the repository and its brief. None saw another role's report or the drafting session's conclusions. This is AI
review of an AI-drafted text, and it does not replace review by the human authors (see the AI disclosure in §8 of the
manuscript).

Verdicts:
- S: the arithmetic is sound, the inference and labelling need fixes.
- N: the novelty is real but narrower than claimed.
- M: major revision.
- X: reject in the current form.
- A: the contributor list is complete, but there are fixes to make before the invitations.
- R: the analysis reproduces strongly, but the experiments reproduce weakly.

Status codes:
- **fixed**: the text or code was changed as asked.
- **partly**: fixed in part; the remainder is stated.
- **rejected**: with the reason given.
- **open**: needs data, a new experiment or more work.
- **owner**: needs the maintainer's decision.

"Evidence" points to the file or the generated macro that supports the response. All numbers are in
`derived/evidence.json`.

## Statistics (S)

| ID | Objection (condensed) | Response | Evidence | Status |
|---|---|---|---|---|
| S1 | The convention-versus-search claim is made in general, but it fails for Haiku (two-object task +0.094; interaction not significant). | Restricted to Qwen as an exploratory finding, using the lab's transform split throughout. Added the transform−other difference, Cochran's Q and the Haiku non-replication. Removed from the abstract as a general claim. | `review_analyses.py` §1; `*/main/trminusot/*`, `*/main/cochranQ*`; 05 "Where the gain sits" | fixed |
| S2 | The Haiku heating placebo harm in the abstract is a post-hoc subgroup with p = 0.064. | Removed from the abstract. Now reported with exact McNemar, Holm over the six types (0.381) and the A/A noise reference (cool +0.143, 8/1). "Recovery" is no longer claimed. | `HardA/type/heat/placebo-none/*`, `HardA/aa/*`; 06 | fixed |
| S3 | The Qwen "active placebo" rests on inconclusive registered tests; the pooled −0.058 lies inside ±SESOI; the placebo−none format imbalance was never flagged; the TextCraft "raised" rests on the invalid EM7. | Reframed: W2 alone is inconclusive; the pooled value is non-zero but small and post hoc; added the untagged-answer mechanism; EM7 is marked descriptive and invalid. | `*/untagged/*`, `pooledQwen/*`; 06 §placebofmt | fixed |
| S4 | V5B stopped at look 2, so its estimate is biased; its sequential schedule was not calibrated before measurement, an undisclosed deviation. | Disclosed in Methods. V6 is now the main Qwen estimate throughout. | V5B README caveats; 04 | fixed |
| S5 | The appendix caption calls all lab intervals "registered"; EM7 and TCB have different binding analyses; the plan arm's state is meaningless. | Caption rewritten: lab automatic Wald at its critical value; EM7/TCB binding analyses differ; unpublished contrasts are computed by us; the plan-arm state is meaningless. | 10 `tab:contrasts` caption | fixed |
| S6 | TCB: give design-effect thresholds; package−wrong-target is unregistered. | Thresholds added (4.8 for practical, 16.5 for positive). Checked against the program object: package − mismatched_target *is* a registered contrast, and mismatched_target − placebo is descriptive. The text was corrected accordingly. | `TCB/deff/*`; TCB `knowledge.jsonl` program object | partly (registration status was reversed) |
| S7 | The T20−T50 shrinkage is not significant. | The paired shrinkage is now reported and the "a third" claim removed. | `HardA/T20minusT50/*`; 05 Time budget | fixed |
| S8 | W2 re-weighting: −0.023 [−0.127, +0.081]; drop the equal-weights version; report V6−W2 and per-type matches. | Done. The equal-weights version was dropped from the text. | `Wtwo/*`, `V6minusW2/*`; 05 §w2 | fixed |
| S9 | Pooling B03 with B07 contradicts the volunteer plan. | Pooling removed from the code and the text. B07 is primary and B03 a sensitivity analysis. | `build_evidence.py` (cellsPooled removed); 05 RQ1 | fixed |
| S10 | Per-type Wald intervals are degenerate; "30–53 games" is wrong (28–122); V4 is unflagged in tab_types; the EM7 stratum display is odd. | Newcombe intervals are used in the figure. The range now comes from the macro (28–122). The V4 caption is flagged. The EM7 stratum display was not changed. | `fig_types`, `types/nmin`, `types/nmax`; 05 | partly (EM7 stratum display open) |
| S11 | "50/50 checks" is really 41 intervals plus 9 timestamps; the TCB binding and EM7 bootstrap are unchecked. | The checks now count separately: 41 intervals, 59 checks in all. EM7 bootstrap recomputed exactly (3 checks). TCB is stated as not checkable. | `derived/CHECKS.md`; `checks/*` | fixed |
| S12 | Haiku's generic share is about 62% of the point estimate. | Text says "part of the gain is generic; how large a part is not estimated precisely". | 05 RQ3 | fixed |
| S13 | Report the V6 steps − task direct contrast. | Added: +0.007 [−0.050, +0.063]. | `VsixQ/retrieved_steps-retrieved_task/*` | fixed |
| S14 | Add a multiplicity statement. | Added to Methods and Limitations. | 04, 07 | fixed |
| S15 | SE divided by n versus n−1, CR1: negligible. | Noted; no change. The convention matches the lab and the community re-checks. | 10 app:stats | rejected (negligible, kept for comparability) |

## Novelty (N)

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| N1 | The claim that no ALFWorld memory study uses a token-matched control is false: MemCryst, SkillRSI and self-simulation do. | Claim withdrawn. Narrowed to: per-game token-matched content-free filler in the same wrapper, plus wrong-type/target walkthroughs and per-arm process counters, on two model families. Added C14 marker and citations. | 01, 02; `claims_evidence.md` C14 | fixed |
| N2 | SkillRSI: the placebo's sign depends on the environment; raw trajectories are at least as good as a per-type procedure. | Cited in Controls, RQ6 and Discussion. | 05 RQ6, 06, 07 | fixed |
| N3 | MATE: action normalisation is the main mechanism. | Cited at actions-only and at Haiku's generic gain. | 05 RQ3 | fixed |
| N4 | `retrieved_task` is the ReAct protocol; C3 replicates ExpeL and Verma; irrelevant controls exist already. | Stated in Methods, RQ3, Contributions and Discussion. | 04, 05, 01, 07 | fixed |
| N5 | The per-type localisation is stated as fact; DICE shows large two-object gains. | Labelled exploratory and Qwen-only; DICE cited. | 05 | fixed |
| N6 | ExpRAG is mis-described. | Description corrected. | 02 | fixed |
| N7 | Hu et al.: detailed trajectories are informative within a task family. | Added in Related work and Discussion. | 02, 07 | fixed |
| N8 | The contributions omit TextCraft and lack the C14 marker. | Added. | 01 | fixed |
| N9 | No TextCraft related work. | ADaPT and the dual-memory agent cited. | 02 | fixed |
| N10 | Uncited bibliography entries; Memory Tax. | MATE and Memory Tax cited. 21 entries remain uncited; to be pruned at submission. | `check_manuscript.py` count | partly |
| N11 | Hajimiri matches the compute budget, not filler. | Corrected. | 02 | fixed |

## Methodology (M)

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| M1 | The validity rule changed after V4 failed; under V4's rule the V6 steps arm fails. | Disclosed in Methods with both rules. The process-table values are quoted, our recomputation added, and C3 qualified. | V6 README process table; `VsixQ/v4rule/*`; 04 | fixed |
| M2 | The W2 composition explanation was registered (H2) and supported, so it is not post hoc; the pool is a residual. | Reframed: W2 is uninformative by design, not a null. The registration is stated. | W2 finding objects; 05 §w2, 07 | fixed |
| M3 | Haiku A is not a replication: ANT-CEIL, the T* revision and DS-HARD-1; the lab verdict is inconclusive; V6 is the registered replication. | Haiku A reclassified as an extension and V6 as a replication. A paragraph on how the instrument was chosen was added. The inconclusive verdict is stated. | `programs.py`; `HardA` program object `pilot.supersedes`; 04, 05 | fixed |
| M4 | The convention category drifts and is post hoc; the Haiku scout prediction failed. | The lab's transform split is used everywhere; the claim is exploratory and Qwen-only. | 04, 05 | fixed |
| M5 | Heat placebo harm: Cochran Q across types p ≈ 0.41. | Reported. | `HardA/plnone/cochranQ*`; 06 | fixed |
| M6 | Contrasts against none fail the format criterion; format disruption is the likely mechanism. | Adopted as the central control finding (C5, C6). | `*/untagged/*`; 06 §placebofmt | fixed |
| M7 | "Disjoint by family" covers only scenes; exact goal overlap affects 51% of games; the same-goal split is missing. | Section added with the type-stratified split. We could not confirm from the public package that Haiku A *registered* its same-goal split, so that claim is not made. | `*/samegoal/*`; 05 §samegoal | partly (registration of the Haiku split not verified) |
| M8 | TCB: 60 targets with up to 10 units each, a deviation from the plan; budget and calibration. | Disclosed. | TCB program object `target_reuse`, `units_per_target_max`; 04 | fixed |
| M9 | V5B early stop: lead with V6. | Done. | 00, 05, 07 | fixed |
| M10 | The SESOI is close to the effect; power overrides. | Disclosed (`run_despite_power_block` in V5B, V6 and Haiku A). | 04 | fixed |
| M11 | `mismatched_type` repeats a few walkthroughs, so relevance is confounded with exposure. | Disclosed. An exposure-sensitivity analysis was not run. | 04, 05 | partly (analysis open) |
| M12 | Haiku tokenizer: the placebo is about 14% longer. | Disclosed with first-step token counts. | `HardA/step0tokens/*`; 04 | fixed |
| M13 | Pre-registration was checked against the end of measurement only; EM7's analysis was fixed during measurement. | Added a check against the estimated start (6–86 min in six packages); "internally pre-registered"; EM7 timing disclosed. | `*/protocolgap`; 04 | fixed |
| M14 | "Reproduces every interval" is overstated. | Narrowed. | 00, 05, 10 | fixed |
| M15 | The B03 retry imbalance is V3's artefact, not V4's. | Corrected. | 10 | fixed |
| M16 | The "search" label is unsupported; W2's H3 gives another mechanism. | The "search" label was dropped and H3 cited as the lab's hypothesis. | 06 | fixed |
| M17 | The abstract's "raised in TextCraft" uses the invalid EM7. | Removed. | 00 | fixed |

## Rejection reviewer (X)

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| X1 | The Qwen placebo is cycled meta-text; all contrasts against none fail the format criterion; no established benefit over none. | Accepted: C5/C6 now say exactly this. The placebo contrast is format-balanced and remains the primary evidence. | 04, 05, 06 | fixed |
| X2 | W2 is the only fresh-pool test and its pool was known in advance; "in line with" is selective. | The registration and the residual nature of the pool are disclosed. The W2-proportion prediction is reported with its interval, and the observed value lies inside it. "Reserved" was replaced. | 05 §w2 | fixed |
| X3 | The type claim is false for Haiku; the taxonomy drifts; per-game seed correlation is weak. | Qwen-only, one taxonomy, and the seed-correlation caution added. | 05 | fixed |
| X4 | Haiku A is not a replication (ANT-CEIL headroom design). | Reclassified as an extension. | 04 | fixed |
| X5 | Omitted data: D8, the side-run pilots, ANT-CEIL, the memory gate, EXP-PILOT-0, zero-unit programs. | D8 added as an exploratory RQ6 section; the inventory appendix lists the rest. Zero-unit programs: disclosed on 2026-12-17 by the maintainer's decision (`data/stopped_programs.csv`). | 04; 05 §pending; 10 app:inventory | done |
| X6 | Pre-registration is internal; checks against the end only; multiple expectations per arm; power overrides; 95% Wald is not the registered analysis. | All disclosed in Methods. | 04 | fixed |
| X7 | V5B bias, clustering, multiplicity, heat subgroup. | Disclosed or reframed (see S2, S4, S14). | — | fixed |
| X8 | TCB tuned instrument; the content control is inconclusive; twins; thinking almost never used. | Disclosed; the registration status of the TCB contrasts was corrected (see S6). | 04, 05 | fixed |
| X9 | Exact goal overlap. | See M7. | 05 §samegoal | fixed |
| X10 | Not finished: PENDING in the abstract; compile error from an underscore. | PENDING removed from the abstract. Underscore fixed, and `check_manuscript.py` now fails on unescaped underscores and dangling references. A real LaTeX compile has not been run on this machine. | `check_manuscript.py` | partly (no TeX compile run) |
| X11 | Reads as a lab notebook. | The narrative was restructured around V6, controls and limitations. A full edit for readability is still needed. | — | open |
| X12 | EM7 and heat in the abstract. | Removed. | 00 | fixed |
| X13 | Bank split wording; "30–53"; B03 pooled; duplicate rows in tab_findings; W2 placebo−none. | Fixed (bank swap disclosed; range macro; no pooling; rows deduplicated). | 04, `tab_findings.tex` | fixed |
| X14 | Scale is thin. | Stated in Limitations. | 07 | fixed |
| X15 | Readability: glossary and a design figure. | Not done. | — | open |
| X16 | Circular, AI-dominated verification. | Stated in Limitations and the AI disclosure. Human checks by contributors are named as the only independent ones. | 07, 08 | fixed (disclosed) |
| X17 | Haiku tokens. | See M12. | — | fixed |

## Authorship (A)

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| A1 | Pooling B03 with B07 breaks VOLUNTEER_COMPUTE. | Removed (see S9). | — | fixed |
| A2 | B01 handling is contradictory: counts are shown, the acknowledgement says "not used". | The table shows B01 as incomplete and not pooled. Whether showing its counts counts as reliance (authorship path 2) is the maintainer's call. | `authorship/contributor_audit.md` | owner |
| A3 | B01 path 1 is likely unattainable; the B01 card is off the reference configuration. | Recorded in the audit. The coordinator was asked to correct the invitation (do not offer path 1). | audit; `community/posted/INV-P*` | partly (posted text correction is with the coordinator) |
| A4 | CRediT credits unused tools; several PRs are not cited in the text. | Yusyer174's Software role removed (tools acknowledged). #280, #303, #316, #242, #283 and #288 are now cited where relied on. | 04, 06, 09, 10 | fixed |
| A5 | The #274 promises: per-type paired counts. | Net gains by type are in the text (macros); Newcombe intervals and gains/losses are in evidence.json. Ask 2018cx to check. | `VfiveB/netgain/*` | partly (contributor check pending) |
| A6 | Scope expanded beyond the reviewed outline. | To be stated in the #274 update; the audit is to be re-run at the final scope. | — | owner |
| A7 | moxclaw's "not eligible" rests on an unpublished rule; drop "Fork". | Now based on its own request plus the AI-tools policy; platform name removed. | 09 | fixed |
| A8 | CRediT degrees missing; Writing–review should go to every author who reviews the final draft. | Degrees present; Writing–review conditioned on reviewing the final draft. | 09 | fixed |
| A9 | AI disclosure gaps. | Added: coordinator posts, AI-drafted audit and invitations, the six AI reviewer roles, contributors' tools (#239, #280). | 08 | fixed |
| A10 | Report W2 placebo−none on its own first. | Done: −0.063 [−0.131, +0.004], containing both 0 and −0.06. | 06 | fixed |
| A11 | The tab:cells caption is wrong for B01. | The caption now points to each cell's card and says B01 counts cover games with all arms. Superseded by H3: that wording was wrong; the caption now separates per-arm counts from paired sample sizes. | 10 | fixed (corrected in H3) |
| A12 | "Not in the erratum's list" versus "added to the erratum". | Harmonised: "since added to the erratum by addendum". | 05, 06, 09 | fixed |
| A13 | The CONTRIBUTORS gap list omits moxclaw. | To be added in the audit. | audit | open |
| A14 | Pin the AUTHORSHIP.md commit; decide credit against the text at cut-off. | To be added in the audit. | audit | open |

## Reproducibility (R)

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| R1 | Instrument files are hash-pinned but not public. | Generated table of pinned versus public files per program; §8 rewritten. Publishing the files needs the owner. | `tab_instruments.tex`; 08 | fixed 2026-12-17 (`tools/api_studies`) |
| R2 | TCB's binding clustered analysis is neither recomputable nor quoted; REPRODUCE.md is wrong. | Stated in the text; REPRODUCE.md corrected. The map and the value need publishing (owner). | 05, 08; `REPRODUCE.md` | partly (owner) |
| R3 | Unescaped underscore causes a compile error. | Fixed; added a check. | `check_manuscript.py` | fixed |
| R4 | The vLLM/GPU PENDING is wrong; decoding details exist. | Replaced with the reference configuration and the decoding parameters. | 04; `docs/research-map/VOLUNTEER_COMPUTE.md` | fixed |
| R5 | The EM7 registered bootstrap was copied, not checked. | Recomputed exactly in the build (3 checks). | `CHECKS.md` | fixed |
| R6 | Pre-registration versus measurement start. | Check added (see M13). | `*/protocolgap` | fixed |
| R7 | Cite the tools paths. | Cited (`tools/alfworld_ladder/v5b`, `v6`, `tools/experience_memory`). | 04 | fixed |
| R8 | "30–53" and "93 recomputable numbers". | Both corrected or removed. | 05 | fixed |
| R9 | Float sums differ between Python 3.11 and 3.12; pin the version or use fsum. | Python 3.12 is stated in REPRODUCE.md. fsum is not used. | `REPRODUCE.md` | partly |
| R10 | PDF CreationDate. | Figures are saved without CreationDate. | `build_evidence.py` | fixed |
| R11 | REPRODUCE.md inaccuracies. | Corrected. | `REPRODUCE.md` | fixed |
| R12 | V3 per_unit.csv was added later and is not in PUBLISHED_FILES.json. | Noted in REPRODUCE.md. | `REPRODUCE.md` | fixed (disclosed) |
| R13 | load_units: duplicates and seed. | Raises on a duplicate (unit, arm). | `build_evidence.py` | fixed |
| R14 | PENDING programs; the process-bootstrap parameters are unstated. | PENDING programs are listed in §pending. The process bootstrap parameters could not be found in the public packages; REPRODUCE.md says so. | `REPRODUCE.md` | partly |

## Co-author comments

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| H1 | Xiao Cui (@2018cx), [PR #342 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/342#issuecomment-7539894645), 2026-12-09: revise the full manuscript in an anti-defensive style (state findings directly, discuss substantive limitations where they matter); remove the standalone "What this report does not show" paragraph from the Introduction and cover its caveats in Limitations; merge the five contribution bullets into three. | Abstract, Introduction, Results, Controls and Discussion now state each finding first and directly. Caveats that concern one result stay next to it, and the general ones are collected in Limitations, which grew from 11 to 14 items (generalisation, content controls, rule versus demonstration, small samples, TextCraft). No limitation was removed, and negative, invalid and inconclusive results are still described as such. The paragraph is gone; its content is in Limitations items 1, 2 and 6. There are now three contributions. Numbers are unchanged: all 198 evidence macros are still used, the build passes 59/59 checks, and the claims register was re-checked. | commit `d479bd6` | resolved (`d479bd6`) |
| H2 | Minchul Kang (@kangtegong), [PR #342 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/342), 2026-12-09: B07 solve counts and paired contrasts match the original submission. In §5 RQ4, (1) package − none is called inconclusive while the published W2 package classifies it as equivalent; separate the registered statistical classification from the limits of its interpretation; (2) "the effect does not appear" is too strong for a positive observed difference (+4.4 pp) whose interval includes zero. | Both accepted and checked against `data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md` (package − none −0.019 [−0.093, +0.054], equivalent). §5 RQ4 now gives the registered classification (equivalent) for package − none, and the interpretation sentence reads "a positive effect was not established on the residual W2 pool", stating that the observed difference was positive with an interval that includes zero. The limits of interpretation (non-representative pool) stay in the same paragraph and in Limitations. Numbers unchanged. | this commit | resolved |
| H3 | Minchul Kang (@kangtegong), PR #342 comment, 2026-12-09 15:24 UTC: (1) the B01 caption (A11) says the counts cover only games played in every arm, but the table shows per-arm counts (12/15, 14/15, 16/16); on the 13 games common to all arms they are 10/13, 12/13, 13/13, and the paired contrasts use n=13 and n=15; (2) the Introduction and Section 8 claim every published interval is re-checked, while REPRODUCE.md says the process-criterion bootstraps are not recomputed. | Both accepted and recomputed from `data/contrib/placebo-v4-B01-r1-mt0-fr0-x139ed663/per_unit.csv` (per arm 12/15, 14/15, 16/16; 13 common games 10/12/13; pairs n=13 and n=15). The tab:cells caption now separates per-arm counts from the paired sample sizes and gives the all-arm counts; the earlier A11 fix was itself wrong. The Introduction and Section 8 now claim only the solve-rate contrast intervals and the three EM7 bootstrap intervals, and Section 8 states that the process-criterion bootstraps are copied, not recomputed. Numbers unchanged. | B01/reproducibility wording commit | resolved |
| H4 | Xiao Cui (@2018cx), [PR #342 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/342), 2026-12-10 01:35 UTC, checked against `3aa09cb` (point estimates and paired counts reproduced): (1) Figure 1 and RQ2: show both the unadjusted Wald interval and the stopping-look interval for memory − none in V5B (−0.7 to +22.6 pp) and V6 (−0.9 to +15.6 pp); move the legend outside the panel; (2) RQ3: separate the descriptive breakdown (cleaning, cooling, lamp inspection; 31 of 34 net gains) from the transform grouping; for the two-object task report negative estimates with intervals spanning zero (vs placebo) instead of an absent effect; (3) RQ1 and appendix: describe B03 as a separate sensitivity result with its retry imbalance (0.545 vs 0.001 per step), not grouped with B07; (4) make the manuscript self-contained: replace bare PR/issue shorthand with the finding itself and a descriptive citation or stable link. | All four accepted (NIA reply 2026-12-10 02:06 UTC). Checked against `generated/macros.tex`: V5B cilab [−0.007, +0.226], V6 cilab [−0.009, +0.156]; two-object retrieved_task − placebo V5B −0.103 [−0.344, +0.137], V6 −0.094 [−0.262, +0.073]. Resolved in `5e5a03a`: (1) Figure 1 draws the lab interval as a band behind each Wald interval, caption and RQ2 name both, legend below the axes; (2) RQ3 separates the transform grouping from the contributor's descriptive tally and reports the two-object memory − placebo estimates as negative with intervals spanning zero (and that the V6 drop against none is shared by the placebo); (3) RQ1 reports B03 as a separate sensitivity result with its retry rates; (4) every bare PR/issue number replaced by a stated finding plus a record tag [R*n*] linking to a new appendix list of project records. | `5e5a03a` | resolved |
| H5 | Minchul Kang (@kangtegong), [#344 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/344#issuecomment-7677000637), 2026-12-13 17:36 UTC, review of §5 at `4c47d49`, point 1: in RQ6 the 238 games with the same outcome are not the reason why walkthroughs − bare card equals walkthroughs − none for Haiku. | Accepted. Recomputed from `per_unit.csv`: `none` and the bare card each solved 201 games and agree in 238; `retrieved_task` also solved 238, a coincidence. The per-game differences disagree in the other 62 games. The text now gives the equal solve counts as the reason. | `RuleD/solved/none`, `RuleD/bare_eq_none`; 05 RQ6 | resolved |
| H6 | The same review, point 2: own − expert experience for Qwen, −0.053 [−0.125, +0.018], misses the margin of −0.12 by 0.005, and the heading reads like a difference between the models. | Accepted. Recomputed from `records.jsonl`: adjusted lower bound −0.1247. Two one-sided tests at the same family-wise level would give equivalence (our bootstrap over floor plans: [−0.116, +0.009]; the reviewer's: [−0.117, +0.007]). That test was not planned, so the label stays inconclusive. The heading and the text now say that the bound is just outside the margin and that the labels do not show a difference between the models. | `RuleQ/retrieved_self-retrieved_task/*`; 05 RQ6; C19 | resolved |
| H7 | The same review, point 3: "W2 does not differ clearly from V6 overall (difference +0.086)" follows the re-weighted −0.023, so the reader cannot see which two values are compared. | Accepted. The +0.086 is V6's +0.130 minus W2's +0.044. The sentence now names both. | `V6minusW2/*`, `VsixQ/retrieved_task-placebo/diff`, `WtwoQ/experience_memory-placebo/diff`; 05 RQ4 | resolved |
| H8 | The same review, point 4 (suggestion): one sentence in RQ6 that points to the failure tags of #384 as a reason for "sooner". The reviewer notes that #384 is their own pull request. | Accepted. The failure-tag paragraph of §6 is in (#389, written by the reviewer; every number checked against `output.txt` and the public `per_unit.csv` files). RQ6 now points to it. The sentence says where the lead lies, not why, because the tags read commands only. | #384, #389; 05 RQ6, 06 | resolved |

## Additions after review

| ID | Change | Reason and checks | Evidence | Status |
|---|---|---|---|---|
| U1 | 2026-12-13, maintainer's request: the Qwen3-4B repeat of RULE-V2 was added to §5 RQ6 (C19). §2, §3, §4, §7 and the appendix were adjusted where a sentence covered Haiku only. The abstract is unchanged: its RULE-V2 sentence is about Haiku and stays true. | The package has episode records but no protocol or result object, so it is analysed next to the volunteer cells (`CONTRIB_RUNS`), not as a laboratory program, and stays out of the program tables and Figure 1. Intervals follow the package's `recheck.py` (clustered by floor plan, adjusted for four comparisons). Twelve new checks: seven compare our numbers with the package README, five test the records (card hash, completeness, same games as V6 and RULE-V2, readings before the interruption); the build passes 103/103. Two points that the package README does not make were found while adding it and are in the text: within 50 steps the walkthroughs' lead over the cards is not established, and two contrasts are format-confounded by the 0.03 rule. | `RuleQ/*`; `derived/CHECKS.md`; 05 RQ6; 07 Limitations | done; not yet reviewed by a co-author or a reviewer role |

### Comparison of the draft with the released data (D)

2026-12-13. Source: a consistency audit of the draft at `062af53` against the released data. The audit was assisted by a
language model, and every point was recomputed from the data before a decision was taken. None of its 19 remarks (D1–D19)
was rejected as a whole; where only part was accepted, the response says which part was not. D20 and D21 were found
during the check. The wording agreed with the co-authors in H1–H4 was kept. No co-author has reviewed these changes yet.

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| D1 | TextCraft (COMPOUND-V1B, RT-SWAP-V1): the abstract and the conclusions rest on unit-level intervals, while the registered analysis, binding for every label, is a bootstrap clustered by target that the released data cannot reproduce. Proposed wording: call the registered verdicts unresolved. | Accepted in part. The gap was real. The proposed wording is not used, because the analysis can now be run: the unit-to-target map is released with anonymised targets and the registered bootstrap is recomputed. The label is practical in both programs: COMPOUND-V1B +0.260 [+0.155, +0.366], RT-SWAP-V1 +0.250 [+0.121, +0.381]. Without the 16 leakage units RT-SWAP-V1 is positive, not practical ([+0.110, +0.351]), and its lower bound depends on the random seed (at least 0.12 for 52 of 60 other seeds); both facts are in the text. Abstract, §4, §5, §7, §8 and the appendix quote the clustered intervals. | `data/textcraft_unit_targets.csv`; `scripts/textcraft_cluster.py`; `derived/textcraft_cluster.json`; `TCB/cl/*`, `TCS/cl/*`, `TCS/clnoleak/*` | fixed |
| D2 | "Only walkthroughs of the right task type helped" (abstract, contributions, §5, §7) is not shown: retrieval ranks by goal words and often returns another type. | Accepted. Replayed from the public banks: both walkthroughs had the game's type in 158 of 201 V5B and 259 of 300 V6 games. Games with fewer than two gained about as much (+0.140, n=43; +0.146, n=41). The other-type arm also had a goal similarity of 0.00 against 0.70, so type and similarity are mixed. The text now says that goal-similar walkthroughs beat dissimilar ones of other types, and "replicating" became "consistent with". | `*/sametype/*`, `VfiveB/similarity/*`; 00, 01, 04, 05 RQ3, 07; C3 | fixed |
| D3 | §5 says that no valid ALFWorld program reached the practical threshold, but RULE-V2 did. | Accepted. RULE-V2 reached it for expert and own walkthroughs against the placebo (secondary contrasts there; the placebo in that run scored below no memory). §5 RQ1 and the list of claims not made are corrected. | `RuleD/retrieved_task-placebo/cilab`, `RuleD/retrieved_self-placebo/cilab`; 05 RQ1 | fixed |
| D4 | The table of hypothesis verdicts prints V4 H3 as supported although an erratum refuted it, and EM7 verdicts of the automatic analysis without the registered ones. | Accepted. The table has a new last column with the corrected or binding verdict (V4 H3 refuted; EM7 H1 and H2 refuted, H3 and H4 supported, all conditional because the program is invalid). The laboratory's original column is kept. | `tab_findings.tex`; erratum 2026-11-19; EM7 package README | fixed |
| D5 | "For Qwen the gain sits in appliance types; for Haiku it does not" holds for Haiku A only. | Accepted. The transform-minus-other difference is −0.055 in A, −0.080 in REP-T20-V1B, +0.165 [+0.053, +0.276] in SELFBANK-V1 and +0.097 in RULE-V2. The text now says that the Haiku runs disagree and that the split is exploratory, and gives the headroom of two types. The separation of the two groupings and the two-object wording from H4 are unchanged. | `RepB/main/trminusot/*`, `SelfC/…`, `RuleD/…`; 00, 01, 05 RQ3, 07; C4 | fixed |
| D6 | The placebo is called token-matched, but the match uses Qwen's tokenizer. | Accepted. For Qwen the largest difference is 1%. In Haiku's tokens the placebo block is about 14% longer in all four ALFWorld programs and 3% longer in TextCraft. This is now in the abstract, the contributions, §4 and §7. | `*/placebolength/*` | fixed |
| D7 | §6 attributes the placebo harm to the format change, and "every block roughly quadrupled untagged answers" is wrong for the plan arm. | Accepted in part. The ratios to no memory in V6 are 4.1 (placebo), 3.9 (full), 3.8 (actions) and 7.4 (plan); the text now gives them. The draft already said that no arm tested the mechanism; the sentences that still read as an attribution now say that the format change may explain the drop. | `VsixQ/untaggedratio/*`; 00, 06 | fixed |
| D8 | Qwen repeat of RULE-V2: the contrasts with the procedure card are confounded by format. | Accepted in part. §5 already said so two paragraphs after the result. The caveat now also stands in the first sentence of that result and in §7, and "beat" became "scored above" for the padded card. | `RuleQ/untagged/*`; 05 RQ6, 07 | fixed |
| D9 | "The placebo effect varies between samples of the same games" is argued from an interval that excludes another run's point estimate. Proposed: drop the claim, because RULE-V2 − A is −0.070 [−0.1402, +0.0002]. | Accepted in part. The argument was wrong and is removed. The proposal leaves out the third run on the same games: RULE-V2 − SELFBANK-V1 is −0.107 [−0.181, −0.032]. The text gives both paired differences and the mean of the three runs, marked as post hoc and unadjusted. | `between/*`; 06, 07; C17 | fixed |
| D10 | "Exact goal overlap does not drive the effect": the split uses the set of content words, not the text, and does not support the sentence. | Accepted. By content words V6 gained +0.179 against +0.076; by literal text the direction reverses (+0.109 against +0.144), and in V5B it does not. The heading and the claim are reworded and both splits are given. | `*/samegoal/*`, `*/literal/*`; 05 RQ3 | fixed |
| D11 | The primary contrast is misdescribed: SELFBANK-V1 lists the agent's own bank first, and RULE-V2's primary decision is arm against arm. | Accepted. The order of SELFBANK-V1's arms in `programs.py` is corrected, so its rows in the headline, per-type and time-budget tables and its points in both figures now show the agent's own bank (+0.177 instead of +0.143). §3 names the two exceptions; own − expert in RULE-V2 is called descriptive. | `programs.py`; 00, 01, 02, 03, 05 RQ6 | fixed |
| D12 | Multiplicity across the series, shared games, and the missing description of REP-T20-V1B and SELFBANK-V1. | Accepted. §7 states that 13 programs and 48 recorded verdicts have no joint error guarantee, and which programs share games (the earlier sentence that the game sample is varied only within Qwen was false). §5 describes both programs. | `findings/*`, `RepB/shared/VfiveB`; 05 RQ6, 07; C20, C21 | fixed |
| D13 | "Disjoint by game family (scene)" suggests that test and bank share no scene. | Accepted. No test game shares its full family key with the bank, but 72 of 77 V5B and 87 of 94 V6 test floor plans also occur there. §4 says so. | `*/floorplans/shared*`; 04 | fixed |
| D14 | Literature wording: ExpeL is not replicated, MATE's result concerns a bank with outdated action syntax, "usually" and "only recently" are not supported. | Accepted in part. MATE was read (arXiv HTML): the bank is in an older action format, and normalising the actions is the authors' main mechanism, so the sentence keeps that finding and adds the setting. "In agreement with" stays for the actions-only arm, because MATE also finds action sequences comparable to its full method. The other phrases are softened. | 00, 01, 02, 05; `literature_review.md` | fixed |
| D15 | Timing of the protocols: more packages than six record the work time. | Accepted. Ten packages, 6 to 166 minutes; now counted by the script. | `protocolgap/*`; 04; C12 | fixed |
| D16 | DS-HARD-1 has fewer than 200 games, and the TextCraft programs do not all use one bank. | Accepted. 200 planned, 195 recorded, 193 complete pairs; RT-SWAP-V1 uses the swapped bank. | `DShardOne/*`; 04 | fixed |
| D17 | Captions: "sequential critical value" for programs with a Bonferroni cutoff, and "Haiku A" over a table of four programs. | Accepted. The Figure 1 caption and legend now name both kinds of cutoff. Both intervals asked for in H4 and the sentence about V5B and V6 are unchanged. | 05 Figure 1; 10 | fixed |
| D18 | §8 claims a SHA-256 for each input, but only `per_unit.csv` was hashed. | Accepted. The script now hashes every input file it reads for the analyses. | `derived/evidence.json` (`source`, `other_inputs`) | fixed |
| D19 | Three bibliography entries are marked as not fully checked. | Accepted in part. The venue of Cuconasu et al. (Crossref) and the clustering advice in Miller (paper, Appendix A) are confirmed. For BIG-bench arXiv gives TMLR, May 2022; the publication date at TMLR itself is still unchecked. | `references.bib`; `literature_review.md` | partly |
| D20 | Found while checking D1: in RT-SWAP-V1 "wrong-target walkthroughs were equivalent to the placebo" does not hold when clustered by target. | The clustered interval is [−0.114, +0.171], wider than the margin of 0.12. The registered label rule covers only the memory contrasts, but the dependence is the same. Abstract, contributions, §5 and §7 now say that walkthroughs of other targets showed no established gain; H4 of that program is marked in the verdict table. | `TCS/cl/mismatched_target-placebo/ci`; C18 | fixed |
| D21 | Found while re-reading §6: the Qwen placebo harm was called similar across task types next to a test with p = 0.027. | Corrected: in V6 it differs between the six types, with the largest harm in the two-object task, but not along the transform split. The same test is now reported for REP-T20-V1B and SELFBANK-V1. | `*/plnone/*`; 06; C5 | fixed |

### Second audit of the draft (Y)

2026-12-14. Source: a full recount of the draft at `4ddf057` (reported first at `5fa28db`) with separate code, requested
by the maintainer. The audit was assisted by a language model. Every point below was checked against the data before a
change was made. No co-author has reviewed these changes yet.

| ID | Objection | Response | Evidence | Status |
|---|---|---|---|---|
| Y1 | The paired score intervals are called Newcombe's method 10 but use the correlation term of method 8. | Accepted. The code now uses method 10 and is checked against a published example, (20, 12, 2, 16) → [0.0562, 0.3292]; the old code gave [0.0618, 0.3242]. The quoted score intervals (per type, volunteer cells, the D8 side run) change by at most 0.018 at one end. None changes its sign or its reading. In `fig_types` one lower bound, SELFBANK-V1 own − placebo in lamp inspection, moves from just above zero to just below. The re-check of #283 already used the right formula. The main Wald and target-clustered intervals are not affected. | `build_evidence.py` `newcombe10` | fixed |
| Y2 | §6 says that #240 and #241 had no effect on published data. | Accepted. The path of #241 leaves a trace, and V5B's table has none. For #240 the number of answers with two complete tags was not recorded, so the effect is unknown. | V5B `per_unit.csv`; 06 | fixed |
| Y3 | §6 says that W2 kept no action logs. | Accepted. The laboratory stored them (618 episodes); they are not in the public package. The text now speaks of public logs. | 06 | fixed |
| Y4 | The numbers of the failure paragraph were typed by hand, and "52 fewer failed searches" can be read as 52 rescued games. | Accepted. They are computed from the episode records and compared with the output of #384. The text splits the 52: 46 − 4 from games that one arm won, 87 − 77 from games both lost. | `scripts/audit_supplement.py`, `fail/*` | fixed |
| Y5 | The hand check in #370 differs from the rules in two B07 games because the environment rejected a command. | Accepted. The text says which command was rejected, and that 18 of 20 is not an estimate of accuracy. | 06; #370 | fixed |
| Y6 | C20: "share no object or place with the goal" holds for the goals of the sources, not for the whole block. | Accepted. The block contains a goal word in 169 of 300 games. Without those games the contrast against the placebo is still positive. | `RepB/goalwords/*`; 05, C20 | fixed |
| Y7 | C13: V5B seed 1 had no placebo. B01 ran another model than the table says. | Accepted. | `tab_side`, B01 `card.json`; 10, C13 | fixed |
| Y8 | EM7: the registered script interpolates between order statistics and uses its own unit order, so "exactly" is too strong. | Accepted. The build now interpolates. The text says what is reproduced and what differs. | `review_analyses.py`; 10, `REPRODUCE.md` | fixed |
| Y9 | Compound TextCraft without both kinds of similarity (twin recipes and target sub-plans). | Added as a post hoc analysis: the direction stays, the lower bounds fall below 0.12 in both programs. The registered labels do not change. | `*/strict/*`; 05 | fixed |
| Y10 | §4 does not give the order of the labels, and V3 registered a SESOI of 0.18. | Accepted. | 04 | fixed |
| Y11 | §6 ranks the invalid programs' effects without naming the comparator. | Accepted. Both comparators are given for V3 and V4. | 06 | fixed |
| Y12 | "Byte-identical" arms in Haiku A: only the construction is identical; after different actions the prompts differ. The transform split names no arm. | Accepted. | 05 | fixed |
| Y13 | The instrument table counts distinct contents, not files. | Accepted. | 10, `tab_instruments` | fixed |
| Y14 | §6, hand check of the failure tags: the sentence on the two B07 games said more than the public record shows (@Yusyer174, #342). | Accepted. Both action lists were run again in ALFWorld; the environment rejected the second placement in L45 and every take of a second object in L57. The sentence now says where this comes from. | `scripts/replay_two_object_games.py`, `derived/replay_two_object_games.txt`; 06 | fixed |
| Y15 | Appendix B2: in 17 of the 600 games the target object starts in two places, so the engine can count the goal as reached while the agent still holds the object. Found in a check of ALFWorld's game files after the results were seen. | Accepted as a sensitivity check. The engine's result is correct and the games stay in the main analysis. Without them the filler-minus-none difference between heating and the other types hardly changes. The interval of expert minus filler then excludes zero and that of expert minus none includes it, so the text calls these two not stable. | `scripts/double_placement.py`, `data/double_placement_games.csv`, `pooled/gap-without-double/*`; 07, 11 | fixed |
| Y16 | The list of Y15 covers only the games of Appendix B2. The same rule was applied to all 1,163 `train` games of the ALFWorld programs after the results were seen: 32 games, among them 12 of V4, 2 of W2 and 1 of K0P. | Accepted as a limitation. Without them no memory-minus-placebo difference changes its sign or whether its 95% interval contains zero. The 95% interval of V6's whole walkthroughs minus no memory then includes zero, and the text says so. V3's `valid_seen` games were not checked. | `scripts/double_placement.py`, `data/double_placement_all_programs.csv`, `double/all/*`; 07 | fixed |
| Y17 | Contributions merged since the contributor audit were missing: #374 and #375 (24 of 24 comparisons), the hand check in #370, the use of #333, the idea of @alexein-taha (#84). §7 said that nobody had checked the Qwen3-4B repeat, although #388 did. | Accepted. A Software role for @Yusyer174 is left as an open question to the contributor. | 06, 07, 09, 10; `authorship/contributor_audit.md` | fixed |
| Y18 | The Qwen3.5-9B repeat of RULE-V2 (#399) was merged after the last draft. | Added to §5 RQ6 with a table of both Qwen repeats (C22) and an exploratory split by place hint and by object-goal pair (C23). §2, §3, §4, §6 and §7 no longer speak of one open model or two models; the abstract says Qwen3-4B where it said Qwen. Not claimed: why the walkthroughs help, that expert episodes are better as such, or that the two Qwen models differ within 50 steps. The package README says that a cut-off answer contains no action; some do, so the text only reports the rates. | `scripts/programs.py`, `scripts/hint_split.py`, `tab_qwen_rule`, `tab_hint_split`; 02–10 | fixed |
| Y19 | The audits made after the results of SELFBANK-V1 (#410) and EM7 (#417), and a second run on EM7's tasks (LOOP-V1, #405), were missing. | Added to §5 RQ5 and RQ6 and §6, with a table of the repeated runs (C24, C25), all marked post hoc. The pooled contrasts are computed from the public tables. Causes of lost games, the lenient quantity rule and the mechanisms cannot be computed from these tables, so the text attributes them to the public pages. EM7's verdict does not change. Not claimed: that own episodes beat expert ones, or that the content of the examples explains the gain in TextCraft. | `scripts/repeated_runs.py`, `tab_repeats`; 04, 05, 06, 10 | fixed |
| Y20 | The place test of #357 and the random-walkthrough test of #409 were run on both Qwen models after the last draft. | Added to §5 RQ6 with two generated tables (C26, C27; text drafted by @kangtegong in #445). C23 and the missing experiments M7 and M17 point to them, §6 no longer calls the random controls unrun, and §7 states what the two tests cannot show. Not claimed: that walkthroughs help only by showing where to look, or that the two models differ in more than these runs show. | `scripts/place_tests.py`, `tab_stale`, `tab_relevance`; 05, 06, 07, 10 | fixed |
| Y21 | Two more seeds of RULE-V2 on Qwen3.5-9B (#403, PR #446), the 54 games with the place hidden (#448) and the card with one sentence about usual places on both Qwen models (#404: the laboratory's SHORT-4B and PR #447) were merged after the last draft. | Added to §5 RQ6 (C28, C29; #448 next to C26; text drafted by @kangtegong). §7 no longer says that the Qwen3.5-9B repeat has one sample per arm; it says that Qwen3-4B still has one seed, what the new seeds can and cannot show, and the limits of #404, among them its drift check. §3 and §4 no longer speak of a single repeat on Qwen3.5-9B. Not claimed: that the sentence can replace the walkthroughs, or that the place names alone do the work. | `scripts/seed_places.py`; 03, 04, 05, 07 | fixed |
| Y22 | Every ALFWorld result rested on games chosen while we were looking at earlier results, mostly the same 300. The confirmation on 285 other games (#456) was run on both Qwen models after the last draft. | Added as its own subsection of §5 with two generated tables (C30), to the abstract, §1, §3, §4, §7. §4 and §7 no longer say that nothing was confirmed; they say what this confirmation is not: not outside the project, not in new rooms, not a test of the SESOI. §5 names the weak points: copied solutions in claim 3 on Qwen3.5-9B, wins without putting the object down, the missing count of untagged answers. | `scripts/confirm_games.py`; 00, 01, 03, 04, 05, 07 | fixed |
| Y23 | Seeds 1 and 2 of #403 on Qwen3-4B (PR #476) were missing; §7 said that they were running. | Added to §5 RQ6 (C31) and §7. The first test is marked as format-confounded on this model, and the 50-step lead as not established. | `scripts/seed_places.py`; 05, 07 | fixed |
| Y24 | The time-budget table called the late column of all four Haiku programs "T = 50", but REP-T20-V1B stopped its games at step 30. | Corrected. The table gives the last step of each program, the build checks it against the longest recorded game and the limit in the package. No text used the late numbers of REP-T20-V1B. | `scripts/build_evidence.py`; `tab_t50`; 10 | fixed |
| Y25 | §5 said that bare card and no memory had the same outcome in 238 games and left out the other 62. | Added: 31 gained, 31 lost. | 05 | fixed |
| Y26 | TextCraft: the effect of the vague message on our results (#452) and ScienceWorld (#462) were missing; RT-SWAP's lead at the later deadline stood only in the appendix. | Added to §5 RQ5 and the time budget (C32, C33), ScienceWorld as descriptive because it has no placebo. The sentences on #427 and #459 are left to @kangtegong; their numbers are in the build (`Syntax/*`). | `scripts/other_tasks.py`, `scripts/budget_supplement.py`; 05, 07 | fixed |
| Y27 | The abstract was longer than arXiv allows (1,920 characters). | Rewritten; `tests/test_preprint_confirm_games.py` counts it with the numbers filled in. | 00 | fixed |
| Y28 | The literature review of 19 December found close work that §2 did not mention. | Four sources added, three of them new in the bibliography. §2 names SkillRSI's random same-type trajectory, so no claim of a first comparison is made. | 02; `references.bib` | fixed |
| Y29 | The list of cited records lacked 18 records used in the text. | Added. | 10 | fixed |
| Y30 | Two merged contributions were missing: seed 0 of #404 on Qwen3.5-9B (#457, @kangtegong) and the check of HARD-V1's step-limit curve, task types and process counters (#414, @Yusyer174). | One descriptive sentence each in §5; §9 and the list of records. The §9 entry for #414 waits for the contributor. | `scripts/seed_places.py`; 05, 09, 10 | fixed |
| Y31 | Independent review of the changes of 2026-12-19: the SkillRSI comparison named the wrong row of Table 11 (the set with the same token budget reaches 86.4%, not 74.3%), and a random walkthrough was added next to the procedure, not exchanged for a chosen one. | Both sentences corrected against the paper. UpliftMem's Qwen3-4B numbers added. | 02 | fixed |
| Y32 | Same review: "rooms that the bank does not contain were not tested" was false; 16 of the 285 games lie in 7 such rooms. | Wins there are reported, with the note that they are too few; abstract, §5 and registers say "nearly all". | 00, 05, 07; `scripts/confirm_games.py` | fixed |
| Y33 | Same review: §6 reports a small placebo harm on Qwen3-4B that the 285 games do not show. | Said in §7. The sentence in §6 is left to the author of that section. | 07; §6 open | partly |
| Y34 | Same review: the defect of 11 of the 350 bank walkthroughs was in the package READMEs but not in the paper. | New limitation with the check without the 18 games concerned. | 07 | fixed |
| Y35 | Same review: "that no file of ours had listed" contradicted §7 (an earlier offline analysis had these start states). | "that no study of ours had played, shown or reserved". | 04 | fixed |
| Y36 | Same review: in 43 games the random pair differs from the similar pair by more than 3% in length. | Stated in §4; claim 3 without these games is in §5. | 04, 05 | fixed |
| Y37 | Same review: the appendix counted the checks before the last ones ran; the introduction said every program has a placebo; the list of repeated seeds and the episode count in §9 were out of date. | Corrected; the count is now taken after the last check. | 01, 07, 09; `scripts/build_evidence.py` | fixed |
| Y38 | Second round of the same review: the introduction's list of runs without a placebo or without an empty arm was incomplete (#409); the list of runs with more than one seed lacked #452; §5 and §7 cited SkillRSI for a wider statement than §2. | All three corrected. | 01, 02, 05, 07 | fixed |
| Y39 | Second round: the check of the bank defect read the README and could not see a negative difference. | The 11 walkthroughs, the 18 games and the eight differences are now computed from the public files and compared with the READMEs. | `scripts/confirm_games.py` | fixed |
| Y40 | Citation review (owner's request): methods and tools were used without a source (vLLM, Qwen3, Newcombe, McNemar, bootstrap, weights by the product of draws, Bonferroni, Holm, O'Brien-Fleming, Cochran's Q, equivalence, early stopping, preregistration). | Sources added, each checked in OpenAlex or on arXiv. | 02, 04, 05, 10; `references.bib` | fixed |
| Y41 | Same review: "fewer tokens per win" stood without the published result that says the opposite (Memory Tax, Table 16). | §5 reports it, two further studies and one possible reason (the cost of building the bank), which does not cover the BM25 result of the third study; §7 asks for both costs. | 02, 05, 07 | fixed |
| Y42 | Same review: published work where a written procedure is enough was missing. | Two studies added; §7 limits the claim to our cards. | 02, 07 | fixed |
| Y43 | Same review: Jia & Li and SkillRSI were described slightly too strongly, and "our design adds" read as a claim of novelty. | Reworded. | 02 | fixed |
| Y44 | Independent review of Y40 to Y43: "no arm showed trajectories" was false for UCE; the tokens per win and per game of different studies were mixed; the settings of Hu et al. and Zhao et al. were incomplete; preregistration and the product weights were described too closely to our case. | All corrected against the papers; our own tokens per game added. | 02, 04, 05, 07; `scripts/confirm_games.py` | fixed |
| Y45 | A search meant to refute our readings found published results on trajectories against lessons in both directions, on choosing the form per task and on a lead that shrinks with more attempts. | Quoted with numbers in §2 and §7. Checked by a separate reviewer on 20 December, see Y47. | 02, 07 | fixed |
| Y46 | The OpenAlex search of Y40 had run without full access, and 18 bibliography entries were not cited. | Search repeated in OpenAlex; seven sources added, one of them a direct parallel to C29 on `valid_unseen`; the 18 entries removed. | 02, 04, 05, bib | fixed |
| Y47 | A check of the sentences of Y45 and Y46 only (Opus) found every number right, but 5 important and 4 minor points of wording: missing model names, a procedural memory left out, the largest gap quoted alone, who ranked the places. | All corrected after a look at the sources. | 02, 05, 07, bib | fixed |
| Y48 | TEXTCRAFT-SYNTAX-V1 (#427) on Qwen3-4B (PR #469) and the tune run on Qwen3.5-9B (PR #459) had numbers in the build (`Syntax/*`) but no text. The build had no registered interval: `decide` groups the items by raw materials, which needs the Minecraft recipes. | Added to §5 RQ5 (C34; text drafted by @kangtegong), with one sentence each in the abstract and §1, §3, §4, §6 and §8. §7 adds the TextCraft answer to "Demonstrations, not rules", a written instruction as a rival to the memory, and the limits of SYNTAX-V1; the limit on the vague game message no longer covers SYNTAX-V1, which used the clear one. The groups of raw materials (as group numbers, without the materials) and the printed output of `decide` are released as two files; `textcraft_syntax.py` computes the registered intervals and answer with the runner's own functions, checks them against that output and the differences against `other_tasks.py`, and with `--recipes` makes both files again. Not claimed: that the gain in TextCraft is command syntax, or that memory is useless where knowledge is missing. | `scripts/textcraft_syntax.py`, `data/textcraft_syntax_*`; 00, 01, 03, 04, 05, 06, 07, 08 | fixed |

## Summary

Counts by status across 89 objections:

| Status | Count |
|---|---:|
| fixed | 69 |
| partly | 13 |
| open | 4 |
| owner | 2 |
| rejected | 1 |

Co-author comments: 8 (H1, resolved in `d479bd6`; H2, resolved in `b200231`; H3, resolved in `3aa09cb`; H4, resolved in `5e5a03a`;
H5–H8, from the review of §5 in #344, resolved).

Comparison with the released data: 21 rows (D1–D21), 20 fixed and 1 partly (D19).

Second audit: 48 rows (Y1–Y48), fixed except the part of Y33 that waits for §6. Y14 to Y48 were added later.

After the merge of #391 (@kangtegong, issue #376), Appendix B2 gained the difference between heating and the other types
(`pooled/gap/*`), marked as added after the results were seen. The numbers were computed twice, by the contributor's
script and by `scripts/audit_budget_controls.py`, and agree to three decimals (`tests/test_audit_budget_controls.py`).

Some partly items also carry an owner decision. The decisions are collected in
`registers/readiness_checklist.md` and in the owner report. A second review round should be run on the revised text
before any public posting of the PDF.
