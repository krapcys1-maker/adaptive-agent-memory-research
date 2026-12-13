# Issue #177 — preliminary audit of 20 published failed episodes

**Status: AI-assisted pre-review only. The independent human hand-check requested by issue #177 is still outstanding.**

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
| `two_object_bookkeeping` | 1 | Exactly one distinct target object is placed in the goal receptacle. |
| `loop` | 4 | At least five identical consecutive parsed actions (`LOOP_THRESHOLD = 5`). |
| `desklamp_procedure` | Not assessable | No selected record has a desk-lamp goal; B03/B07 v4 pools do not validate this tag. |

### Difference from the earlier exploratory pass

The earlier AI-assisted exploratory pass counted eight `skipped_transform` positives. Applying the merged rule's final-goal-receptacle condition gives seven. The known changed case is B03 L44 (tomato): the trace puts the tomato into the microwave as an intermediate step, heats it, then places it in the goal sidetable. That is not a skipped transform and is not tagged by the current rule. This is the correction requested in the maintainer review. The other previously reported sample counts remain: `loop` 4, `search_exhausted` 3 and `two_object_bookkeeping` 1. These are counts in this convenience sample, not precision, recall, agreement or causal estimates.

## 4. Explicit non-claims and requested independent check

This report was prepared with AI assistance from the public action records and the published rule implementation. It is **not** a human hand-check and does **not** complete the second acceptance item in [issue #177](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/177).

Please have a person who did not write the tagger independently inspect the 20 linked records and record disagreements, corrections or confirmation in this PR:
- @2018cx — B03's ten selected records;
- @kangtegong — B07's ten selected records;
- project maintainers — please confirm whether this split satisfies the requested independent hand-check once the human review is recorded.

The public files do not contain `observations[i].admissible_actions`; the minimum field needed to test out-of-list format violations is the admissible command list shown immediately before each action, aligned with `actions[i]`. The public B03/B07 sample also cannot validate `desklamp_procedure`. Those categories must remain unverified here.

No experimental result, model-performance estimate, calibrated tag accuracy, or acceptance completion is claimed.
