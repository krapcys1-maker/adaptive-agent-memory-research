# Missing experiments and analyses (preprint 1)

**No experiment listed here has been started by the preprint work.** New paid runs need the maintainer's consent.

Cost estimates come from the published API ledgers:

- HARD-V1 (ALFWorld, Claude Haiku 5.5): 1500 episodes for 8.02 USD, about **0.0053 USD per episode**
  (`\ev{HardA/usd}`).
- COMPOUND-V1B (TextCraft): 1200 episodes for 10.48 USD, about **0.0087 USD per episode**.

The local Qwen runs cost no API money but need the lab's GPU time; this preprint does not use a GPU.

Priority scale:

- **P0**: needed before the draft can be shared as a complete preprint.
- **P1**: removes a named weakness the reviewers raised.
- **P2**: strengthens the paper but is not required for an honest first version.

| # | What | Why (which claim or weakness) | Priority | Cost | Value | Status |
|---|---|---|---|---|---|---|
| M1 | **done (text added 2026-12-13, C20).** Publish the ALFWORLD-API-HAIKU-REP-T20-V1B package (repo export with README, per_unit.csv and manifest) | Content-dissection results (type-only vs entity-only memory, RQ4) were PENDING in the manuscript until public | P0 | 0 USD (run finished; export only, via `scripts/aamr_export.py`) | Turns P1 of the claims register into a citable result | package public; described in §5 |
| M2 | **done (text added 2026-12-13, C21).** Publish the ALFWORLD-API-HAIKU-SELFBANK-V1 package | Self-generated vs expert bank (RQ5) was PENDING | P0 | 0 USD (export only) | Lets the paper speak to the self-generated-memory literature (Sarukkai et al.) | package public; described in §5 |
| M3 | ~~Finish and publish ALFWORLD-API-HAIKU-RULE-V1~~ **done as RULE-V2 (PR #351, 2026-12-09)** | Type-rule arm (RQ4): is a one-line rule as good as a walkthrough? | P0 | budgeted by the lab (about 6 USD) | Completes the dissection | package public; described in §5 |
| M4 | Publish the TextCraft unit-to-target map for COMPOUND-V1B and RT-SWAP-V1 | The binding target-clustered interval could not be recomputed from public data (claims register C9; reproducibility review) | P0 | 0 USD | Makes the strongest single result recomputable from public files | done 2026-12-13 (anonymised, `data/textcraft_unit_targets.csv`, `scripts/textcraft_cluster.py`) |
| M5 | Type-balanced acceptance test of the released package on Qwen3-4B (fresh games with the V5B/V6 task-type mix, or stratified by type) | W2 was uninformative by design: its residual pool (two-object 59%) lacked the task types that carry the gain, as the lab's registered H2 predicted. The package has not been tested on a representative pool. | P1 | 0 USD API; about 1–2 lab GPU days for 3 arms × ~300 games (estimate) | The only way to accept or reject the package; also tests the exploratory transform-type pattern prospectively if the split is registered. It is the most informative single experiment for the paper. | not registered |
| M6 | TextCraft `retrieved_task` arm (the plain retriever, not the package) on the COMPOUND-V1B units | Whether the TextCraft gain belongs to the package's structure or to retrieval in general | P1 | about 9 USD (300 units × ~3.5 tool-heavy episodes; lab estimate) | Separates the package's effect from that of a plain retriever on TextCraft | not registered |
| M7 | Random-bank, length-matched control (PR #332 by Yusyer174) | Distinguishes "any real walkthrough" from "a relevant walkthrough". `mismatched_type` partly does this (V5B equivalent; Haiku +0.083). | P1 | about 1.6 USD per 300-game arm on Haiku; 0 USD API on Qwen | Sharpens RQ3 (relevance vs presence) | **done.** Run on Qwen3-4B (`data/lab/alfworld-relevance-v1`) and by @kangtegong on Qwen3.5-9B (#409, #434). Not run on Haiku. §5 RQ6 (#445), C27 |
| M8 | Second sampling seed for HARD-V1 (at least the `none`, `placebo`, `retrieved_task` arms) | All API programs use one seed; temperature noise is estimated only by `experience_memory` − `retrieved_task` (+0.017) | P2 | about 4.8 USD (3 arms × 300) | A direct seed-to-seed reliability estimate | not registered |
| M9 | Confirmation on `valid_unseen` (issue #276, stage 2) | Every cohort is from `train`, also the 285 games of #456 (C30), of which only 16 lie in rooms outside the bank | P1 | rented GPUs, maintainer | Whether the results hold in rooms that the bank does not contain | **done** (§5, C37): five claims, one prediction and the analysis fixed in public before the first episode (#276, #477, #478); result #499 on both Qwen models. Only four rooms, 77 of 134 games in one kitchen; no Claude model |
| M10 | Rule-based failure tags on the action logs (PR #333) | The failure analysis (§6) is descriptive | P2 | 0 USD (CPU) | Mechanism evidence: which failure modes memory removes | done: rules merged (#333), hand check 18 of 20 (#370), applied to the runs with public action logs (#384), described in §6 (#389) |
| M11 | Community replication on another GPU/model family (ladder M8) | One co-author repeated RULE-V2 on Qwen3.5-9B with their own GPUs (#399, C22). New games: done by the maintainer on both Qwen models (#456, C30). Still missing: another open model family, and an outside repeat of V5B, V6 or #456 | P2 | volunteer hardware | Outside replication | partly done (#399); open call (#179, #359) |
| M12 | Publish the B03 empty-response retry rates next to its paired counts | Promised in #274 (2026-12-04) for the B03 appendix | P0 | 0 USD (from the public cell package) | Keeps a public commitment | done (appendix, generated macros) |
| M13 | Publish the hash-only instrument files of HARD-V1, EM7 and COMPOUND-V1B (agent, environment, prompts, banks, unit lists, placebo texts) | Reproducibility review R1: those experiments cannot be re-run by outsiders (`tab_instruments`) | P0 | 0 USD | Turns analytic reproducibility into experimental reproducibility | done 2026-12-17 for the six Haiku programs (`tools/api_studies`); EM7 now has 27 of 30 pinned files public |
| M14 | Within-run randomised one-sentence-rule arm on Qwen3-4B (D8 as a registered arm with `none`, `placebo`, `retrieved_task` on fresh games) | D8 evidence is across runs and the two pilots disagree in size (§5 RQ6) | P2 | 0 USD API; about 1 lab GPU day | Settles the rule-versus-demonstration question for the open model alongside RULE-V1 for Haiku | not registered; partly covered by the Qwen3-4B repeat of RULE-V2 (C19, and C31 with two new seeds under a public plan: a procedure card, not the D8 sentence; not fresh games) |
| M15 | Exposure-matched wrong-type control (sample other-type walkthroughs uniformly instead of the least similar ones) | Methodology review M11: `mismatched_type` repeats a few walkthroughs | P2 | 0 USD API on Qwen; about 1.6 USD per 300-game arm on Haiku | Separates relevance from exposure in RQ3 | not registered |
| M16 | Format-balanced placebo for Qwen against `none` (a placebo whose untagged-answer rate matches `none`, or a format-repair step applied to all arms) | Every Qwen contrast against `none` is format-confounded (§6) | P1 | 0 USD API; about 1 lab GPU day | Separates content from format in the benefit over no memory, which C30 showed as a higher solve rate | not registered; a design (a format repair in every arm, 5,400 episodes, about 445 million tokens) is in #466 (PR #483); a pilot of the repair (#496) met its limit, and the full run follows after this report (#466). The counts of C35 show that without memory Qwen3-4B leaves out the tag least |
| M18 | A placebo arm in ScienceWorld | The ScienceWorld run (C33) has no placebo, so it cannot separate the walkthrough from added text | P1 | volunteer hardware | Outside check in a third environment | in preparation by @kangtegong (#473) |
| M19 | One sentence about the commands against remembered wins in TextCraft (#427) | C24 does not separate remembered content from command syntax | P1 | volunteer hardware | Tells whether the TextCraft gain of Qwen3-4B needs a memory | run by @kangtegong on Qwen3-4B (#469); on Qwen3.5-9B the tune run was too easy and no chunk was started (#459). Described in §5 RQ5 (C34), with its limits in §7 |
| M17 | Walkthroughs with the place of the object hidden or changed, everything else the same (#357, @kangtegong; arms merged in #390) | C23 is a post hoc split: place hints and easy games may go together | P1 | volunteer hardware | Tests directly whether examples help by showing where to look | **done.** Run by @kangtegong on Qwen3.5-9B and Qwen3-4B (#431). §5 RQ6 (#445), C26 |

## What the paper says while these are missing

- M1–M3: published and described; the build still writes PENDING macros for any program without a public package.
- M4: the paper quotes the registered interval clustered by target, recomputed from the released map, and shows the
  unit-level interval next to it.
- M5, M6, M8–M11 and M18: listed as limitations in §7.
- M19: run; §5 RQ5 reports it (C34) and §7 its limits.
- M7 and M17: run; §5 RQ6 reports them (C27, C26) and §7 their limits. Random walkthroughs from the whole bank,
  as M7 was first written, have not been measured.
