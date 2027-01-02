# Who does what in preprint 1

State on 22 December 2026, after the merge of #505, the result of #507 and the review of the maintainer's sections on 22 December. Sources: the commits on this branch, the comments in #342, #274,
#344 and #345, and the registers. If a line about you is wrong, please say so in #274.

**The order of authors was decided by the maintainer on 20 December 2026:** Krzysztof Teodorowski and Minchul Kang (@kangtegong) as
joint first authors with equal contribution, then Xiao Cui (@2018cx), then Yus-Builds (@Yusyer174), whose group still depends on their answer to the offer
of 19 December. Everyone else follows AUTHORSHIP.md in alphabetical order; so far these are Anas Bedraoui (@AnasBedr), who asked for it on 29 December, Junhao Chen (@yisuanwang), who accepted on 28 December, Jiachen Li (@utjiachenli2001), who accepted on 27 December, Andre Shmelkov (@shmlkv), who asked for it on 27 December, Haoyang Su (@Hoyant-Su), who accepted on 22 December, and Ruslan Udintsev (@ruslanudintsev-ai), who accepted on 30 December. New authors can join until the cut-off. The order of names and rows in the tables below says nothing
about the order of authors. Details are in
[`authorship/contributor_audit.md`](authorship/contributor_audit.md), the rules are in [AUTHORSHIP.md](../../AUTHORSHIP.md).

## Dates

