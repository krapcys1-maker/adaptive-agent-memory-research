# Placebo check B07, replicate 1, `min_tokens` 8

Submitted by @kangtegong for #179 and the placebo-check challenge #193.
Assigned on #179 in comment 7378838438; the published draw
`random.Random(7348858627).choice(cells)` over the 32 open replicate-1 cells
reproduces `('B07', 8)`. The frozen `v4` block contains 20 games. All three
arms ran in one model server session with replicate seed 1, `min_tokens=8`,
and the format reminder off.

## Configuration

| Item | Value |
|---|---|
| Model | `Qwen/Qwen3-4B-Instruct-2507-FP8` |
| Checkpoint revision | `8591804019c8b22094c3b5b4454e0edc05dffc98` |
| Weight SHA-256 | `b6154d74332140fd6dfbfbe70bbb3650dd6955861132bd59dda6789e6322b485` |
| Hardware and driver | One NVIDIA GeForce RTX 3090 24 GB (Ampere), driver 580.178.04 |
| Serving software | vLLM `0.33.0` (server `/version` reports `0.33.0`) |
| Precision and kernel | Weight-only FP8, `MarlinFP8ScaledMMLinearKernel` for `Fp8LinearMethod` (the vLLM log line is on the card) |
| Server flags | As `tools/alfworld_ladder/vllm_serve.sh`: `VLLM_ATTENTION_BACKEND=FLASH_ATTN`, `VLLM_USE_FLASHINFER_SAMPLER=0`, `--max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0`, host 127.0.0.1, port 8001 |
| Environment | ALFWorld 0.4.2, TextWorld 1.7.0, fast-downward-textworld 20.6.4, Python 3.12.11 |
| Game archive | Reference `json_2.1.2_tw-pddl.zip` (ALFWorld release 0.4.0, the URL `alfworld-download` of ALFWorld 0.4.2 fetches), zip SHA-256 `eea90499df27b9cb3147d1d1927264146d38194b575e25f70a82875545742dcb`, extracted into `json_2.1.1/`; every scheduled game passed the pinned-manifest preflight before any episode started (receipt on the card) |
| Public harness commit | `6943c29b59d99564af06e2647d004c46fabe4787` |
| Runner settings | Temperature 0.7, 2,048 completion tokens, `min_tokens` 8, 50 steps, 24 parallel workers |
| Run window in UTC | 2026-12-04 02:14:49 to 03:38:38 (1 h 23 min 49 s) |

The checkpoint revision, the vLLM version, the quantisation kernel and the
game archive are at the reference values of
[VOLUNTEER_COMPUTE.md](../../../docs/research-map/VOLUNTEER_COMPUTE.md#the-reference-configuration),
so the cell is intended for the primary analysis; classification is the lab's,
from the card alone.

## Results

| Arm | Solved | Steps | Empty retries | Empty retries per step | Untagged per step | Untagged, not truncated, per step |
|---|---:|---:|---:|---:|---:|---:|
| `none` | 12/20 | 646 | 0 | 0.000 | 0.077 | 0.017 |
| `placebo` | 11/20 | 664 | 0 | 0.000 | 0.090 | 0.021 |
| `retrieved_task` | 15/20 | 456 | 0 | 0.000 | 0.138 | 0.037 |

Placebo minus none was -5 percentage points (1 gain and 2 losses).
Retrieved minus placebo was +20 percentage points (6 gains and 2 losses).
Retrieved minus none was +15 percentage points (4 gains and 1 loss).
With `min_tokens = 8` there were no empty answers in any arm, as in the lab's
V4 program. These are descriptive comparisons within B07; a single block of
20 games decides nothing by itself, and pooling is left to the lab.

## Verification

The project's finish check found all 60 expected game/arm/seed records and
reported zero missing, duplicated, extra, seed-mismatched or setting-mismatched
records (status `complete`; one archive-preflight receipt, closed as `run`
with return code 0). The fixed file hashes (agent, placebo text, bank, prompt
template) match the card, and the card records `prompts_match_v3_v4: true`.
The CSV solve flags and step counts match the JSONL, the placebo block is
token-matched to the retrieved block of the same game and seed within 4
tokens, and the logged memory sources do not share a task family with their
evaluation games.

An independent pass through the environment on CPU replayed each submitted
action sequence with the B03 cell's replay script. All 60 solve flags and
step counts matched.

From the repository root, with the environment versions above and
`ALFWORLD_DATA` pointing to the directory containing `json_2.1.1`:

```sh
python tools/alfworld_ladder/placebo_check.py summary data/contrib/placebo-v4-B07-r1-mt8-fr0
python data/contrib/placebo-v4-B03-r1-mt0-fr0/replay_cell.py data/contrib/placebo-v4-B07-r1-mt8-fr0
```

The generated records, card, CSV and frozen jobs are included as
`records.jsonl`, `card.json`, `per_unit.csv` and `batch.jsonl`.

## Review request

Please confirm cell validation (including the lab spot-check), whether the
cell can be included in the next report, and whether it will qualify
@kangtegong for co-authorship as `Investigation` under
[`AUTHORSHIP.md`](../../../AUTHORSHIP.md).

Per [`AUTHORSHIP.md`](../../../AUTHORSHIP.md) section 4, please credit this
cell to **Minchul Kang** (Korea University; GitHub
[@kangtegong](https://github.com/kangtegong); mckang@os.korea.ac.kr).
