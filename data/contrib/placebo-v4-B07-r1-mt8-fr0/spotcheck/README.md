# Lab spot-check of B07, replicate 1, `min_tokens=8`

**Passed on 4 December 2026.** The lab completed all 15 episodes and independently replayed their actions on CPU.
All 15 matched the submission on the required retrieval fields. The solved counts were within the limits of the
[published validation rule](../../../../docs/research-map/VOLUNTEER_COMPUTE.md#how-results-are-checked).

## The draw and lab configuration

The five games have the lowest `sha256(salt + cell_id + game_path)` using the
[salt committed in `0646fce`](../../../../docs/challenges/SPOT_CHECK_SALT.md). The [draw](draw.json) and
[batch](batch.jsonl) cover the same seed (`1`), all three arms, `min_tokens=8`, format reminder off, temperature `0.7`,
2,048 completion tokens and a 50-step limit. The batch ran in one vLLM session from 12:23 to 13:02 UTC.

The lab used an RTX 3060 12 GB with Windows driver 616.92 and WSL2. Its vLLM 0.33.0 log reported
`MarlinFP8ScaledMMLinearKernel` for `Fp8LinearMethod`. The model revision `8591804019c8b22094c3b5b4454e0edc05dffc98`
and the SHA-256 of the checkpoint weight file matched the [submitted card](../card.json). ALFWorld 0.4.2,
TextWorld 1.7.0 and fast-downward-textworld 20.6.4 ran in Python 3.12.3. All five `game.tw-pddl` files matched the
[reference archive manifest](../../../../tools/alfworld_ladder/contrib/archive_manifest_reference.json) before
inference. The agent, placebo, walkthrough bank and template hashes matched the submitted card. The server emitted
an engine teardown warning during shutdown after the worker had written all 15 successful records and exited with code 0.

## Results on the five drawn games

| Arm | Solved by Minchul Kang | Solved by the lab | Lab minus submission | Allowed absolute difference |
|---|---:|---:|---:|---:|
| `none` | 4 | 4 | 0 | 4 |
| `placebo` | 4 | 4 | 0 | 4 |
| `retrieved_task` | 3 | 4 | +1 | 4 |
| Total | 11 | 12 | +1 | 8 |

The retrieved entry IDs, memory token counts and both four-decimal similarity fields were identical for all 15
episodes. The `retrieved_task` episode for Plate on CounterTop 5 switched from unsolved to solved. Both runs had zero
empty retries in the sample. This sample checks for gross discrepancies under the declared limits.

The [lab records](records.jsonl) include the scored actions, counters and settings needed for replay and comparison.
The [original B07 submission](../README.md) contains the full 60 volunteer episodes. B07 is a validated reference cell.
