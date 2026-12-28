# Preprint 1 (draft, not for distribution)

**Status: draft, unpublished.** The order of authors was decided on 2026-12-20; the list stays open until the cut-off. No number waits for a public package any more; only consents of authors are marked PENDING.

Draft title: *Do Retrieved Walkthroughs Beat Length-Matched Filler? Placebo-controlled experiments with experience
memory in ALFWorld and TextCraft*

| Path | Contents |
|---|---|
| `manuscript/` | LaTeX sources (`main.tex`, `sections/`, `references.bib`), plus the generated tables and figures |
| `scripts/programs.py` | Inventory of the programs, side runs, volunteer cells and repeat runs used in the paper |
| `scripts/build_evidence.py` | Recomputes every number, table and figure from `data/lab/` and `data/contrib/` |
| `scripts/textcraft_cluster.py` | Registered bootstrap clustered by target for the two compound TextCraft programs |
| `scripts/double_placement.py` | Appendix B2 without the games whose target object starts in two places; also rebuilds the list of these games |
| `scripts/hint_split.py` | Exploratory split of the two Qwen repeats of RULE-V2, and the table that compares them |
| `scripts/place_tests.py` | The place test of #357 and the random-walkthrough test of #409 on both Qwen models, and their two tables |
| `scripts/seed_places.py` | Two more seeds of RULE-V2 on both Qwen models (#403), the 54 games with the place hidden (#448) and the card with one sentence about usual places on both Qwen models (#404) |
| `data/` | Anonymised unit-to-target map of those programs, two lists of those games (Appendix B2; all ALFWorld programs), the answer-format counts of the confirmation, and the two files that stand in for the Minecraft recipes in SYNTAX-V1, with descriptions |
| `scripts/confirm_games.py` | The confirmation on 285 games that no earlier study had played, both Qwen models (#456), and three of its tables |
| `scripts/confirm_format.py` | Answers without an action tag in that confirmation, and their table; `--records` makes the data file again from the full records |
| `scripts/repeat_intervals.py` | The laboratory's process-criterion intervals, all intervals of EM7 and the three of K1, computed again from public files |
| `scripts/other_tasks.py` | TextCraft with a clearer message (#452), one sentence against remembered wins (#427) and ScienceWorld (#462) |
| `scripts/textcraft_syntax.py` | The registered intervals and answer of #427 on Qwen3-4B (#469) and the Qwen3.5-9B tune run (#459), with the runner's own `decide` code, checked against `other_tasks.py`; `--recipes` makes its two data files again |
| `scripts/section6.py` | Section 6: answer format, wasted steps and copied commands in the Qwen runs (#466, #483) and the failure tags of the five other RULE-V2 runs (#487), checked against the two packages' output |
| `scripts/readable.py` | The example of the memory blocks, the share of games won, the design figure and the main-result figure |
| `scripts/check_manuscript.py` | Static checks on the sources |
| `derived/` | `evidence.json` (all estimates) and `CHECKS.md` (cross-checks against the lab's result objects) |
| `registers/claims_evidence.md` | Each claim, its evidence and its status, and the claims not made |
| `registers/literature_review.md` | Literature review and novelty assessment |
| `registers/review_log.md` | Objections from the six reviewer roles, with responses and status |
| `registers/missing_experiments.md` | Missing experiments, with priority, cost and value |
| `registers/readiness_checklist.md` | What is still needed before posting |
| `WHO-DOES-WHAT.md` | Who writes and reviews each section and register, with state and dates |
| `authorship/contributor_audit.md` | Contributor audit, the order of authors and the open consents |
| `community/` | Final texts of the #274 update, the #84 cut-off notice (cut-off 2027-01-06 23:59 UTC) and the invitations, to be posted by the maintainer's bot |
| `REPRODUCE.md` | How to rebuild everything |

The history of this draft is the git history of branch `claude/preprint-1-58b4b6`.
