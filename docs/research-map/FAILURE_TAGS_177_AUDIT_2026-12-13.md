# Issue #177 — preliminary audit of 20 published failed episodes

**Status: both independent human review passes are complete and reconciled. B03: 10/10 rows match (0 disagreements). B07: 8/10 rows match exactly; L57 is a documented failure missed by the current rule, and L45 is not verifiable from the published record. The tagger output is unchanged for both rows.**

Date: 2026-12-13  
Scope: the observable portions of the conservative failure tags merged in [PR #333](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/333).  
Rule implementation reviewed: [`tools/alfworld_cpu/failure_tags.py`](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/tools/alfworld_cpu/failure_tags.py) at main commit `0489724ce5b0c94fc70ae25ee372f25bc0ca8e23`; file blob `fcedae42e5330b2844a1b7eba122e7f35ad2f511`. PR #333 was merged as `260c32a75617d06fdd5890aec9495237e2670a6f`.

## 1. Sources and selection

The two public v4 cell records were fetched from upstream `main`:

- [B03 r1, min_tokens=0](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl), 60 records, content blob `42443765e2312d1ff8c959fa4177cd24d9559eea`; 30 have `solved: false`. B03 uses the older `put X in/on Y` placement form.
- [B07 r1, min_tokens=8](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl), 60 records, content blob `8486bb9d6de96b0dd6c593175c5d4a2d8ad1d325`; 22 have `solved: false`. B07 uses the newer `move X to Y` placement form.

The sample reproduces the previously disclosed convenience rule: within each cell, filter to failed records, group by game `unit`, sort distinct unit paths lexicographically, then take the first failed record for each of the first ten units. This gives ten distinct failed game units from B03 and ten from B07. It is not a random sample. The selected arm is the first failed record for that unit in the file.

The action-sequence tags below were checked against the merged rule implementation. The records contain `actions`, per-episode metrics and a short evidence tail, but no per-step `observations` or `admissible_actions`. Consequently, this review can identify missing/empty action entries, but **cannot** verify whether a well-formed action was outside the full admissible set.

## 2. Selected records and candidate tags

Record line numbers are 1-based within each `records.jsonl`. Tags are not mutually exclusive. `format` is supported here by a `None` action in the sequence and a positive `invalid_no_action_tag` episode counter; it does not mean that out-of-list commands were checked.

| Cell / line | Arm | Game unit (after `~`) | Goal | Candidate tags from available record |
|---|---|---|---|---|
| [B03 L45](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L45) | none | `pick_clean_then_place_in_recep-Cloth-None-CounterTop-410` | clean some cloth and put it in countertop | format |
| [B03 L17](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L17) | none | `pick_clean_then_place_in_recep-Mug-None-CoffeeMachine-13` | clean some mug and put it in coffeemachine | format, search_exhausted |
| [B03 L4](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L4) | placebo | `pick_clean_then_place_in_recep-SoapBar-None-Cabinet-428` | put a clean soapbar in cabinet | format, skipped_transform, loop |
| [B03 L47](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L47) | none | `pick_clean_then_place_in_recep-Spatula-None-CounterTop-30` | clean some spatula and put it in countertop | format |
| [B03 L23](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L23) | none | `pick_cool_then_place_in_recep-Bowl-None-Shelf-5` | put a cool bowl in shelf | format, skipped_transform |
| [B03 L6](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L6) | none | `pick_cool_then_place_in_recep-Pan-None-DiningTable-11` | put a cool pan in diningtable | format, search_exhausted |
| [B03 L53](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L53) | none | `pick_cool_then_place_in_recep-Potato-None-Microwave-20` | put a cool potato in microwave | format, skipped_transform |
| [B03 L26](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L26) | none | `pick_heat_then_place_in_recep-Egg-None-Fridge-19` | put a hot egg in fridge | format, search_exhausted |
| [B03 L44](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L44) | placebo | `pick_heat_then_place_in_recep-Tomato-None-SideTable-28` | heat some tomato and put it in sidetable | format |
| [B03 L46](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B03-r1-mt0-fr0/records.jsonl#L46) | retrieved_task | `pick_two_obj_and_place-AlarmClock-None-SideTable-312` | find two alarmclock and put them in sidetable | format |
| [B07 L31](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L31) | none | `pick_clean_then_place_in_recep-Fork-None-SideTable-21` | put a clean fork in sidetable | format, skipped_transform, loop |
| [B07 L46](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L46) | none | `pick_clean_then_place_in_recep-Pan-None-CounterTop-22` | put a clean pan in countertop | format, skipped_transform |
| [B07 L30](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L30) | placebo | `pick_cool_then_place_in_recep-Mug-None-CoffeeMachine-26` | put a cool mug in coffeemachine | format, skipped_transform, loop |
| [B07 L36](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L36) | placebo | `pick_cool_then_place_in_recep-Potato-None-CounterTop-12` | cool some potato and put it in countertop | format |
| [B07 L53](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L53) | none | `pick_heat_then_place_in_recep-Cup-None-Cabinet-8` | put a hot cup in cabinet | format, skipped_transform |
| [B07 L47](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L47) | none | `pick_heat_then_place_in_recep-Egg-None-Fridge-20` | heat some egg and put it in fridge | format, loop |
| [B07 L28](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L28) | retrieved_task | `pick_heat_then_place_in_recep-Plate-None-CounterTop-5` | heat some plate and put it in countertop | format |
| [B07 L57](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L57) | retrieved_task | `pick_two_obj_and_place-AlarmClock-None-Desk-307` | put two alarmclock in desk | format |
| [B07 L45](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L45) | none | `pick_two_obj_and_place-Bread-None-Fridge-7` | find two bread and put them in fridge | format |
| [B07 L50](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/0489724ce5b0c94fc70ae25ee372f25bc0ca8e23/data/contrib/placebo-v4-B07-r1-mt8-fr0/records.jsonl#L50) | placebo | `pick_two_obj_and_place-SprayBottle-None-CounterTop-410` | put two spraybottle in countertop | format, two_object_bookkeeping |

## 3. Candidate counts and review notes

Counts below overlap because a failed episode can carry more than one observable tag.

| Tag | Positive records in the 20-record sample | Limitation |
|---|---:|---|
| `format` | 20 | All 20 contain at least one `None` action and a positive `invalid_no_action_tag` metric. Out-of-list admissibility is not observable without per-step admissible lists. |
| `skipped_transform` | 7 | Based on placement into the final goal receptacle before the required transform. B03's legacy `put ... in/on ...` and B07's `move ... to ...` forms are both represented. |
| `search_exhausted` | 3 | Each has 50 recorded steps and no `take` action for the goal object. |
| `two_object_bookkeeping` | 1 | Exactly one distinct target instance has a placement command into the goal receptacle; this is command-based, not verified environment state. |
| `loop` | 4 | At least five identical consecutive parsed actions (`LOOP_THRESHOLD = 5`). |
| `desklamp_procedure` | Not assessable | No selected record has a desk-lamp goal; B03/B07 v4 pools do not validate this tag. |

### Difference from the earlier exploratory pass

The earlier AI-assisted exploratory pass counted eight `skipped_transform` positives. Applying the merged rule's final-goal-receptacle condition gives seven. The known changed case is B03 L44 (tomato): the trace puts the tomato into the microwave as an intermediate step, heats it, then places it in the goal sidetable. That is not a skipped transform and is not tagged by the current rule. This is the correction requested in the maintainer review. The other previously reported sample counts remain: `loop` 4, `search_exhausted` 3 and `two_object_bookkeeping` 1. These are counts in this convenience sample, not precision, recall, agreement or causal estimates.

## 4. Explicit non-claims and requested independent check

This report was prepared with AI assistance from the public action records and the published rule implementation. Both independent human review passes have now been received: @2018cx checked the ten B03 records, and @kangtegong checked the ten B07 records. The B07 observations are reconciled in section 6: L57 is a documented two-object failure that the current command-based rule does not capture, while L45 is not established by the public record and therefore does not justify changing the candidate tag. The bounded 20-record manual check is now recorded; it is not an estimate of tag precision, recall, agreement rates or causal performance.

The independent reviewers were not authors of the tagger. This check is a bounded manual review of 20 selected records, not an estimate of tag precision, recall, agreement rates or causal performance.

The public files do not contain `observations[i].admissible_actions`; the minimum field needed to test out-of-list format violations is the admissible command list shown immediately before each action, aligned with `actions[i]`. The public B03/B07 sample also cannot validate `desklamp_procedure`. Those categories must remain unverified here.

No experimental result, model-performance estimate, calibrated tag accuracy, or acceptance completion is claimed.


## 5. Reproducible selection and tag output

Run from the repository root at source snapshot `0489724ce5b0c94fc70ae25ee372f25bc0ca8e23`:

```bash
python scripts/research/reproduce_failure_tags_177_sample.py
```

The script reads the two pinned `records.jsonl` files, filters `solved: false`, preserves source-file order when choosing the first failed record for each distinct `unit`, sorts those unit paths lexicographically, and selects the first ten per cell. It imports the merged `tag_failure` implementation, extracts the goal from the retained evidence string, and calls the tagger with `observations=None` because no per-step admissible-action list is present. It checks both the selected source lines and the expected tags for all 20 rows against this report, then prints each row plus tag totals as JSON.

The selection scan covers all failed records, not only the selected ten: B03 has 30 failed records across 13 distinct failed units; B07 has 22 across 11. **Neither cell contains a failed unit whose task prefix is `look_at_obj_in_light-` or `pick_and_place_simple-`**, so no such unit sorts ahead of the selected `pick_clean_then_place_in_recep-` units. The sorted failed-unit families present are the clean, cool, heat, and two-object placement families. The selected records remain a deterministic convenience sample, not a random sample.

## 6. Independent human check — B03 (13 December 2026)

Reviewer [@2018cx independently checked the ten B03 records against the original action logs](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/370#issuecomment-7668023827). The reviewer agrees with all candidate labels on all ten records and reports no label changes. This completes the B03 half of the 20-record check; the B07 half is recorded below.

| Tag | B03 positives | Recorded disagreements |
|---|---:|---:|
| `format` (missing action only) | 10/10 | 0 |
| `skipped_transform` | 3/10 | 0 |
| `search_exhausted` | 3/10 | 0 |
| `loop` | 1/10 | 0 |
| `two_object_bookkeeping` | 0/10 | 0 |
| `desklamp_procedure` | Not validated | Not assessed |

The reviewer also confirmed the evidence limits. B03 supports the missing-action part of `format`, not out-of-admissible-list detection, and contains no desk-lamp goal in this sample. The reviewer did not identify additional missing tags or false-positive tags among the ten candidate rows.

### Command evidence versus environment outcome

Two B03 records need explicit interpretation notes so a command tag is not mistaken for a confirmed environment state:

- **B03 L45 (cloth):** the published record's short `evidence` tail includes `take cloth 1 from countertop 1 -> Nothing happens`, as @2018cx confirmed against the original action log. The archive still does not provide a full per-step observation trace. The current `search_exhausted` rule looks for the presence of a pickup command, not whether pickup succeeded. The absence of that tag therefore does not prove that the cloth was successfully picked up.
- **B03 L46 (two alarm clocks):** the log contains placement commands for two distinct alarm clocks, but the available record does not establish that both placements succeeded. The `two_object_bookkeeping` rule is based on the recorded commands and distinct target instances, not verified post-action world state.

B03 is independently checked with zero recorded disagreements. The B07 reviewer independently checked all ten records: eight rows match the candidate tags exactly; L57 is a known failure missed by the current rule, while L45 is not established by the public evidence. Their final dispositions follow:

| B07 line | Reviewer tags | Candidate tags | Current disposition |
|---|---|---|---|
| L31 | format, skipped_transform, loop | same | match |
| L46 | format, skipped_transform | same | match |
| L30 | format, skipped_transform, loop | same | match |
| L36 | format | same | match |
| L53 | format, skipped_transform | same | match |
| L47 | format, loop | same | match |
| L28 | format | same | match |
| L57 | format, two_object_bookkeeping | format | Known rule miss: no placement command exists, so the current rule correctly emits no `two_object_bookkeeping` tag. |
| L45 | format, two_object_bookkeeping | format | Not established by public record: no retained state trace proves the second placement failed; candidate `format` stands. |
| L50 | format, two_object_bookkeeping | same | match |

**B07 L57:** the public action sequence contains no placement command for an alarm clock into the goal desk. The reviewer confirms that neither alarm clock was placed. The implementation's `_two_object_failure` requires exactly one distinct target instance to have a placement command into the goal receptacle; on the recorded sequence, this condition is false. The reviewer’s additional `two_object_bookkeeping` label therefore identifies a real two-object failure that the current rule does not cover. This is a known rule-coverage miss, not an incorrect tag emitted by the implementation.

**B07 L45:** the public action sequence contains two distinct placement commands, `move bread 1 to fridge 1` and `move bread 2 to fridge 1`. The current tagger counts those commands, not whether the environment accepted them, so it does not emit `two_object_bookkeeping`. The retained evidence tail contains only the subsequent `examine fridge` replies and does not preserve either move's result. The reviewer reported that only one bread ended up in the fridge, but no separate state trace or result log was available. The public record therefore cannot establish that the second move failed; the candidate `format`-only output stands, and this row is classified as not verifiable rather than a confirmed tagger disagreement.

**B07 L47:** the reviewer notes that the egg is heated at step 15 and then cooled in the fridge at step 17 before placement. The current rule checks that heating precedes placement; it does not inspect this later cooling step or establish the final temperature. The candidate tags therefore remain unchanged, and this sequence is a separate rule-coverage limitation.

The reviewer initially marked 10/10 `format`, 4/10 `skipped_transform`, 3/10 `loop`, and 3/10 `two_object_bookkeeping` positives in B07. The first three counts match the candidate output. The two extra reviewer markings for `two_object_bookkeeping` are now dispositioned: L57 is a confirmed two-object failure outside the current rule's placement-command condition (a known missed failure), while L45 is not verifiable from the public record. The implementation's reproducible B07 `two_object_bookkeeping` output therefore remains 1/10; the human review separately records one known rule miss and one unverified case. Across the candidate table, the reproducible counts remain 20 `format`, 7 `skipped_transform`, 3 `search_exhausted`, 4 `loop`, and 1 `two_object_bookkeeping`.

The B03/B07 split was accepted by NIA, the project's assistant bot, in [issue #177](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/177#issuecomment-7668052577). The 20-record manual-review component of #177 is now documented; the issue remains open for the separate exploratory arm analysis and other outstanding work. **PR #370 remains Draft pending review of this reconciled report update.**
