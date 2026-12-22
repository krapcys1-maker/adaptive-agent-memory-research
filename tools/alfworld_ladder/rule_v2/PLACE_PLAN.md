# Place or procedure: why does a walkthrough help? (plan, fixed before the first episode)

Status: **frozen after two review rounds** (2026-12-21). Its sha256 goes into the issue.

## Question

Two expert walkthroughs of similar goals help small models in ALFWorld, also in the 134 `valid_unseen` games in four
rooms the memory bank never saw (#499). We do not know why. A walkthrough carries two things:

- **the place**: where the object of its task was found (`take mug 1 from countertop 2`);
- **the rest of the walkthrough**, called "the procedure" below: its steps in order, the commands and the observations
  (find, take, go to the fridge, cool, go to the target, put). This is more than the order of the steps; the plan does not
  split order from the other content of the steps.

Earlier runs give partial answers on the 300 RULE-V2 games, whose rooms the bank knows:

- #357 (run by @kangtegong): hiding the place in the same walkthroughs costs Qwen3-4B 13 points and Qwen3.5-9B 5
  (equivalent); a wrong place costs Qwen3.5-9B 15 points against a hidden one; walkthroughs with a wrong place still
  beat filler.
- #404 (the Qwen3.5-9B run by @kangtegong): a sentence with the usual places added to the task-type rule gains 11.0
  points over the rule (two seeds; 13.3 on seed 0); the places alone are 21.0 points below rule plus places.
- #499: in `valid_unseen`, the gain of matched over random walkthroughs sits in the games whose walkthroughs found the
  object in the right kind of place (hypothesis, not shown causally).

No run has crossed both factors on the same walkthroughs: place with and without the procedure, procedure with and
without the place, in rooms the bank never saw. This plan does that.

## Design

- **Games:** the 134 `valid_unseen` games of #499 (`data/unseen_games.json`), all of them.
- **Walkthroughs:** for each game the two that `retrieved_task` showed in #499 (`data/unseen_blocks.csv`, seed 0). Every
  arm except `none` is built from these same two.
- **Player:** one OpenAI model through the API, chosen in the pilot from a fixed list (below). Prompt, game loop,
  history, action parsing: the V6 loop with the admissible-action list and the closing format reminder
  (`rule_agent.episode`, `--prompt v6`), as in #499. Temperature 0.7 if the model takes one; a reasoning model gets no
  temperature and the lowest reasoning effort the API accepts above "none" (`low` for `gpt-6-luna`, which refuses
  `minimal` and any temperature but 1). At most 2,048 output tokens per answer, and at most 4 answers per step (an
  empty answer is asked again up to 3 times). The runner accepts no other setting.
- **Steps:** games run up to 50 steps. Primary outcome: **won within 20 steps** (as #499), unless the pilot sets 50 by
  the rule below. The other limit is secondary.
- **Repeats:** 1 to 3 plays of every game and arm, decided from the pilot cost by the rule below. Repeats differ only
  in sampling. Order: repeat by repeat; inside a repeat the games in a seeded random order, the six arms of a game next
  to each other in a seeded random order. A stopped run leaves whole repeats behind it.

### Arms

| Arm | Place | Procedure | What the agent sees before every step |
|---|---|---|---|
| `none` | – | – | nothing |
| `placebo` | no | no | V6 filler, as long as `full` |
| `full` | yes | yes | the two walkthroughs, exactly as `retrieved_task` in #499 |
| `masked` | no | yes | the same walkthroughs; the place where the object was found written as `P` (`P1` and `P2` for two different places of one walkthrough, 17 of 134 games), and one line before them: "P, P1 and P2 stand for hidden names of the places where the object was found." |
| `places_only` | yes | no | for each walkthrough its task line and one line "The mug was found at countertop 2." (two places when it took two objects). No steps. |
| `stale` | wrong | yes | the same walkthroughs; that place replaced by another receptacle of the walkthrough's room where the bank never finds that object (`loc_stale` of #357; 277 of 290 places at the strictest level, 9 and 4 at the two relaxed levels) |

All blocks except `none` are padded with the V6 filler (filler items first) to the token length of `full` in the same
game (tiktoken `o200k_base`). A block longer than `full` cannot be padded down. Built offline for all 134 games
(`place_agent.py blocks`, the file and its sha256 published with the pilot): `placebo` −0.7% to +1.0% of `full`,
`masked` −1.0% to +2.3%, `places_only` −0.7% to +0.8%, `stale` −1.0% to +4.1% (2 of 134 above 3%). The rewrite of the
place is `src/stale_blocks.py` of #357, unchanged; `masked` uses its `loc_stale` rewrite with the symbols in place of
the other receptacle.

PLACE therefore measures hiding the explicit mentions of where the object was found, up to its last take. The task
line stays (it can name a receptacle, such as the lamp), and the place can come back later in the walkthrough when the
object is put back where it was found.

"Place" here means only where the object was found. The receptacles of the procedure (fridge, microwave, sink, lamp,
the target) stay in `masked` and `stale`, and are absent from `places_only` unless they are where the object was found.
As in #357, only mentions up to the last take of the object are rewritten, and the first observation of a walkthrough
(the list of everything in its room) stays: it names the place among all the others, without saying which one held the
object.

Limits of the arms, written now: `full` has no definition line while `masked` has one (+2.3% at most); `places_only` is a
new format and also loses the observations of the walkthrough, so PROC measures the whole rest of the walkthrough, not
order alone; the `stale` place is wrong for the walkthrough's room, and only sometimes wrong for the test game's room
(classes below).

## Analysis (code before the data: `src/place_analysis.py`)

Unit: the game. For each game and arm, the share of complete repeats won within the primary limit. Only complete
repeats count (all 134 × 6 episodes of the repeat played). A contrast is the mean over 134 games of the paired
difference; its interval is the wider of two: games independent (t, 133 df) and games clustered by goal and room (the
47 task folders without the trial, t, 46 df). Every decision reads the unrounded values; the report rounds them.

**Gate** (95% intervals): `full − none` **and** `full − placebo` both above 0. If not, the player gets no gain to split:
we report the arms and stop the reading there.

**Three primary contrasts** (97.5% intervals):

- **PLACE = `full − masked`**: what the place adds to the procedure;
- **PROC = `full − places_only`**: what the procedure adds to the place;
- **DOM = `masked − places_only`**: which of the two alone carries more (above 0: the procedure; below 0: the place).

A contrast is "above 0" if the interval's lower end is above 0, "below 0" if its upper end is below 0, else "not shown".
The reading is the first row that matches:

| Condition | Reading |
|---|---|
| gate fails | **no gain to split** |
| PLACE or PROC below 0 | reported as found; **open** |
| PLACE above 0 and PROC above 0 | **both: each adds to the other** |
| PLACE above 0 and DOM below 0 | **mainly the place** |
| PROC above 0 and DOM above 0 | **mainly the procedure** |
| upper ends of PLACE and PROC both under 10 points, and `masked − placebo` and `places_only − placebo` both above 0 (97.5%) | **either one is enough** |
| anything else | **open** |

**Power, written now**, from the #499 records (`retrieved_task − placebo`, games independent / clustered by family):
Qwen3-4B standard error 0.048 / 0.049 with one repeat, 0.038 / 0.041 with two, 0.035 / 0.040 with three; Qwen3.5-9B
0.048 / 0.056, 0.040 / 0.047, 0.036 / 0.044. With the wider of the two, the half-width of a 97.5% interval is about 11
to 13 points with one repeat, 10 to 11 with two, 9 to 10 with three; the smallest effect found 80% of the time
is about 1.4 times that half-width (about 13 to 18 points). The variance of the new contrasts is unknown.
Smaller effects will mostly stay "not shown", and the reading will then often be **open**.

**Secondary, fixed now, reported with 95% intervals and no verdict:**

1. Shares of the gain `(arm − placebo) / (full − placebo)` for `masked`, `places_only` and `stale`, with a bootstrap
   interval over families (10,000 draws, seed 0); only if the whole gate passed and the lower end of `full − placebo`
   is above 5 points.
2. `stale − masked` (does a wrong place mislead?) over all games, and separately in the games where `stale` moved a place
   that holds the test game's object type at the start to one that does not ("misleading" class), and in the others;
   in both classes also `stale − full`.
3. PLACE and PROC in the four cells of: some walkthrough is about the same object as the test game (`same_object ≥ 1` in
   `unseen_blocks.csv`) × some walkthrough found its object in a kind of place that holds the test game's object at the
   start (`place_right ≥ 1`). Observational: the cells are not randomised.
4. Mechanism, from the observations of the replay: the share of episodes whose first `go to` the game accepted ("You
   arrive at") goes to a kind of place that holds the object at the start (`holding` in `unseen_games.json`), per arm;
   episodes with no such step count as 0.
5. Failure causes per arm within the primary limit, from the observations of the replay: never took the object (no
   "You pick up the <object> N"); in two-object games, took only one of the two (one object number); took it but the
   game never confirmed the step of the task type on that object after the first pick-up ("You cool / heat / clean the
   <object> N", or "You turn on the ...lamp" for looking in light); did the step but did not finish.
6. Every primary contrast and the wins of every arm (count and denominator) also within the other limit; per task
   type (wins); kitchen versus the other three rooms (PLACE, PROC, DOM); every arm against `none`; share of invalid
   actions and mean steps per arm; cost of the records and of the failed attempts.

Items 4 and 5, the process measures and the per-type wins are descriptive (counts and shares, no interval).

## Prediction (before any episode)

From #357, #404 and #499 on Qwen: the procedure carries most of the gain. Expected: PROC above 0; PLACE between 0 and
+10 points, most likely "not shown"; DOM above 0; reading **mainly the procedure** (our probability about 0.45; "both"
about 0.25; "open" about 0.25; other 0.05). `stale − masked` below 0, mostly in the misleading class. PLACE larger where
the walkthroughs show the right kind of place. A strong general model may lean on the place less than Qwen3-4B did.

## What the result changes

- The sentence in the preprint (#342) on why examples help: today it is a hypothesis.
- The next memory to test: if the procedure carries the gain, short procedural memories (plans, rules) are the way; if
  the place does, a place sentence (as in #404) may replace whole walkthroughs; if both, walkthroughs stay.

Limits, written now: one player from another family than the preprint's Qwen models; four rooms (#499); the arm limits
above; the power above.

## Pilot (before the main run; never on the 134 games)

20 of the 300 RULE-V2 `train` games (fixed draw in `place_agent.py`; most of their rooms are in the bank, 18 of the 300
games in seven rooms are not; none of them is one of the 134), 50 steps, one play each: the first 10 games in all six arms, the other 10 in `none` and `full` only (80
episodes). Every prompt and answer of the pilot is kept. Candidate players, cheapest first: `gpt-6-luna`, `gpt-4o-mini`,
`gpt-5.4-nano` (prices per 1M tokens in `place_agent.py`, OpenAI pricing page read 2026-12-21). No other model may play;
the runner refuses it.

A candidate passes (`place_analysis.py pilot`) when:

1. all 80 pilot episodes have a record under the candidate's pilot manifest, no other record is mixed in, and every
   record was replayed in the game with the same result: the same win, win step, number of steps and last four
   observations as the record (receipt `<records>.replay.jsonl`);
2. at least 95% of the steps in every arm give an admissible action;
3. no floor and no ceiling on the 20 games: `none` wins 3 to 12 games, `full` at most 17;
4. a gain to split: `full` wins at least 2 games more than `none`;
5. the cost allows at least one repeat (rule below).

Criteria 3 and 4 are checked within 20 steps. If within 20 steps only the floor fails (`none` under 3 games, criteria 3
for `full` and 4 hold), and within 50 steps criteria 3 and 4 all hold, the candidate passes with **50 steps as the
primary limit**. Otherwise the next candidate is tried. If no candidate passes, there is no main run; the pilot is
reported. `place_analysis.py pilot --out` writes the decision once, with the digests of the records, the replay and
the ledger it read. The main manifest is made only from decisions: the passing one and a failing one for every
candidate before it; player, settings, primary limit and repeats come from the passing decision, not from the
command line.

The first candidate's pilot was played with the runner of commit cf6c62e. The later changes of the runner (review
round 2) touch the bookkeeping only: the ledger and its lock, the cost of an episode, the manifest and its digests,
the answer files, the order of repeats, and the replay checks. The prompt, the blocks, the API request and the game
loop are the same.

Also in the pilot: two full prompts of every arm are shown in the issue (rebuilt from the public code and data, not
copied from API logs); a person reads 10 random pilot episodes step by step (prompt, answer, action, observation) and
writes down anything that looks like a fault of the instrument. Any fault found stops the main run until it is fixed and
the pilot repeated.

## Freezing the run

`place_agent.py freeze` writes a manifest before a run: player and its settings, the format reminder, primary limit,
maximum steps, repeats, every job, the study ledger, the pilot decisions, and the sha256 of the runner, the analysis,
this plan, the bank, the filler, the game list, the walkthrough table, the agent code and the game files played.
The manifest has its own sha256, posted in the issue before the first main episode. `run` refuses a manifest whose files
changed, a records file holding another manifest's records, and a dry-run manifest writing to a real records file (or
the other way round). The analysis reads only records of its manifest, refuses dry runs, two successes of one job, and
records without a replay receipt, data files that differ from the manifest, and a repeat that is not 134 games × 6
arms. The runner finishes a repeat (every job with a record) before it starts the next one.

## Budget and stop

- The maintainer's exception for this study only (reports/TABLICA, 21.12): an OpenAI model may play, from the list
  above, paid from the API, at most **40 USD** in all; the review of the plan and of the result uses no API money.
- The spend is kept in one ledger file named in every manifest; the main manifest must name the ledger of its pilot
  decisions, and it must exist. Before every HTTP attempt the runner writes a reservation, on disk (whole line,
  fsync) before the request leaves: the most that attempt can cost (every byte of the prompt a token, plus 64, at the
  input price; the output limit at the output price). Reading the spend, checking the lines and writing the
  reservation happen under one lock shared by all workers. The answer's token counters settle it. An attempt that
  times out or gets 408 or 5xx keeps its reservation; an answer without counters is settled at its reservation; 429
  and other refusals are settled at 0. A broken ledger line stops every paid call. The cost of an episode is what the
  ledger was charged for it.
- No attempt starts once settled spend plus open reservations reach **38 USD**, and none whose reservation would take
  them past 40 USD. The workers check this before every game and every attempt, the parent before handing out a
  game; a STOP file next to the records stops them the same way. Only one run can hold the study at a time, and it
  reads the records only after taking the lock.
- **Repeats:** c = 134 × (sum over the six arms of the pilot's mean cost of an episode of that arm) × 1.2. R = the
  largest of 3, 2, 1 with R × c ≤ 38 − (ledger spend so far) − 1. If even R = 1 does not fit, or if any pilot episode
  had an answer without counters or an open reservation, no main run.
- **Compute:** the model runs at OpenAI; the game engine runs locally (Linux or WSL: the pool forks), at most 4 games at
  a time, in one pool at the lowest process priority. No GPU.
- A run stopped by money or time: only complete repeats count; below one complete repeat, no reading.

## Extra question: does the form of a walkthrough help without its content? (added 2026-12-21)

Added while the main run was playing, before any result of the main run was computed or read (only the pilot and a
manual check of single pilot episodes had been read). The main run, its manifest and its analysis are not changed:
the main manifest carries the plan, runner and analysis as they were before this section, so the main run is finished,
resumed, replayed and analysed only from that version (commit `989881d`), never from a checkout with this section.

**Why.** Studies disagree on what a block without content does. In one, an empty skill scaffold raised the mean score
by 19.84 points while the real skill raised it by 4.05 and an unrelated skill by 1.52 (arXiv 2607.09711, a 4-task
ablation run once, which its authors call a diagnostic control). In two others, controls without the right content
(unrelated memory of the same site, arXiv 2607.10608; random memories, arXiv 2611.03930) stay near zero. Our own filler
(`placebo`) is fixed neutral text, not the form of a walkthrough, so it cannot tell which side ALFWorld is on.

**The arm `skeleton`.** The `full` block of the game (the same two walkthroughs) with every field emptied: the item
headers, the task line, each step's `[Observation k: '…', Action k: '…']` and the final observation keep their labels,
brackets, quotes, numbering and order, and every field holds `...` marks, one per token of the text it replaces
(`src/place_agent.py`, `skeleton_text`). No task, object, place, command or observation word is left. Two things of
the walkthroughs remain and are part of the form: the number of steps and the size of each field. Over the 134 games
the block is 0.9% to 1.9% longer than `full` (counted with o200k); without the emptying it is `full` byte for byte
(`place_agent.py blocks --extra` writes the 134 skeleton blocks; a test checks both facts on all 134 games).

**Runs.** Its own manifest (`freeze --games skeleton`), made from the same pilot decision as the main run: the same
player and settings, 20 steps, 3 repeats, the 134 games, the same games' units (`pp<repeat>~<task>`) so that each
skeleton game pairs with the same game and repeat of the main run, and the same study ledger and stop line. The
skeleton manifest names the main manifest it was made with, and its run is refused while any job of that main run has
no record. Cost at the main run's rate so far (0.0013 USD an episode for `full` up to 0.0044 for `placebo`, which is
the most expensive arm): at most about 2.2 USD for 402 episodes with the 1.2 safety factor, inside the 38 USD line
together with the main run.

**Analysis** (`place_analysis.py skeleton`, written before the data). Only repeats complete in both runs; per game the
mean over them; the wider of the t and family-clustered intervals, at 95%:

- `skeleton − none` and `skeleton − placebo`: does the form help on its own;
- `full − skeleton`: does the content add to the form.

Reading, fixed now (the first version was changed after review, before any skeleton episode, see below):

- **form alone helps**: `skeleton − none` and `skeleton − placebo` both above 0;
- **the skeleton beats filler but not the empty prompt** (or **the empty prompt but not filler**): form not shown to
  help; this row exists because filler can cost points against no block (the published result above is a gain over
  no block);
- **no sign that form alone helps**: neither above 0, and both upper ends under 10 points;
- **open**: otherwise.

A second sentence says whether `full − skeleton` is above 0. Only repeats complete in both runs are read; until every
repeat of both runs is complete the reading is printed as INTERIM. The analysis refuses two manifests that differ in
anything the episodes depend on (player, limits, repeats, pilot decision, ledger, games, bank, prompt and game loop,
filler, stale blocks); the runner, plan and analysis digests differ by necessity. The same numbers within 50 steps and
by task type are reported as description only.

**Prediction (before any skeleton episode).** No sign that form alone helps: about 0.55; open: about 0.30; form alone
helps: about 0.15. `full − skeleton` above 0: about 0.85.

**Limits.** The skeleton episodes are played after the main run, not mixed with it, so a change of the player's
service between the two runs would show as a difference; the `none` and `placebo` games of the main run are the
comparison. One skeleton shape is tested; other forms of emptying (shorter fields, no step lines) are not. The field
sizes carry a little of the procedure: an action's length hints at its kind (`go to shelf 2` is about 4 marks,
`take mug 1 from shelf 2` about 7), and the number of steps follows the task type. A positive result therefore cannot
separate the layout from this length-coded trace of the procedure.

**Review.** Two review rounds of this section and its code (2026-12-21), both before any skeleton episode. Round 1:
no critical point, two important ones, both fixed: the reading now needs the skeleton above both `none` and `placebo`
for "form alone helps" (it first needed only `placebo`), and the new test no longer calls the real tokenizer. Round 2:
no critical or important point; the freeze now also refuses a skeleton manifest whose game loop, bank, filler, stale
blocks or game list differ from the main run's.

**Runner.** The main run was resumed on 2026-12-21 with a runner that never stops for one game (a request timeout
with patient retries, a clock per game, a lost game handed out again alone); its records were carried, with the
manifest and runner each was played with. The skeleton run uses the same runner. Neither the prompt nor the game
changed.

## Who

Maintainer side (krapcys1-maker). The plan is reviewed by a GPT model (at most two rounds, from the maintainer's
subscription, not from the API budget) before it is frozen; the result is reviewed the same way before it is published.
