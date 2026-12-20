# ScienceWorld pilot on Qwen3-4B: 120 episodes (#182)

The pilot of [#182](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/182), run with the runner of
#473 (`tools/scienceworld/src/sw_pilot.py`). Exploratory: 30 `dev` variations, one seed, no interval. On #182 the
laboratory reads it as Qwen3-4B at the floor on these variations, so it is not evidence about memory.

## What was run

- **Variations:** 30 `dev` variations of ScienceWorld 1.2.3, `easy` preset, picked by `sw_pilot.py pick` (one per task
  type; none played by a model before; none whose shown walkthroughs copy its gold path). They are in `units_a.jsonl`
  and `units_b.jsonl`, 15 each, one file per GPU.
- **Arms:** `none`, `placebo` and `retrieved_task` on 18 December 2026 (90 episodes), `mismatched` on 19 December (30
  episodes), UTC. Seed 0.
- **Model:** `Qwen/Qwen3-4B-Instruct-2507-FP8`, revision `8591804`, vLLM 0.33.0, one RTX 3090 per units file. The server
  command is `serve.sh` (`--max-model-len 40960 --gpu-memory-utilization 0.85 --enforce-eager --seed 0`). Sampling as in
  the runner: temperature 0.7, max_tokens 2048, min_tokens 8. Eight episodes in parallel per GPU.
- **Runner:** for the first 90 episodes, the files `tools/scienceworld/src/sw_pilot.py`, `tools/scienceworld/src/sciworld.py`
  and `tools/experience_memory/` were the same as at `167aa57`; the local commit that ran them was rebased before it was
  pushed, and only `sw_tools.py` changed in between. The `mismatched` arm ran at `657c2a0`. Both commits are on main
  through #473.
- **Bank:** the `train` rows of `sw_tools.py survey --split train` (ScienceWorld 1.2.3, `easy`), with the 3,582
  walkthroughs that both replays solved. That file is 48 MB and not included; `survey` makes it again (sha256
  `ec0c4d4f5ed284d26f44ba7ff59dd722cb53ec8c501498f648cfff9086320eb9`).

## Notes

- **Bank fingerprint.** The units files record `0caf28a92e2515d2`, the fingerprint of the runner at the time: a sha256 of
  the walkthroughs' ids in bank order. Since #473 the fingerprint also covers each walkthrough's content; for the same
  bank it is `e9463f36cb3070c4`. So the current `run` refuses these units files; `pick` makes them again with the new
  fingerprint.
- **boil/18.** In the first pass, `none` and `retrieved_task` of boil/18 stopped at the episode time limit of 5,400
  seconds, at steps 118 and 108, while eight episodes ran on the GPU (`logs/run_a.log`). An error is not written, so
  both were run again alone, with the same seeds, and took 4,205 and 4,284 seconds (`logs/run_a_retry.log`).
- **Best score.** Three rows (boil/18 with `placebo`, chemistry-mix-paint-secondary-color/19 and find-living-thing/221
  with `mismatched`) ended on their first action with a wrong focus and hold `best_score` −100, as the runner of the
  time wrote it. `summary` reads the best score from each row's `scores`, with the starting 0, so these count 0 (#473).
- **Rows without a bank field.** The rows were written before #473 added `bank` to each row. They all have the same
  settings and preset, so `summary` reads them as one run.
- Two episodes of a technical trial before the pilot are not included.

## Files

| File | Content |
|---|---|
| `records.jsonl` | the 120 result rows, one per (variation, arm, seed), sorted |
| `transcripts.jsonl.gz` | every episode's answers, actions, observations and scores, in the same order |
| `units_a.jsonl`, `units_b.jsonl` | the two units files that `run` read |
| `summary.md` | `python tools/scienceworld/src/sw_pilot.py summary --results data/contrib/scienceworld-pilot-qwen3-4b-kangtegong/records.jsonl` at main |
| `serve.sh` | the vLLM server command |
| `logs/` | the progress output of the four `run` calls and of the rerun |
