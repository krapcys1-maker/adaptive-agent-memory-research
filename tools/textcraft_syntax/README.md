# TextCraft: is a memory better than one sentence about commands?

An agent plays a small crafting game. Two solved examples from its memory raised the share of solved games from 67% to 82%
in an [earlier study](../../data/lab/textcraft-loop-v1/README.md), and from 81% to 90% after we made one message of the game
[clearer](../../data/lab/textcraft-clear-v1/README.md). This kit uses the clearer game. But the examples may only show how
to write a valid command. **So we compare them with one sentence and two invented examples of commands.** The question, the one test and
the decision table are in [PLAN.md](PLAN.md).

The work is split into **8 chunks per model**. A chunk is 127 games under four conditions = 508 episodes. Chunks are
independent, so each can run on a different machine. The game itself runs on the CPU.

| Model | Card | Time per chunk |
|---|---|---|
| `Qwen/Qwen3-4B-Instruct-2507-FP8` | 12 GB | about 8 hours on an RTX 3060 |
| `Qwen/Qwen3.5-9B`, BF16 | 24 GB | 6 to 10 hours on an RTX 3090 (a guess, see PLAN.md) |

## Set up

You need Linux or WSL with git and Python 3.12.

**1. The code.** The runner needs only the Python standard library.

```bash
git clone https://github.com/krapcys1-maker/adaptive-agent-memory-research ~/adaptive-agent-memory-research
```

**2. The recipes.** They are Minecraft 1.16.5 game data by Mojang. The repository below has no licence, so we do not copy
the files here and you should not publish them either. This fetches two small folders at a fixed commit:

```bash
git init -q ~/mc-1.16.5 && cd ~/mc-1.16.5
git config core.autocrlf false
git remote add origin https://github.com/InventivetalentDev/minecraft-assets
git sparse-checkout set data/minecraft/recipes data/minecraft/tags/items
git fetch --depth 1 --filter=blob:none origin 1b7a1d48b0343c0b8da80604598707df428dc32a
git checkout -q FETCH_HEAD
```

The runner compares the resulting game with a pinned digest and stops if anything differs. Look at the four prompts of one
game (no GPU needed):

```bash
cd ~/adaptive-agent-memory-research/tools/textcraft_syntax
python3 src/syntax_agent.py show --recipes ~/mc-1.16.5/data/minecraft --chunk 1
```

**3. vLLM,** in its own shell and its own environment.

```bash
python3.12 -m venv ~/vllm-server && source ~/vllm-server/bin/activate
pip install vllm==0.33.0
```

Both sections below write the server command to `~/serve.sh`, because the runner stores it with your results. Keep keys and
private paths out of that file, and give every flag only once. You may change the memory share, the port and the context
length (16,384 or more). The model, `--revision`, `--dtype` and the thinking setting must stay.

## 24 GB card: Qwen3.5-9B

**1. Start the server** in the shell with vLLM. For one card:

```bash
cat > ~/serve.sh <<'END'
VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0 \
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.5-9B \
  --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a --dtype bfloat16 --host 127.0.0.1 --port 8001 \
  --max-model-len 16384 --gpu-memory-utilization 0.90 --seed 0 \
  --language-model-only --default-chat-template-kwargs '{"enable_thinking": false}'
END
bash ~/serve.sh
```

We have not tried this on one card. If it runs out of memory, lower `--parallel` below and tell us in the issue.

**Two 24 GB cards** are the tested variant. It ran 1,800 episodes of [another study](../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md).
Use `--gpu-memory-utilization 0.85 --tensor-parallel-size 2` in the file above, and `--parallel 32` below.

**2. Check the difficulty,** in a second shell. Nobody has tried this model on these games. If the issue already links a good
result, skip this step.

```bash
cd ~/adaptive-agent-memory-research/tools/textcraft_syntax
python3 src/syntax_agent.py tune --recipes ~/mc-1.16.5/data/minecraft --model Qwen/Qwen3.5-9B --out runs/9b-tune \
  --server-command ~/serve.sh --parallel 24
```

These are 80 short episodes, about an hour (a guess). Post the last line in the issue. If it says "Go on with a chunk", go
on. Otherwise stop here: the 9B set does not start.

**3. Run a chunk,** for example chunk 3:

```bash
python3 src/syntax_agent.py run --chunk 3 --recipes ~/mc-1.16.5/data/minecraft --model Qwen/Qwen3.5-9B \
  --out runs/9b-chunk-3 --server-command ~/serve.sh --parallel 24 --tune-result runs/9b-tune
```

`run` refuses this model without `--tune-result`. It is the folder from step 2, or the `https://` link to the posted result
of somebody else. The runner checks a folder. It only writes down a link, so read the result first.

## 12 GB card: Qwen3-4B

**1. Start the server** in the shell with vLLM:

