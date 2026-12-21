# Place or procedure: why does a walkthrough help? (plan, fixed before the first episode)

Status: **draft for review**. The sha256 of the frozen version goes into the issue before the pilot.

## Question

Two expert walkthroughs of similar goals help small models in ALFWorld, also in the 134 `valid_unseen` games in four
rooms the memory bank never saw (#499). We do not know why. A walkthrough carries two things:

- **the place**: where the object of its task was found (`take mug 1 from countertop 2`);
- **the procedure**: the order of the steps (find, take, go to the fridge, cool, go to the target, put).

Earlier runs give partial answers on the 300 RULE-V2 games, whose rooms the bank knows:

- #357 (run by @kangtegong): hiding the place in the same walkthroughs costs Qwen3-4B 13 points and Qwen3.5-9B 5 (equivalent);
  a wrong place costs Qwen3.5-9B 15 points against a hidden one; walkthroughs with a wrong place still beat filler.
- #404 (the Qwen3.5-9B run by @kangtegong): a sentence with the usual places added to the task-type rule gains 11–18 points over the rule; the places
  alone are 21 points below rule plus places on Qwen3.5-9B.
- #499: in `valid_unseen`, the gain of matched over random walkthroughs sits in the games whose walkthroughs found the
  object in the right kind of place (hypothesis, not shown causally).

No run has crossed both factors on the same walkthroughs: place with and without the procedure, procedure with and
without the place, in rooms the bank never saw. This plan does that.

## Design

- **Games:** the 134 `valid_unseen` games of #499 (`data/unseen_games.json`), all of them.
- **Walkthroughs:** for each game the two that `retrieved_task` showed in #499 (`data/unseen_blocks.csv`, seed 0). Every
  arm except `none` is built from these same two.
- **Player:** one OpenAI model through the API (chosen in the pilot, see below). Prompt, game loop, history, action
  parsing: the V6 loop with the admissible-action list (`rule_agent.episode`, `--prompt v6`), as in #499. Temperature
  0.7 if the model takes one; for a reasoning model the lowest reasoning effort the API accepts above "none".
  At most 2,048 output tokens per step.
- **Steps:** games run up to 50 steps. Primary outcome: **won within 20 steps** (as #499). Within 50: secondary.
- **Repeats:** 1 to 3 plays of every game and arm, decided from the pilot cost by the rule below. Repeats differ only
  in sampling.

### Arms

| Arm | Place | Procedure | What the agent sees before every step |
|---|---|---|---|
| `none` | – | – | nothing |
| `placebo` | no | no | V6 filler, as long as `full` |
| `full` | yes | yes | the two walkthroughs (as `retrieved_task` in #499) |
| `masked` | no | yes | the same walkthroughs; the place where the object was found written as `P`, defined in one line (`loc_masked` of #357) |
| `places_only` | yes | no | for each walkthrough its task line and one line "The mug was found at countertop 2." No steps. |
| `stale` | wrong | yes | the same walkthroughs; that place replaced by another receptacle of the walkthrough's room where the bank never finds that object (`loc_stale` of #357) |

All blocks except `none` are padded with the V6 filler (filler items first) to the token length of `full` in the same
game (tiktoken `o200k_base`). Built offline for all 134 games: `placebo`, `masked`, `places_only` within ±1% of `full`;
`stale` within −1% to +4.1% (it cannot be cut down; 2 of 134 above 3%). The code is `src/place_agent.py`; the rewrite of
the place is `src/stale_blocks.py` of #357, unchanged.

"Place" here means only where the object was found. The receptacles of the procedure (fridge, microwave, sink, lamp,
the target) stay in `masked` and `stale`, and are absent from `places_only` unless they are where the object was found.

## Analysis (code before the data: `src/place_analysis.py`)

Unit: the game. For each game and arm, the share of complete repeats won within 20 steps. Only complete repeats count
(all 134 × 6 episodes of the repeat played). A contrast is the mean over 134 games of the paired difference; its interval
is the wider of two: games independent (t, 133 df) and games clustered by goal and room (the 47 task folders without the
trial, t, 46 df).

**Gate.** `full − placebo`, 95% interval above 0. If not, the player gets no gain to split: we report the arms and stop
the reading there.

**Two primary contrasts** (97.5% intervals, Bonferroni for two):

- **PLACE = `full − masked`**: what the place adds to the procedure;
- **PROC = `full − places_only`**: what the procedure adds to the place.

A contrast is "above 0" if the interval's lower end is above 0, "below 0" if its upper end is below 0, else "not shown".

| PLACE | PROC | Reading |
|---|---|---|
| above 0 | not shown | **mainly the place** |
| not shown | above 0 | **mainly the procedure** |
| above 0 | above 0 | **both: each adds to the other** |
| not shown | not shown | **either one is enough** if `masked − placebo` and `places_only − placebo` are both above 0 (95%); else **open** |
| any below 0 | | reported as found; reading **open** |

**Secondary, fixed now, reported with 95% intervals and no verdict:**

1. Shares of the gain: `(masked − placebo) / (full − placebo)` and `(places_only − placebo) / (full − placebo)`, with a
   bootstrap interval over games (10,000 draws, seed 0).
2. `stale − masked`: does a wrong place mislead?
3. PLACE and PROC within the games whose walkthroughs found the object in a kind of place that holds the test game's
   object at the start (`place_right ≥ 1` in `unseen_blocks.csv`, 98 games) and in the others (36 games). If the place
   is used, PLACE should be larger in the first group.
4. Mechanism: the share of episodes whose first `go to` goes to a kind of place that holds the object at the start
   (`holding` in `unseen_games.json`), per arm.
5. Failure causes per arm (within 20 steps): never took the object; took it but did not do the step of the task type
   (cool, heat, clean, lamp); did the step but did not finish.
6. Every contrast also within 50 steps; per task type; kitchen versus the other three rooms; every arm against `none`.

## Prediction (before any episode)

From #357, #404 and #499 on Qwen: the procedure carries most of the gain. Expected: PROC above 0; PLACE between 0 and
+10 points, most likely "not shown"; reading **mainly the procedure** (our probability about 0.55; "both" about 0.30;
other 0.15). `stale − masked` below 0. PLACE larger where the walkthroughs show the right kind of place. A strong
general model may lean on the place less than Qwen3-4B did.

## What the result changes

- The sentence in the preprint (#342) on why examples help: today it is a hypothesis.
- The next memory to test: if the procedure carries the gain, short procedural memories (plans, rules) are the way; if
  the place does, a place sentence (as in #404) may replace whole walkthroughs; if both, walkthroughs stay.

Limits, written now: one player from another family than the preprint's Qwen models; four rooms (#499); `places_only`
is a new format; 134 games give an interval of about ±8 to ±11 points per contrast (from the #499 records: standard
error 0.048 with one repeat, 0.038 with two, 0.035 with three), so effects under about 11 points may stay "not shown".

## Pilot (before the main run; never on the 134 games)

20 of the 300 RULE-V2 games (fixed draw in `place_agent.py`; their rooms are in the bank, so they never enter the
analysis), 50 steps, one play each: the first 10 games in all six arms, the other 10 in `none` and `full` only (the floor,
ceiling and gap checks need more games than the format check). Candidate players, cheapest first: `gpt-6-luna`,
`gpt-4o-mini`, `gpt-5.4-nano`. A candidate passes when:

1. at least 95% of the steps in every arm give an admissible action;
2. no floor and no ceiling, on the 20 games: `none` wins 15–60% (3 to 12 games), `full` at most 85% (17 games);
3. a gain to split: `full − none` at least 10 points (2 games) on the 20 games;
4. no API error left after the retries;
5. the cost allows at least one repeat (rule below).

Criteria 2 and 3 are checked first within 20 steps. If they fail only because `none` is under 15% within 20 steps and
all of them pass within 50 steps, the candidate passes with **50 steps as the primary limit** (20 steps then secondary).
Otherwise the next candidate is tried. If no candidate passes, there is no main run; the pilot is reported. The player,
its settings and the primary limit are written into the issue before the first main episode.

Also in the pilot: two full prompts of every arm are shown in the issue; a person reads 10 random pilot episodes step
by step (prompt, answer, action, observation) and writes down anything that looks like a fault of the instrument; every
pilot episode is replayed in the game from its actions and must give the same result. Any fault found stops the main
run until it is fixed and the pilot repeated.

## Budget and stop

- OpenAI API, for the player in the pilot and the main run: at most **40 USD**. Cost is
  counted from the token counters of every API response at the prices in `place_agent.py` (OpenAI pricing page, read
  2026-12-21). The runner starts no new game once the study's spend reaches **38 USD**.
- **Repeats:** c = mean cost of a pilot episode with memory × 1.2. R = the largest of 3, 2, 1 with
  804 × R × c ≤ 38 − (spent so far) − 1 (1 USD of margin). If even R = 1 does not fit, no main run.
- **Compute:** the model runs at OpenAI; the game engine runs locally, at most 4 games at a time, in one pool at low
  process priority. No GPU.
- A run stopped by money or time: only complete repeats count; below one complete repeat, no reading.

## Who

Maintainer side (krapcys1-maker). The plan is reviewed by a GPT model (at most two rounds) before it is frozen; the
result is reviewed the same way before it is published. The repeats rule uses the pilot cost; the critic does not
count against the API budget.
