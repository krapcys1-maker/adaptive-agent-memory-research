# Failure tags on the report's runs that keep action logs (#177)

Status: descriptive analysis of published records, for the failure analysis that §6 of the preprint draft (#342)
marks as pending. Claimed in [#177](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/177).
Not registered: the tables below were chosen after a first look at the tag counts. No GPU, no model calls, no frozen
file touched.

Inputs, at main `dfd5758`:

- RULE-V2 on Qwen3-4B, six arms, 300 games each
  ([`rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl`](../rulev2-qwen3-4b-krapcys1-maker-b1-15/), blob `1566d4199ca6`);
- the volunteer cells B03 and B07 (`records.jsonl` blobs `42443765e231` and `8486bb9d6de9`);
- the merged tagger [`tools/alfworld_cpu/failure_tags.py`](../../../tools/alfworld_cpu/failure_tags.py), blob
  `fcedae42e533`, used as is.

The lab packages of V5B, V6 and W2 publish per-game tables but no action logs, so they cannot be tagged.

## Reproduction

From a full checkout, with any recent Python 3 (standard library only):

```sh
python data/contrib/kangtegong-failure-tags-2026-12/failure_analysis.py
```

Its full output is [`output.txt`](output.txt). Every number below comes from it.

A game counts as failed if it was not won within the window: 20 steps, the primary window of the RULE-V2 package, or
50 steps (descriptive). Its tags use only the actions inside that window, with the tagger's step limit set to the
window. Counts are per game, and one game can have several tags. Intervals are 95% intervals of the paired difference
over the same 300 games, clustered by floor plan (94 plans) as in the package's `recheck.py`. They are not adjusted
for the number of comparisons.

## Walkthroughs win by finding the object sooner

RULE-V2, within 20 steps, out of 300 games:

| Arm | Failed | Failed without picking up the target | Failed after skipping a transform |
|---|---:|---:|---:|
| `none` | 221 | 149 | 17 |
| `placebo` | 228 | 142 | 20 |
| `type_rule` | 205 | 133 | 1 |
| `type_rule_bare` | 198 | 145 | 2 |
| `retrieved_self` | 174 | 105 | 5 |
| `retrieved_task` | 158 | 81 | 9 |

- `retrieved_task` − `type_rule`: failures −0.157 [−0.216, −0.097]; failures without picking up the target
  (`search_exhausted`) −0.173 [−0.233, −0.113]. The gap in failed searches covers the whole gap in failures.
- Of the 63 games that `retrieved_task` won and `type_rule` lost within 20 steps, the `type_rule` episode never picked
  up the target in 46.
- The rule cards remove skipped transforms but barely help the search. `type_rule` − `none`: skipped transforms −0.053
  [−0.084, −0.023] (1 game against 17), failed searches −0.053 [−0.102, −0.005]. For `type_rule_bare` the failed
  searches do not move: −0.013 [−0.058, +0.031].
- The model's own episodes sit in between: `retrieved_self` − `retrieved_task` failed searches +0.080
  [+0.034, +0.126].

## Why the lead over the rule fades at 50 steps

The RULE-V2 README reports that walkthroughs beat the rule at 20 steps but not at 50. With 50 steps (descriptive), the
two strengths pull in opposite directions:

| Arm | Failed | Failed without picking up the target | Failed after skipping a transform |
|---|---:|---:|---:|
| `none` | 146 | 56 | 43 |
| `placebo` | 149 | 58 | 41 |
| `type_rule` | 125 | 67 | 3 |
| `type_rule_bare` | 115 | 56 | 3 |
| `retrieved_self` | 132 | 61 | 11 |
| `retrieved_task` | 113 | 31 | 14 |

- Walkthroughs still halve the failed searches: `retrieved_task` − `type_rule` −0.120 [−0.175, −0.065].
- The rule cards almost remove skipped transforms: `type_rule` − `none` −0.133 [−0.183, −0.084], against
  `retrieved_task` − `none` −0.097 [−0.136, −0.057]; `retrieved_task` − `type_rule` +0.037 [+0.016, +0.058].
- Net: `retrieved_task` − `type_rule` failures −0.040 [−0.097, +0.017].

## By task type (20 steps)

Failed / failed without picking up the target / failed after skipping a transform, per arm:

| Type | Games | `none` | `placebo` | `type_rule` | `type_rule_bare` | `retrieved_self` | `retrieved_task` |
|---|---:|---|---|---|---|---|---|
| `look_at_obj_in_light` | 50 | 40/28/0 | 40/29/0 | 31/17/0 | 31/18/0 | 30/23/0 | 25/18/0 |
| `pick_and_place_simple` | 46 | 12/11/0 | 13/12/0 | 16/13/0 | 14/12/0 | 11/10/0 | 7/7/0 |
| `pick_clean_then_place_in_recep` | 53 | 41/33/7 | 43/32/7 | 37/31/1 | 37/31/2 | 34/26/4 | 32/16/7 |
| `pick_cool_then_place_in_recep` | 49 | 46/40/4 | 44/35/6 | 42/36/0 | 41/39/0 | 28/23/0 | 22/15/0 |
| `pick_heat_then_place_in_recep` | 49 | 34/22/6 | 36/22/7 | 28/23/0 | 30/26/0 | 22/13/1 | 24/12/2 |
| `pick_two_obj_and_place` | 53 | 48/15/0 | 52/12/0 | 51/13/0 | 45/19/0 | 49/10/0 | 48/13/0 |

The search advantage of the walkthroughs is largest on the clean, cool and heat tasks. On the look-at tasks the rule
cards cut failed searches about as much as the walkthroughs. On the two-object tasks no arm helps.

## Sensitivity

- Blocks 1–14 only (before the run's interruption): `retrieved_task` − `type_rule` failed searches −0.189
  [−0.251, −0.127].
- 39 games had a retrieved episode, in either retrieval arm, from their own floor plan. Without them (261 games):
  −0.161 [−0.222, −0.100]. Seeing the same room does not explain the search advantage.

## Cells B03 and B07 (descriptive, 20 games, 50 steps)

| Cell | Arm | Failed | Failed without picking up the target | Failed after skipping a transform |
|---|---|---:|---:|---:|
| B03 | `none` | 11 | 4 | 3 |
| B03 | `placebo` | 11 | 3 | 3 |
| B03 | `retrieved_task` | 8 | 1 | 0 |
| B07 | `none` | 8 | 1 | 4 |
| B07 | `placebo` | 9 | 0 | 4 |
| B07 | `retrieved_task` | 5 | 2 | 0 |

Too few games for a comparison; the skipped transforms point the same way as in RULE-V2.

## What the tags cannot show

- The tags read commands, not outcomes. `search_exhausted` means no `take` command for the target inside the window,
  whether or not the object was ever seen, and a `take` that failed still counts as a pickup. Placement-based tags
  count commands, not successful placements (see #370).
- `format` fires whenever an action is missing. It follows the answer-format differences already noted in the RULE-V2
  README (65 games for `none`, 191 for `type_rule`), so it is not read here as a separate failure type.
- One model, one seed, descriptive intervals. This shows where the failures moved between arms, not why. Whether the
  walkthroughs help the search because they name typical places for objects of that kind is not tested here.
- The hand check (#177, #370) did not validate `desklamp_procedure` or the out-of-list part of `format`, and it found
  a two-object failure in which nothing was placed that no tag catches (B07 L57). `output.txt` prints these columns,
  but no conclusion here rests on them.
