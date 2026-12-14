# Independent re-check of RULE-V2 on Qwen3-4B (#365)

A re-check of [`rulev2-qwen3-4b-krapcys1-maker-b1-15`](../rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md), the
300-game, six-arm run that the preprint draft (#342) reports for Qwen3-4B. CPU only.

- Step 1 of the issue: the package's own `recheck.py`, run unchanged in its folder. Its output is in
  `recheck_py_output.txt`. Its rates, differences and gain/loss counts equal those from `check.py`. Its intervals are
  the clustered Wald intervals of the package README; the table below sets them beside my bootstrap intervals.
- `check.py` is my own code (standard library only). It does not reuse the package's `recheck.py`.
- The replay (step 4 of the issue) runs the `play` function of the package's own `replay.py`, through a small driver,
  `replay_recycled.py`, for the reason below.

```bash
python data/contrib/kangtegong-rulev2-qwen-recheck-2026-12/check.py        # about 6 s, writes the text in output.txt
python data/contrib/kangtegong-rulev2-qwen-recheck-2026-12/replay_recycled.py \
    --data-root "$ALFWORLD_DATA/json_2.1.1" --workers 6                    # needs ALFWorld 0.4.2 / TextWorld 1.7.0
```

**The replay needs disk space.** The issue says a laptop is enough, but `replay.py` as published needs about 78 GB of
free disk:
- TextWorld's planner (`fast_downward.load_lib`) copies its 34.7 MB library into a temporary folder for every game it
  loads;
- the copy is deleted at once but stays mapped until the worker process exits, so its space is not returned;
- `replay.py` keeps its workers for the whole run, so 2,244 episodes hold about 78 GB.

With 26 GB free it stopped after 6 minutes with "No space left on device".

`replay_recycled.py` imports `play` from the package's `replay.py` unchanged and restarts each worker after 20
episodes, which keeps the peak under 1 GB per worker. The same applies to the GPU runner: a long `rule_agent.py run`
holds 34.7 MB per finished episode until it exits.

## Result

Everything I checked agrees with the package. `check.py` reports 0 problems. The replay reproduces `won`, the winning
step and the step count in 1,800/1,800 main episodes, 350/350 stage-1 episodes and 94/94 aborted HARD-mode episodes
(`replay_output.txt`).

| Comparison (20 steps) | Difference | Gains / losses | Package: adjusted interval | Bootstrap: adjusted interval | Reading |
|---|---:|---|---|---|---|
| `retrieved_task` − `type_rule` | +0.157 | 63 / 16 | [+0.081, +0.233] | [+0.080, +0.233] | difference, both |
| `type_rule_bare` − `none` | +0.077 | 42 / 19 | [+0.018, +0.136] | [+0.020, +0.138] | difference, both |
| `retrieved_self` − `retrieved_task` | −0.053 | 34 / 50 | [−0.125, +0.018] | [−0.124, +0.015] | inconclusive, both |
| `retrieved_task` − `placebo` | +0.233 | 77 / 7 | [+0.174, +0.293] | [+0.174, +0.294] | difference, both |

The bootstrap resamples the 94 floor plans (20,000 draws, fixed seed) and takes percentile intervals at 98.75%
(Bonferroni for the four comparisons). The package uses a clustered Wald interval. The two methods agree to within
0.003 on every bound, so no reading changes. The same holds for the seven descriptive differences at 20 and 50
steps (`output.txt`, section 5).

## What else was checked

- The digests in `card.json` match `records.jsonl` and the seven instrument files on `main`.
- Each of the 1,800 batch jobs has exactly one record: 300 games (exactly `rule_v2/data/units.json`), six arms,
  seed 0.
- `solved` equals "won within 20 steps" in all 1,800 records. A won episode ends at its winning step.
- **The shown walkthroughs.** I recomputed the two entries of every `retrieved_task` and `retrieved_self` episode
  from the goal text with the goal-word overlap rule. They match `memory_sources` in 300/300 and 300/300.
  - The goal text comes from `v6/data/unit_goals.json`, and it equals the goal in each record.
  - No shown walkthrough comes from the evaluated game's own task folder.
- **The self bank.** It is exactly the 158 won stage-1 games, and its steps are the recorded stage-1 actions. Stage 1
  won 92 of 350 games within 20 steps (0.263), inside the band [0.15, 0.85].
- The per-type table and the untagged-answer rates (0.012, 0.073, 0.115, 0.050) equal the README.
- The largest length difference from the `retrieved_task` block is 0.0115, inside the 0.03 contract.

## One reading sits on the margin

`retrieved_self` − `retrieved_task` misses equivalence by 0.004–0.005: its lower bound is −0.125 (package) or −0.124
(bootstrap), against a margin of −0.12. Under the paper's rule (the adjusted two-sided interval must lie inside
±0.12), "inconclusive" is right.

The same data read differently under other common conventions:
- two one-sided tests at the same family-wise level use the 97.5% interval, [−0.117, +0.007], which reads
  "equivalent";
- within 50 steps, own experience is below the expert walkthroughs, −0.063 [−0.116, −0.013] (descriptive).

So the C19 sentence in #342 is correct as written. It should not be read as evidence either for or against "own
experience is as good as expert walkthroughs" on this model.

The descriptive `type_rule` − `none` (+0.053) is also on an edge. Its lower bound is −0.001 in the package and exactly
0.000 in the bootstrap (3.0% of draws are at or below 0). It touches zero but does not exclude it.

## Environment

- `check.py`: Python 3.13.5, standard library.
- Replay: Python 3.12, ALFWorld 0.4.2, TextWorld 1.7.0, game archive from `alfworld-download`, 6 workers on a 20-core
  Linux machine, 34 minutes.
