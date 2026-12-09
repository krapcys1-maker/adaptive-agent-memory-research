# Missing experiments and analyses (preprint 1)

**No experiment listed here has been started by the preprint work.** New paid runs need the maintainer's consent.

Cost estimates come from the published API ledgers:

- HARD-V1 (ALFWorld, Claude Haiku 4.5): 1500 episodes for 8.02 USD, about **0.0053 USD per episode**
  (`\ev{HardA/usd}`).
- COMPOUND-V1B (TextCraft): 1200 episodes for 10.48 USD, about **0.0087 USD per episode**.

The local Qwen runs cost no API money but need the lab's GPU time; this preprint does not use a GPU.

Priority scale:

- **P0**: needed before the draft can be shared as a complete preprint.
- **P1**: removes a named weakness the reviewers raised.
- **P2**: strengthens the paper but is not required for an honest first version.

| # | What | Why (which claim or weakness) | Priority | Cost | Value | Status |
|---|---|---|---|---|---|---|
| M1 | Publish the ALFWORLD-API-HAIKU-REP-T20-V1B package (repo export with README, per_unit.csv and manifest) | Content-dissection results (type-only vs entity-only memory, RQ4) are PENDING in the manuscript until public | P0 | 0 USD (run finished; export only, via `scripts/aamr_export.py`) | Turns P1 of the claims register into a citable result | finished in the lab, private package only |
| M2 | Publish the ALFWORLD-API-HAIKU-SELFBANK-V1 package | Self-generated vs expert bank (RQ5) is PENDING | P0 | 0 USD (export only) | Lets the paper speak to the self-generated-memory literature (Sarukkai et al.) | finished in the lab, private package only |
| M3 | Finish and publish ALFWORLD-API-HAIKU-RULE-V1 | Type-rule arm (RQ4): is a one-line rule as good as a walkthrough? | P0 | budgeted by the lab (about 6 USD) | Completes the dissection | running |
| M4 | Publish the TextCraft unit-to-target map for COMPOUND-V1B | The binding target-clustered interval cannot be recomputed from public data (claims register C9; reproducibility review) | P0 | 0 USD | Makes the strongest single result fully reproducible | not started |
| M5 | Type-balanced acceptance test of the released package on Qwen3-4B (fresh games with the V5B/V6 task-type mix, or stratified by type) | W2 failed to reproduce the effect. Its task-type mix differs sharply (two-object 59%), and the re-weighting in §5 is post hoc. | P1 | 0 USD API; about 1–2 lab GPU days for 3 arms × ~300 games (estimate) | Decides between "package does not transfer" and "composition explains W2". It is the most informative single experiment for the paper's central tension. | not registered |
| M6 | TextCraft `retrieved_task` arm (the plain retriever, not the package) on the COMPOUND-V1B units | Whether the TextCraft gain belongs to the package's structure or to retrieval in general | P1 | about 9 USD (300 units × ~3.5 tool-heavy episodes; lab estimate) | Separates the package's effect from that of a plain retriever on TextCraft | not registered |
| M7 | Random-bank, length-matched control (PR #332 by Yusyer174) | Distinguishes "any real walkthrough" from "a relevant walkthrough". `mismatched_type` partly does this (V5B equivalent; Haiku +0.083). | P1 | about 1.6 USD per 300-game arm on Haiku; 0 USD API on Qwen | Sharpens RQ3 (relevance vs presence) | PR open, not merged |
| M8 | Second sampling seed for HARD-V1 (at least the `none`, `placebo`, `retrieved_task` arms) | All API programs use one seed; temperature noise is estimated only by `experience_memory` − `retrieved_task` (+0.017) | P2 | about 4.8 USD (3 arms × 300) | A direct seed-to-seed reliability estimate | not registered |
| M9 | Confirmation on `valid_unseen` (issue #276, stage 2) | No result is confirmatory; every cohort is from `train` | P2 | lab only (sealed data, outside this work) | The first confirmatory result | decision rule in design (#276) |
| M10 | Rule-based failure tags on the action logs (PR #333) | The failure analysis (§6) is descriptive | P2 | 0 USD (CPU) | Mechanism evidence: which failure modes memory removes | PR open |
| M11 | Community replication on another GPU/model family (ladder M8) | Only the lab and two volunteer cells ran Qwen | P2 | volunteer hardware | Outside replication | open call (#179) |
| M12 | Publish the B03 empty-response retry rates next to its paired counts | Promised in #274 (2026-12-04) for the B03 appendix | P0 | 0 USD (from the public cell package) | Keeps a public commitment | to do in the appendix |

## What the paper says while these are missing

- Every M1–M3 number is set by `\pending{}`; the build writes PENDING macros for programs without a public package.
- M4: the paper reports the reproducible unit-level interval and states that the binding clustered interval is the
  lab's, not re-derived.
- M5–M11: listed as limitations in §7.
