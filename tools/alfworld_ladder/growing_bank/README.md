# Growing bank: does an agent keep learning from its own experience?

An agent plays 300 ALFWorld games in a row and stores its wins. Before each new game it is shown the two most similar
wins so far. We then test it on other games with the bank it had after 50, 150 and 300 games. **If it keeps learning,
the later bank is better.** The question, the test and the decision rule are in [PLAN.md](PLAN.md).

The work is split into **8 chunks**. A chunk is one complete repeat with its own games in its own order: 1,320
episodes, about 10 hours on two RTX 3090 (estimate). Take one chunk or several. Each can run on a different machine.

## What you need

- The setup of [RULE-V2](../rule_v2/README.md#running-it): ALFWorld 0.4.2, TextWorld 1.7.0, the games from
  `alfworld-download`, and vLLM. The runner checks the games of your chunk against our copy before it starts.
- A GPU for `Qwen/Qwen3.5-9B` in BF16. The earlier run used two RTX 3090 (24 GB each).
- Up to 22 GB of free space in the temporary folder with 32 parallel episodes (34.7 MB per loaded game, freed every 20
  games).

## Run one chunk

Start the server with the settings of the [earlier run](../../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md#setup).
Thinking must be off; the runner checks it. On one card, leave out `--tensor-parallel-size`.

```bash
VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0 \
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.5-9B \
  --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a --host 127.0.0.1 --port 8001 \
  --tensor-parallel-size 2 --max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 \
  --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'
```

Then, for example for chunk 3:

```bash
cd tools/alfworld_ladder/growing_bank
export LADDER_VLLM=http://127.0.0.1:8001 LADDER_MODEL=Qwen/Qwen3.5-9B
python src/growing_agent.py run --chunk 3 --out runs/chunk-3 --data-root "$ALFWORLD_DATA/json_2.1.1" --parallel 32
```

**Stopped?** Run the same command again. Finished episodes are kept, and the bank is built again from them. Do not edit
the files of a run. Episodes that fail (server error, empty answer, dead process) are written to `errors.jsonl` and
played again. They never count as lost games.

When the chunk is complete:

```bash
python src/growing_agent.py check runs/chunk-3 --data-root "$ALFWORLD_DATA/json_2.1.1"    # CPU, replays every game
python src/growing_agent.py summary runs/chunk-3
```

**Another model** is welcome as a separate set of chunks, for example Qwen3-4B on a 12 GB card (about 30 hours per
chunk on an RTX 3060, estimate). It does not enter the registered test. Our forecast for it is small, so eight chunks
may not settle it.

## Hand it in

Say in the issue which chunk you take. Then open a pull request that adds
`data/contrib/growing-bank-<model>-<your login>-c<chunk>/` with everything from the chunk's folder except `run.lock`,
and a short `README.md`: GPU, vLLM version and flags, model revision, anything unusual. Hand in every chunk you
started, also an unfinished one. Use relative paths only.

With all eight chunks, `python src/growing_agent.py decide <the eight folders>` gives the answer by the fixed rule. It
refuses to give one for fewer chunks or mixed settings.

## Files

| File | Content |
|---|---|
| [`PLAN.md`](PLAN.md) | question, conditions, the one test, predictions, power, limits |
| `src/growing_agent.py` | `run`, `summary`, `check`, `decide`. Uses the RULE-V2 and V6 runners unchanged |
| `src/forecast.py` | the numbers in the plan, from published runs (CPU, under a minute) |
| `src/build_games.py`, `data/games.json` | the 1,045 stream games and 300 held-out games, with goals and file digests |

A chunk's folder holds `run.json` (settings and file digests), `records.jsonl` (one line per episode with all
actions; won stream games also keep their full run), `banks/` (every bank that was used), `errors.jsonl`,
`sessions.jsonl` (hours, GPU) and `summary.json`.

Records have the fields of RULE-V2, and also `chunk`, `phase`, `cond`, `position`, `bank_size`, `bank_sha256`,
`shown_same_type`, `shown_similarity` and `multi_action_answers` (answers with more than one action; the last one is
played).

Tests: `python -m pytest tests/test_alfworld_ladder_growing_bank.py` (CPU, a toy game and a stand-in for the model).
