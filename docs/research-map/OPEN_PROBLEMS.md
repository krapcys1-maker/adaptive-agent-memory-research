# Open problems you can own

These are research questions, not chores. Each one has:
- a hypothesis;
- the cheapest test that could refute it;
- what you need to run it.

They come from our first measurements (V3, V4, V5B and V6; updated 22 November 2026) and from a survey of related work, done on
17 November 2026. The sources are in [corpus.json](corpus.json), and the longer-term directions are in
[DIRECTIONS.md](DIRECTIONS.md). Ideas from contributors that nobody has measured yet are in its
[section 9](DIRECTIONS.md#9-open-ideas-from-contributors).

**Status note, 21 December 2026.** The problems below were written on 22 November, from V3 to V6. Since then P2 (a) has an answer for two models: similar examples led random examples of the same task type by 12.0 points on Qwen3-4B and by 2.0 points (not shown) on Qwen3.5-9B ([README, "Similar or random examples"](../../README.md)). The tasks that are open now, with their state, are on the [status board (#84)](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84).

Pick one and say so in its issue, or open a new issue with the
[mechanism proposal](../../.github/ISSUE_TEMPLATE/06-mechanism-proposal.md) template. You can use your own model, your own
setup and your own idea. A refuted hypothesis is a result. Any one of these, contributed before the cut-off
announced in #84, makes you a co-author of the next report: a validated cell included in its results, a merged
substantive pull request it relies on, or a written review or independent replication of a result in it
([AUTHORSHIP.md](../../AUTHORSHIP.md)). GPU cells of the placebo check (P2, P5) are still requested on
[#179](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/179) and assigned there at random.

**What we know so far.** On ALFWorld with Qwen3-4B:
- In V3 (100 `valid_seen` games, six task types, `min_tokens` not set) a token-matched placebo block raised the
  solve rate by 13 points over no memory (0.57 vs 0.44, [+0.04, +0.22]). In the same run the placebo almost removed
  empty answers (per step: none 0.743, memory 0.582, placebo 0.001), so V3's placebo was not a neutral control.
- In V4, with `min_tokens = 8` in every arm, there were no empty answers, and placebo and no memory were equivalent
  (0.45 vs 0.47, difference −0.02 [−0.07, +0.02]). V4 also changed the games (300 `train` games, five task types,
  no game shared with V3, a different family split), so the V3 → V4 change does **not** tell how much of the
  13 points came from the decoding artefact. That is a hypothesis. The direct test is the same games with
  `min_tokens` 0 and 8, all else fixed (P5).
- In V4 retrieved walkthroughs beat the placebo by 24 points (0.69 vs 0.45, interval [+0.18, +0.30]). Limits: one
  model, one seed, and five of the six task types (no `look_at_obj_in_light` games in V4's pool). The lab flags a
  measurement problem because the pre-registered format criterion was exceeded when untagged answers are counted
  per step, pooled over the 300 episodes of each arm (memory − placebo +3.4 pp, interval [+1.4, +5.3], criterion
  3 pp). Averaged per game instead (the mean of the 300 per-episode rates, a sensitivity analysis from the public
  `per_unit.csv`), the difference is +0.45 pp: the memory arm's episodes are shorter (26 vs 37 steps on average), so
  the per-step figure depends on how steps are weighted. The status is `measurement_problem`: neither established
  nor closed (see also the [V4 H3 erratum](../11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v4-h3-verdict.md):
  H3 is refuted, not supported).
- In [V5B](../../data/lab/autolab-alfworld-ladder-r4-v5b/README.md) (201 held-out `train` games across all six task
  types, 360-item bank, `min_tokens = 8`, unified format reminder on, stopped at sequential interim look 2 with
  `z = 2.7777`), solve rates were `none` 0.51, `placebo` 0.45, `mismatched_type` 0.46 and `retrieved_task` 0.62.
  Primary contrasts (paired sequential intervals at look 2, `n = 201`, `z = 2.7777`): `retrieved_task − placebo`
  +0.169 [+0.053, +0.285] (55/21, `positive`, direction `open`; lower bound below the 0.12 SESOI, so practicality
  is not shown) and `mismatched_type − placebo` +0.015 [−0.067, +0.097] (19/16, `equivalent` at the declared ±0.12
  margin for this model, sample and seed, direction `closed`; the interval still includes small benefits and harms). Secondary contrasts: `placebo − none` −0.060 [−0.157, +0.037]
  (`inconclusive`), `retrieved_task − none` +0.109 [−0.007, +0.226] (`inconclusive`), and in the
  [secondary contrast addendum](../11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md),
  `retrieved_task − mismatched_type` +0.154 [+0.035, +0.273] (55/24, `positive`). This contrast also changes the task
  type and the exposure (227 vs 141 distinct walkthroughs), so it does not isolate goal similarity. Process criteria `empty_retries` (0.000 in every arm) and
  `untagged_not_truncated` (`retrieved_task − placebo` −0.013 [−0.025, −0.001]) were balanced; code audit verdict
  **valid**. `invalid_actions`/step remained higher in `retrieved_task` (0.266 vs 0.194 placebo, 0.135 none) and
  `truncated`/step was 0.063 vs 0.036 placebo.
- In [V6](../../data/lab/autolab-alfworld-ladder-r4-v6/README.md) (published; 300 `train` games not measured in V3–V5B, all six task types,
  five arms, one seed). V6 swapped bank and test relative to V5B: its 300 test games come from the 360 families of V5B's bank, and its bank holds the replayed walkthroughs of V5B's 350 test games. It is a new bank and new games, not a same-bank re-run of V5B. Within V6 the three memory arms show the same two retrieved walkthroughs, but not the same amount of their content: about 720 tokens for full walkthroughs, 197 for actions and 112 for plans. The actions and plan blocks are padded with placebo filler to the same length of about 800 tokens.
  Against placebo (paired sequential intervals at the final look, look 3, `n = 300`, `z = 2.4166`): full walkthroughs +0.130 [+0.049, +0.211] (72/33), actions only
  +0.137 [+0.055, +0.219] (75/34), abstract plans +0.130 [+0.060, +0.200] (60/21). All three are `positive`; none is
  `practical`. Full walkthroughs and actions are `open`. The plan arm has a measurement problem: its
  `untagged_not_truncated`/step exceeded the pre-registered criterion (+0.042 [+0.032, +0.052] > 0.03), so its
  positive contrast does not separate content from format. Against no memory (secondary): full walkthroughs +0.073 [−0.009, +0.156] (64/42, `inconclusive`), actions +0.080 [+0.000, +0.160] (62/38, `positive`), plans +0.073 [+0.002, +0.145] (51/29, `positive`), and `placebo − none` −0.057 [−0.122, +0.009] (`inconclusive`). The three point estimates are close (+0.073, +0.080, +0.073) with lower bounds at or near zero, so the different labels reflect the decision threshold, not a difference between renderings; no contrast between renderings was tested. Inconclusive is not the same as no effect.
- On another GPU and serving stack, the first volunteer placebo-check cell
  ([`placebo-v4-B03-r1-mt0-fr0`](../../data/contrib/placebo-v4-B03-r1-mt0-fr0/README.md), `@2018cx`, A100-SXM4-80GB,
  vLLM 0.20.0, 20 `v4` games, `min_tokens = 0`, `format_reminder = 0`, older `json_2.1.1` archive; sensitivity cell,
  CPU replay and lab spot-check passed) showed the same empty-answer pattern in this single cell (`empty/step`: none 0.577, placebo
  0.001, retrieved_task 0.545) with solve rates 0.45 / 0.45 / 0.60 (`placebo − none` 0.00, 2/2).
- In V4, V5B and V6 the memory arm makes more invalid actions per step (V4: 0.291 vs 0.195 placebo; V5B: 0.266 vs
  0.194 placebo; V6 full walkthroughs: 0.322 vs 0.197 placebo, actions only 0.271, plans 0.214): walkthroughs may help
  planning while adding actions that do not fit the current room. Open question, see P1.
- In V4 the memory arm produced more answers without an action tag (0.133 vs 0.099 placebo). V3 and V4 did not record
  truncation; V5B does, and shows `truncated`/step 0.063 (`retrieved_task`) vs 0.036 (`placebo`) while
  `untagged_not_truncated`/step is 0.049 vs 0.062.
- None of the agent-memory papers we surveyed used a length-matched placebo: not AdaMEM, ExpeL, RAP, TRAD, Memp or
  ReasoningBank.

## P1. Does the memory gain depend on how well the walkthrough matches? (CPU only)

- **Hypothesis:** the gain grows with goal similarity, and truncated or untagged answers cluster in low-similarity
  games.
- **Test, part 1 (the public tables only):** re-analyse the published per-task tables, V3
  [`per_unit.csv`](../../data/lab/autolab-alfworld-ladder-r4-v3/per_unit.csv) and V4
  [`per_unit.csv`](../../data/lab/autolab-alfworld-ladder-r4-v4/per_unit.csv). They hold, per game and arm, the
  solve outcome, steps, empty retries, untagged answers (`invalid_no_action_tag`), invalid actions, memory tokens,
  `n_memory_sources` and `error`; the task type is part of the game name. From them you can run paired win/loss
  tests per task type and look at untagged answers and invalid actions by arm and type.
- **What they do not hold:** goal similarity and truncation were **not recorded** for V3 and V4. Truncation
  (`finish_reason`) was added to the agent after the V4 pin and cannot be recovered. Similarity can only be
  recomputed: the goal text comes from the ALFWorld game files, the walkthroughs from
  `tools/alfworld_ladder/data/bank.jsonl`, and the retrieved pair can be re-derived with the agent's deterministic
  Jaccard ranking and hash tie-break. That needs the ALFWorld data, not just the tables.
- **Test, part 2 (V5B and later — now published):** V5B's
  [`per_unit.csv`](../../data/lab/autolab-alfworld-ladder-r4-v5b/per_unit.csv) (as well as placebo-check cells) now
  includes `truncated`, `untagged_not_truncated`, `top1_similarity` and `memory_similarity`. Initial community
  reanalyses by `@2018cx` already decompose V5B by task type, step- vs task-weighting and three-arm discordance
  ([reanalysis](../../data/contrib/2018cx-alfworld-ladder-r4-v5b-reanalysis/README.md),
  [placebo discordance](../../data/contrib/2018cx-alfworld-ladder-r4-v5b-placebo-discordance/README.md)); fitting
  success and the truncation/untagged rates directly against `top1_similarity` and `memory_similarity` remains open.
- **Needs:** a laptop (part 1 and part 2); the ALFWorld data to recompute similarity for V3/V4.
- **Why it matters:** it is free, and it sets the threshold for the relevance gate (P3, D10).

## P2. Relevant content, or just the shape of an expert trajectory? (12 GB GPU)

- **Hypothesis:** the gain needs a *relevant* walkthrough. A length-matched walkthrough from a different task family
  does not help.
- **Status after V5B:** V5B tested `mismatched_type` on 201 `train` games with Qwen3-4B, one seed:
  `mismatched_type − placebo` was +0.015 [−0.067, +0.097] (19/16). That is `equivalent` at the declared ±0.12 margin
  (direction `closed`) for this model, sample and seed. It is not evidence of exactly zero effect: the interval
  includes small benefits and small harms. The secondary contrast `retrieved_task − mismatched_type` was +0.154
  [+0.035, +0.273] (55/24, `positive`,
  [addendum](../11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md)). It changes
  the task type and the exposure at once (227 vs 141 distinct walkthroughs), so it does not show that goal similarity
  caused the difference. Two questions remain open: (a) whether retrieval by goal similarity beats a random
  walkthrough of the same task type with balanced exposure (rung 3, `random_same_type`), and (b) whether the
  `mismatched_type` result replicates on other models, seeds and hardware.
- **Test:** add a `mismatched` arm to a placebo-check cell (`placebo_check.py prepare --with-mismatched`, 20 games:
  none, placebo, memory, mismatched) on another model or stack, or compare `retrieved_task` against `random_same_type`
  with balanced exposure.
- **Needs:** one cell on a 12 GB GPU, about 2.5 hours.
- **Why it matters:** a length-matched walkthrough of another task type separates relevant content from the bare
  format of a walkthrough. Separating retrieval specificity from task-type procedure needs a balanced same-type random
  control as well. ExpeL's random examples gave only +2.5 points against +19 for matched ones, without a length control.

## P3. Show memory only when it fits (needs code, then cells)

- **Hypothesis:** showing memory only when similarity is at least τ, and the placebo otherwise, keeps the gain and
  removes the extra deliberation.
- **Test:** compare a gate, always-memory and the placebo on about 100 games, with τ taken from P1.
- **Why it matters:** this is direction D10. AdaMEM reports that more retrieved trajectories can lower success.

## P4. Is the memory "cost" a token-budget artefact? (12 GB GPU)

- **Hypothesis:** with a larger max_tokens budget, the memory arm's extra untagged answers disappear, and no-memory
  and the placebo do not change.
- **Test:** max_tokens 512 / 1024 / 2048 / 4096 × none / placebo / memory, with 20 games per cell. These are
  independent cells.
- **Why it matters:** it tells us whether memory hurts the agent, or only our budget.

## P5. Does the empty-answer artefact appear on your model? (12 GB GPU)

- **Hypothesis:** first-token end-of-sequence, and any part of the V3 placebo effect that came from it, depend on the
  model and the serving stack.
- **Test:** the placebo-check cell (#193) with `--min-tokens 0` and `8` on the same block, everything else fixed
  (this is also the direct test of the decoding hypothesis on those games), with Qwen3-4B or on another model
  (Qwen3-1.7B, Llama-3.2-3B, Gemma-3-4B) or another vLLM version. A different model makes the cell a conceptual
  replication; the card records it. One `--min-tokens 0` sensitivity cell
  ([`placebo-v4-B03-r1-mt0-fr0`](../../data/contrib/placebo-v4-B03-r1-mt0-fr0/README.md), A100, vLLM 0.20.0,
  spot-check passed) is merged and showed the same empty-answer pattern in this single cell (`0.577 / 0.001 / 0.545`); its paired
  `--min-tokens 8` cell on B03 and reference-configuration cells remain open.
- **Why it matters:** if it generalises, every memory evaluation without such a control is suspect.

## P6. Does AdaMEM's raw-trajectory gain survive a placebo? (12 GB GPU)

- **Hypothesis:** the Synapse-style baseline in AdaMEM (+5 to 7 points with the same 4B model) shrinks once a
  length-matched placebo and `min_tokens` are added.
- **Test:** run the public AdaMEM code with these two additions on ALFWorld seen tasks.
- **Why it matters:** this is an external replication, with the same model, of the closest published work.

## P7. One instruction line against mismatch (12 GB GPU)

- **Related result:** in a synthetic task a generic reminder did not protect three models from a stale note
  ([stale-notes study](../../data/lab/stale-notes-v1/README.md), C1). Whether that holds on ALFWorld is open.

- **Hypothesis:** an instruction such as "if the example does not fit this room, ignore it", added to every arm,
  cuts deliberation and truncation in the memory arm.
- **Test:** 60 games, each arm with and without the line.
- **Why it matters:** it is the cheapest possible fix. Irrelevant context is a known distractor, and an instruction
  partly helps.

## P8. Shorter memory: actions only, or a summary (needs code, then cells)

- **Hypothesis:** an action-only walkthrough or a short script recovers the gain with less deliberation.
- **Test:** compare the full walkthrough, actions only and a summary, each with its own length-matched placebo.
- **Why it matters:** this is direction D11. Memp and AWM report that the format of memory matters.

## P9. An objection at the moment of commitment (code, then a 12 GB GPU)

- **Background:** in the [stale-notes study](../../data/lab/stale-notes-v1/README.md) two small models tested the weak
  point of a stored note, wrote that the item was missing, and in about one of five stale tasks still took the irreversible
  step that needs it. Claude Haiku did not.
- **Hypothesis:** a check outside the model that objects right before that step, and says which earlier answer rules it out,
  removes most of these failures. A message that only repeats that the item is missing helps much less.
- **Test:** the public workshop of that study with Gemma 4 12B and Qwen3.5 9B, at a step limit that does
  not bind; the preprint's coding suggests the missing link between product and item more for Qwen than for Gemma. Arms: the objection with
  the reason, the bare repetition, a bare prohibition, and a neutral message of the same length. Outcome: the first
  irreversible choice, then completion.
- **What would refute it:** the objection with the reason is no better than the repetition or the neutral message.
- **Needs:** the code and task files of
  [stale-notes-llm-agents](https://github.com/krapcys1-maker/stale-notes-llm-agents), a written plan first, and a 12 GB GPU.
  Writing the arms and testing them on a fake model needs no GPU.
- **Why it matters:** if it works, a cheap program can guard an agent's memory without a better model, where the
  program can tell which action depends on which checked fact.

## P10. What share of stale notes can a memory tolerate? (CPU first, then a 12 GB GPU)

- **Background:** in the same study a note shown next to a generic reminder helped while it was valid and hurt when it was
  stale. Simple arithmetic on the completion table puts the break-even at about 13% stale notes for Claude Haiku, 15% for
  Gemma 4 12B and 50% for Qwen3.5 9B, without intervals and in one synthetic task.
- **Hypothesis:** on household tasks the break-even share lies below one half, as it did for two of the three
  models, and an average over an unreported
  mix hides it.
- **Test, part 1 (CPU):** add intervals to the break-even shares from the public aggregates or from simulation, and say how
  many tasks a direct test needs.
- **Test, part 2 (GPU):** ALFWorld with valid and stale walkthroughs reported separately. A first run, where every stale
  walkthrough names a wrong place, is done on two models
  ([package](../../data/contrib/stale357-kangtegong-2026-12/README.md)). A memory that mixes valid and stale entries is still
  open: write a short plan in a new issue first.
- **What would refute it:** stale walkthroughs cost no more than the placebo, or the break-even share is above one half.
- **Why it matters:** it tells a memory system when to withhold a note instead of adding a warning to it.

Results go into the [results table](../challenges/RESULTS.md) when they are cells of the placebo check. Other results
go in a short README in `data/contrib/<your-login>-<problem>/`, linked from the problem's issue.
