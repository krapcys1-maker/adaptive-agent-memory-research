# Adaptive Agent Memory Research

**Do examples from past tasks help an AI agent solve new ones?**

We test experience memory in [ALFWorld](https://github.com/alfworld/alfworld), where a language-model agent has to find, move, clean, heat or cool objects, and in TextCraft, where it has to craft items from recipes. The models are Qwen3-4B, run locally, and Claude Haiku 5.5, through its API. On the same games we compare an agent with no added examples, one given filler matched to the length of the memory block (in Qwen's tokens; in Claude Haiku's tokens the ALFWorld filler is about 14% longer), and one shown walkthroughs retrieved from earlier tasks. That lets us ask whether useful content helps beyond the extra text itself.

**Short answer so far:** yes, when the examples match the kind of task. Two walkthroughs of similar tasks raised the success rate by about 13 to 26 percentage points over neutral filler in most of our studies. One study with Qwen3-4B on fresh games showed no clear gain.

| Question | What we found |
| --- | --- |
| [Can an LLM agent learn from its own successful runs?](docs/questions/own-experience.md) | Claude Haiku 5.5 did: +17.7 and +21.3 points over placebo in two studies. |
| [Should agent memory store rules or worked examples?](docs/questions/rules-or-examples.md) | Two examples beat a short rule in both models when games were scored at step 20. |
| [Do irrelevant examples help an LLM agent?](docs/questions/irrelevant-examples.md) | Mostly not measurably, and less than relevant ones in three of four studies. |
| [Why does an agent memory benchmark need a placebo?](docs/questions/placebo-control.md) | Adding a block of filler went with changes of −10 to +13 points. |
| [What happens when an agent's memory is out of date?](docs/questions/outdated-memory.md) | A stale note hurt three models in a crafting task, even with a reminder to check it. |

[Results](#what-we-have-learned) · [Method](#how-we-work-the-ladder) · [Open problems](#open-problems) · [Get involved](#where-to-help-now)

![Three ALFWorld conditions on the same games: no memory, a token-matched placebo, and retrieved walkthroughs.](assets/promo/experiment-design.svg)

## What we have learned

Early runs showed why the controls matter. In [V3](data/lab/autolab-alfworld-ladder-r4-v3/README.md), adding filler changed how often the model returned an empty answer. Later experiments tracked action-format failures alongside task success.

| Study | Key result |
| --- | --- |
| [V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) · 201 games | Retrieved walkthroughs scored **+16.9 percentage points** against token-matched placebo. Walkthroughs from unrelated task types scored **+1.5 points** against placebo. That second contrast met the study's equivalence rule. |
| [V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) · 300 games | Full walkthroughs scored **+13.0 points** and actions alone **+13.7 points** against placebo. Abstract plans also scored **+13.0 points**, with a flagged action-format imbalance. The study compared each form with placebo. |
| [V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) · 206 games | The released memory package scored **+4.4 points** against placebo on fresh games (95% interval **−2.5 to +11.3 points**). The interval stayed inside the registered equivalence margin of 12 points in either direction. |
| [K0P](data/lab/autolab-alfworld-ladder-r4-k0p/README.md#instrument-check-cycle-1-primary-measure) · 36 games | Natural-prose filler increased the rate of non-truncated answers without a valid action tag by **0.055 per step** versus the old filler. The preregistered instrument decision was **not better**. Solve rate was descriptive. |
| [RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) · Claude Haiku 5.5 · 300 games, 20-step limit | Two retrieved walkthroughs scored **+22.3 points** and two of the model's own earlier successful runs **+21.3 points** against placebo. A short rule for the task type, derived from the same walkthroughs, scored **+6.7 points** (95% interval **−0.0 to +13.4 points**, inconclusive). The placebo alone scored **10.0 points** below no memory. |
| [RULE-V2 on Qwen3-4B](data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md) · 300 games, 20-step limit | Two expert walkthroughs scored **+15.7 points** against the short rule for the task type (adjusted 95% interval **+8.1 to +23.3 points**) and **+23.3 points** against placebo. The rule without filler scored **+7.7 points** against no memory (**+1.8 to +13.6 points**). With 50 steps the lead over the rule was not established (**+4.0 points**, **−1.7 to +9.7 points**, descriptive). Whether the model's own successful runs match the expert ones stayed **inconclusive**. Both comparisons with the rule also differ in answer format by more than the project's tolerance. |
| [SELFBANK](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) · Claude Haiku 5.5 · 300 games, 20-step limit | The model's own successful runs scored **+17.7 points** and expert walkthroughs **+14.3 points** against placebo. |
| [RT-SWAP](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) · Claude Haiku 5.5 · 240 TextCraft tasks | Retrieved solutions of similar tasks scored **+25.0 points** against placebo (registered 95% interval, clustered by target: **+12.1 to +38.1 points**). Solutions for the wrong targets scored **+2.9 points**. That met the equivalence rule when tasks are treated as independent, but not when they are clustered by target (**−11.4 to +17.1 points**, [addendum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)). |

Each row covers its own games, model and settings. V5B, V6, V6-W2 and K0P used Qwen3-4B. RULE-V2 ran on both models, with different prompts. The V5B and V6 bounds use their sequential stopping cutoffs. The [full results](#current-findings) link each comparison to its uncertainty, caveats and errata.

### What the project has built

- **An experience-memory package** that retrieves and formats earlier walkthroughs. An external CPU check reproduced the V5B retrieval and rendering certificate, including a negative control. [Package and parity certificate](tools/experience_memory/README.md) · [External check](data/contrib/2018cx-v5b-parity-recheck/README.md)
- **Recomputable result packages** with per-game tables, provenance, decisions and errata. The verifier runs on a CPU from the public files. [Reproduction guide](REPRODUCE.md) · [Research lab](docs/11-research-laboratory/README.md)
- **A volunteer replication workflow** with frozen batches, CPU action replay and lab spot-checks. The first volunteer sensitivity cell is in the results table. [Volunteer protocol](docs/research-map/VOLUNTEER_COMPUTE.md) · [Volunteer results](docs/challenges/RESULTS.md)

## How we work: the ladder

The ladder starts without memory, then adds fixed examples, random examples, random examples from the same task type, retrieval by task and finally retrieval by the agent's current state. The published memory experiments focus on **task-based retrieval**. The other rungs tell us how much value comes from selecting information well. See the [roadmap](ROADMAP.md) and [research map](docs/research-map/README.md).

We write decision rules before measuring, retain run fingerprints and keep ALFWorld's `valid_unseen` split for a final confirmation. Public packages carry the research question, per-game outputs, caveats and the decisions made from them. For what can be checked directly from those files, see [Reproduce the results](REPRODUCE.md#the-autolab-result-packages-recompute-the-published-numbers-from-the-package-alone).

## Open problems

| Question | Where to start |
| --- | --- |
| Why do retrieved walkthroughs show no clear net gain for Qwen3-4B in `pick_two` games? | Unexplained. This type is 122 of V6-W2's 206 games, which is enough to account for its smaller effect. Compare gained and lost games, then check the episode records. [Task-type note](docs/11-research-laboratory/2026-12-13-w2-task-type-mix.md) · [W2 per-game table](data/lab/autolab-alfworld-ladder-r4-v6-w2/per_unit.csv) · [process-balance erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-w2-process-balance.md) · [recheck (#289)](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/289) |
| Does retrieval beat a random walkthrough of the same kind of task? | Build the random-bank controls and keep format and token budget comparable. [Random-bank controls](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/167) |
| Can the same V6 setup work with a model from a different family? | Keep games and instrument fixed, then check whether the positive control works on the second model. [Second-model check](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/255) |
| When does an outdated memory cost more than it gives, and can a check at the moment of action prevent it? | Read the stale-notes results, then take P9 or P10 from the catalogue or help plan the ALFWorld version. [Stale notes](data/lab/stale-notes-v1/README.md) · [Plan for stale experience (#357)](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357) |
| Can the best method hold up on reserved tasks? | Simulate the decision rule and its power before the three-seed confirmation. [Confirmation design](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/276) |

[Open-problem catalogue](docs/research-map/OPEN_PROBLEMS.md) · [Technical report scope and status](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274)

## Where to help now

- **A few minutes:** read the [W2 per-game table](data/lab/autolab-alfworld-ladder-r4-v6-w2/per_unit.csv) and [its caveats](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md#caveats).
- **Laptop or browser:** open the [CPU-only Codespace](https://codespaces.new/krapcys1-maker/adaptive-agent-memory-research?quickstart=1) or follow [Start here](START_HERE.md). Run `python scripts/verify_autolab_packages.py` to recheck the published results. For a first contribution, try [the stratified development split](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/176), [subgoal grouping](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/183) or the [fresh-clone walkthrough check](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/113).
- **A GPU with about 12 GB:** ask for a [placebo-check cell](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/179); it is assigned to you at random. A cell covers 20 frozen games across three conditions and typically takes about two hours.

[Contribution guide](CONTRIBUTING.md) · [Contributors](CONTRIBUTORS.md) · [Credit and authorship](AUTHORSHIP.md) · [How to cite](CITATION.cff)

## Side studies (outside the lab pipeline)

**When memory is out of date:** in a [controlled study of stale notes](data/lab/stale-notes-v1/README.md) an outdated note lowered correct first choices in the three models of its confirmation runs, even next to a reminder to check. An instruction that named the note's weak spot repaired this in Claude Haiku and only partly or not at all in two small models. The small models tested that spot, wrote that the item was missing and in about one of five stale tasks still took the step that needs it. One synthetic task family; preprint, not peer reviewed ([doi:10.5281/zenodo.25143782](https://doi.org/10.5281/zenodo.25143782)).

See the [exploratory ALFWorld studies](docs/11-research-laboratory/side-studies-2026-11.md) and their [evidence summary](docs/11-research-laboratory/evidence-summary-2026-11.md) for early tests across models, modes and seeds. The earlier preregistered [K1 study](data/lab/aamr-k1/README.md) used BFCL tool-use tasks. [Earlier research and negative results](docs/ARCHIVE_INDEX.md) remain available in the archive.

<!-- aamr-findings:start (generated by the lab's code from the published packages in data/lab/autolab-*; manual edits here are replaced on the next update) -->
## Current findings

The latest published lab result is **[TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md)** (n = 240 units).
Its question: Does retrieved_task (two goal-similar expert TextCraft solutions inserted by the instrument, the package rule of experience_memory 0.1.0, k = 2) raise the solve rate of Claude Haiku 5.5 on COMPOUND TextCraft units (2 depth-3/4 targets at once, >= 30 distractor recipes, solved = both targets by step ceil(1.25 x the expert path)) over the token-matched placebo (lower 95% bound > 0), not being worse than none by more than 0.05, with the roles of bank and test SWAPPED against study B (targets = the former bank side, bank = solutions of the former test side), and is it the content of the retrieved solutions (retrieved_task - mismatched_target lower bound > 0, TEXTCRAFT-CONTENT-R)?

| comparison (primary) | difference | 95% interval | gains / losses | state | direction status |
|---|---|---|---|---|---|
| [`retrieved_task` − `placebo`](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | +0.250 | [+0.170, +0.330] | 74 / 14 | practical | open |
| [`mismatched_target` − `placebo`](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | +0.029 | [-0.052, +0.110] | 41 / 34 | equivalent | closed |

### Every published lab program

| program | units | primary comparison | primary measure | difference | interval (not 95% where marked: [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md)) | state | direction status | read before citing |
|---|---|---|---|---|---|---|---|---|
| [TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | 240 | `retrieved_task` − `placebo` | solve rate | +0.250 | [+0.170, +0.330] | practical | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md) |
| [TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | 240 | `mismatched_target` − `placebo` | solve rate | +0.029 | [-0.052, +0.110] | equivalent | closed | [caveats (2)](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md) |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.223 | [+0.155, +0.292] | practical | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md#caveats) |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | 300 | `retrieved_self` − `placebo` | solve rate | +0.213 | [+0.140, +0.287] | practical | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md#caveats) |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | 300 | `type_rule` − `placebo` | solve rate | +0.067 | [-0.000, +0.134] | inconclusive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md#caveats) |
| [ALFWORLD-API-HAIKU-SELFBANK-V1](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | 300 | `retrieved_self` − `placebo` | solve rate | +0.177 | [+0.111, +0.242] | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md#caveats) |
| [ALFWORLD-API-HAIKU-SELFBANK-V1](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.143 | [+0.079, +0.208] | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md#caveats) |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.140 | [+0.067, +0.213] | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md#caveats) |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | 300 | `type_only` − `placebo` | solve rate | +0.137 | [+0.068, +0.205] | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md#caveats) |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | 300 | `entity_only` − `placebo` | solve rate | +0.070 | [+0.003, +0.137] | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md#caveats) |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | 300 | `experience_memory` − `placebo` | solve rate | +0.150 | [+0.080, +0.220] | positive | open | [caveats (3)](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md#caveats) |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.133 | [+0.067, +0.199] | positive | open | [caveats (3)](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md#caveats) |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | 300 | `mismatched_type` − `placebo` | solve rate | +0.083 | [+0.017, +0.150] | positive | open | [caveats (3)](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md#caveats) |
| [TEXTCRAFT-API-HAIKU-COMPOUND-V1B](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | 300 | `experience_memory` − `placebo` | solve rate | +0.260 | [+0.187, +0.333] | practical | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md) |
| [TEXTCRAFT-API-HAIKU-COMPOUND-V1B](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | 300 | `mismatched_target` − `placebo` | solve rate | +0.060 | [-0.017, +0.137] | inconclusive | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md) |
| [TEXTCRAFT-M5-EM7](data/lab/autolab-textcraft-m5-em7/README.md) | 300 | `experience_memory` − `placebo` | solve rate | +0.100 | [+0.043, +0.157] | positive | open | [caveats (3)](data/lab/autolab-textcraft-m5-em7/README.md#caveats) |
| [TEXTCRAFT-M5-EM7](data/lab/autolab-textcraft-m5-em7/README.md) | 300 | `mismatched_target` − `placebo` | solve rate | +0.060 | [+0.005, +0.115] | positive | positive_below_sesoi | [caveats (3)](data/lab/autolab-textcraft-m5-em7/README.md#caveats) |
| [ALFWORLD-LADDER-R4-K0P](data/lab/autolab-alfworld-ladder-r4-k0p/README.md) | 36 | `placebo_v2` − `placebo` | `untagged_not_truncated` per step (instrument check) | +0.0551 | [+0.0220, +0.0890] | not_better (decision); imbalanced (criterion) | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-k0p/README.md#caveats) |
| [ALFWORLD-LADDER-R4-V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) | 206 | `experience_memory` − `placebo` | solve rate | +0.044 | [-0.025, +0.113] | equivalent | closed | [caveats (2)](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-w2-process-balance.md) |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | 300 | `retrieved_steps` − `placebo` | solve rate | +0.137 | [+0.055, +0.219] (not 95%) | positive | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v6/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md) |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | 300 | `retrieved_plan` − `placebo` | solve rate | +0.130 | [+0.060, +0.200] (not 95%) | positive | measurement_problem | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v6/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md) |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.130 | [+0.049, +0.211] (not 95%) | positive | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v6/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md) |
| [ALFWORLD-LADDER-R4-V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | 201 | `retrieved_task` − `placebo` | solve rate | +0.169 | [+0.053, +0.285] (not 95%) | positive | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v5b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md) |
| [ALFWORLD-LADDER-R4-V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | 201 | `mismatched_type` − `placebo` | solve rate | +0.015 | [-0.067, +0.097] (not 95%) | equivalent | closed | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v5b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md) |
| [ALFWORLD-LADDER-R4-V4](data/lab/autolab-alfworld-ladder-r4-v4/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.240 | [+0.177, +0.303] | practical | measurement_problem | [caveats (3)](data/lab/autolab-alfworld-ladder-r4-v4/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v4-h3-verdict.md) |
| [ALFWORLD-LADDER-R4-V3](data/lab/autolab-alfworld-ladder-r4-v3/README.md) | 100 | `retrieved_task` − `placebo` | solve rate | +0.070 | [-0.042, +0.182] | inconclusive | measurement_problem | [caveats (2)](data/lab/autolab-alfworld-ladder-r4-v3/README.md#caveats) |

### The control itself: placebo against no memory

| program | placebo − none | interval (not 95% where marked: [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md)) | state |
|---|---|---|---|
| [TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | -0.017 | [-0.099, +0.066] | equivalent |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | -0.100 | [-0.162, -0.038] | negative |
| [ALFWORLD-API-HAIKU-SELFBANK-V1](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | +0.007 | [-0.057, +0.070] | equivalent |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | -0.033 | [-0.101, +0.034] | equivalent |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | -0.030 | [-0.097, +0.037] | equivalent |
| [TEXTCRAFT-API-HAIKU-COMPOUND-V1B](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | +0.003 | [-0.071, +0.078] | equivalent |
| [TEXTCRAFT-M5-EM7](data/lab/autolab-textcraft-m5-em7/README.md) | +0.080 | [+0.024, +0.136] | positive |
| [ALFWORLD-LADDER-R4-K0P](data/lab/autolab-alfworld-ladder-r4-k0p/README.md) | -0.028 | [-0.149, +0.094] | inconclusive |
| [ALFWORLD-LADDER-R4-V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) | -0.063 | [-0.131, +0.004] | inconclusive |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | -0.057 | [-0.122, +0.009] (not 95%) | inconclusive |
| [ALFWORLD-LADDER-R4-V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | -0.060 | [-0.157, +0.037] (not 95%) | inconclusive |
| [ALFWORLD-LADDER-R4-V4](data/lab/autolab-alfworld-ladder-r4-v4/README.md) | -0.023 | [-0.071, +0.024] | equivalent |
| [ALFWORLD-LADDER-R4-V3](data/lab/autolab-alfworld-ladder-r4-v3/README.md) | +0.130 | [+0.040, +0.220] | positive |

Every number above is copied by code from the results table of the package README it links to. The primary comparisons are also cross-checked against the package's `knowledge.jsonl`, both files' SHA-256 against `PUBLISHED_FILES.json`, and the whole package against the digest the maintainer approved for publication. Each package lists its caveats and the scope of its conclusions; a result applies only to that program's tasks, model and scale. For an instrument-check program the primary row comes from the package's instrument-check table and is cross-checked against `result.instrument_check` in `knowledge.jsonl`. Recompute the numbers yourself with `python scripts/verify_autolab_packages.py`.

Related: [the preregistered placebo study K1](data/lab/aamr-k1/README.md); [the placebo check you can run on your own model](docs/challenges/placebo-check.md); [the public results table of the placebo check](docs/challenges/RESULTS.md).

<sub>Updated 2026-12-13 from `main` at 6797759.</sub>
<!-- aamr-findings:end -->

## License

Code under Apache-2.0, documentation and data under CC BY 4.0, as before (see [LICENSE](LICENSE), `LICENSES/`, [REUSE.toml](REUSE.toml) and [NOTICE](NOTICE)). Third-party code will carry its own licence and attribution. All participants are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
