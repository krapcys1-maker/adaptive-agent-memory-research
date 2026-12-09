# Readiness checklist for preprint 1

Legend: [x] done · [ ] open · [~] partly done · **(O)** needs the owner's decision.

## Evidence

- [x] Every empirical number in the text comes from `\ev{}`, built from public packages. The static check flags
  hand-typed decimals.
- [x] The lab's intervals are reproduced: 50/50 cross-checks in `derived/CHECKS.md`.
- [x] Programs without a public package print PENDING: REP-T20-V1B, SELFBANK-V1 and RULE-V1.
- [x] Negative and invalid results are reported: V3, V4, EM7 (measurement_problem), the W2 null result, and the
  invalid plan arm in V6.
- [x] Programs are classified as instrument, invalid, development, acceptance, replication or extension. None is
  confirmatory.
- [x] The dependency and overlap between programs is tabulated (`tab_dependency`).
- [ ] The REP-T20-V1B and SELFBANK-V1 packages are published (M1, M2).
- [ ] RULE-V1 is finished and published (M3).
- [ ] The TextCraft unit-to-target map is published (M4).
- [ ] **(O)** Whether to disclose the unpublished predecessor programs that measured zero units (§4, `\ownerdecision`).

## Scope and novelty

- [x] Literature review on OpenAlex/arXiv (`registers/literature_review.md`), with 72 verified BibTeX entries.
- [x] No priority claim for retrieved walkthroughs or for placebo controls. Jia & Li (2026) is cited as prior work.
- [x] Claims, and the claims deliberately not made, are listed in `registers/claims_evidence.md`.
- [ ] **(O)** The title. The draft title differs from the working title posted in #274.

## Review

- [x] Six independent reviewer roles were run; objections and responses are in `registers/review_log.md`.
- [ ] Contributors review the draft (AUTHORSHIP.md §2: every author is invited to review).
- [ ] An outside reviewer is invited in #274 (draft in `community/`).

## Authorship and community

- [x] Contributor audit (`authorship/contributor_audit.md`).
- [ ] **(O)** Author list, order, and the "major contributor" question (2018cx).
- [ ] **(O)** Paramesh-Aennam: acknowledgement or author.
- [ ] **(O)** The maintainer's credited name and affiliation.
- [ ] **(O)** Announce the cut-off in #84 at least 14 days in advance (draft in `community/`).
- [ ] Each author accepts, chooses their credited name and approves the final text (AUTHORSHIP.md §4).
- [ ] **(O)** Bring CONTRIBUTORS.md up to date (separate PR).

## Technical

- [x] Reproduction instructions (`REPRODUCE.md`).
- [~] The LaTeX compiles. **Untested:** no TeX distribution is installed on the build machine. Only the static check
  has run.
- [ ] CITATION.cff and a release with a DOI, after the author list is final.
- [ ] arXiv category and licence **(O)**: suggested cs.CL, with cs.AI and cs.LG as cross-lists; CC BY 4.0.
- [x] AI-tool disclosure (§8). AI systems are not listed as authors.
- [x] No private, SCOMP or sealed data is used.
