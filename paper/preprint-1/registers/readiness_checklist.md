# Readiness checklist for preprint 1

Legend: [x] done · [ ] open · [~] partly done · **(O)** needs the owner's decision.

## Evidence

- [x] Every empirical number in the text comes from `\ev{}`, built from public packages. The static check flags
  hand-typed decimals.
- [x] 106/106 checks passed in `derived/CHECKS.md`, including 65 Wald intervals, three EM7 bootstrap intervals, protocol timing, Qwen comparisons and three deadline checks.
- [ ] **(O)** The hash-only instrument files of HARD-V1, EM7 and COMPOUND-V1B are published (M13, `tab_instruments`).
- [x] REP-T20-V1B, SELFBANK-V1 and RULE-V2 have public packages and results text.
- [x] Negative and invalid results are reported: V3, V4, EM7 (measurement_problem), the W2 null result, and the
  invalid plan arm in V6.
- [x] Programs are classified as instrument, invalid, development, acceptance, replication or extension (V6 =
  replication; Haiku programs = extension). None is confirmatory.
- [x] The dependency and overlap between programs is tabulated (`tab_dependency`).
- [x] M1 and M2 are public.
- [x] The rule test is published as RULE-V2 (M3, PR #351) and described in §5 RQ6.
- [x] The Qwen3-4B repeat of RULE-V2 (`data/contrib/`) is described in §5 RQ6 (C19), with its limits in §7.
- [ ] The Qwen3-4B repeat has an independent review.
- [x] RT-SWAP-V1 (PR #353) is described in §5 RQ5 (C18), with the B1 no-leak analysis.
- [ ] The TextCraft unit-to-target map is published (M4).
- [ ] **(O)** Whether to disclose the unpublished predecessor programs that measured zero units (§4, `\ownerdecision`).

## Scope and novelty

- [x] Literature review on OpenAlex/arXiv (`registers/literature_review.md`), with 79 verified BibTeX entries (21 not
  yet cited; prune before submission).
- [x] No priority claim for retrieved walkthroughs or for placebo controls. Jia & Li, MemCryst, SkillRSI and the
  self-simulation study are cited as prior work.
- [x] Claims, and the claims deliberately not made, are listed in `registers/claims_evidence.md`.
- [ ] **(O)** The title. The draft title differs from the working title posted in #274.

## Review

- [x] Round 1 of six independent reviewer roles: 88 objections logged with responses in `registers/review_log.md`
  (68 fixed, 13 partly, 4 open, 2 owner, 1 rejected).
- [ ] Round 2 of the reviewer roles on the revised text.
- [ ] Readability edit, glossary and a design figure (review X11, X15).
- [ ] Contributors review the draft (AUTHORSHIP.md §2: every author is invited to review).
- [~] Open invitation to review and join in #274 (`community/FINAL-274.md`); draft PR #342 opened 2026-12-09.

## Authorship and community

- [x] Contributor audit (`authorship/contributor_audit.md`).
- [ ] **(O)** Author list, order, and the "major contributor" question (2018cx).
- [ ] **(O)** Paramesh-Aennam: acknowledgement or author.
- [ ] **(O)** The maintainer's credited name and affiliation.
- [~] Cut-off: announcement 2026-12-09, cut-off 2027-01-06 23:59 UTC (owner's approval relayed 2026-12-09); final texts in `community/FINAL-84.md`, `FINAL-274.md` and `FINAL-invitations-274.md`, to be posted through the NIA bot gate.
- [~] Each author accepts, chooses their credited name and approves the final text (AUTHORSHIP.md §4). Accepted so
  far: Xiao Cui (2018cx), 2026-12-09, #274. Final-text approval is still open for everyone.
- [ ] **(O)** Bring CONTRIBUTORS.md up to date (separate PR).

## Technical

- [x] Reproduction instructions (`REPRODUCE.md`).
- [x] Tectonic typeset the main file with BibTeX. Independent clean-clone verification remains open in #345.
- [ ] CITATION.cff and a release with a DOI, after the author list is final.
- [ ] arXiv category and licence **(O)**: suggested cs.CL, with cs.AI and cs.LG as cross-lists; CC BY 4.0.
- [x] AI-tool disclosure (§8). AI systems are not listed as authors.
- [x] No private or sealed data is used.
