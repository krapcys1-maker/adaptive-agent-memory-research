# R4 interim contrast identifiability

This CPU-only audit supplements [#261](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/261), using the V5B/V6 public packages at `98a48d21d9c80d985f66ad0453809f12375c0e74`. Its four source SHA-256 digests are in `tools/alfworld_cpu/r4_interim_identifiability.py`. It reads the published interim decision labels and evaluates how much those labels and the final rows identify about the earlier `retrieved_task − placebo` contrast. It leaves the scalar replication in #303 and the final stopped V5B look outside scope.

For each nonfinal, nonstopping look, an interim table is attainable from final rows if its gains, losses and ties are individually within the corresponding final counts and sum to the stage size. For gains G, losses L and n pairs, the mean is (G−L)/n and its protocol Wald variance is ((G+L)n−(G−L)²)/n³. The protocol uses 1/n for the standard error when variance is zero, design effect 1 and SESOI .12. The script applies the published label ordering and retains witnesses whose labels agree at both ends of the ±.00005 interval around the printed z. Tables compatible only at some hidden precision are therefore outside the robust counts.

| Look | Recorded label | Robust matching tables | Attainable paired means for the two witnesses |
| --- | --- | ---: | --- |
| V5B 1 | inconclusive | 722 | −17/103 and 31/103 |
| V6 1 | inconclusive | 1469 | −24/103 and 38/103 |
| V6 2 | positive | 858 | 9/201 and 50/201 |

These results show that each reported contrast label and the final paired margins alone are insufficient to recover its interim point estimate. Each table is feasible for that contrast at that look. Joint treatment outcomes and stage nesting are addressed by the supplement below; the historical scheduling constraints and exact joint decision history still need additional records. A chronological completed-unit membership list for each stage, paired outcomes for those units, and full-precision decision parameters would support historical reconstruction.

From the repository root:

```sh
python3 -m unittest discover -s tests -p test_r4_interim_identifiability.py -v
python3 tools/alfworld_cpu/r4_interim_identifiability.py | diff -u data/contrib/r4-interim-identifiability/expected.json -
```

AI assistance (OpenAI Codex) was used to inspect the public packages and draft the script, tests and documentation. Maintainer review is pending. Repository licensing applies (Apache-2.0 for code, CC BY 4.0 for documentation/data).

## Joint, nested-stage supplement

The marginal witnesses above do not enforce joint treatment outcomes or stage nesting. The new constructive check does: from the complete public outcome vectors relative to the common placebo, it verifies two different nested allocations per package. In V5B at n=103 the retrieved-task difference is 2/103 versus 26/103; in V6 it is 0/103 versus 25/103. All published primary labels at the recorded looks agree at both endpoints of the printed z rounding range. The witnesses also preserve the final joint vector counts, so the allocated subsets can be drawn from the actual final records. They are not historical stage membership, extremal bounds, a scheduling reconstruction or a probability estimate. Unrecorded constraints and full-precision decision inputs could further restrict the set. No new final-result discrepancy is claimed.

The fixture contains only aggregate joint counts and constructed stage allocations, not copied raw records. The verifier checks the four exact source SHA-256 digests using `git show` at the pinned revision (a full checkout is required), pairs the complete public units, validates the protocol and stage labels, and compares the deterministic result with the checked-in expected output.

```sh
python -m tools.alfworld_cpu.r4_nested_witnesses | diff -u data/contrib/r4-interim-identifiability/nested-expected.json -
python -m unittest discover -s tests -p test_r4_nested_witnesses.py -v
```

The previous exploratory witness checker passed on aggregate data; a separate CPU-only check verified all four pinned raw SHA-256 digests and reconstructed the joint counts through the public repository. The integrated Python raw-Git verifier and full suite passed on the code revision documented below. OpenAI GPT-6.2/Codex assisted this supplement after exposure to the public results.

## Evidence provenance (2026-12-06)

| Evidence | Contributor-side | Repository-side hosted check |
| --- | --- | --- |
| Marginal enumeration | 722, 1,469, 858 robust matching tables; original candidate `bff4114` | `test_r4_interim_identifiability.py` compares the computed result with the committed reference output |
| Joint nested allocations | Four constructive witnesses; deterministic subset search and separate aggregate checker | `test_r4_nested_witnesses.py` verifies the four source hashes, actual joint counts, recorded labels and nested allocations; compares with the committed expected output |
| Full repository gates | No fresh full local `tasks.py check` is claimed for the integrated revision | [CI 47650830440](https://github.com/krapcys1-maker/adaptive-agent-memory-research/actions/runs/47650830440) at `07f12549e42f15009ceed7b9acd828740c027e8a`: 13/13 jobs passed; each of Python 3.11 and 3.12: 4,291 passed, 76 skipped, 22 subtests passed |

The hosted suite verifies the contributor-supplied code and expected results, not an independent analysis by another researcher. The counts above refer to the tested code revision, before this documentation-only follow-up. The subsequent documentation-only revision `a8ee2dc52dcb91d5712efafa27dddbf766f55366` also passed [CI 47657997304](https://github.com/krapcys1-maker/adaptive-agent-memory-research/actions/runs/47657997304), 13/13 jobs, with 4,291 passed, 76 skipped, 22 subtests passed on each of Python 3.11 and 3.12. Neither a full local rerun at the integrated head nor independent methodological approval is claimed.

## Status of public-data reconstruction

| Check | Status | Scope |
| --- | --- | --- |
| Four pinned source digests, complete joint counts and robust marginal enumeration | Reproduced | Contributor verifier and hosted tests; not an independent maintainer rerun. |
| Final scalar comparisons covered by #283, #288 and #303 | Reproduced in part by earlier submissions | No claim that every side-run contrast has been checked. |
| Interim nested allocations at n=103 | Witness only | Deterministic subset search, not a probability estimate; neither historical membership nor extrema. |
| Unique historical interim contrast and stopping path | Not identifiable from public data under the checked constraints | Requires stage membership, ordering and complete decision inputs. |
| Exact original bootstrap stream, side-run steps/format, actual shown sources and provenance | Not verifiable from the published tables alone | See the inventory below; a fresh bootstrap may be possible, not an exact reproduction of the original stream. |
| Remaining arithmetic checks with adequate paired public rows | Open, publicly computable | Separate from missing-input limitations. |

## Remaining verification inventory for #261

This inventory concerns the published November side-run tables and R4 packages, not every experiment in the repository. See [side-run table documentation](../../lab/side-runs-2026-11/README.md), [V6 addendum](../../../docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [V5B addendum](../../../docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md), and [side-studies note](../../../docs/11-research-laboratory/side-studies-2026-11.md).

| Check | Public evidence and remaining limit | Additional evidence needed |
| --- | --- | --- |
| Paired solve differences, exact McNemar, paired Newcombe, two-seed t and difference-of-differences intervals | Recomputable where aligned game/arm/seed rows and the relevant cohort and analysis rule are available; #283/#288/#303 cover parts, not the whole checklist. Remaining publicly computable contrasts are separate work, not intrinsically unidentifiable. | Complete a contrast-by-contrast inventory and independent arithmetic recheck; retain missing pairs and documented exclusions. |
| Original bootstrap endpoints (e.g. side-study Q5) | A new bootstrap from appropriate public paired outcomes may be possible, but exact original random-stream endpoints are not established by this PR. | Original algorithm, seed/RNG state, resampling order, sample count, quantile convention and any unpublished inputs. |
| R4 interim effect, interval and stopping path | Final rows plus published labels admit multiple nested allocations as shown here. | Chronological completed-unit membership at each look, scheduling/eligibility constraints and full-precision decision parameters. |
| Side-run Wilcoxon step contrasts | Side-run tables publish binary solved values, not step counts; main R4 per-unit counters do not supply missing side-run steps. | Paired per-episode step counts including failure convention and test settings. |
| Format/invalid-command rates, missing episode causes | Side-run CSVs lack per-step counters, error causes and action logs. | Per-episode/per-step counters, denominators, mode and error records. |
| Walkthrough identity, exposure, same-floor-plan and length checks | Public exclusion flags can reproduce the declared included cohort, not verify the underlying length rule or actual retrieval; source identity is not in the public side-run tables. | Actual shown source IDs, per-episode exposure and lengths, relevant bank pins and mapping. |
| Costs, exact runtime fidelity and plan chronology | Published descriptions and hashes are commitments, not the underlying logs, rules, timestamps or billing records. | Redacted auditable receipts, pinned run configuration and plan/provenance evidence; no private data is requested by this PR. |

No new mismatch in final published results is asserted. #261 remains open. Any further release of inputs belongs to the maintainers and must respect their privacy and frozen-evidence policy.
