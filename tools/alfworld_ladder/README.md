# ALFWorld ladder runner (rungs 0–4)

**Status:** works end to end on one RTX 3060 (12 GB). Two short pilots on train games outside the test set and
the bank. No ladder result yet: this is the instrument, not a finding.

A small, self-contained episode runner for the experience-memory ladder (see `docs/research-map/DIRECTIONS.md`).
It runs a whole batch of `(unit, task, arm, seed)` jobs against a local vLLM server and writes one JSON line per
job. The format is the batch contract of the autonomous lab (`solved`, `memory_sources`,
`metrics.memory_tokens`, `evidence`), so the same file is valid input for the lab and a volunteer cell.

| Arm | Memory block (fixed for the episode, same position for every memory arm) |
|---|---|
| `none` | none. The prompt is AdaMEM's no-memory ALFWorld prompt (`yunx-z/AdaMEM`, Apache-2.0). |
| `placebo` | AdaMEM's retrieval wrapper with neutral filler (`instrument/placebo.txt`), token-matched to the `retrieved_task` block of the same game and seed |
| `random_bank` | optional rung-2 control (`--with-random-bank`): seeded whole-bank candidates with evaluated-task exclusion and a closest-token-length match to `retrieved_task`; selection bias and source overlap are documented below |
| `random_same_type` | seeded same-type candidate pairs (rung 3), selected to match the `retrieved_task` token budget; the final length-matched pair is not a uniform sample |
| `retrieved_task` | the 2 bank walkthroughs whose goal is most similar to this game's goal (rung 4) |
| `mismatched_type` | 2 bank walkthroughs of OTHER task types from the least goal-similar quarter, chosen so the block is about as long as the `retrieved_task` block: real walkthrough content, wrong task. Separates "any walkthrough" from "the right walkthrough". `placebo_check.py prepare --with-mismatched` adds it to a cell |

The `random_same_type` rung-3 control first draws up to 400 distinct candidate pairs from the evaluated task's type, using a deterministic task/run-seed stream with its own `aamr.random-same-type.v1` salt, separate from the `random_bank` stream. It ranks the rendered full prompts by character length, checks at most eight candidates with the model tokenizer, and selects the pair whose full memory-wrapper token count is closest to `retrieved_task`. The chosen pair remains same-type and excludes the evaluated task. The exact two-item pair shown by `retrieved_task` is removed from the candidate set, so the control cannot reproduce the retrieval arm verbatim; a different pair may still share one source, and that overlap is recorded. The per-episode token target, selected count, signed difference, candidate count and overlap with the retrieved sources are recorded. Because the final pair is selected for length parity, it is not a uniform sample over every same-type pair; that selection effect must remain visible in interpretation.

