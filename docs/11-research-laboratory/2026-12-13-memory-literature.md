# Which memory changes the next decision?

**Research review and study proposal · 13 December 2026**

Our immediate question is whether an agent can tell, **before the first action**, when a full example earns its additional cost over a short rule. The public record gives a reason to test this in two stages. First establish how much room any selector has. Then test whether a cheap, observable signal identifies the cases where the choice matters. The [deadline analysis](2026-12-13-budget-controls.md) is descriptive.

## A counterexample on three games

Run `python scripts/audit_selection_bounds.py` from the repository root. It joins the [published goals](../../tools/alfworld_ladder/v6/data/unit_goals.json) with [Haiku](../../data/lab/autolab-alfworld-api-haiku-rule-v2/per_unit.csv) and [Qwen](../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl) RULE-V2 outcomes using the complete game path.

All three games ask **“put a hot cup in cabinet”**. Cells show first win step for expert examples / bare rule. A dash means no recorded win through 50.

| Floor plan | Haiku | Qwen |
|---|---:|---:|
| 18 | 29 / 11 | 9 / — |
| 25 | 9 / 29 | — / 11 |
| 27 | 8 / 36 | 7 / — |

At step 20, a single choice based only on this goal text misses an observed win on at least one of the three games for each model. Even the preferred choice by floor differs across models. A lucky draw, a layout difference or a prompt effect could produce these observations. They do not prove that the correct action is determined by the floor or that a selector would work on another run.

## How much room is there?

Given a grouping, choose the arm with more wins in **that same group's observed outcomes**. The resulting count is the best hindsight score possible for a deterministic choice fixed within each group. Ties use the bare rule. The last column credits a win whenever either trajectory won. Every column uses the same 300 games.

| Model, step | Expert only | Bare only | Both | Neither | Best constant | By type | By literal goal | Per game |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Haiku, 20 | 56 | 19 | 182 | 43 | 238 | 238 | 255 | 257 |
| Haiku, 50 | 28 | 12 | 245 | 15 | 273 | 275 | 284 | 285 |
| Qwen, 20 | 64 | 24 | 78 | 134 | 142 | 145 | 164 | 166 |
| Qwen, 50 | 41 | 39 | 146 | 74 | 187 | 201 | 222 | 226 |

For a group with *a* expert-only and *b* rule-only wins, any fixed choice misses at least min(*a*, *b*) of the wins available from either arm. The [script](../../scripts/audit_selection_bounds.py) sums those minima. There are six types but 232 distinct goal strings, so memorising the outcomes by goal is especially optimistic. The rows are upper bounds for the observed sample only. The analysis used outcomes to choose the example and grouping, and reused both models' games.

**Implication.** At 20 steps even perfect hindsight by type improves on always showing examples by at most 0 games on Haiku and 3 on Qwen. At 50 on Qwen, two similar totals conceal 80 discordant games. A type-only selector has at most 14 extra wins there. The more promising question is whether progress information adds value beyond a constant, a type rule and a cheap length policy.

## Search and evidence quality

[Replay script](../../scripts/openalex_memory_review.py) · [Frozen discovery index](2026-12-13-openalex-index.csv) · [Earlier AAMR map](../research-map/README.md)

```sh
python scripts/openalex_memory_review.py --output openalex-new.csv
```

OpenAlex search, 2022-01-01 through 2026-12-13. Each of 24 queries takes at most 30 records in relevance order. The exact query text is in the script. It reads an optional OpenAlex credential from the environment. The snapshot contains 685 query hits, 585 distinct DOI or work identifiers, 579 normalised titles and 74 identifiers appearing in multiple lists. Of the 585 records, 516 are dated 2026. A later replay may rank papers differently. The file stores identifiers, title, date and query ranks only.

This is a targeted scan. The index includes unrelated hits, datasets and different versions. It is not a set of 585 reviewed papers. We prioritised the same environments, direct controls, budget manipulations, negative findings and methods that distinguish retrieval from use. The [quantitative review](2026-12-13-memory-source-checks.md) checks the relevant full-text sections of all 22 selected papers, including the three ACL Anthology papers, and recounts a released MERIT replay from individual log rows. We added direct lookups for B-MEM, MemCryst and SkillRSI and the public workshop preprint. The ranking missed some of these, so absence from the index cannot support priority claims.

### Retrieval and action

