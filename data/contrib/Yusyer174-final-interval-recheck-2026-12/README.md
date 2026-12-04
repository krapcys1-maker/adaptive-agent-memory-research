# Supplemental final-interval recheck (#261)

Status: retrospective verification of the published final tables. Source revision `cf4cdedc22619a21919f741ee9bc0dedffe88659`.

## Reproduction
From a full AAMR checkout with Node.js 18+:

```sh
node data/contrib/Yusyer174-final-interval-recheck-2026-12/recheck.mjs --verify
```
The script reads four pinned Git blobs (two CSVs and two errata), verifies the byte-level Git hashes, rejects incomplete/duplicate arm cells and checks the recorded seed, cycle and binary outcomes. It computes the paired differences and standard errors (variance divided by n), intervals at the published final cutoffs and 1.96, and floor-plan clustered standard errors with the published G/(G−1) correction. Output includes each comparison's expected value, computed value, source line and precision, including any mismatch. The same calculation function that generated output.json ran on connector-fetched public file text with matching reported Git blob IDs. The standalone verifier passed in a full checkout of the candidate head. The maintainer reran it separately and verified all four pinned Git blobs and all 180 scalar comparisons. The candidate also passed all 13 hosted CI jobs.

## Results

| Package | Observed games | CSV rows | Floor plans | Contrasts | Scalar checks matched |
|---|---:|---:|---:|---:|---:|
| V5B | 201 | 804 | 77 | 5 | 75/75 |
| V6 | 300 | 1500 | 94 | 7 | 105/105 |

All 180 related scalar comparisons matched at published precision; these are not independent experiments. No new discrepancy was identified. V6's three primary comparisons versus placebo continue to exclude zero at the final cutoff with floor-plan grouping. Two secondary comparisons versus none (retrieved_plan and retrieved_steps) cease to exclude zero when grouped. This reproduces the published sensitivity, not a new finding or a change to registered decisions.

## Scope and credit

[Issue #261](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/261) explicitly identifies sequential intervals and unsupported quantities as remaining work. This supplements [#283](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/283) and [#288](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/288), which covered public side-run comparisons, alternative bootstrap estimates and observed cohorts. Credit for the existing interval-label discrepancy and its correction remains with [the #231 audit](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231) and [#273](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/273). The project already provides its own calculation; this is a separately implemented cross-family numerical check of the final intervals referenced by the addenda, not a replacement or a claim to have discovered the erratum.

## Remaining limits

- The final z values (2.7777 and 2.4166) are taken as published. Intermediate look membership, order and stopping decisions cannot be reconstructed from these final CSVs. No validation of the sequential design's error control is claimed.
- Original side-run bootstrap random stream, exact memory-source identity, side-run steps/format counters, error causes, run plans and cost remain unsupported by the solved-only public tables. The #288 shared-cell denominator is not proof of source identity. The original bootstrap method details/stream would be needed for exact reproduction; no request for private logs.
- This is not exhaustive verification of every remaining descriptive claim or completion of #261. No frozen files or prior PRs modified, no agent execution, no paid compute.
- OpenAI GPT-6.2 assisted the implementation and calculations after exposure to the published results. Not a blind review, independent human review, or replication of agent execution. Full maintainer-local project-memory/worktree tooling unavailable to this external contributor.
