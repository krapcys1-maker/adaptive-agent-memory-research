# Proposed Rung 0 flip annotation for AAMR #169

Status: local proposal tested on synthetic inputs. The outstanding acceptance criterion in #169 remains open. This CPU tool does not run ALFWorld. It adds annotations to an already paired comparison. It preserves the meanings of #297's gain, loss, both solved and both unsolved labels; the existing comparator and viewer remain untouched.

## Input v1

The JSON fixture is the full worked example. Its keys and pins have these roles:

| Field | Contract |
| --- | --- |
| `schema` | `aamr.rung0-flips.v1` |
| `cohort` | Stable ID, `valid_seen` split, and the complete nonempty roster of full game IDs. IDs are case sensitive, nonempty and contain no whitespace. |
| `configuration` | Model and exact revision, runtime identifier with version, scope of seed control, digest of the pinned protocol file, and a nonempty settings object. The configuration SHA-256 hashes ASCII JSON with sorted keys and compact separators. Archive the pinned protocol and settings separately for review. |
| `repeats` | Exactly three planned repetitions, each with a unique repeat ID, distinct nonnegative integer seed, cohort/configuration pins and an execution block ID. Allocation blocks that group games on one host are a separate part of the protocol. Here the execution-block ID identifies the scheduled repetition batch. |
| `independence_documented`, `independence_ref` | Boolean and reference to the predeclared design. A true flag, a nonblank design reference and distinct execution block IDs are necessary to issue a compatibility annotation. The CLI checks these declarations. Statistical independence and truthful provenance require external review. |
| `attempts` | One row per unit, repeat and attempt number. The sequence starts at one, is contiguous and can continue only after an infrastructure error. `completed` requires binary `solved` 0 or 1. `missing` and `infrastructure_error` require null and a nonblank `reason` describing the missingness or failure. An absent row contributes no observation. A valid task failure is a completed 0 and is final. A retried infrastructure failure can yield at most one observation; store its earlier attempts and why they failed. |
| `comparison` | Cohort ID, baseline configuration digest matching Rung 0, a `baseline_run_id`, a distinct `candidate_run_id`, candidate configuration digest and per-unit pairs `[baseline, candidate]`. The baseline run ID may identify one of the three reference repeats (then its per-unit outcomes must match that repeat) or a separate run (then its recorded baseline outcomes are included in observed reference support). The candidate run cannot alias a reference repeat. Candidate and baseline configuration digests must differ. Use the existing comparator to establish compatibility before preparing these pairs. This tool validates declared IDs/digests and matching metadata, not execution truth. Null or absent outcomes remain missing. |

The roster, repeats and attempts must be JSON arrays, including an explicit empty attempts array if nothing was recorded. Objects and strings are rejected rather than interpreted as missing evidence. Output includes the candidate configuration digest and each game's observed binary reference support (empty, `[0]`, `[1]` or `[0, 1]`), including a separately identified baseline observation when applicable.

Root metadata, repeats and comparison together bind findings to one cohort and one declared baseline. They do not prove which files a runtime actually used. Do not mix host/kernel/decoder policy or alter retry rules after viewing results. Record hardware, software versions, interleaving and independence assumptions in the design. Zero and null stay distinct.

## Interpretation

Let the reference support for a game be the set of recorded completed binary outcomes across its three scheduled repetitions, plus the paired baseline outcome when that baseline run is separate. If the baseline run is one of the repeats, it is not double-counted and its paired outcome must match that repeat. `completed_repeats` counts the planned repetitions; `reference_observations` also counts a separately recorded baseline run. Record observed disagreement whenever at least two observations exist. It stays descriptive, even with missing repeats or shared execution blocks.

- Equal endpoints give `no_flip`. Report limitations alongside the direction labels.
- Missing comparison, incomplete references or unestablished independence give `insufficient_evidence` for a possible flip.
- For a real comparison flip with three complete references and documented design, both endpoints in the reference give `compatible_with_observed_reference_variation`. This is a support check against observed values.
- A flip with three complete, unanimous repeats and a separately observed baseline matching their sole outcome gives `interpretation_unestablished`. A unanimous triple does not rule out a rare alternative outcome.

A support check gives neither a p-value nor attribution to the intervention. For an illustration under independent Bernoulli repetitions, observing 0 occurrences of one outcome in 3 trials gives a one-sided 95% upper limit of `1 - 0.05^(1/3) = 0.6316`. The three pairwise differences derived from the same triple are dependent. Treating them as independent exaggerates the evidence. Calibration would require a preregistered estimand, acceptance margin, multiplicity policy, enough genuinely independent replications, and held-out verification. A hierarchical estimate could trade precision for exchangeability assumptions. This proposal abstains from calibrated classification.

## Reproduce

```bash
python tools/alfworld_cpu/rung0_flips.py data/contrib/rung0-flip-contract/fixture.json
python -m unittest discover -s tests -p test_rung0_flips.py -v
```

Compare the first command with `expected.json`; this output was generated from the synthetic fixture. Report full cohort size and completed-reference coverage separately before reporting any cohort-level observed disagreement. No real result or frozen material is changed.

Refs [#169](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/169), [#172](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/172), [#297](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/297), and [NIST exact binomial limits](https://www.itl.nist.gov/div898/software/dataplot/refman2/auxillar/exacbici.htm). License follows the repository path map. Disclosure: OpenAI Codex assisted design, implementation and testing after exposure to the issue and the public comparator. This is a contributor proposal with synthetic tests.
