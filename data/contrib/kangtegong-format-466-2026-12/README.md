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
- **Refused:** an answer the runner did not play, because it had no readable command or a command outside the
  admissible list (`invalid_actions`). It includes the untagged answers and the cut answers without a complete
  admissible command; a cut answer that already had one is played. In the replay, a step is refused if its command was
  not in the environment's admissible list before the step.
- **Named:** a refused command that is not "None", so the answer had a readable command.
- **Copy:** a named refused command that is exactly an action of a walkthrough. **Same form:** the same, but the object
  numbers may differ ("take soapbar 2 from countertop 1" for "take soapbar 1 from countertop 1").
- **Chance level:** the same count against the walkthroughs `retrieved_task` was shown in the same game and seed, in a
  condition that saw no walkthrough.

Counts are given per episode and per step, because episodes with walkthroughs are shorter. Paired differences are by
game (RULE-V2: game and seed), with 95% intervals clustered by floor plan, as in
[`kangtegong-failure-tags-2026-12`](../kangtegong-failure-tags-2026-12/). Episodes with errors are kept.

## Results

**Without memory, Qwen3-4B leaves out the action tag least.** Every block raises the untagged answers: from
0.39–0.50 per episode (0.011–0.013 per step) without memory to 1.93–2.37 (0.053–0.062) with the placebo, 1.35–1.66
(0.048–0.052) with goal-similar walkthroughs and 3.30 (0.101) with the procedure card. Other-type walkthroughs in V5B
give 1.83 (0.050). So for missing tags, memory − none works against memory. Cut answers do not follow this pattern:
Qwen3.5-9B has more cut answers per episode without memory than with walkthroughs (3.31 against 2.60 in RULE-V2) and
fewer per step (0.107 against 0.136). Qwen3.5-9B rarely gives untagged answers (29 in 4,200 episodes, at least one in every condition; at most about 0.01 per episode over the three seeds),
shows no placebo harm and has the largest gain over no memory.

**Walkthroughs add refused commands, many of them copied, and mostly by repeating the same command.**
`retrieved_task` minus `none`, per episode:

| | named refused | exact copies | same form |
|---|---:|---:|---:|
| Qwen3-4B, 900 games × seeds | +2.08 [+1.42, +2.75] | +1.28 [+0.71, +1.85] | +1.71 [+1.13, +2.30] |
| Qwen3-4B, two-object games (159) | +2.79 [+1.01, +4.57] | +0.77 [+0.15, +1.40] | +1.17 [+0.22, +2.12] |
| Qwen3.5-9B, 900 | +0.31 [−0.01, +0.63] | +0.39 [+0.19, +0.59] | +0.41 [+0.20, +0.62] |

The chance level is 8.1% of the named refused commands without memory and with the placebo, against 30.3% with
walkthroughs (Qwen3-4B). One command carries much of this: "use desklamp 1" is 641 of the 4,507 named refused commands
with walkthroughs. Without the "use desklamp" commands the extra named refused commands are +1.39 [+0.78, +1.99] and
the exact copies +0.58 [+0.35, +0.81], 42% of them. Counted once per episode, the different named refused commands
hardly change (+0.05 [−0.06, +0.15]), and the different copies rise by +0.15 [+0.10, +0.19]: the walkthroughs make the
agent repeat a refused command, often one it copied, rather than try more different ones. In the two-object games
copies explain less than half of the extra refused commands.

**Wasted steps explain about a third of the placebo harm.** Over V5B, V6, W2 and RULE-V2 seeds 0 to 2 (1,607 games of
Qwen3-4B), the placebo lost 209 games that no memory won and won 153 that no memory lost, a net loss of 56. If each extra
untagged or cut answer of the placebo episode had only cost a step, about 20 wins without memory would have passed the
step limit, equal to 36% of the net loss; the placebo lost 17 of those 20. This is an estimate, not a strict limit: the
loss is a net figure, and waste that the placebo would have had after the end of its own episode is not counted.

## Proposed control

**A format repair, the same in every condition.** When an answer has no action tag and was not cut, the runner asks
again with the same prompt and a new seed (from unit, arm, seed, step and a repair counter), up to two times, and uses
the first answer with a tag for that step. The step counts once. If both repairs fail, the step is wasted, as now. Two
attempts, because missing tags cluster: in Qwen3-4B's placebo episodes without cut answers, the step after an answer
without a command has none either in 270 of 1,360 cases (20%). Cut answers stay as they are, because the 2,048 tokens
are part of the agent's budget. Each row records the number of repaired answers and keeps the first answers.

A placebo matched on the broken-answer rate would have to be tuned on outcomes of the same model, would match a mean
rather than each game, and has no rate to match for Qwen3.5-9B. Repair removes the mechanism in every condition instead
of balancing it.

**Design.** First a pilot: the `placebo` arm with repair on 30 of the games, to measure how often a repair fails. Then
Qwen3-4B on the 300 games of V6, as RULE-V2 and its seeds; three new seeds; six arms: `none`, `placebo` and
`retrieved_task`, each with and without repair; 5,400 episodes. The extra model calls are 1–6% of steps. **Cost:** from
the recorded token counts of RULE-V2 on Qwen3-4B (71,642 tokens per episode without memory, 98,392 with the placebo and
77,105 with walkthroughs), about 445 million tokens before repairs.

**Checks and reading,** to be fixed before the run:

- With repair, untagged answers after repair stay at or below the rate without memory and without repair (about
  0.012 per step) in every arm; otherwise the run says nothing about format.
- The gain is mostly format if, with repair, `retrieved_task` − `none` falls to less than half of its value without
  repair, in the same games and seeds. The counts above predict the opposite.
- The placebo harm is format if, with repair, `placebo` − `none` moves to zero. This run cannot settle it: the pooled
  harm is about −0.035, and a change of that size between repair on and off needs about 3,000 games per arm.

## Files

| File | Content |
|---|---|
| `counts.py` | untagged, cut and refused answers per condition, per episode and per step, in every run above |
| `wasted_steps.py` | an estimate of how much of the placebo harm the extra wasted steps could explain |
| `replay_steps.py` | the CPU replay of the 8,400 RULE-V2 episodes (needs ALFWorld) |
| `replay_steps.jsonl.gz` | its output, one line per episode, sorted |
| `copies.py` | refused commands that copy a walkthrough, per condition and paired, from that output |
| `output.txt` | the output of the three standard-library scripts |
