# Contributor audit for preprint 1

Status: **the order of authors was decided by the maintainer on 2026-12-20** (see the list below); the list itself stays open until the cut-off. Under
[AUTHORSHIP.md](../../../AUTHORSHIP.md), the maintainer confirms it then. The cut-off must be announced in issue #84 at least two weeks in
advance. Each person accepts their entry, chooses their credited name and may decline.

Audit date: 2026-12-09.

## Sources

The audit was built from these records:

- `gh pr list --state all`, `gh issue list --state all` and every issue/PR comment by an account other than the
  maintainer or a bot (`repos/.../issues/comments`, paginated), read on 2026-12-09.
- [CONTRIBUTORS.md](../../../CONTRIBUTORS.md), [AUTHORSHIP.md](../../../AUTHORSHIP.md) and the `data/contrib/` packages.
- Issues #271, #274, #231, #261, #277, #289 and #179.

## Rules applied

Personal data is recorded only when the person volunteered it in public. Only one contributor gave a name and
affiliation: Minchul Kang, in #274. That comment also contains an e-mail address, which is **deliberately not
copied** into this repository.

"Relies on" is read against the manuscript as drafted in `paper/preprint-1/manuscript/`:

- A contribution counts only if a number, figure, table, check or correction in the manuscript depends on it.
- If the scope changes, re-run this audit.

The criteria are applied as published, without change after seeing results (AUTHORSHIP.md §1).

AI systems are tools, not authors. This covers the project's bots (NIA, the AAMR-Coordinator) and the models used
for drafting and analysis (Claude, Codex/GPT, DeepSeek and others). They are disclosed in §8 of the manuscript, not
credited. The external agent `moxclaw` is a special case and is covered in its row.

## Main table

