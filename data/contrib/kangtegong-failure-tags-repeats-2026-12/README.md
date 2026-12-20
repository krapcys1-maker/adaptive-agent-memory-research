# Failure tags on the RULE-V2 repeats of both Qwen models

Status: descriptive analysis of published records, for the failure analysis in §6 of the preprint draft (#342), which
says that the Qwen3.5-9B repeat "has not been tagged with these rules". Not registered. No GPU, no model calls, no
frozen file touched.

It extends [`kangtegong-failure-tags-2026-12`](../kangtegong-failure-tags-2026-12/) (Qwen3-4B seed 0, #384) to the
other five runs of RULE-V2 on the same 300 games, with the same rules and the same code:

- Qwen3-4B seeds 1 and 2 (#403, laboratory run): `data/contrib/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/`;
- Qwen3.5-9B seed 0 (#399): `data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/`;
- Qwen3.5-9B seeds 1 and 2 (#446): `data/contrib/rulev2-qwen35-9b-kangtegong-seeds-1-2/`.

The seeds 1 and 2 runs have four arms (`none`, `placebo`, `type_rule`, `retrieved_task`); the seed 0 runs have six.

## Reproduction

From a full checkout, with any recent Python 3 (standard library only):

```sh
python data/contrib/kangtegong-failure-tags-repeats-2026-12/failure_analysis.py
```

Its full output is [`output.txt`](output.txt); every number below comes from it. The script loads the functions of
`kangtegong-failure-tags-2026-12/failure_analysis.py` (the merged tagger `tools/alfworld_cpu/failure_tags.py`, the
20- and 50-step windows, the intervals clustered by floor plan) and uses them unchanged; that package is not edited.
Each seed is tagged on its own. A game counts as failed if it was not won within the window, and its tags use only the
actions inside the window. Intervals are 95% intervals of the paired difference over the same 300 games, not adjusted
for the number of comparisons.

## The six runs side by side

`retrieved_task` − `type_rule` (the padded procedure card), in the share of the 300 games:

| Run | Window | Failed | Failed without picking up the target | Failed after skipping a transform | Games only the walkthroughs won: card episode without a pickup |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B seed 0 | 20 | −0.157 [−0.216, −0.097] | −0.173 [−0.233, −0.113] | +0.027 [+0.010, +0.043] | 46 of 63 |
| Qwen3-4B seed 1 | 20 | −0.127 [−0.186, −0.068] | −0.177 [−0.245, −0.109] | +0.033 [+0.012, +0.054] | 41 of 62 |
| Qwen3-4B seed 2 | 20 | −0.133 [−0.195, −0.071] | −0.150 [−0.220, −0.080] | +0.033 [+0.012, +0.054] | 47 of 63 |
| Qwen3.5-9B seed 0 | 20 | −0.137 [−0.198, −0.075] | −0.107 [−0.155, −0.058] | −0.013 [−0.031, +0.004] | 36 of 63 |
| Qwen3.5-9B seed 1 | 20 | −0.177 [−0.241, −0.112] | −0.143 [−0.193, −0.094] | −0.003 [−0.036, +0.029] | 42 of 73 |
| Qwen3.5-9B seed 2 | 20 | −0.137 [−0.193, −0.080] | −0.113 [−0.168, −0.058] | −0.003 [−0.018, +0.011] | 36 of 62 |
| Qwen3-4B seed 0 | 50 | −0.040 [−0.097, +0.017] | −0.120 [−0.175, −0.065] | +0.037 [+0.016, +0.058] | 31 of 49 |
| Qwen3-4B seed 1 | 50 | −0.067 [−0.125, −0.008] | −0.080 [−0.130, −0.030] | +0.027 [+0.005, +0.048] | 29 of 58 |
| Qwen3-4B seed 2 | 50 | −0.017 [−0.087, +0.054] | −0.067 [−0.130, −0.004] | +0.037 [+0.016, +0.058] | 24 of 50 |
| Qwen3.5-9B seed 0 | 50 | −0.077 [−0.125, −0.029] | −0.050 [−0.080, −0.020] | −0.027 [−0.051, −0.002] | 20 of 42 |
| Qwen3.5-9B seed 1 | 50 | −0.083 [−0.132, −0.034] | −0.057 [−0.093, −0.021] | −0.013 [−0.041, +0.014] | 20 of 45 |
| Qwen3.5-9B seed 2 | 50 | −0.100 [−0.150, −0.050] | −0.083 [−0.124, −0.043] | −0.033 [−0.060, −0.006] | 24 of 46 |

- **The walkthroughs' lead over the card lies in the search, on both models and every seed.** Within 20 steps they
  have fewer failures without a pickup of the target in all six runs. Of the games only the walkthroughs won, the card's
  episode never picked up the target in 41 to 47 of 62–63 for Qwen3-4B and in 36 to 42 of 62–73 for Qwen3.5-9B.
- **The card removes skipped transforms on both models.** `type_rule` − `none`, skipped transforms within 20 steps:
  −0.050 [−0.079, −0.021] and −0.050 [−0.078, −0.022] for Qwen3-4B seeds 1 and 2, and −0.097, −0.120 and −0.123
  for Qwen3.5-9B seeds 0 to 2; failed searches move little (between −0.063 and −0.010).
- **The models differ in what the walkthroughs do for transforms.** For Qwen3-4B the walkthroughs leave more skipped
  transforms than the card in every seed and window (+0.027 to +0.037). For Qwen3.5-9B they leave as few or fewer
  (−0.003 to −0.033). This fits the lead within 50 steps: for Qwen3-4B the card's transforms offset part of the
  walkthroughs' search advantage, and the failure difference is −0.017 to −0.067, with an interval that includes zero
  in two of the three seeds; for Qwen3.5-9B it stays at −0.077 to −0.100, with every interval below zero.

## What the tags cannot show

The limits of [`kangtegong-failure-tags-2026-12`](../kangtegong-failure-tags-2026-12/README.md#what-the-tags-cannot-show)
hold here too:

- The tags read commands, not outcomes. `search_exhausted` means no `take` command for the target inside the window, and
  a `take` that failed still counts as a pickup.
- `format` fires whenever an action is missing. For Qwen3.5-9B these are cut answers, not answers without a tag, so it
  is not read here as a failure type.
- The hand check (#177, #370) did not validate `desklamp_procedure` or the out-of-list part of `format`, and found a
  two-object failure in which nothing was placed that no tag catches (#401). `output.txt` prints these columns, but no
  conclusion here rests on them.
- The seeds are repeats on the same games, bank and model, so they show how much one run moves, not how the result
  carries over to other games. The two models also differ in family and precision. This shows where the failures moved
  between arms, not why.
