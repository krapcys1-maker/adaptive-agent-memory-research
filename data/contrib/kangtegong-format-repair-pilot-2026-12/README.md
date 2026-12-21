# Pilot of the format repair for #466

The pilot planned on [#466](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/466): it only
measures how often the format repair fails. It says nothing about format or memory: one arm, 30 games, one seed.

## What was run

- **Runner:** `tools/alfworld_ladder/rule_v2/src/repair_agent.py` with `--format-repair 2`, at commit `5cd640e3` of the
  pull request that adds it (digest `831aa35d5c1a` in every record), through `guarded_run.py` (`11bcf4545d48`), on the
  unchanged `rule_agent.py`. An answer without an action tag that was not cut off was asked again, at most twice.
- **Games:** 30 of the 300 RULE-V2 games, the five per task type with the lowest sha256 of the game id, as fixed on #466
  before the run. `pick_games.py` prints the batch again; `batch.jsonl` is the one the run used.
- **Arm and seed:** `placebo`, seed 3, the V6 prompt (`--prompt v6`), 50 steps, 16 episodes in parallel.
- **Model:** `Qwen/Qwen3-4B-Instruct-2507-FP8`, revision `8591804`, vLLM 0.33.0 on one RTX 3090, with the flags of the
  RULE-V2 repeats on Qwen3-4B (`serve.sh`). 20 December 2026, 16:02 to 16:58 UTC.

## Result

From `analysis.py` (full output in [`output.txt`](output.txt)):

| | Count |
|---|---:|
| Episodes, steps | 30, 1,030 |
| Answers without a tag, not cut off, before repair | 59 (0.057 per step) |
| The same after repair | 1 (0.001 per step) |
| Steps repaired with an answer that has a tag | 56 of 59 |
| Steps that needed a second attempt | 4 |
| Model calls for repair | 63 (0.061 per step) |

The rule fixed on #466 was that answers without a tag stay at or below 0.012 per step after repair, the rate without
memory. They are at 0.001, so the repair stays as it is: at most two attempts. Of the three steps not repaired, two
ended with a cut-off answer and one still had no tag. Before repair the rate, 0.057 per step, is close to that of the
`placebo` arm of RULE-V2 on Qwen3-4B without repair (0.061 per step over seeds 0 to 2). Described only: 10 of the 30
games were won within 20 steps and 16 within 50.

## Files

| File | Content |
|---|---|
| `records.jsonl` | the 30 records, with the repair counts and the first answers of the repaired steps |
| `batch.jsonl` | the jobs of the run |
| `pick_games.py` | prints `batch.jsonl` again from `tools/alfworld_ladder/rule_v2/data/units.json` |
| `analysis.py` | the counts above, standard library only: `python data/contrib/kangtegong-format-repair-pilot-2026-12/analysis.py` |
| `output.txt` | its output |
| `serve.sh` | the vLLM server command |
| `run.log` | the runner's progress output |