```bash
cat > ~/serve.sh <<'END'
VLLM_ATTENTION_BACKEND=FLASH_ATTN VLLM_USE_FLASHINFER_SAMPLER=0 \
python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3-4B-Instruct-2507-FP8 \
  --revision 8591804019c8b22094c3b5b4454e0edc05dffc98 --host 127.0.0.1 --port 8001 \
  --max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0
END
bash ~/serve.sh
```

**2. Run a chunk,** in a second shell, for example chunk 3. This model needs no `tune`.

```bash
cd ~/adaptive-agent-memory-research/tools/textcraft_syntax
python3 src/syntax_agent.py run --chunk 3 --recipes ~/mc-1.16.5/data/minecraft \
  --model Qwen/Qwen3-4B-Instruct-2507-FP8 --out runs/4b-chunk-3 --server-command ~/serve.sh --parallel 24
```

## Stopped, finished, checked

**Stopped?** Run the same command again. Finished episodes are kept. Episodes that fail (server error, empty answer) are
written to `errors.jsonl` and played again. They never count as lost games. An answer that reaches 2,048 tokens is not an
error: it counts as the agent's step. Do not edit the files of a run.

When the chunk is complete (CPU, under a minute):

```bash
export RECIPES=~/mc-1.16.5/data/minecraft
python3 src/syntax_agent.py check --recipes $RECIPES runs/4b-chunk-3       # must end with 0 problems
python3 src/syntax_agent.py summary --recipes $RECIPES runs/4b-chunk-3     # results, and the cause of every lost game
```

**Another model** is welcome as a separate set. Name its `--revision`. It gets numbers but no registered answer.

## Hand it in

1. Say in the issue which model and chunk you take. Then start, no need to wait for us.
2. Open a pull request that adds a folder like `data/contrib/textcraft-syntax-qwen3-4b-yourlogin-c3/` with everything from
   the chunk's folder except `run.lock` and `answers.jsonl.gz`, and a short `README.md`: GPU, anything unusual. Use
   relative paths only. If you ran `tune`, add its folder too. Hand in every chunk you started, also an unfinished one.
3. Keep `answers.jsonl.gz` until the study is closed. It holds every answer of the model, in case we need to look at one.
4. We run `check` on our side. A chunk with 0 problems is accepted.

With all eight chunks of one model in `runs/`, this gives the answer by the fixed rule:

```bash
python3 src/syntax_agent.py decide --recipes $RECIPES runs/4b-chunk-{1..8}
```

It checks and replays every chunk first. For fewer chunks, for a chunk with problems or for other settings it prints the
numbers without an answer. Chunks of different models or versions of the runner's files are refused.

## What the server confirms and what you declare

| Confirmed by the running server | Only declared, in `~/serve.sh` |
|---|---|
| name of the loaded model, vLLM version, context length | `--revision` and precision (`--dtype`) of the weights |
| it answers a simple question at once, so thinking is off | all other flags |

The runner reads the declared settings from your file and refuses wrong or repeated flags. It cannot see whether the server
was really started with that file. So start it with `bash ~/serve.sh`, and restart it after every change of the file.

## Files

| File | Content |
|---|---|
| [`PLAN.md`](PLAN.md) | question, decision table, conditions, games, the one test, power, limits |
| `src/syntax_agent.py` | `show`, `tune`, `run`, `check`, `summary`, `decide` |
| `src/textcraft.py` | the game: recipes, environment and the program that solves the stored games |
| `src/syntax_forecast.py` | the numbers in the plan, from two published runs (CPU, a few seconds) |

A chunk's folder holds:

| File | Content |
|---|---|
| `run.json` | model, revision, precision, all settings, vLLM version, the server command, the result of `tune` (9B), digests of the runner's files |
| `records.jsonl` | one line per episode: solved, all commands, the two stored games shown, block length, refused commands, cut-off answers, tokens |
| `starts.jsonl`, `errors.jsonl` | every start and every failed start of an episode |
| `sessions.jsonl` | start and end of each call, GPU, server command |
| `answers.jsonl.gz` | the full answers with token counts and the server's request ids. Stays with you |
| `summary.json` | results of the chunk and every lost game with its kinds of mistakes |

Tests: `python -m pytest tests/test_textcraft_syntax.py` (CPU, an invented set of recipes and a stand-in for the model).
Set `TEXTCRAFT_RECIPES` to your `data/minecraft` folder to run the two tests on the real games as well.

## Sources

The game follows TextCraft (Prasad et al. 2023, *ADaPT*, [arXiv 2311.05772](https://arxiv.org/abs/2311.05772)) in our own
re-implementation. The action instruction in the prompt is from AdaMEM (`yunx-z/AdaMEM`, Apache-2.0). Minecraft is a
trademark of Mojang. This project is not connected to Mojang or Microsoft.
