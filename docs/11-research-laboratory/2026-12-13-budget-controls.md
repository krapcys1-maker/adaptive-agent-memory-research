# Do retrieved examples help agents finish earlier?

**13 December 2026 · secondary analysis of published trajectories · CPU only**

On the 300 RULE-V2 games, expert walkthroughs led a short rule without filler by 40 Qwen wins at step 20 and two at step 50. On the 240 RT-SWAP tasks, the expert lead over filler fell from 60 wins to 11. Extra time closes much of the observed gap. These comparisons rescore the same trajectories. They cannot tell us how an agent would plan if told it had a different budget.

Run `python scripts/audit_budget_controls.py` from the repository root for counts, paired transitions, floor-clustered intervals and first-input token differences. Use `--svg` for the plot. The [script](../../scripts/audit_budget_controls.py) checks complete panels, endpoint flags, horizon censoring, budget rounding and cross-study overlap. Run `python -m pytest -q tests/test_audit_budget_controls.py` for independent count identities and malformed-input tests.

## RULE-V2 on ALFWorld

[Haiku table](../../data/lab/autolab-alfworld-api-haiku-rule-v2/per_unit.csv) · [Qwen records](../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl) · [Step analysis discussion](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/356)

![Cumulative success by step for six arms on Haiku and Qwen. The vertical line marks step 20.](2026-12-13-rule-v2.svg)

Each cell gives wins by **20 → 50 steps** out of 300. The original decision endpoint stays at 20. Prompts and generation settings differ across models.

| Arm | Haiku 5.5 | Qwen3-4B |
|---|---:|---:|
| No memory | 201 → 255 | 79 → 154 |
| Placebo | 171 → 238 | 72 → 151 |
| Expert | 238 → 273 | 142 → 187 |
| Own successes | 235 → 273 | 126 → 168 |
| Rule with filler | 191 → 251 | 95 → 175 |
| Bare rule | 201 → 257 | 102 → 185 |

Within each game subtract the expert-minus-bare gap at 50 from that at 20. The average narrowing in percentage points was **7.0 [2.5, 11.5]** on Haiku and **12.7 [6.6, 18.8]** on Qwen (94 floor plans). Two similar final counts can hide different successes. This analysis does not establish equivalence or isolate the effect of filler.

