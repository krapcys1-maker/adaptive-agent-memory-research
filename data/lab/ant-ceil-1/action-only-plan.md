# ANT-CEIL-2 — action-only ALFWorld ceiling probe

Planned on 2026-12-04. ANT-CEIL-1 stopped at its technical smoke test with 0 of 4 scored episodes. Its inherited prompt
asked for the model's reasoning in tags, and every response returned `reasoning_extraction`. The pilot's records and
preregistration are retained. The next protocol uses an instruction whose only requested output is the action the game
can execute. [Public protocol and decision](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/304)
· [Anthropic's API refusal documentation](https://platform.claude.com/docs/en/build-with-claude/refusals-and-fallback#keep-reasoning-in-thinking-blocks)

## Question and instrument

How often does Claude Haiku 5.5 solve an ALFWorld game with no memory block when the response consists of one action?
Both conditions use the same one-action suffix in the `action_only` arm. The normal condition supplies the list of
admissible actions. HARD supplies the command grammar. The emulator, observations, action parser, history length and
50-step budget are inherited from the pinned W2 instrument. The study keeps the settings of `claude-haiku-5-5` from
ANT-CEIL-1, including disabled thinking, medium effort, a 2,048-token limit per reply, and the API's default sampling.
The protocol uses the `train` sample detailed below. Its results describe this action-only prompt and environment.

## Sample and procedure

- 52 distinct development games, drawn from the existing pilot list, with 17 `pick_two`, 17 `clean`, and 18 `simple`
  games. Game families are disjoint from the W2 evaluation pool and from the memory bank.
- 104 planned main episodes. Each game is played once in the normal condition and once in HARD with no memory block.
- Separately, the two first games under both conditions supply four technical smoke episodes. The existing runner
  requires four scored rows, zero refusals, normal stopping modes, no thinking or cache blocks, the expected model,
  and a cost projection within the remaining study budget. Smoke episodes are excluded from the main analysis.
- Check the exact outgoing prompt with a local fake API under both conditions. This checks the plugin separately from
  the inherited prompt parity metric, because the plugin uses its own suffix as the reference for that metric.
- Bind the reviewed plugin, protocol and job list in the freeze manifest. Register the manifest's protocol hash in the
  lab before any hosted episode. Main starts on a passing smoke decision for this exact plan and batch.

## Outcome and decision

Report solved divided by scored in each condition with a 95% Wilson interval. Report missing episodes, format counters,
token use and booked spend. Report counts by task type and rates weighted to the W2 mix (122 `pick_two`, 30 `clean`,
54 `simple`). Report the paired HARD minus normal difference descriptively over games scored in both conditions.

Outcomes from failed episodes are missing. If either condition has fewer than 50 scored games, the pilot is
inconclusive and no condition is chosen. When both counts qualify, choose normal at a rate of at most 85%.
If normal exceeds 85%, choose HARD at a rate of at most 85%.
If both rates exceed 85%, stop the follow-up. Report when the Wilson interval includes 85% or the difference between
`solved / 52` and `(solved + missing) / 52` crosses the cutoff. The rule uses the point estimate over scored games.

## Spend

The frozen cap is USD 0.49 for smoke and USD 7.99 cumulative for this version. Adding ANT-CEIL-1's booked USD 0.0007148
keeps the combined probe below the original USD 0.50 smoke and USD 8.00 total ceilings. The existing spend ledger,
reservation checks, attempt limits and technical smoke gate apply.
