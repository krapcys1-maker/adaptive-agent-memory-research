# ANT-CEIL-2 — Claude Haiku 5.5 without memory in ALFWorld

Stop this follow-up on Haiku. Both baseline rates exceed the 85% threshold.

A feasibility pilot on the same 52 development games in two prompt conditions. The normal prompt lists admissible
actions. The HARD prompt gives the command grammar and requires the agent to generate an action. Each episode had
a limit of 50 steps and no memory block. The agent was asked for one playable action per response.
[Public protocol and decision](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/304)

| Condition | Solved / scored | Missing of 52 | Solve rate | 95% Wilson interval | Weighted to W2 task mix | Steps without a valid action tag / steps |
|---|---:|---:|---:|---|---:|---:|
| Normal | 46/52 | 0 | 88.5% | 77.0% to 94.6% | 92.2% | 0/791 |
| HARD | 45/52 | 0 | 86.5% | 74.7% to 93.3% | 86.1% | 0/905 |

## Decision and uncertainty

The frozen rule requires at least 50 scored games in each condition. It chooses the normal condition if its scored
rate is at most 85%, then HARD if its scored rate is at most 85%. The point estimate governs the decision.

- Normal missing-data bounds 88.5% to 88.5%. The Wilson interval includes 85%.
- HARD missing-data bounds 86.5% to 86.5%. The Wilson interval includes 85%.

Paired HARD minus normal was -0.019 (-1.9 percentage points) across 52 games completed in both conditions. There were 2 HARD-only and 3 normal-only successes.

## By task type

| Task type | Normal solved / scored | HARD solved / scored |
|---|---:|---:|
| `pick_and_place_simple` | 18/18 | 18/18 |
| `pick_clean_then_place_in_recep` | 12/17 | 13/17 |
| `pick_two_obj_and_place` | 16/17 | 14/17 |

## Action errors and token use

| Condition | Invalid actions / steps | Truncations | Input tokens | Output tokens |
|---|---:|---:|---:|---:|
| Normal | 21/791 | 0 | 1,103,852 | 68,880 |
| HARD | 171/905 | 0 | 1,137,763 | 94,709 |

## Recorded API usage

| Phase | HTTP attempts recorded | Booked USD |
|---|---:|---:|
| Smoke | 39 | 0.003654 |
| Main | 1696 | 0.305956 |

## Provenance

| Evidence | SHA-256 |
|---|---|
| Protocol | `8fa6527c2d5ad41ae6d721766045c4576cbc8a1049e878a280c12e1bb0953cec` |
| Freeze manifest | `214b61bc6e493415102ba33a46e7e497001cff2ea2604b22c6ca9201ceefc0fd` |
| Main batch | `65be479499a2c15f5f60e2136b37aeb572833faa2979294085ae657d6925781a` |
| Main records | `8030a7985f8bd593d72b5072bace4557a592be67d43a59723cdf604f42f1258d` |

- One no-memory episode per game and condition. The four smoke episodes are separate from the measurement.
- The Claude API uses default sampling and offers no sampling seed. The 52 development games represent three task types.
- The pilot measures baseline task performance. The memory comparison requires its own planned treatment and control.
- Paired HARD minus normal is descriptive and uses complete pairs. The decision uses the two condition rates.

## Original instrument (ANT-CEIL-1)

ANT-CEIL-1's technical test stopped with 0 of 4 scored episodes. All 15 API attempts returned
`reasoning_extraction`. The inherited prompt requested that the model output step-by-step reasoning in tags.
The original main measurement never started. The lab retained the stopped pilot as `external_run:f0af716ab8f35b1c`.
The recorded cost of the original technical test was USD 0.0007148.

ANT-CEIL-2 uses a new instrument suffix that asks solely for the action to execute. The plan was separately
reviewed and preregistered. The approved upper limits apply across both versions.
[Public record of the change](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/304#issuecomment-7412435270)
· [Anthropic's API refusal documentation](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback#keep-reasoning-in-thinking-blocks)

## Independent calculation by the lab

The lab ingested this as a descriptive pilot with report receipt `external_run:3eed4e4a2261fcd3` and preregistration
`external_run:0541cca3fd072ef9`. It recomputed the descriptive paired counts and contrast from the saved episodes.
The [per-game CSV](per_unit.csv) contains all 104 scheduled rows with the scored flag, outcomes and diagnostic counts.
The [frozen protocol](action-only-plan.md) and [provenance](provenance.json) record the study version and input digests.