Following the suggestion in [#84](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84), we separate solve rates from mean steps among successes by step 20. The common set requires success by 20 in all four arms below. This selects easier games and conditions on outcomes.

| Haiku arm | Wins by 20 | Mean on own wins | Mean on 137 common wins |
|---|---:|---:|---:|
| No memory | 201 | 10.24 | 9.65 |
| Placebo | 171 | 9.85 | 9.51 |
| Expert | 238 | 8.59 | 8.08 |
| Own successes | 235 | 8.64 | 7.97 |

Of 56 games solved only by the expert arm in the pair with no memory at step 20, no memory caught up on 33 and missed 23 through step 50. In the reverse direction, the expert arm caught up on 10 of 19. Of all 99 no-memory misses at 20, 54 later succeeded and 45 ran to the limit without success. Zero failures stopped early. These records cannot diagnose loops or differences in plan quality.

## TextCraft with bank and test roles swapped

[RT-SWAP table](../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/per_unit.csv). For each task round the multiplier times expert path length **up** before scoring. A blank first-win step means failure through the recorded horizon. Count both targets completed, out of 240.

| Arm | 1× | 1.25× | 1.5× | 1.75× | 2× |
|---|---:|---:|---:|---:|---:|
| Expert | 49 | 190 | 223 | 234 | 238 |
| Placebo | 19 | 130 | 181 | 212 | 227 |
| No memory | 13 | 134 | 196 | 221 | 232 |
| Other targets | 25 | 137 | 202 | 220 | 230 |

At 1.25×, 74 tasks were expert-only and 14 placebo-only in that pair. By 2×, placebo caught up on 66 of 74 and expert caught up on all 14. Both arms approach the ceiling. The endpoint gap also includes tasks missed by both arms at 1.25×. Target reuse matters for uncertainty. The original table alone lacks target IDs. The [draft now supplies an anonymous mapping](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/69257452a5a3d6a3745a9d7406927a6b65ca086f/paper/preprint-1/data/textcraft_unit_targets.csv) and [clustered estimates](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/69257452a5a3d6a3745a9d7406927a6b65ca086f/paper/preprint-1/manuscript/generated/tab_cluster.tex). At 1.25× the expert advantage over placebo is +25.0 points [12.1, 38.1]. Other targets versus placebo gave +2.9 [−11.4, 17.1], outside the equivalence margin at the upper end. Excluding the 16 units with a target solution inside a shown example gives +23.2 [11.0, 35.1] for expert versus placebo. This remains positive but the lower bound falls below 12 points. The other deadlines above remain descriptive.

## Why keep both baselines?

In four Haiku series the heating subset had fewer wins with filler than with no memory by step 20. This subset was inspected after seeing results.

| Series | Heating games | Placebo | None | Expert |
|---|---:|---:|---:|---:|
| [HARD](../../data/lab/autolab-alfworld-api-haiku-hard-v1/per_unit.csv) | 49 | 8 | 17 | 20 |
| [SELFBANK](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/per_unit.csv) | 49 | 4 | 17 | 24 |
| [RULE-V2](../../data/lab/autolab-alfworld-api-haiku-rule-v2/per_unit.csv) | 49 | 11 | 20 | 24 |
| [REP](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/per_unit.csv) | 50 | 9 | 23 | 19 |

Average each paired contrast over the three repeats of a game, then give every unique game equal weight, including REP's disjoint games. Differences below are percentage points with descriptive 95% normal intervals.

| Games | Placebo − none | Expert − placebo | Expert − none |
|---|---:|---:|---:|
| Heating, 99 games on 26 floors | −24.6 [−34.5, −14.7] | +25.3 [12.8, 37.7] | +0.7 [−10.3, 11.7] |
| Other types, 501 games on 105 floors | +0.4 [−2.9, 3.7] | +13.4 [9.6, 17.2] | +13.8 [10.1, 17.5] |

For both ALFWorld analyses let `s_g` sum the centered game differences on floor g. The standard error is `sqrt(G / (G - 1) * sum(s_g²)) / N` for G floors and N games. Use ±1.96 standard errors. Floors may recur across groups. These intervals omit selection, multiplicity and model-run uncertainty. They do not test a between-group interaction.

Matching depends on the tokenizer. In RULE-V2 the mean first input grew by 1,200.4 API tokens for placebo and 1,049.0 for expert relative to no memory. In RT-SWAP the increases were 831.9 and 808.2. The difference could matter. Its causal contribution is unknown.

## What to test next

A targeted OpenAlex search on 13 December 2026 combined ALFWorld with step budget, procedural memory and placebo. The following papers motivate tests. Their success rates use different agents and protocols.

1. **Control the control.** [Li](https://arxiv.org/abs/2610.27714) varies warmup pools and uses irrelevant filler in a driving environment. On fresh floor plans, predefine heating versus the other types and vary the filler draw and bank independently. Include no memory and match the actual model's input length. Estimate the paired interaction before interpreting individual types.
2. **Measure time and compute separately.** [SPEM](https://arxiv.org/abs/2610.26995) evaluates skill composition with token and runtime costs. Fix the primary step limit before running. Report full success curves, capped time to success including failures, model tokens and environment steps. Check whether Qwen's late catch-up with the bare rule survives across seeds.
3. **Test applicability.** [MetaDecomp](https://arxiv.org/abs/2611.33822) adapts plans to feedback and [B-MEM](https://arxiv.org/abs/2612.16400) assesses skills against current beliefs. Compare the same example intact, with completed steps removed, and with an equally short random deletion. Hold the retrieval pool fixed and include a same-type example that conflicts with the current state, as suggested in [#84](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84). Count the first infeasible action as well as success. Coordinate with [#275](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/275) and [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357).

These are designs for discussion. No new model runs were made.
