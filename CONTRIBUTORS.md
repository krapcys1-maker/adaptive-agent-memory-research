# Contributors

This record covers everyone who has contributed to the project other than the maintainer, grouped by their roles
in the [CRediT](https://credit.niso.org/) taxonomy. [AUTHORSHIP.md](AUTHORSHIP.md) defines report co-authorship
separately, with each report's cut-off announced in
[#84](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84).

Entries link to public records of the work, such as a merged pull request, a validation record, or a contributed
result documented in an issue. Submitted experimental work is identified by its current status. If you are missing
or want to be credited under another name, open an issue.

## Investigation

| Contributor | Contribution |
|---|---|
| [@2018cx](https://github.com/2018cx) | Placebo-check cell `placebo-v4-B03-r1-mt0-fr0`, run on an A100 and merged in [#243](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/243). It passed the lab's code checks and the CPU replay of all 60 action sequences. It is a sensitivity cell: its vLLM version (0.20.0) differs from the reference, and its game text (`put … in/on …`) matches the older game archive. Its TextWorld version (1.6.2) also differs; that is recorded but does not decide the class. Its lab spot-check passed on 2026-11-24 ([report](data/contrib/placebo-v4-B03-r1-mt0-fr0/spotcheck/README.md)). |
| [Minchul Kang (@kangtegong)](https://github.com/kangtegong) | Ran placebo-check reference cell `placebo-v4-B07-r1-mt8-fr0` on an RTX 3090 and submitted all 60 episodes in [#298](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/298). The cell passed the lab's code checks, CPU replay and [GPU spot-check](data/contrib/placebo-v4-B07-r1-mt8-fr0/spotcheck/README.md). |
| [@Paramesh-Aennam](https://github.com/Paramesh-Aennam) | Measured GPU latency and peak allocated memory for four embedding models on an RTX 3060 ([#173](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/173#issuecomment-6919233112), [#208](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/208)). Submitted an incomplete B01 placebo-check run with 46 of 60 episodes finished ([#268](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/268), merged as an incomplete cell: kept on the record, not validated or pooled). |

## Formal analysis

| Contributor | Contribution |
|---|---|
| [@2018cx](https://github.com/2018cx) | Analyses of the V5B result: per-task outcomes ([#239](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/239)), action-format counter coverage ([#240](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/240)), scoring after mixed retry exhaustion ([#241](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/241)) and placebo versus no-memory outcomes by task ([#242](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/242)). |
| [Minchul Kang (@kangtegong)](https://github.com/kangtegong) | Failure tags on the report's runs that keep action logs: RULE-V2 on Qwen3-4B and the cells B03 and B07 ([#384](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/384)). Check of the heating comparison against both baselines across four Haiku series ([#391](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/391)). |

## Validation

| Contributor | Contribution |
|---|---|
| [@2018cx](https://github.com/2018cx) | Independent CPU re-check of the V5B retrieval and rendering parity certificate, including input SHA-256 verification and a negative control ([#277](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/277), [reproduction and logs](data/contrib/2018cx-v5b-parity-recheck/README.md)). |
| [Minchul Kang (@kangtegong)](https://github.com/kangtegong) | Independent CPU re-checks of the W2 acceptance package, including a per-step artefact added to the erratum ([#311](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/311)), and of RULE-V2 on Qwen3-4B, with a replay of all 2,244 episodes and a disk-use defect in the published replay script ([#388](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/388)). |
| [@Yusyer174](https://github.com/Yusyer174) | Partial outside recheck of the November 2026 side-run statistics from the public per-game tables, in separate code, towards [#261](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/261) ([#283](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/283), merged). It found two rounding errors in the V6 addendum, corrected in an [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md). |

## Software

| Contributor | Contribution |
|---|---|
| [@dchaudhari7177](https://github.com/dchaudhari7177) | Added the cross-platform `tasks.py` entry point for local verification gates ([#44](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/44)). |
| [Minchul Kang (@kangtegong)](https://github.com/kangtegong) | Masked and stale walkthrough arms for the stale-experience test, with their runner, CPU tests and place table ([#390](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/390), plan in [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357)). |
| [@Mr-Neutr0n](https://github.com/Mr-Neutr0n) | Added the top-level scratch directory exclusion and its regression test to the project-memory index ([#91](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/91), merged through [#92](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/92)). |

## Writing – original draft

| Contributor | Contribution |
|---|---|
| [Minchul Kang (@kangtegong)](https://github.com/kangtegong) | The failure-tag paragraph in §6 of the first preprint draft ([#389](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/389)). |

## Writing – review & editing

| Contributor | Contribution |
|---|---|
| [@dchaudhari7177](https://github.com/dchaudhari7177) | Audited the MemEval repository and corrected its research catalog classification ([#45](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/45)). |
| [@doge-th](https://github.com/doge-th) | Contributed full-read notes on Agent Workflow Memory ([#219](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/219)) and ExpHarness ([#223](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/223)), and updated onboarding and test counts ([#220](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/220)). |
| [@henderson-01](https://github.com/henderson-01) | Added the code of conduct and linked it from the contribution guide ([#32](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/32)). |
| [@jay23606](https://github.com/jay23606) | Added and tested the first-contribution walkthrough ([#131](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/131)). |
| [Minchul Kang (@kangtegong)](https://github.com/kangtegong) | Review of §5 of the first preprint draft ([#344](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/344#issuecomment-7677000637)). Fixed the clipped y-axis label of `fig_types` and pinned the figure build ([#387](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/387)). |
| [@Mr-Neutr0n](https://github.com/Mr-Neutr0n) | Checked LifeSim design digest citations, resolving two discrepancies and reviewing four additional references ([#129](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/129), [#130](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/130)). |