| Date | What |
|---|---|
| 23 December 2026 | Answer-format counts and control design, @kangtegong (#466, pull request #483) |
| 26 December 2026 | Changes to §6, @kangtegong (#274) |
| 31 December 2026, evening | Text freeze: writing ends. After it only corrections of errors and the entries of new authors |
| 6 January 2027, 23:59 UTC | Cut-off for contributions (#84) |
| after the cut-off | The maintainer confirms the author list, and every author approves the final text (AUTHORSHIP.md §4) |

## Layout since 22 December

The main text is short; every detail is in the appendix.

| Main text | Full text |
|---|---|
| `02_related_work` | `15_related_in_full` (Appendix P) |
| `03_questions`, `04_methods` | `12_design_in_full` (Appendix L) |
| `05_results` | `13_results_in_full` (Appendix M) |
| `07_discussion_limitations` | `14_limits_in_full` (Appendices N and O) |
| `08_reproducibility_ethics` | `16_reproducibility_in_full` (Appendix Q) |

The longer paragraphs by contributors in §5 keep their own files. `05a_hint_test` (#427) and `05b_place_tests`
(#357, #403, #404, #409, #448) by @kangtegong stand word for word in the appendix (Results in full), and the main text has a short version of each by @kangtegong (`05a_hint_test_short`, `05b_place_tests_short`); `05c_where_the_gain_sits` by @2018cx stays in the main text. Smaller edits by contributors inside the old paragraphs moved to the
appendix with those paragraphs. `06_controls_failures` stays whole, with updates by @kangtegong. New detail goes to the appendix file; the main text gets a sentence.

## Sections

- **§ numbers** follow the file names in `manuscript/sections/`, as in #274 and #344. Files 06, 07 and 08 hold two sections
  each, so the PDF numbers them differently; those numbers are in brackets.
- **Maintainer** is @krapcys1-maker, with the project's tools. The replies on pull requests come from the project's assistant, NIA (a bot).
- **Reviewed by** names the contributors who reviewed the section or a named part of it, and the maintainer where the text came from
  a contributor. The project's own review rounds are in [`registers/review_log.md`](registers/review_log.md), where H1 to H8 are
  contributor reviews.
- **State:** *done* = written, reviewed by a contributor at least in part, nothing promised is missing. *In progress* = someone is working on it.
  *Waiting* = written, but it needs a reviewer, an answer or a result. Every section can still change before the freeze.

| Section | Writes | Reviewed by | State | Due | Links |
|---|---|---|---|---|---|
| Abstract | Maintainer; sentence on #427 by @kangtegong | @2018cx (style, H1) | waiting for a full review | freeze | #344, #481 |
| §1 Introduction | Maintainer; sentence on #427 by @kangtegong | @2018cx (structure, H1), @kangtegong (reproducibility claim, H3) | waiting for a full review | freeze | #344, #481 |
| §2 Related work | Maintainer | no contributor yet | waiting for a reviewer | freeze | #344 |
| §3 Research questions | Maintainer; additions by @kangtegong | no contributor yet | waiting for a reviewer | freeze | #344, #458, #481 |
| §4 Methods | Maintainer; additions by @kangtegong | no contributor yet | waiting for a reviewer | freeze | #344, #458, #481 |
| §5 Results, RQ1 to RQ4 | Maintainer; edits to RQ1, RQ3 and the Figure 1 caption by @2018cx | @2018cx (V5B task types, Figure 1, B03; H4, #480), @kangtegong (B07, RQ4; H2, H7) | done | – | #344, #480 |
| §5 Results, RQ3: place or procedure (#504, #507) and §5, time budget: first five steps (#502) | Maintainer (the maintainer's runs of 21 and 22 December) | no contributor yet | waiting for a reviewer | freeze | #502, #504, #507 |
| §5 Results, which content: the wording of the goal (#516, #533) | Maintainer (the maintainer's run of 22 and 23 December) | no contributor yet | waiting for a reviewer | freeze | #516, #533 |
| §5 Results, RQ5 (TextCraft) and ScienceWorld | Maintainer; #427 and #459 by @kangtegong. The paragraph on the ScienceWorld pilot on Qwen3-4B (#486, @kangtegong's study) was drafted by the maintainer and checked by @kangtegong (#274) | the text on #427 and #459 by the maintainer; the rest by no contributor yet | waiting for a reviewer | freeze | #452, #462, #481, #486 |
| §5 Results, RQ6 | Maintainer; #357, #409, #403 on Qwen3.5-9B, #404 and #448 by @kangtegong | @kangtegong (H5, H6, H8); their own text by the maintainer | done | – | #344, #445, #458 |
| §5 Results, confirmation on 285 games | Maintainer | no contributor yet | waiting for a reviewer | freeze | #456 |
| §6 Control studies and failure analysis (PDF: 6, 7) | **@kangtegong leads.** Nobody else rewrites it in the meantime. The failure-tag paragraph is already theirs | @Yusyer174 (the passage on two B07 games, Y14) | done | – | #274, #389, #488, #503, #514 |
| §6, answer format | @kangtegong | Maintainer | merged | – | #466, #483, #488 |
| §7 Discussion and limitations (PDF: 8, 9, 10) | Maintainer; parts by @kangtegong; W2 paragraph by @2018cx | @2018cx | done | – | #450, #458, #480, #481 |
| §8 Reproducibility, ethics and AI disclosure (PDF: 11, 12) | Maintainer; note on #427 by @kangtegong | @kangtegong (H3; clean build on Linux) | waiting for a second clean build, taken by @jay23606 | freeze | #344, #345, #481 |
| §9 Author contributions (PDF: 13) | Maintainer | each person, their own entry | waiting, see below | 6 January | #274 |
| Appendices | Maintainer; list of records extended by @kangtegong | @kangtegong (B01 table, H3), @2018cx (B03, H4) | waiting for a full review | freeze | #344, #378, #450 |

@Yusyer174 also recomputed published numbers that §5 uses: all 24 comparisons of the Haiku programs HARD-V1, COMPOUND-V1B, RULE-V2 and RT-SWAP-V1
(#374, #375) and the step, task-type and process checks of HARD-V1 (#414).

## Results still to come

| Result | Who | State | Links |
|---|---|---|---|
| Confirmation on `valid_unseen` | Maintainer | result merged (#499); §5 text added on 2026-12-21, no human reviewer yet | #276, #477, #478, #484, #499 |
| First five steps with the walkthroughs (Qwen3-4B) | Maintainer | result merged (#502); §5 text added on 2026-12-21 (C40), no human reviewer yet | #502 |
| Place or procedure (gpt-6-luna, `valid_unseen`) | Maintainer | result merged (#507); §5 RQ3 text added on 2026-12-22 (C39), no human reviewer yet | #504, #507 |
| The wording of the goal (both Qwen models) | Maintainer | result merged (#533); §5 text added on 2026-12-24 (C42), no human reviewer yet | #516, #533 |
| Notes that go out of date (Qwen3-4B: first place visited, whole games, order of the notes, deleting old notes) | Maintainer | results merged; Appendix C text added on 2026-12-24 (C43), no human reviewer yet | #536, #545, #547, #549 |
| The wording of a short note (failure notes, both Qwen models; words of a lesson, Qwen3-4B) | Maintainer | results in #556 and #557; §5 and Appendix M text added on 2026-12-25 (C44, C45), no human reviewer yet | #531, #550, #556, #557 |
| A lesson without its story (Qwen3-4B) | Maintainer | result in #564; §5 and Appendix M text added on 2026-12-26 (C46), no human reviewer yet | #555, #564 |
| A lesson where it does not fit (Qwen3-4B) | Maintainer | result in #570; §5 and Appendix M text added on 2026-12-27 (C47), no human reviewer yet | #560, #561, #570 |
| Older runs on tool-use tasks, among them the placebo run K1 | Maintainer | named in Appendix H and in the limits since 2026-12-25, no human reviewer yet | `data/lab/aamr-k1/` |
| Confirmation on the 285 games with Llama-3.1-8B-Instruct | @Hoyant-Su (run), maintainer (§5 text) | result merged (#506); §5 text added on 2026-12-22 (C41); the contributor checked the text and confirmed the §9 entry on 2026-12-22 | #463, #494, #506 |
| Answer format in the Qwen runs | @kangtegong | counts and replay merged (#483); the repair pilot (#496) is in §6; the run that tests the mechanism follows after the text freeze (#466) | #466, #483, #496 |

## Registers

| File | Writes | Reviewed by | State |
|---|---|---|---|
| [`claims_evidence.md`](registers/claims_evidence.md) | Maintainer; @kangtegong for the studies they wrote up | Maintainer (#450, #458, #481) | done up to C41; C30 narrowed on 20 December |
| [`literature_review.md`](registers/literature_review.md) | Maintainer | no contributor yet | done: 103 sources, all cited |
| [`missing_experiments.md`](registers/missing_experiments.md) | Maintainer; @kangtegong for the studies they wrote up | Maintainer (#450, #481) | done; next change with the next result |
| [`review_log.md`](registers/review_log.md) | Maintainer; @kangtegong for Y48 and their studies | reviewers, for their own rows | done up to Y55; grows with each review |
| [`readiness_checklist.md`](registers/readiness_checklist.md) | Maintainer; @kangtegong for the studies they wrote up | – | in progress until posting |
| [`contributor_audit.md`](authorship/contributor_audit.md) | Maintainer | each person, their own entry | waiting, see below |

## Waiting for an answer

| Who | What | Where |
|---|---|---|
| Maintainer | The final author list, after the cut-off (the order is decided) | #274 |
| @Yusyer174 | The offer of 19 December (major contributors, Methodology), and the §9 entry for #414 | #274 |
| @jay23606 | The second build from a clean clone | #345 |
| Everyone on the list | Reading the frozen text and approving it | #342 |

## Free to take

§2, §3, §4, the confirmation on 285 games, the TextCraft part of §5 and the two maintainer runs of 21 and 22 December (first five steps, place or procedure) have no contributor review yet. To take one, write "I take
section N" in #344. Text changes go as pull requests to the branch `claude/preprint-1-58b4b6`, not to `main`.

Commits by `irvingcui` on this branch come from the GitHub account @2018cx, commits by `Minchul Kang` from @kangtegong.
