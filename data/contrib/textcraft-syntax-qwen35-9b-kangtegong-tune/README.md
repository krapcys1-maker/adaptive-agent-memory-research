# #427 on Qwen3.5-9B: the `tune` run (too easy, no chunk started)

This folder is the `tune` step of [`tools/textcraft_syntax`](../../../tools/textcraft_syntax/README.md) for `Qwen/Qwen3.5-9B`
(#427): 40 games played twice, without help.

**Result:** 77 of 80 solved (0.96), outside 0.15–0.85. As the plan says, no chunk was started with this model.

- The three lost episodes are *nether brick slab* (both repeats) and *nether brick fence* (one repeat). All three ran
  to the 50-step limit.
- 77 answers reached 2,048 tokens and were cut off, in 17 episodes. The three lost episodes had 8, 17 and 18 of them.
  All other episodes with cut-off answers were solved.

**Check:** `python src/syntax_agent.py check --recipes <data/minecraft> <this folder>` reports 80 episodes and
0 problems. No episode failed, so there is no `errors.jsonl`.

**Setup**
- Two RTX 3090 with `--tensor-parallel-size 2 --gpu-memory-utilization 0.85`, `--parallel 32`, vLLM 0.33.0. The
  server command is in `run.json`.
- The machine also has two V100. `sessions.jsonl` lists them because the runner records every GPU it sees, but the
  server used only the two 3090.
- The weights are a local copy of revision `c202236`, the same files as in #399, #403 and #404. They were served under
  the name `Qwen/Qwen3.5-9B` from an offline Hugging Face cache.
- The 80 episodes took 16 minutes.

**Files:** everything from the run folder except `run.lock` and `answers.jsonl.gz`. As the README asks, I keep
`answers.jsonl.gz` until the study is closed.
