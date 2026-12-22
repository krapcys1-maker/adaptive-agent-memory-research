# Confirmation on 285 unused games: Llama-3.1-8B-Instruct

Played on 21–22 December 2026 on two NVIDIA GeForce RTX 4090 GPUs for [#463](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/463).
Model: `meta-llama/Llama-3.1-8B-Instruct` (BF16, Hugging Face revision `0e9e39f249a16976918f6564b8830bc894c89659`).
Game: ALFWorld. Runner and table: `main` at `c485803f` ([PR #494](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/494),
`tools/alfworld_ladder/rule_v2/src/confirm_llama31_agent.py`, `runner = 5819f10823f0`).
The [plan](../../../tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md) (#456) was fixed before the first game: 285 games
that no earlier study had played, shown, or reserved, four conditions, three repeats, 3,420 episodes. The same 285
games, retrieval bank, prompt (`v6`), and rules were used as in the
[Qwen3-4B](../../lab/alfworld-confirm-285-qwen3-4b/README.md) and
[Qwen3.5-9B](../../lab/alfworld-confirm-285-qwen35-9b/README.md) runs, with random same-type walkthrough pairs matched
for length under the Llama-3.1 tokenizer (`confirm_blocks_llama31_8b.csv`).

**Short answer.** All four pre-registered claims are confirmed on this non-Qwen model family. Two solved examples with
a similar goal raise wins within 20 steps from 22.2% without memory (`190/855`) to 31.2% (`267/855`, **+9.0 points**).
Length-matched filler gives 19.5% (`167/855`, difference **+11.7 points**). Two random solved examples of the same task
type give 21.9% (`187/855`, difference **+9.4 points**), showing no gain over no memory (`−0.4` points, 95% interval
`−3.8` to `+3.1`). Over the full 50-step episode, matching examples lead no memory by **+7.4 points** (40.5% vs 33.1%).

Every episode finished cleanly on the first attempt (`3,420` starts, `0` errors, `0` retries) and was replayed offline
from its recorded actions without the model, reproducing `won`, `won_step`, and `steps` on all **3,420 of 3,420**
episodes (`records.jsonl.replay.jsonl`).

## Server command and card

Served with vLLM `0.33.0` (PyTorch `2.14.0+cu130`) using the exact command recorded in `card.json`:

```bash
vllm serve <local_model_dir> \
  --served-model-name meta-llama/Llama-3.1-8B-Instruct \
  --tensor-parallel-size 2 \
  --max-model-len 16384 \
  --seed 0 \
  --host 127.0.0.1 \
  --port 8000
```

`card.json` is the card written by `confirm_llama31_agent.py card` before episode 1, with only the local directory
prefix in `weights.root` replaced by `<local folder>/Llama-3.1-8B-Instruct` (as in
`data/contrib/relevance-qwen35-9b-kangtegong/card.json`). All four weight shard SHA-256 digests, revision, instrument
hashes, `confirm_agent_sha256`, `games_sha256`, `batch_sha256`, `vllm_version`, GPU fields, and server arguments are
unchanged. The SHA-256 of the unredacted `card.json` written into `records.jsonl.card` during the run was
`4582b8f528e84654ee585a5469a5c5e9fd41305474a3c04be7ffa60a716a4bc2`.

### Analysis and verification commands

`report.json` was generated on the unredacted run directory (where `records.jsonl.card` matches the unredacted
`card.json`) with:

```bash
python tools/alfworld_ladder/rule_v2/src/confirm_analysis.py report \
  --records <run_dir>/records.jsonl \
  --card <run_dir>/card.json \
  --json data/contrib/confirm-llama31-8b-hoyant-su/report.json
```

`per_episode.csv` was extracted directly from `records.jsonl` joined with
`tools/alfworld_ladder/rule_v2/data/confirm_games.json` (`two_places`) and `tools/alfworld_ladder/v6/data/bank.jsonl`
(`copied`, exact equality between an episode's `actions` and a shown `memory_sources` walkthrough; `put_down`, whether
any `move`/`put` action targets the task destination receptacle). Every row and derived column of `per_episode.csv`
(including `source_1`/`source_2` against `memory_sources`, `two_places`, `put_down`, and `copied`), the per-step
invalid/format rates, the sensitivity breakdowns, the `Δplace_right` repeat-invariance check, and all `report.json`
statistics are independently recomputed and verified from the published files by:

```bash
python data/contrib/confirm-llama31-8b-hoyant-su/check.py
```

## The four claims

Unit: a game, its value the share of wins over three repeats. The four claims share a 5% error rate, so each interval
is 98.75%, the wider of two: games independent and games grouped by room (91 rooms).

| Claim | Difference | 98.75% interval | Games better / worse | Verdict |
|---|---:|---:|---:|---|
| matching examples − no memory, 20 steps | **+9.0 points** | +3.9 to +14.1 | 79 / 42 | confirmed |
| matching examples − filler, 20 steps | **+11.7 points** | +6.5 to +16.9 | 85 / 34 | confirmed |
| matching examples − random of the same type, 20 steps | **+9.4 points** | +4.1 to +14.6 | 84 / 41 | confirmed |
| matching examples − no memory, whole game of 50 steps | **+7.4 points** | +1.4 to +13.4 | 85 / 58 | confirmed |

Wins, of 855 episodes per condition:

| Condition | Within 20 steps | Within 50 steps |
|---|---:|---:|
| no memory (`none`) | 190 (22.2%) | 283 (33.1%) |
| filler (`placebo`) | 167 (19.5%) | 267 (31.2%) |
| random of the same task type (`random_same_type`) | 187 (21.9%) | 280 (32.7%) |
| matching examples (`retrieved_task`) | 267 (31.2%) | 346 (40.5%) |

## Planned checks and sensitivity

- **Every task type counted the same (95%)**: +7.6 `[+3.9, +11.2]`, +10.5 `[+6.6, +14.5]`, +7.1 `[+3.1, +11.2]`, and
  +6.3 `[+1.3, +11.3]` points — all four positive.
- **Without the 7 two-place games (278 games, 95%)**: +8.8 `[+4.7, +12.8]`, +11.5 `[+7.4, +15.6]`,
  +9.5 `[+5.4, +13.6]`, and +7.2 `[+2.4, +12.0]` points — all four positive.
- **Wins without putting the object down at the target (`put_down = 0`)**: 6 won episodes across the two-place mug/coffee-machine
  games (`none`: 2, `placebo`: 1, `random_same_type`: 2, `retrieved_task`: 1). Counting them as losses gives +9.1,
  +11.6, +9.4, and +7.5 points — all four 98.75% intervals stay above zero.
- **Copied solutions (`copied = 1`)**: 7 won episodes across 5 games in `retrieved_task` match a shown example's exact
  action sequence. Excluding those 5 games leaves Claim 3 at +8.6 points `[+3.4, +13.7]` (98.75%).
- **Examples about the same object and destination**: in the 149 games where a matching example shares both object and
  destination, the four differences are +11.4 `[+4.1, +18.8]`, +13.2 `[+5.9, +20.6]`, +9.8 `[+2.7, +17.0]`, and
  +11.0 `[+2.1, +19.8]` (98.75%). In the other 136 games they are +6.4 `[−1.1, +13.9]`, +10.1 `[+1.3, +18.8]`,
  +8.8 `[+1.0, +16.6]`, and +3.4 `[−4.9, +11.8]`.
- **Equal conditions and format**: filler length is within 0.8% of the matching pair in every game (`0.0%` over 3%);
  random same-type differs by >3% in 44 of 285 games (`15.4%`). Per step, untagged non-truncated answers are 0.7%
  (`none`), 2.8% (`placebo`), 1.7% (`random_same_type`), and 1.6% (`retrieved_task`); truncated answers are 3.9%, 3.3%,
  4.7%, and 4.0%; invalid actions are 20.3%, 23.3%, 32.6%, and 35.3%; empty retries are 0.0% in all four arms.

## Where it helped and post-hoc place-hint split

Wins within 20 steps, of 3 × games:

| Task type | Games | No memory | Filler | Random same type | Matching |
|---|---:|---:|---:|---:|---:|
| place an object (`pick_and_place_simple`) | 106 | 140 | 131 | 118 | 164 |
| clean, then place (`pick_clean_then_place_in_recep`) | 65 | 26 | 18 | 40 | 64 |
| cool, then place (`pick_cool_then_place_in_recep`) | 46 | 8 | 12 | 17 | 25 |
| heat, then place (`pick_heat_then_place_in_recep`) | 26 | 11 | 5 | 8 | 11 |
| place two objects (`pick_two_obj_and_place`) | 42 | 5 | 1 | 4 | 3 |

On Llama-3.1-8B-Instruct, gains come from simple placement (+24 wins over no memory), clean-then-place (+38), and
cool-then-place (+17). Unlike Qwen3.5-9B (where random same-type examples captured most of the gain), random same-type
examples give zero net gain over no memory here (187 vs 190 at 20 steps; 280 vs 283 at 50 steps), while hurting on
plain placement (118 vs 140) and two-object tasks (15 vs 26 at 50 steps).

Splitting the 285 games post hoc by `Δplace_right = place_right(retrieved_task) − place_right(random_same_type)`
(the place-hint decomposition raised in [#465](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/465))
reproduces the same pattern on this non-Qwen model (20-step `retrieved_task − random_same_type`, 95% intervals):

| Post-hoc stratum (`Δplace_right`) | Games | Difference | 95% interval | Games better / worse |
|---|---:|---:|---:|---:|
| `Δplace_right < 0` | 41 | +0.0 points | −8.2 to +8.2 | 8 / 7 |
| `Δplace_right = 0` | 128 | +2.1 points | −3.0 to +7.1 | 20 / 20 |
| `Δplace_right = +1` | 99 | +19.5 points | +11.6 to +27.5 | 45 / 11 |
| `Δplace_right = +2` | 17 | +27.5 points | +3.7 to +51.2 | 11 / 3 |
| Pooled `Δplace_right > 0` | 116 | +20.7 points | +13.2 to +28.2 | 56 / 14 |

## What this does not show

- that the agent learns or updates memory online: all shown examples come from a fixed bank;
- that the gain is purely procedural: the post-hoc `Δplace_right` split shows the advantage over random same-type
  examples concentrates in games where matching examples name the right receptacle type;
- that examples help Llama-3.1-8B-Instruct on `pick_heat_then_place_in_recep` or `pick_two_obj_and_place`;
- anything about unseen rooms (`valid_unseen`) or agents without an admissible-action list.

## Files

| File | Description |
|---|---|
| `records.jsonl` | All 3,420 completed episode records written by `confirm_llama31_agent.py run` |
| `records.jsonl.replay.jsonl` | Offline deterministic replay of all 3,420 episodes (`3,420/3,420 ok=true`) with `record_sha256` |
| `records.jsonl.errors.jsonl` | Error log (0 bytes; 0 errors) |
| `records.jsonl.started.jsonl` | Start log (3,420 starts; 0 unfinished or restarted episodes) |
| `batch.jsonl` | Exact 3,420-job batch schedule (`sha256: f0113dbf5a76...`) |
| `card.json` | Run card written by `confirm_llama31_agent.py card` (with local path prefix in `weights.root` redacted) |
| `per_episode.csv` | Flat 3,420-row table matching `data/lab/alfworld-confirm-285-qwen3-4b/per_episode.csv` |
| `report.json` | Full analysis output matching `confirm_analysis.py report` schema |
| `report.txt` | Output of `confirm_llama31_agent.py status` and `check.py` |
| `check.py` | Standard-library verifier checking raw records, replay hashes, `card.json`, `per_episode.csv`, and `report.json` |