Bank, families and the separation from the test games: `instrument/memory_build.md`.
**RULE-V2 on a local model:** [`rule_v2/`](rule_v2/README.md) runs the six arms of the lab program
ALFWORLD-API-HAIKU-RULE-V2 (task-type rule versus expert walkthroughs versus the model's own successes) with an open
model on your own GPU, on top of the V6 runner.

**Growing bank:** [`growing_bank/`](growing_bank/README.md) tests whether an agent's own wins from 300 games
help it more than its wins from 50: 8 independent chunks of 780 episodes, ready to run.

Prompts: `instrument/prompt_template.txt`. Since V5 every arm ends with the same one-line format reminder (`LADDER_FORMAT_REMINDER=0` turns it off and reproduces the V3/V4 prompts).

## Placebo check: a volunteer cell (no coding needed)

In the lab's V3 run (100 valid_seen games), a token-matched block of neutral filler added about 13 points over
no memory. In the same run it almost removed an artefact: in the other arms the model often ended its answer at
once (empty answers). The runner now sets vLLM `min_tokens = 8` for every arm. `--min-tokens 0` re-creates the V3
decoding condition on train games (not the V3 games). `--format-reminder 0` (the default) keeps the V3/V4 prompts.

```
python placebo_check.py prepare --pool v4 --block B03 --replicate 1   # use the cell assigned to you on #179
python placebo_check.py run data/contrib/placebo-v4-B03-r1-mt8-fr0       # archive check, then 60 episodes, about 1.5 h on 12 GB
python placebo_check.py finish data/contrib/placebo-v4-B03-r1-mt8-fr0    # card: GPU, driver, vLLM version, checks
python placebo_check.py summary data/contrib/placebo-v4-B03-r1-mt8-fr0
```

Then open a pull request with `data/contrib/<cell-id>/`.
- Pool `v4` holds the 354 held-out train games the lab measures in its V4 program, so a cell replicates them on
  other hardware.
- Pool `fresh` holds 242 games that nobody has measured, but only three task types. Use it only if the cell board
  asks.
- The bank is in `data/bank.jsonl`. Do not rebuild it: the card records its sha256.

### Optional rung-2 whole-bank control

The whole-bank random arm is opt-in and does not change the default three-arm cell. The evaluated task is excluded
from the bank in every arm; for the published pools this removes nothing, as checked against the real
`bank.jsonl` and `contrib/pools.json` by `test_published_pools_do_not_overlap_the_bank_by_task_or_family`.
The exclusion is by exact task path: another trial of the same task family would still be eligible, and the same
test fails if a published pool ever shares a family with the bank.
After the maintainer has approved a cell containing this arm, prepare it with:

```sh
python placebo_check.py prepare --pool v4 --block B03 --replicate 1 --with-random-bank
```

The arm generates up to 400 deterministic candidate pairs across the **entire bank's task types**, without a
task-type or goal-relevance filter, but always excludes the evaluated game's own task. It first ranks rendered
blocks by character length and then checks at most eight candidates with the vLLM tokenizer, selecting the one
whose full memory wrapper is nearest to the `retrieved_task` token count for that task and seed.

**This is not a uniformly sampled final control.** The deterministic candidate pool is drawn from the whole bank,
but choosing the length-closest candidate can favour walkthroughs whose lengths correlate with task type or
content. The per-episode overlap with the task's `retrieved_task` sources is recorded so this selection can be
audited. The exact signed token difference, candidate count and number of tokenizer checks are also recorded.
When no candidate is exactly matched, the real difference remains visible; it is not described as an exact match.
The cell ID ends in `-rdb`, and only cards containing this arm pin `random_bank.py`.

This implements the CPU-side runner/control only. It is not a measured result, and a single volunteer block is
not evidence that retrieval beats random memory.

## Run it

Inside the environment that has `alfworld`, `textworld` and a vLLM server for Qwen3-4B-Instruct-2507-FP8 on port 8001:

```
python build_data.py --data-root $ALFWORLD_DATA/json_2.1.1 --out data --per-type 120 --workers 8
python make_pilot.py $ALFWORLD_DATA/json_2.1.1 data 5        # 5 non-test train games per type x 3 arms
python agent.py --batch data/pilot_batch.jsonl --out pilot/pilot_out.jsonl --parallel 24
python analyse_pilot.py pilot
```

`run_episode.sh` wraps the same call for a Windows host with WSL. It starts the server and stops it afterwards,
and a watchdog stops exactly this run's processes if the caller is killed. `vllm_serve.sh` holds the server
settings. Paths in both scripts assume the layout of our test machine. Adjust them for yours.

### New runs: start the runner through `guarded_run.py`

The runner files (`agent.py`, `v5b/src/agent.py`, `v6/src/agent.py`, `rule_v2/src/rule_agent.py`) are pinned by SHA-256 in
published packages or in other instruments, so they keep three known flaws. `guarded_run.py` runs the same files with the same
arguments and repairs the flaws in memory:

- a server outage that follows an empty answer ends the episode as an error, not as a lost step (@2018cx, #241);
- `metrics.multi_action_answers` counts the answers with more than one `<action>` pair (@2018cx, #240);
- each worker process is restarted after 20 episodes, so a long run does not fill the disk (@kangtegong, #388).

```
python guarded_run.py ladder --batch data/pilot_batch.jsonl --out pilot/pilot_out.jsonl --parallel 24
python guarded_run.py v6 --batch batch.jsonl --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python guarded_run.py rule_v2 run --batch batch.jsonl --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
```

`v5b` and `stale` work the same way. Prompts, seeds, the played action and the scoring do not change. Do not add guarded
episodes to a file that an unguarded run started: every guarded record has `metrics.guarded_run`, the others do not.

## What to check before trusting a run

- The placebo block is within a few tokens of the memory block (`analyse_pilot.py` prints the difference).
- No `memory_sources` family appears in the test units (`families.json`).
- `valid_unseen` is never used. The agent refuses any task outside `valid_seen` and `train`.
- Unparsed answers per arm (`metrics.invalid_actions`, `invalid_no_action_tag`). Since November 2026 two more counters
  split them: `truncated` (the answer hit max_tokens, which is behaviour) and `untagged_not_truncated` (missing or
  malformed `<action>` tags in a complete answer, which is a format problem). Bank items must use the same
  format as the agent's own history. In our first pilot a `> action` rendering made the memory arm drop the
  `<action>` tags: 7.2 unparsed actions per successful episode against 0.3 for placebo. The history-format
  rendering cut that to 2.5 against 1.5.
- Throughput: on 12 GB the KV cache holds about 35k tokens. An episode takes about 45 s per step with 24 in
  parallel, so 137 games × 3 arms take roughly 8–10 h.

Tests: `tests/test_alfworld_ladder_arms.py` and `tests/test_alfworld_ladder_guarded_run.py` (CPU only, no model).
