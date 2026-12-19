# #427 on Qwen3-4B: chunk 7

Chunk 7 of [`tools/textcraft_syntax`](../../../tools/textcraft_syntax/README.md) for
`Qwen/Qwen3-4B-Instruct-2507-FP8` (#427): 508 episodes.

**Check:** `python src/syntax_agent.py check --recipes <data/minecraft> <this folder>` reports 508 episodes and
0 problems. No episode failed, so there is no `errors.jsonl`. The chunk ran in one session, 3.76 hours from
2026-12-18 11:32:47 UTC.

**Setup**
- One RTX 3090 with `--max-model-len 16384 --gpu-memory-utilization 0.80 --enforce-eager --seed 0`, `--parallel 32`,
  vLLM 0.33.0. The server command is in `run.json`. Chunks 1, 3, 5 and 7 ran one after another on this card, while the
  other four ran on the second 3090.
- `sessions.jsonl` also lists the machine's two V100, because the runner records every GPU it sees. The server used
  only the one 3090.
- The weights are revision `8591804`, served from an offline Hugging Face cache.
- For part of this chunk the CPU was also busy with an unrelated job (no GPU). That can only have changed the speed.

**Files:** everything from the run folder except `run.lock` and `answers.jsonl.gz`. `summary.json` is the output of
`summary`. As the README asks, I keep `answers.jsonl.gz` until the study is closed.