| Source | Relevant design or observation | What AAMR can check |
|---|---|---|
| [Procedural retrieval benchmark](https://arxiv.org/abs/2511.21730) | Separates retrieval on familiar and unfamiliar language from downstream ALFWorld execution. | Rename entities while preserving the procedure. Score retrieval and execution separately. |
| [AdaMEM](https://arxiv.org/abs/2606.05684) | Changes which experience is used during execution. | In [#205](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/205), hold the number of refreshes fixed and compare with random refreshes. |
| [MemCredit](https://arxiv.org/abs/2611.15600) | Uses controlled changes to the memory set to estimate conditional utility. The paper reports 86.57% ALFWorld success at 50 steps with a 500-token history budget. | Compare the gain from selection against the same candidate pool, with equal helper calls. This score cannot be compared directly to RULE-V2. |
| [MetaDecomp](https://arxiv.org/abs/2611.33822) | Updates a decomposition as steps become complete. | Remove an already completed step versus an equally long random deletion. |
| [B-MEM](https://arxiv.org/abs/2612.16400) | Checks a procedure against beliefs about the current state. | Keep one example constant and change one observed precondition. Score the next action. |
| [BeliefMem](https://arxiv.org/abs/2605.05583) | Retains alternative hypotheses with confidence updates. | Compare a hard rejection with withholding advice when evidence conflicts. |
| [EffectMem](https://aclanthology.org/2026.findings-emnlp.859/) | Uses applicability conditions and guards informed by failures. | Compare a fixed precondition check against a learned guard. Keep failure examples available to both. |

### Controls, compression and budgets

| Source | Relevant design or observation | What AAMR can check |
|---|---|---|
| [Driving with resampled pools](https://arxiv.org/abs/2610.27714) | On a different driving task, retrieval did not consistently outperform matched filler across independently drawn experience pools. | Resample banks and fillers independently. Keep the interaction with task type prespecified. |
| [SkillRSI](https://arxiv.org/abs/2612.07398) | A compiled procedure is one component of the full system. A structured placebo also changes performance. | Compare procedure alone, rules alone and both against a raw example. |
| [MemCryst](https://arxiv.org/abs/2610.32295) | Studies serving memory records and skills together, including random-record controls. | Match record type as well as native input tokens. |
| [Memp](https://aclanthology.org/2026.findings-acl.866/) | Retains detailed steps and higher abstractions. | Preserve source identity across compression conditions. |
| [From Trajectories to Workflows](https://aclanthology.org/2026.realm-1.78/) | The mean of 12 MemP/TaskWF stored-token ratios is 3.53. The ratio of sums is 2.48. Results vary on difficult tasks. | Count total prompt and serving costs, including writing the workflow. |
| [SPEM](https://arxiv.org/abs/2610.26995) | Combines individual skills with structured compositions and reports runtime and token use. | Charge helper operations to a shared resource budget. |
| [Selection versus extraction](https://arxiv.org/abs/2609.34227) | In conversational recall, reranking mattered most under a tight item limit. | Cross the context limit with the action limit. These constrain different decisions. |
| [Value of memory](https://arxiv.org/abs/2610.31303) | Distinguishes recoverable decision value from what a particular reader can exploit. | Score a deterministic reader and the model on the same permitted facts. This is a conceptual comparison. |

### Stale information and growing stores

| Source | Relevant design or observation | What AAMR can check |
|---|---|---|
| [LongMemEval](https://arxiv.org/abs/2410.10813) | Tests temporal reasoning, updates and abstention in dialogue. | Include trials where an old note remains valid. |
| [STALE](https://arxiv.org/abs/2605.06527) | Separates resolving state changes, resisting a false premise and using updates implicitly. | Ask for the action without telling the agent that a change occurred. |
| [Stale, Misattributed, or Late](https://arxiv.org/abs/2610.10265) | Identifies obsolete or misattributed evidence in the prompt before generation. | Record which facts were actually served and their scope. |
| [Provenance sensitivity](https://arxiv.org/abs/2607.20827) | Changes the source of a proposition while holding wording and position fixed. | Counterbalance source, position and wording independently of truth. |
| [Cost-aware tool-use evaluation](https://arxiv.org/abs/2609.05441) | Varies whether tasks require remembered information and whether that information was updated. | Include no-need and memory-essential tasks. Report unnecessary interventions. |
| [Evo-Memory](https://arxiv.org/abs/2511.20857) | Reuses experience across a stream of tasks. | Freeze stream order and rerun with a second order before attributing gains to the writer. |
| [Teodorowski, stale notes](https://doi.org/10.5281/zenodo.25143782) | A project preprint in one synthetic task family. Agents sometimes acknowledged an unavailable item and then chose the route requiring it. | Track observation, acknowledgement and action separately. This does not establish a mechanism in ALFWorld. |

## Study card for a fresh test

This proposal adapts the small-example strategy in [Levent Alpöge's personal account](https://alpo.ge/remark.pdf). The experimental controls and decision thresholds below are our proposal. **No registration, resource allocation or fresh run has taken place.**

- **Decision.** At a fixed observation point, offer a retrieved example or default to a bare rule. A signal based on the goal alone cannot distinguish the cup examples above. The missing information may be which step is already complete or which precondition conflicts with the observation.
- **A and B.** A checks observable prerequisites. B deletes completed steps from a fixed retrieved example. Test neither, A alone, B alone and A+B, with the same candidate bank. Include always-bare, always-expert, matched random deletion and the cheapest length-only selector. For the distinct filler question keep both no-memory and native-token-matched filler.
- **Small calibration.** Plant a pair differing only in whether the agent already holds the cup. A procedure that repeats pickup should be shortened in the second case. If the inventory is hidden, abstain. A permutation of unseen future actions or outcomes must never change the choice. Break the mapping deliberately and require the check to fail.
- **Exposure and cost.** Use new families and unexposed floor plans for the next development test. Reserve the sealed split. Freeze retrieval candidates, model version, seeds, wrappers, helper access, exclusions and stopping rule. Charge every extra observation, including failures. Match available action limits and record native tokens, latency and actual steps. Give the same facts to a deterministic reader.
- **Proposed endpoint.** At step 20 use the paired solve-rate change versus always-expert. Count rescues and displaced wins separately on all eligible games. Report the 50-step curve as secondary. Estimate uncertainty by floor with bank and seed sensitivity. Treat type interactions as exploratory unless separately powered.
- **Decision rule to debate before scoring.** A possible target is at least three extra solves per 100 games with at most two lost wins per 100. Before registration simulate paired nulls, shared floors and several effect sizes. If the available pool cannot distinguish these limits, stop at feasibility. If a probe costs c in solve-equivalent units per game, require rescue rate minus lost-win rate to exceed c. On equal performance and cost favour the simpler method.
- **Failure conditions.** Abandon the mechanism claim if a shortcut explains the gain, if outcome fields leak, if a matched random deletion works equally well under a predeclared equivalence margin or if the agent ignores the advice. Save all attempted variants. A second analyst should count the decisive events blind to the proposed result.

Start with [#376](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/376) and [#377](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/377). Discuss a state-based follow-up under [#275](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/275) and a changed-world control under [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357).
