# Place or procedure: why does a walkthrough help? (gpt-6-luna, 134 ALFWorld valid_unseen games)

Plan, fixed before any measured episode: [`PLACE_PLAN.md`](../../../tools/alfworld_ladder/rule_v2/PLACE_PLAN.md) (program
`place-or-procedure-v1`, issue [#504](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/504)). Code:
`place_agent.py` and `place_analysis.py`; the main run was played by `place_agent.py` as of commit c1bc795 (runner
`cf66365a…`), the skeleton by the version in this branch (90da5c3, runner `e5a9db39…`), which only adds the skeleton
arm and its checks. The main run's manifest (`main.manifest.json`, sha256 `c9c85973…`) names the
plan version it was frozen with (`f78235df…`); the extra arm "empty skeleton" was added to the plan before its first
episode (`skeleton.manifest.json`, sha256 `98de6031…`, plan `87fd1a99…`). Status: after an audit by a model that did not
write the analysis (see the end).

## Short answer

**The plan's reading is "open".** The walkthroughs help: `full − none` **+26.6 points [17.4, 35.8]** and
`full − placebo` **+24.9 [15.2, 34.5]** (95%). Of the three primary contrasts (97.5%), only one is shown:

| Contrast | What it asks | Difference | Interval | Reading |
|---|---|---:|---:|---|
| PROC = `full − places_only` | does the rest of the walkthrough add to the places alone? | **+10.4** | +4.7 to +16.2 | above 0 |
| PLACE = `full − masked` | does the place add to the walkthrough with places hidden? | +6.5 | −1.4 to +14.4 | not shown |
| DOM = `masked − places_only` | which half weighs more? | +4.0 | −6.1 to +14.1 | not shown |

DOM is exactly PROC − PLACE, so **this run does not say which half of a walkthrough weighs more**. The row "mainly the
procedure" needed DOM above 0. With three repeats the half-width of the DOM interval is 10.1 points: a difference below
about 14 points was out of reach. "Open" means "not settled at this precision", not "the two halves are equal".

Each half alone helps: `masked − placebo` **+18.4 [8.7, 28.1]**, `places_only − placebo` **+14.4 [4.5, 24.4]** (both 97.5%).
Their shares of the gain add up to more than 1 (masked 0.74, places only 0.58): the two halves carry partly the same
information. Exploratory: the interaction (`full − masked`) − (`places_only − placebo`) is −8.0 [−14.8, −1.1] (95%).

**Extra arm, the empty skeleton:** the `full` block with every word replaced by `...` marks (labels, brackets,
numbering, number of steps and field sizes kept; 0.9% to 1.9% longer). Reading fixed before its first episode: **"no sign
that form alone helps"**: `skeleton − none` +3.5 [−1.3, 8.2], `skeleton − placebo` +1.7 [−2.3, 5.8], both upper ends
under 10 points; **`full − skeleton` +23.1 [13.8, 32.4]** (95%). The gain is in the walkthroughs' content, not in their
layout or length: form alone gives at most about 8 points (upper end, 95%), about a third of `full − none`. In clean,
cool and heat, where the walkthroughs help most, the skeleton is at the level of `none` or `placebo`; it does not teach
the heat command (the object goes into the microwave before any "heat" in 30 of 69 skeleton episodes).

gpt-6-luna (OpenAI API, reasoning effort low, no temperature setting), the 134 `valid_unseen` games of
[#499](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/499) in four rooms the example bank never
saw, 20 primary steps out of 50, two solved walkthroughs of the most similar goal, three repeats.

| Arm | What the player sees | Won within 20 steps (of 402) | Mean steps | Won within 50 steps |
|---|---|---:|---:|---:|
| `none` | no block | 244 | 19.1 | 375 |
| `placebo` | neutral filler of the same length | 251 | 18.5 | 374 |
| `full` | the two walkthroughs | 351 | 11.2 | 392 |
| `masked` | the walkthroughs, every place hidden | 325 | 13.2 | 390 |
| `stale` | the walkthroughs, places replaced by wrong ones | 286 | 16.6 | 390 |
| `places_only` | only the places of the walkthroughs, padded | 309 | 15.3 | 380 |
| `skeleton` (extra run) | the walkthroughs with every word emptied | 258 | 17.9 | 378 |

**For this player a win within 20 steps measures speed.** Within 50 steps `none` already wins 93%: there `full − none`
is +4.2 [0.9, 7.6]; PLACE +0.5, PROC +3.0 and DOM +2.5 are not shown. PLACE and PROC here are effects on the number of steps
to the goal; they are not comparable one to one with the Qwen runs (#357, #404), where a win more often means ability.

## Planned secondary results (95%, no verdict)

- **Wrong places mislead:** `stale − masked` −9.7 [−17.2, −2.2]. In the "misleading" class (97 games: the stale block
  moved a place that holds the object to one that does not) −8.6 [−17.4, 0.3], in the others (37) −12.6 [−25.6, 0.4];
  `stale − full` −20.3 [−29.8, −10.7] and −5.4 [−16.0, 5.2]. The two classes overlap; their difference was not tested.
- **The place helps where the walkthroughs show the right kind of place** (observational; the cells are not
  randomised): PLACE +10.9 [2.2, 19.6] in the 98 games whose walkthroughs found their object in a kind of place that
  holds the test object at the start, −5.6 [−12.5, 1.4] in the other 36. Cells of `same_object × place_right`: (1,1) 79
  games +12.2 [1.7, 22.8]; (0,1) 19 games +5.3; (1,0) 30 games −7.8; (0,0) 6 games +5.6.
- **First accepted `go to` to a kind of place that holds the object:** places only 71.6%, full 65.9%, masked 58.7%,
  none and placebo 46.8% each, stale 12.7% (descriptive).
- **Per task type** (exploratory, about 60 intervals with no correction): the gain of `full` over `none` is shown in
  clean (+30.1), cool (+41.3) and heat (+47.8), not in the other three types. PROC is largest in heat (+26.1 [9.8,
  42.3]); without the heat games PROC is still +7.2 [1.7, 12.7] (97.5%, 111 games). Room 10 (the kitchen) holds every
  heat and cool game, so room and task type cannot be told apart there.
- **Most of the extra wins within 20 steps are in the kitchen** (added 27 December 2026). The plan announced the split between
  the kitchen and the other three rooms for PLACE, PROC and DOM, with 95% intervals and no verdict. The numbers were in
  `result.json`, but this page did not report them. @yisuanwang pointed to the split in an
  [independent recount](../../contrib/yisuanwang-place-or-procedure-recount-2026-12/README.md). In the other three rooms
  neither PROC nor PLACE is shown. "Not shown" does not mean "no effect": the smaller parts leave wide intervals, and we
  did not test whether the parts differ. The last two columns and the split by task were not in the plan.

  | Games, 95% intervals | Number | PROC | PLACE | `full − none` | `full − skeleton` |
  |---|---:|---:|---:|---:|---:|
  | kitchen | 77 | +14.7 [7.2, 22.2] | +11.3 [0.5, 22.0] | +37.7 [24.9, 50.4] | +35.5 [23.2, 47.8] |
  | the other three rooms | 57 | +4.7 [−0.8, 10.2] | 0.0 [−7.3, 7.3] | +11.7 [0.7, 22.7] | +6.4 [−5.0, 17.9] |
  | clean, cool and heat, all rooms | 75 | +16.9 [9.4, 24.3] | +10.2 [−1.3, 21.8] | +38.7 [25.9, 51.5] | +35.1 [22.1, 48.1] |
  | the other task types, all rooms | 59 | +2.3 [−2.5, 7.1] | +1.7 [−4.3, 7.7] | +11.3 [0.7, 21.9] | +7.9 [−3.0, 18.9] |

**One mechanism, in heat (descriptive).** Without the procedure the player puts the object into the microwave ("move X
to microwave") before it ever uses the game's command "heat X with microwave": 49 of 69 episodes with no block, 37 with
filler, 41 with places only, against 0 with `full`, 1 with `masked` and 3 with `stale`. In heat the steps of the
walkthrough, not its places, show the game's command. In cool and clean this pattern is almost absent.

## How the run went

- 2412 main records (134 games × 6 arms × 3 repeats) and 402 skeleton records; every one replayed in the game with the
  same result (`*.replay.jsonl`).
- 510 main records were carried with `place_agent.py carry` from two earlier manifests of the same study, stopped to fix
  the spend bookkeeping and then a hanging game; those manifests differ from the main one only in the runner digest.
  Each carried record keeps a `carried` field naming the manifest and runner it was played with.
- 77 of the carried records were played while the runner file was being edited on disk (the ledger race fix
  3de423e and four unsaved states), so the rule "runner frozen in the manifest" was not kept to the letter. Signs that
  this did not change the game: every one of the 804 (game, arm) pairs has the same first-step prompt
  (`prompt_sha256_step0`) in all three repeats, whatever runner played it, and every record replays. Prompts after the
  first step and the four unsaved states could not be checked.
- One game hit the API's safety filter once (`records.jsonl.errors.jsonl`: `look_at_obj_in_light-Book-None-DeskLamp-308`,
  arm `stale`, repeat 3, HTTP 400 `pc_blocked`). The runner played it again from the start in its retry round (won in
  22 steps, so not within 20). `stale` is not in the primary verdict, but it is in the secondary `stale − masked`. In
  that game every arm gives the same result in all three repeats (`full`, `masked` and `places_only` win in 4 steps;
  `none`, `placebo` and `stale` lose), so with its repeat 3 left out of all six arms no game mean changes, and so no
  number, `stale − masked` included (primary contrasts in `result.json`, `sensitivity_safety_filter_game`).
- Cost: 9.74 USD for the 2814 records and 0.0007 USD for the failed attempt; the study ledger (pilot and stopped runs
  included) stood at 10.41 USD at the end, under the 40 USD cap.

## Prediction (written before any episode) and result

- PROC above 0: **yes**. PLACE between 0 and +10, likely not shown: **yes** (+6.5). DOM above 0: **no** (+4.0, not shown),
  so the reading is "open" (our probability 0.25; "mainly the procedure" had 0.45).
- `stale − masked` below 0: **yes**. Mostly in the misleading class: **not shown**.
- Skeleton: "no sign that form alone helps" (0.55) and `full − skeleton` above 0 (0.85): **both yes**.

## Limits

- One player of another family than the preprint's Qwen models; for it the 20-step result measures speed.
- Four rooms; in them, room and task type are tied (kitchen).
- The interval is the wider of games independent and games grouped by family (goal and room). 29 of the 141 source
  walkthroughs appear in more than one family, which the grouping does not cover. If families that share a walkthrough
  are put together, 20 groups remain (the same recount). The intervals get wider, and these three contrasts stay above 0:
  `full − none` [11.3, 41.9], `full − placebo` [9.0, 40.8], PROC [1.8, 19.1] (97.5%; the other two 95%).
- With only four rooms, intervals grouped by room (3 degrees of freedom) contain 0 for the same three contrasts.
- **`masked` hides the name of a place, not everything about it** (added 26 December 2026). The text around the name stays, so the player can
  still read "The P is closed" or "On the P, you see ...". That tells whether the object was found on an open surface or behind a door.
  The first `go to` went to a kind of place that needs no opening in 78.9% of the `masked` plays, against 43.3% with `none`, 43.8% with
  `placebo`, 88.8% with `places_only` and 91.3% with `full` (402 plays each, descriptive; closed kinds: cabinet, drawer, fridge,
  laundry hamper, microwave, safe). So "the walkthrough without its places" still carries part of the place, and `full − masked` measures what the name adds, not the whole place.
- The plan does not split the order of the steps from the rest of their content.
- The skeleton was played after the main run, hours later, with no `none` or `placebo` played alongside; one skeleton
  shape was tested.
- **This is the second use of the `valid_unseen` games** (after the confirmation of #499). Nothing was tuned on them,
  but they are no longer fresh for a future confirmation.
- The plan named a GPT model as the result's reviewer; following the maintainer's rule, the result was reviewed by a
  model that did not write the analysis, of another family than GPT.

## Files

| File | What it holds |
|---|---|
| `records.jsonl` | 2412 main records (actions, metrics, sources, `carried` where carried) |
| `records.jsonl.errors.jsonl` | the one failed attempt (safety filter) |
| `records.jsonl.replay.jsonl` | the replay receipt of every main record |
| `skeleton.records.jsonl`, `skeleton.records.jsonl.replay.jsonl` | the 402 skeleton records and their replay |
| `main.manifest.json`, `skeleton.manifest.json` | the frozen manifests (jobs, settings, digests of code and data) |
| `result.json` | the output of `place_analysis.py main` and `skeleton`, and the safety-filter sensitivity |
| `check.py` | recomputes the wins and every primary contrast from the records (standard library only) |
| `card.json` | player, settings, digests |

`python data/lab/alfworld-place-or-procedure-134-luna/check.py` prints every primary contrast and stops at the first
number that does not match `result.json`.

## Audit

The result was audited by a model that did not write the analysis, with the records, the replay and the code,
in two rounds (round 1: 2 critical, 6 important, 7 minor; round 2: 0, 0, 6), and the skeleton result in one more
round. Every objection was first checked against the records; all were accepted. The main changes after review: the
draft said the data "lean towards the procedure", which is the DOM question the plan left open, and named a failure
category "skips the step", while all such episodes did the step after step 20; both were removed. Not peer reviewed.
