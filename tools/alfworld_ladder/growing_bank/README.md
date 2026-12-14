# Growing bank: do wins from 300 games help more than wins from 50?

An agent plays 300 ALFWorld games and stores its wins. From the 26th game on it is shown the two most similar wins it
had when the current round of games began (rounds of 25 or 50 games). Then we test the same agent on 120 other games,
once with the wins of its first 50 games and once with the wins of all 300. **Does the larger bank help more, and is
the gain worth 250 more games?** The question, the test and the decision rule are in [PLAN.md](PLAN.md).

The work is split into **8 chunks**. A chunk is one complete repeat with its own games in its own order: 780
episodes, about 6 hours on two RTX 3090 (estimate). Take one chunk or several. Each can run on a different machine.

## What you need

- Linux or WSL with Python 3.12 (the earlier run used 3.12.11) and a GPU for `Qwen/Qwen3.5-9B` in BF16. The earlier run used two RTX 3090 (24 GB each).
- About 22 GB of free space in the temporary folder with 32 parallel episodes (34.7 MB per loaded game, freed every 20
  games).

The server and the games get separate environments, because their packages can conflict.

**1. The games and the code.** The runner itself needs only these two packages:

```bash
python3.12 -m venv ~/growing-bank && source ~/growing-bank/bin/activate
pip install alfworld==0.4.2 textworld==1.7.0
export ALFWORLD_DATA="$HOME/alfworld_data"  # the same folder in every shell you use
alfworld-download                           # creates $ALFWORLD_DATA/json_2.1.1
git clone https://github.com/krapcys1-maker/adaptive-agent-memory-research ~/adaptive-agent-memory-research
```

The runner compares the games of your chunk with our copy before it starts.

**2. The server,** in its own shell. Write the command to a file, because the runner stores it with your results. Keep
keys and private paths out of it.

```bash
python3.12 -m venv ~/vllm-server && source ~/vllm-server/bin/activate
pip install vllm==0.33.0
cat > ~/serve.sh <<'EOF'
VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0 \
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.5-9B \
  --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a --dtype bfloat16 --host 127.0.0.1 --port 8001 \
  --tensor-parallel-size 2 --max-model-len 16384 --gpu-memory-utilization 0.85 --seed 0 \
  --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'
EOF
bash ~/serve.sh
```

On one card, leave out `--tensor-parallel-size 2`. You may change the memory share, the port and the context length
(16,384 or more). The model, `--revision`, `--dtype` and the thinking setting must stay.

## Run one chunk

For example chunk 3, in a second shell:

```bash
source ~/growing-bank/bin/activate
export ALFWORLD_DATA="$HOME/alfworld_data" LADDER_VLLM=http://127.0.0.1:8001 LADDER_MODEL=Qwen/Qwen3.5-9B
cd ~/adaptive-agent-memory-research/tools/alfworld_ladder/growing_bank
python src/growing_agent.py run --chunk 3 --out runs/chunk-3 --server-command "$HOME/serve.sh" \
  --data-root "$ALFWORLD_DATA/json_2.1.1" --parallel 32
```

**Stopped?** Run the same command again. Finished episodes are kept, and the bank is built again from them. Do not edit
the files of a run. Episodes that fail (server error, empty answer, dead process) are written to `errors.jsonl` and
played again. They never count as lost games. If one episode fails five times while the server is up, the chunk ends
there; write in the issue. If the server comes back with another vLLM version, context length or thinking setting, the
run stops; start the server as before and continue.

When the chunk is complete:

```bash
python src/growing_agent.py check runs/chunk-3 --data-root "$ALFWORLD_DATA/json_2.1.1"    # CPU, replays every game
python src/growing_agent.py summary runs/chunk-3
```

`check` must end with `0 problems`.

**Another model** is welcome as a separate set of chunks, for example Qwen3-4B on a 12 GB card (about 15 hours per
chunk on an RTX 3060, estimate). Name its `--revision` in `~/serve.sh`. It does not enter the registered test. Our
forecast for it is small, so eight chunks may not settle it.

## Hand it in

1. Say in the issue which chunk you take.
2. Open a pull request that adds a folder like `data/contrib/growing-bank-qwen35-9b-yourlogin-c3/` with everything from
   the chunk's folder except `run.lock`, and a short `README.md`: GPU, anything unusual. Use relative paths only. Hand in
   every chunk you started, also an unfinished one.
3. We run `check` with the games on our side. A chunk with 0 problems is accepted. If there are problems, we say which,
   and the chunk stays listed without entering the test.

With all eight chunks in `runs/`, this gives the answer by the fixed rule:

```bash
python src/growing_agent.py decide runs/chunk-{1..8} --data-root "$ALFWORLD_DATA/json_2.1.1"
```

It checks and replays every chunk first. It gives no answer for fewer chunks, for a chunk with problems or for other
settings.

**What we cannot check without a GPU.** From your files we can replay every game, confirm the wins, rebuild the banks
and confirm which runs were shown. We cannot recompute what the model wrote, the length of the memory blocks in tokens,
or how many answers were cut off or had no action. The revision and precision are read from your `serve.sh`, not from
the server. We rely on you for these.

## Files

| File | Content |
|---|---|
| [`PLAN.md`](PLAN.md) | question, conditions, the one test, predictions, power, limits |
| `src/growing_agent.py` | `run`, `summary`, `check`, `decide`. Uses the RULE-V2 and V6 runners unchanged |
| `src/forecast.py` | the numbers in the plan, from published runs (CPU, under a minute) |
| `src/build_games.py`, `data/games.json` | the 1,045 stream games and 300 held-out games, with goals and file digests |

A chunk's folder holds:

| File | Content |
|---|---|
| `run.json` | model, revision, precision, all settings, ALFWorld, TextWorld and vLLM versions, the server command, digests of the runner's files |
| `records.jsonl` | one line per episode with all actions; won stream games also keep their full run |
| `banks/` | every bank that was used |
| `starts.jsonl`, `errors.jsonl` | every start and every failed start of an episode |
| `sessions.jsonl` | start and end of each call of `run`, GPU, server command |
| `summary.json` | results of the chunk, failed and interrupted starts per condition, and the games that the two banks decide differently |

Records have the fields of RULE-V2, and also `chunk`, `phase`, `cond`, `position`, `bank_size`, `bank_sha256`,
`attempt` (which start of this episode it was), `empty_repeats`, `shown_steps` (which steps of the two runs were shown),
`shown_same_type`, `shown_similarity` and `multi_action_answers` (answers with more than one action; the last one is
played). `truncated` counts answers cut off at 2,048 tokens. `untagged_not_truncated` counts the other answers that have
no complete action tag.

Tests: `python -m pytest tests/test_alfworld_ladder_growing_bank.py` (CPU, a toy game and a stand-in for the model).
