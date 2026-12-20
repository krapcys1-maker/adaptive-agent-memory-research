# Answer format and copied commands in the Qwen ALFWorld runs (#466)

Status: descriptive counts from published files, and a proposed control, for
[#466](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/466) and §6 of the preprint draft (#342).
Not registered: the counts and the comparisons were chosen after the runs. No GPU, no model calls, no frozen file
touched.

## Inputs

At main `6fe6969`:

- the per-episode files of V5B, V6, W2 (`data/lab/autolab-alfworld-ladder-r4-*/per_unit.csv`), #409
  (`data/lab/alfworld-relevance-v1/per_unit.csv`) and the two 285-game runs
  (`data/lab/alfworld-confirm-285-*/per_episode.csv`);
- the records of the RULE-V2 repeats: Qwen3-4B seeds 0 to 2
  (`data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/`, `-seeds-1-2/`) and Qwen3.5-9B seeds 0 to 2
  (`data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/`, `-seeds-1-2/`), 8,400 episodes;
- the expert bank `tools/alfworld_ladder/v6/data/bank.jsonl` and the model's own stage-1 wins in the two
  `build_records.jsonl` files.

## Reproduction

From a full checkout, with any recent Python 3 (standard library only):

```sh
python data/contrib/kangtegong-format-466-2026-12/counts.py
python data/contrib/kangtegong-format-466-2026-12/wasted_steps.py
python data/contrib/kangtegong-format-466-2026-12/copies.py
```

Their full output is [`output.txt`](output.txt); every number below comes from it. `copies.py` reads
`replay_steps.jsonl.gz`, which `replay_steps.py` makes by playing every recorded action again in ALFWorld 0.4.2 and
TextWorld 1.7.0 on a CPU:

```sh
python data/contrib/kangtegong-format-466-2026-12/replay_steps.py --data-root "$ALFWORLD_DATA/json_2.1.1" \
    --out replay_steps.jsonl --workers 6
```

All 8,400 episodes reproduce their recorded win, winning step and number of steps.

## Definitions

- **Untagged:** an answer without an action tag that was not cut (`untagged_not_truncated`).
- **Cut:** an answer stopped at 2,048 tokens (`truncated`).
- **Refused:** an answer whose command was not admissible (`invalid_actions`; it includes the other two). In the
  replay, a step is refused if its command was not in the environment's admissible list before the step.
- **Named:** a refused command that is not "None", so the answer had a readable command.
- **Copy:** a named refused command that is exactly an action of a walkthrough. **Same form:** the same, but the object
  numbers may differ ("take soapbar 2 from countertop 1" for "take soapbar 1 from countertop 1").
- **Chance level:** the same count against the walkthroughs `retrieved_task` was shown in the same game and seed, in a
  condition that saw no walkthrough.

Counts are given per episode and per step, because episodes with walkthroughs are shorter. Paired differences are by
game (RULE-V2: game and seed), with 95% intervals clustered by floor plan, as in
[`kangtegong-failure-tags-2026-12`](../kangtegong-failure-tags-2026-12/). Episodes with errors are kept.

## Results

**No memory breaks the format least.** For Qwen3-4B, every block raises the untagged answers: from 0.39–0.50 per
episode (0.011–0.013 per step) without memory to 1.93–2.37 (0.053–0.062) with the placebo and 1.35–1.66
(0.048–0.052) with goal-similar walkthroughs. Other-type walkthroughs in V5B give 1.83 (0.050). So in memory − none the
format works against memory. Qwen3.5-9B gives no untagged answers in any condition (at most 0.01 per episode), shows
no placebo harm and has the largest gain over no memory.

**Walkthroughs add refused commands, and most of them are copies.** `retrieved_task` minus `none`, per episode:

| | named refused | exact copies | same form |
|---|---:|---:|---:|
| Qwen3-4B, 900 games × seeds | +2.08 [+1.42, +2.75] | +1.28 [+0.71, +1.85] | +1.71 [+1.13, +2.30] |
| Qwen3-4B, two-object games (159) | +2.79 [+1.01, +4.57] | +0.77 [+0.15, +1.40] | +1.17 [+0.22, +2.12] |
| Qwen3.5-9B, 900 | +0.31 [−0.01, +0.63] | +0.39 [+0.19, +0.59] | +0.41 [+0.20, +0.62] |

The chance level is 8.1% of the named refused commands without memory and with the placebo, against 30.3% with
walkthroughs (Qwen3-4B). In the two-object games copies explain less than half of the extra refused commands.

**Wasted steps explain at most a third of the placebo harm.** Over V5B, V6, W2 and RULE-V2 seeds 0 to 2 (1,607 games of
Qwen3-4B), the placebo lost 56 more games than no memory. If each extra untagged or cut answer of the placebo episode had
only cost a step, at most 20 of those games would have been lost to the step limit.

## Proposed control

**One format repair, the same in every condition.** When an answer has no action tag and was not cut, the runner asks
once more with the same prompt and a new seed (from unit, arm, seed, step and a repair counter) and uses the second
answer for that step. The step counts once. If the second answer is broken too, the step is wasted, as now. Cut answers
stay as they are, because the 2,048 tokens are part of the agent's budget. Each row records the number of repaired
answers and keeps the first answers.

A placebo matched on the broken-answer rate would have to be tuned on outcomes of the same model, would match a mean
rather than each game, and has no rate to match for Qwen3.5-9B. Repair removes the mechanism in every condition instead
of balancing it.

**Design.** Qwen3-4B on the 300 games of V6, as RULE-V2 and its seeds; three new seeds; six arms: `none`, `placebo` and
`retrieved_task`, each with and without repair; 5,400 episodes. The extra model calls are 1–6% of steps.

**Checks and reading,** to be fixed before the run:

- With repair, untagged answers after repair stay below 0.005 per step in every arm; otherwise the run says nothing
  about format.
- The gain is mostly format if, with repair, `retrieved_task` − `none` falls to less than half of its value without
  repair, in the same games and seeds. The counts above predict the opposite.
- The placebo harm is format if, with repair, `placebo` − `none` moves to zero. This run cannot settle it: the pooled
  harm is about −0.035, and a change of that size between repair on and off needs about 3,000 games per arm.

## Files

| File | Content |
|---|---|
| `counts.py` | untagged, cut and refused answers per condition, per episode and per step, in every run above |
| `wasted_steps.py` | the most of the placebo harm that the extra wasted steps could explain |
| `replay_steps.py` | the CPU replay of the 8,400 RULE-V2 episodes (needs ALFWorld) |
| `replay_steps.jsonl.gz` | its output, one line per episode, sorted |
| `copies.py` | refused commands that copy a walkthrough, per condition and paired, from that output |
| `output.txt` | the output of the three standard-library scripts |