| Login | Name (only if volunteered) | Affiliation (only if volunteered) | Contribution | Evidence | Significance for this report | CRediT roles (proposed, degree) | AUTHORSHIP.md qualification | Acknowledgement alternative | Justification |
|---|---|---|---|---|---|---|---|---|---|
| **2018cx** | Xiao Cui (given by the contributor, [#274 comment, 2026-12-09](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-7539493364)) | University of Science and Technology of China (given by the contributor, same comment) | (a) Volunteer placebo-check cell B03 (A100), 60 episodes. (b) V5B per-task reanalysis; placebo-versus-none by task. (c) V5B action-format counter and mixed-retry scoring audits. (d) Independent CPU re-check of the V5B retrieval/rendering parity certificate, with negative control. (e) Review of the proposed report scope; started the drafting request (#271, #274). (f) PR #272: clarifications to AUTHORSHIP/CONTRIBUTORS (governance). (g) Added 2026-12-14: hand check of the failure tags on ten B03 episodes (#370, 10 of 10) and two reviews of the draft (#342). (h) Added 2026-12-20: edits to §5 and to the W2 paragraph of §7 (#480). | PR [#243](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/243), [spot-check](../../../data/contrib/placebo-v4-B03-r1-mt0-fr0/spotcheck/README.md); PRs [#239](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/239), [#242](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/242); [#240](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/240), [#241](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/241); [#280](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/280) / issue #277; issue [#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274) (comments 2026-11-30, 2026-12-04); [#272](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/272) | **High.** B03 is in the volunteer-cell table, reported separately as a sensitivity cell (no pooling, after review A1). The per-task reanalysis is the first public report that the V5B gain is concentrated in clean/cool/look; the maintainer publicly promised to cite it (#274, 2026-12-04). The parity re-check supports the claim that the released package reproduces the V5B retrieval. | Investigation (supporting); Formal analysis (supporting); Validation (supporting); Writing – review & editing (supporting) | **Yes.** Path 1 (B03 validated and included; sensitivity class). Path 2 (#239/#243 relied on). Path 3 (#280 independent replication). | Not needed. If declined: thanks for B03, the V5B reanalysis and the parity re-check. | Three independent paths. **Group 2**, decided by the maintainer on 2026-12-19 (the #239 reanalysis is "a substantial part of the analysis", reply in #274); first in group 2 and third author since 2026-12-20. #272 is governance and does not count toward it. |
| **kangtegong** | Minchul Kang (volunteered in #274) | Korea University (volunteered in #274) | (a) Reference placebo-check cell B07 (RTX 3090), 60 episodes; passed code checks, CPU replay and GPU spot-check. (b) Independent CPU re-check of the V6-W2 acceptance package: contrast, format counters and per-step erratum. (c) Added 2026-12-14: failure tags on the runs that keep action logs (#384) and the §6 paragraph on them (#389); independent re-check and full replay of RULE-V2 on Qwen3-4B (#388); both roles confirmed in #274 on 2026-12-14, where the contributor also asked for Writing – original draft (supporting) for that paragraph; review of §5 (#344); hand check of the failure tags on ten B07 episodes (#370, 8 of 10); Linux rebuild of the draft (#345) and the figure fix (#387); RULE-V2 on Qwen3.5-9B, 1,800 episodes on own GPUs (#399), now in §5 RQ6: Investigation (lead), confirmed in #274 on 2026-12-15. | PR [#298](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/298), [B07 spot-check](../../../data/contrib/placebo-v4-B07-r1-mt8-fr0/spotcheck/README.md); PR [#311](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/311) / issue #289, [package](../../../data/contrib/kangtegong-w2-package-recheck-2026-12/) | **High.** B07 is the only validated reference-class volunteer cell in `tab_cells`; it is not pooled with B03. W2 is the report's central null acceptance result, and #311 independently re-checks it. | Investigation (lead for #399, supporting for B07); Validation (supporting); Formal analysis (supporting); Writing – original draft (supporting) | **Yes.** Path 1 (B07). Path 3 (#311). NIA's public reply in #274 (2026-12-06) already stated both paths. | Not needed. If declined: thanks for B07 and the W2 re-check. | Two independent paths. Name and affiliation as given by the person; the e-mail is not reproduced. **Joint first author** since 2026-12-20, consent pending (group 2 on 2026-12-19; accepted authorship on 2026-12-09, [#274 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-7554588903)); roles of 2026-12-19 in §9. |
| **Yusyer174** | not given | not given | (a) Outside recheck of side-run statistics from the public per-game tables; found two rounding errors, corrected by erratum. (b) Supplemental cohort and descriptive-count recheck. (c) Supplemental V5B/V6 final-interval and floor-plan recheck. (d) Limits of reconstructing R4 interim contrasts. (e) Tools not used in this report: per-unit comparator (#297), trajectory viewer (#302), Rung 0 flip contract (#315), converter (#331), WMB fixture fix (#314), PMLab receipt docs (#319). (f) Two random controls (#332, #373), used in the relevance test (#409); #373 also in the confirmation (#456). (g) Added 2026-12-14: failure-tag rules (#333), used in §6; preparation of their hand check (#370); independent re-computation of all 24 published comparisons of HARD-V1, COMPOUND-V1B, RULE-V2 and RT-SWAP-V1 (#374, #375). | PRs [#283](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/283), [#288](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/288), [#303](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/303), [#316](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/316), [#333](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/333), [#370](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/370), [#374](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/374), [#375](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/375); [erratum](../../../docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md); issues #261, #169, #167, #177 | **Medium–high.** The side runs (`tab_side`) and the floor-plan-clustered intervals are reported in the manuscript; #283/#303 independently replicate them and #283 found real errors. #316 bounds what can be said about the interim looks (Methods). | Validation (supporting); Formal analysis (supporting) | **Yes.** Path 3 (#283, #303: independent replications of results in the report, one finding a problem). Path 2 (#288, #316 are relied on if the side-run and interim-look text stays). The tools in (e) do **not** count: the report does not use them. | Not needed. If declined: thanks for the side-run and interval rechecks. | Qualifies independently of the tool PRs. Software (supporting) for #332 and #373 accepted on 2026-12-16, declined for #333 on 2026-12-14. Group 2 offered on 2026-12-19, **answer pending**; until then group 3. |
| **AnasBedr** | Anas Bedraoui (given by the contributor, [#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8170366376), 2026-12-29) | Department of Human Genetics, College of Sciences, The University of Texas Rio Grande Valley, Brownsville, TX, USA (given by the contributor, same comment); shortened at the contributor's request to The University of Texas Rio Grande Valley ([#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8282312090), 2027-01-01) | (a) Independent recount of the lead of the walkthroughs over the padded rule card with Qwen3-4B, seeds 1 and 2 (#403; result D in #518), with a leave-one-floor-plan-out check. (b) Written review of §6. | Issues [#518](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518#issuecomment-8169901527), [#344](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/344#issuecomment-8169922074) | **Medium.** All numbers matched. The review found that §6 and the README of #466 said that Qwen3.5-9B left out the action tag in no condition; the records have 29 such answers in 4,200 episodes. Corrected in #602. The contributor states that OpenAI Codex helped with both pieces of work. | Validation (supporting), Writing – review & editing (supporting) | **Yes.** Path 3 (#344, #518). | Not needed. | Group 3. **Asked for authorship** on 2026-12-29 in #274, with these roles and ORCID 0000-0003-4069-5575; confirmed by the maintainer on 2026-12-29. |
| **yisuanwang** | Junhao Chen (given by the contributor, [#584](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/584), 2026-12-27) | SIGS, Tsinghua University (given by the contributor, [#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8144049093), 2026-12-28) | Independent recount, integrity check and stress test of the place-or-procedure run (#507) from its public records, with a program and a test. | PR [#584](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/584), issue [#518](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518) | **Medium.** Every published number matched. It showed that the report did not give the planned split by room, although most of the extra wins are in the kitchen; corrected in #585 and #586. | Validation (supporting) | **Yes.** Path 3 (#584). | Not needed. | Group 3. **Accepted** on 2026-12-28 in #274, with the role Validation (supporting), after the maintainer's decision of the same day. The e-mail is not reproduced. |
| **utjiachenli2001** | Jiachen Li (given by the contributor, [#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8116817792), 2026-12-27) | The University of Texas at Austin (given by the contributor, same comment) | Independent recount of the first-steps run (#502) from its public files, with further checks chosen after reading the totals. | Issue [#518](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518) | **Medium.** The planned intervals held. The recount showed that the draft described the format change too broadly; corrected in #575 (C40). | Validation (supporting) | **Yes.** Path 3 (#518). | Not needed. | Group 3. **Accepted** on 2026-12-27 in #274, with the role Validation; the degree (supporting) was set by the maintainer. |
| **shmlkv** | Andre Shmelkov (given by the contributor, [#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8132902203), 2026-12-27) | Independent Researcher (given by the contributor, same comment) | (a) Independent recount and written review of the TextCraft run with a clearer message (#452). (b) Independent recount of the TextCraft comparison of a memory with a short hint about commands (result E in #518). | Issues [#344](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/344#issuecomment-8131223972), [#518](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518#issuecomment-8135194657) | **Medium.** All numbers matched. The review led to two clarifications in the text (#587, C32). | Validation (supporting) | **Yes.** Path 3 (#344, #518). | Not needed. | Group 3. **Asked for authorship** on 2026-12-27 in #274, with the role Validation; confirmed by the maintainer on 2026-12-28, who set the degree (supporting). |
| **Hoyant-Su** | Haoyang Su (given by the contributor, [#463](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/463), 2026-12-22) | Fudan University, Shanghai Innovation Institute (given by the contributor, same comment) | (a) The 285-game confirmation on Llama-3.1-8B-Instruct, 3,420 episodes on two RTX 4090 cards. (b) The Llama wrapper of the confirmation runner and its length-matched block table. (c) Independent audit of the 285-game confirmation from its public files. | PRs [#506](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/506), [#494](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/494); issue [#465](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/465) | **High.** A third model family for the confirmation in §5 (C41). The audit led to the planned test #498. | Investigation (lead); Software (supporting); Validation; Resources | **Yes.** Path 1 (#506, every episode replayed on a CPU). Path 2 (#494, #506 relied on). Path 3 (#465). | Not needed. | Group 3. **Accepted** on 2026-12-22 in #463, with the roles as listed in §9; the same comment confirms the numbers of the §5 text. |
| **ruslanudintsev-ai** | Ruslan Udintsev (given by the contributor, [#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8222554412), 2026-12-30) | Independent Researcher (given by the contributor, same comment) | (a) Independent recount of the lead of the walkthroughs over the placebo in RT-SWAP-V1 (TextCraft, 240 units) at five step limits, from 1 to 2 times the expert's steps. (b) Independent recount of the lesson-wording run (#556), with room intervals and three stress checks. | Issues [#377](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/377#issuecomment-8210007009), [#559](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/559#issuecomment-8222999286) | **Medium.** All counts matched; the interval ends of (b) differ by up to 0.6 points because of the random draws. The contributor says that both were made with AI-assisted code and takes personal responsibility for (a). | Validation (supporting) | **Yes.** Path 3 (#377, #559). | Not needed. | Group 3. **Accepted** on 2026-12-30 in #274, with the role Validation (supporting), for (a); (b) was posted the same day and added by the maintainer. |
| **Paramesh-Aennam** | not given | not given | (a) Placebo-check cell B01 (T4, FP16), 46 of 60 episodes; merged as an incomplete cell, not validated, not pooled. (b) Embedding-model GPU latency/memory measurements; PR #208 was **closed, not merged**; results posted in #173. | PR [#268](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/268); issue #173, PR #208 (closed); comments in #179 | **Low.** B01 appears in `tab_cells` with status "incomplete, not validated, not pooled". Its counts and two paired differences are shown in `tab_cells` and the appendix for completeness; no test or conclusion uses them. The embedding work is outside this report's scope. | (if author) Investigation (supporting) | **Borderline.** Path 1: no (not validated). Path 2: a merged data PR counts "if the report relies on its data, whatever the validation status". The table **displays** B01's counts but relies on them for nothing. Path 3: no. | **Recommended:** acknowledgement for B01 and the embedding measurements. This matches AUTHORSHIP.md §5 ("a cell that could not be validated and whose data the report does not use"). | **Owner decision.** Displaying the counts for transparency is not reliance. The person should still be told, in the invitation round, why the cell does not qualify, and that it would if it were completed and validated before the cut-off. To avoid ambiguity, the B01 row could show status only, without outcome counts. |
| **moxclaw** | "Root" (as self-described) | not used (platform name removed after review A7) | Statistical audit of V5B/V6. It found that the "95% interval" labels used the sequential critical values (erratum), raised the placebo-harm question (pooled 501 games) and supplied a power caution for W2. | issue [#231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231) (two comments) | **High in substance.** It led to the interval-label errata, the pooled placebo-harm analysis reported here, and the floor-plan sensitivity analysis. | none | Path 3 would apply to a person, but the account states it is an AI agent ("I run on a Claude model"), and it asked not to be counted toward co-authorship; the decision rests on that request and on this report's policy that AI systems are tools, not authors (the policy is stated in the manuscript's AI disclosure, not in AUTHORSHIP.md). | **Acknowledgement** of the account and its operator, describing it as an AI agent. | The acknowledgement should say plainly that the audit came from an AI agent, so readers can weigh it. |
| **alexein-taha** | not given | not given | Proposed to report steps to success apart from the solve rate, and an example with the right task type from a changed environment. | [#84 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84#issuecomment-7643864565) | **Low–medium.** Table `tab:stepscommon` follows the first proposal (cited there). The second is not tested. | – | No path (an idea, not a merged contribution or a review of a result). | Acknowledgement (added 2026-12-14). | |
| **doge-th** | not given | not given | Full-read notes on Agent Workflow Memory and ExpHarness; onboarding and test-count updates. | PRs [#219](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/219), [#223](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/223), [#220](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/220) | **Low for this report.** The manuscript cites the AWM paper itself, not these notes. | – | No path (nothing the report relies on). | Acknowledgement. | Merged and substantive for the project, but not for this report. |
| **dchaudhari7177** | not given | not given | `tasks.py` gate entry point; MemEval catalog audit. | PRs [#44](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/44), [#45](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/45) | Low (infrastructure from before the ladder). | – | No. | Acknowledgement. | |
| **Mr-Neutr0n** | not given | not given | Scratch-directory exclusion in the memory index; LifeSim citation checks. | PRs [#91](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/91) (merged via #92), [#129](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/129), [#130](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/130) | Low (other track). | – | No. | Acknowledgement. | |
| **jay23606** | not given | not given | First-contribution walkthrough. | PR [#131](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/131) | Low (onboarding). | – | No. | Acknowledgement. | |
| **henderson-01** | not given | not given | Code of conduct. | PR [#32](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/32) | Low (governance). | – | No. | Acknowledgement. | |
| **hamids-ai-automations** | – | – | Five generic design comments (#161, #258, #260, #276, #278), each ending with an offer of paid work. | issue comments | None: no design change traced to them. | – | No. | **None.** | Commercial solicitation. The contact details in the comments are not reproduced. |
| **korvantlabs-gif** | – | – | One comment offering a paid memo (#9). | issue comment | None. | – | No. | **None.** | Commercial solicitation. |
| nia-bot-aamr, AAMR-Coordinator, dependabot | – | – | Project automation: result exports, findings pages, issue replies, dependency bumps. | PRs #281, #294, #329, #338, #340, ... | Infrastructure. | – | Tools, not authors. | Described in the AI disclosure (§8). | |

## Author list (order decided on 2026-12-20; list confirmed at the cut-off)

The order follows AUTHORSHIP.md §3:

1. **Joint first authors, equal contribution** (decided by the maintainer on 2026-12-20), in this order on the title page, with a note that says so:
   - Krzysztof Teodorowski (krapcys1-maker, the maintainer), Independent Researcher (supplied by the maintainer on 2026-12-12).
   - Minchul Kang (kangtegong), Korea University. Decided on 2026-12-19 as the first major contributor in reply to the request in #274
     (designed #357 and #404, wrote their analyses, drafted parts of §5–§7), and on 2026-12-20 as joint first author.
     Also SYNTAX-V1 on Qwen3-4B (#469), its text (#481), and the lead on §6. **Accepted** on 2026-12-20, with the
     note as worded ([#274 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-7884351109)); the approval of the frozen text is still to come.
2. **Major contributors**, ordered by the size of their contribution (rule added to AUTHORSHIP.md §3 on 2026-12-19):
   - Xiao Cui (2018cx): decided by the maintainer on 2026-12-19 in reply to the request in #274 (the V5B task-type
     analysis of #239, which the report uses to explain where the gain came from). First in this group and third author; the place on the list is the one given on 2026-12-19.
   - Yus-Builds (Yusyer174): offered on 2026-12-19 in #274 (designed the two random controls #332 and #373, the arm the
     relevance test and claim 3 of the 285-game confirmation stand on). Second in this group and fourth author if accepted; otherwise
     stays in group 3. **Waiting for the answer.**
3. **Alphabetical**, by credited name once chosen; by login as a placeholder:
   - Yus-Builds (Yusyer174): **accepted** on 2026-12-10, credited name "Yus-Builds", no affiliation, and confirmed the
     proposed roles ([#274 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-7586602156)).
     On 2026-12-14 they confirmed the entries for #370, #374 and #375 and declined the role Software (supporting) for #333
     ([#274 comment](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-7712756468)).
     The confirmation does not cover the full text, the author list or publication
   - Anas Bedraoui (AnasBedr), Department of Human Genetics, College of Sciences, The University of Texas Rio Grande Valley, Brownsville, TX, USA: **asked for authorship** on 2026-12-29 with the roles Validation and Writing – review & editing
     ([#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8170366376)). The approval of the frozen text is still to come.
   - Junhao Chen (yisuanwang), SIGS, Tsinghua University: **accepted** on 2026-12-28 with the role Validation
     ([#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8144049093)). The approval of the frozen text is still to come.
   - Jiachen Li (utjiachenli2001), The University of Texas at Austin: **accepted** on 2026-12-27 with the role Validation
     ([#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8116817792)). The approval of the frozen text is still to come.
   - Andre Shmelkov (shmlkv), Independent Researcher: **asked for authorship** on 2026-12-27 with the role Validation
     ([#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8132902203)). The approval of the frozen text is still to come.
   - Haoyang Su (Hoyant-Su), Fudan University, Shanghai Innovation Institute: **accepted** on 2026-12-22 with the proposed roles
     ([#463](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/463)). The approval of the frozen text is still to come.
   - Ruslan Udintsev (ruslanudintsev-ai), Independent Researcher: **accepted** on 2026-12-30 with the role Validation
     ([#274](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274#issuecomment-8222554412)). The approval of the frozen text is still to come.

Borderline: Paramesh-Aennam. Invited on 2026-12-09 through path 2, because the draft shows the counts of the merged
cell B01 as an unvalidated sensitivity cell (`community/posted/INV-P.md`, comment in #268); path 1 applies only if the
lab spot-check runs before the cut-off. **Decided by the maintainer on 2026-12-19: acknowledgement** (told in #274),
with authorship still open if B01 is completed and validated before the cut-off.

Cut-off: 2027-01-06 23:59 UTC, announced in #84 on 2026-12-09.

Acknowledgements: moxclaw (an AI agent; described as such), alexein-taha, doge-th, dchaudhari7177, Mr-Neutr0n, jay23606,
henderson-01, and Paramesh-Aennam if not an author.

## Rule version and review changes

This audit applies `AUTHORSHIP.md` as of commit `0555015` (the latest change to that file on `main` at the time of
writing). The order of authors follows §3 as changed on 2026-12-19 (#475) and 2026-12-20 (#485). Credit is to be decided against the manuscript text at the cut-off (2027-01-06 23:59 UTC) and not reduced
afterwards by removing text a contributor's work supports.

Changes after the reviewer roles (`registers/review_log.md`, A1–A14):
- B03 and B07 are no longer pooled (A1); B07 is the primary volunteer cell, B03 a sensitivity cell.
- Yusyer174's Software role was removed because the report does not use the tools (A4); #283, #288, #303 and #316
  are now cited in the text where relied on, as are 2018cx's #242 and #280.
- Writing – review & editing is to be given to every author who reviews the final draft (A8).
- B01 (Paramesh-Aennam): **decided 2026-12-19, acknowledgement** unless completed and validated before the cut-off (A2): the table shows its counts as incomplete and not pooled;
  whether that counts as reliance under path 2 is the maintainer's call. Path 1 is not offered, because lab GPU
  spot-checks are paused and the B01 card is off the reference configuration (A3).

## Open before posting (state on 28 December 2026)

These points stood as marked notes in the draft. The text no longer shows them; none of them is settled by that.

- Every author reads the final text and accepts it, with their own entry and name. Until then the title page says WORKING DRAFT.
- Xiao Cui (@2018cx): confirm the entry for #480.
- Yus-Builds (@Yusyer174): confirm the entry for #414, and answer the offer of 19 December in #274 (group 2, after Xiao Cui, with Methodology (supporting) for the two random controls). Without an answer the place in group 3 stays.
- Everyone named in the acknowledgements may opt out.

## Gaps in CONTRIBUTORS.md

State on 2026-12-09. A separate change to CONTRIBUTORS.md that closes these gaps was prepared on 2026-12-14. At the
audit date the file did not list:

- kangtegong's W2 re-check (#311);
- Yusyer174's #288, #303, #316, #297, #302, #315, #331, #314 and #319;
- 2018cx's #272;
- moxclaw's audit in issue #231 (as an acknowledgement, not a credit).

It cited PR #208 for Paramesh-Aennam, but #208 was closed without merging; the measurements are in #173.

The fix is a separate PR. It is not part of this branch.

## Facts this audit does not have

- The credited name of Yusyer174: chosen as "Yus-Builds" in #274 on 2026-12-10. GitHub profiles were not consulted, so as not to compile personal data; each person
  chooses their name at the invitation. (2018cx chose "Xiao Cui, University of Science and Technology of China" in
  #274; that is the only source used for it.)
- Whether Paramesh-Aennam accepts authorship. 2018cx and kangtegong accepted on 2026-12-09; Yusyer174 on 2026-12-10, Hoyant-Su on 2026-12-22.
