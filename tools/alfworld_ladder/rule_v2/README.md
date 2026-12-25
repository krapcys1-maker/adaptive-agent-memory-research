# RULE-V2 on your own GPU: rule, demonstration or own experience

This folder lets you repeat the lab program
[ALFWORLD-API-HAIKU-RULE-V2](../../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) with an open model that
you serve yourself with vLLM. The lab ran it with one model, Claude Haiku 5.5, through the API. Whether the pattern
holds for open models of other sizes is the open question.

**What the lab found with Claude Haiku 5.5** (300 ALFWorld games, solved = won within 20 steps, one sample per arm):

| arm | what the agent sees before every step | solved |
|---|---|---|
| `none` | nothing | 0.670 |
| `placebo` | neutral filler text, as long as the `retrieved_task` block | 0.570 |
| `retrieved_task` | 2 expert walkthroughs of the most similar goals | 0.793 |
| `retrieved_self` | 2 of the model's own earlier successful episodes, same retrieval rule | 0.783 |
| `type_rule` | the procedure of the goal's task type (below), padded with the filler to the same length | 0.637 |
| `type_rule_bare` | the same procedure, no filler | 0.670 |

The coordinator's registered arm-versus-arm analysis gives `retrieved_task` − `type_rule` = +0.157
(multiplicity-adjusted interval [+0.092, +0.221]), `type_rule_bare` − `none` = 0.000 and `retrieved_self` −
`retrieved_task` = −0.010 (both inside the equivalence margin of 0.12). In words: for this model, concrete
episodes helped and a short task-type procedure did not; the model's own successes were as useful as expert
walkthroughs; and the filler itself cost 10 points against no memory. That is one model in one environment.

**What we found with Qwen3-4B** (`--prompt v6`, the same 300 games, one sample per arm): walkthroughs again beat the
rule, and here the bare rule helped a little. The numbers, the caveats and all records are in
[`data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/`](../../../data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md).
With `--prompt hard` this model won 0 of 94 games.

**What @kangtegong found with Qwen3.5-9B** (`--prompt v6`, thinking off, the same 300 games;
numbers confirmed by an independent audit): walkthroughs beat the padded rule again (+0.137 [+0.059, +0.215]), the bare rule helped more
than in Qwen3-4B (+0.170 [+0.100, +0.240] over no memory), and the model's own episodes helped less than expert
walkthroughs (−0.113 [−0.193, −0.033]). Numbers, caveats and all records:
[`data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/`](../../../data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md).
Models other than these two are still to be tested.

## The arms

- `none`, `placebo` and `retrieved_task` are the V6 arms, run by the public V6 runner (`../v6/src/agent.py`,
  imported unchanged) on the V6 expert bank (`../v6/data/bank.jsonl`).
- `type_rule` shows one item per task type from [`rule/type_rules.json`](rule/type_rules.json) (SHA-256
  `e7961f036b30a2fca6f515db0d2b4c2d0f2eef3940e034536d7a2365dac5a8f2`). The rules were derived by code, with no
  model and no hand-written rule text, from the V6 expert bank and frozen before any episode: the steps present in
  at least 80% of a type's expert walkthroughs, in median order, with symbols for the object and the game-dependent
  places, and the type's fixed appliance by name (for example the microwave for heating). The task type comes from
  the goal text, never from the game id. Example (heating):

  ```
  Task type: heat some O and put it in R / put a hot O in R.
  Procedure (the steps common to the expert solutions of this type; O = the object named in the task, R = the receptacle named in the task, P = the place where O is found):
  - go to P
  - take O from P
  - go to microwave
  - heat O with microwave
  - go to R
  - move O to R
  ```

  The block is padded with the V6 filler items (filler first, rule last) to the token length of the
  `retrieved_task` block of the same game and seed, as the padded V6 arms are.
- `type_rule_bare` is the same rule item with no filler and no length match. In the lab it was a descriptive arm.
- `retrieved_self` needs a **self bank built from your own model** (stage 1 below). Its two episodes are chosen by
  the same goal-similarity rule as `retrieved_task`. They are trimmed to the `retrieved_task` length (no-op steps
  first, the winning step always kept) and padded with the filler.

`src/rule_derive.py` is the lab's derivation, byte for byte (its SHA-256 is recorded inside the rules file), so its
own default paths and command line refer to the lab's layout; use it only through `check-rules`.
`python src/rule_agent.py check-rules` derives the rules again from the public V6 bank and checks that the result
is identical to the frozen file, byte for byte.

## The games

[`data/units.json`](data/units.json) (SHA-256 `ef16c88986382f51988eb974de31910f03ea95b3bc603ac18d40a385fdded3d6`)
lists the 300 `train` games of RULE-V2, the games in the published `per_unit.csv`. They are a subset of
`../v6/data/units.json`, and no game shares a family with a bank walkthrough. Stage 1 runs on the 350 bank games
themselves, as the lab did, so a self-bank episode never comes from a test game's family. No `valid_seen` or
`valid_unseen` game is used, and the runner refuses any game outside these two lists.

## The prompt

- `--prompt hard` (the default) is the prompt of the Haiku programs. It has the V6 step template with the
  admissible-action list replaced by a short command grammar, and ends with a one-line "reply with one action in
  `<action>` tags" instruction (no reasoning request). This is what RULE-V2 measured.
- `--prompt v6` is the V6 prompt: the admissible-action list, step-by-step reasoning in `<think>` tags and the
  format reminder. Use it if your model solves almost nothing in HARD mode (`none` below about 0.15 within 20 steps
  on your first block). Report it as a different setup.

Every episode runs up to `--max-steps` (default 50, as the lab). `solved` means won within `--t-star` steps
(default 20). Each record also keeps `won_step`, so success within 10, 30, 40 or 50 steps can be computed later.
`--max-steps 20` cuts the cost of failed episodes and gives the same `solved` at T* = 20, but loses the later step
limits.

## Running it

You need the environment of the V6 runner (ALFWorld 0.4.2, TextWorld 1.7.0, the `json_2.1.2_tw-pddl` game archive
that `alfworld-download` extracts into a folder named `json_2.1.1`; see [`../v6/SETUP_SAME.md`](../v6/SETUP_SAME.md))
and a vLLM server for your model. The runner uses vLLM's `/tokenize` endpoint for every length match, so the
lengths are counted in your model's own tokens. Other OpenAI-compatible servers do not have that endpoint.

```bash
cd tools/alfworld_ladder/rule_v2
python src/rule_agent.py check-rules          # CPU, no model: must end with "fresh derivation identical: True"

# your model, served on port 8001 (any vLLM flags that fit your GPU)
python -m vllm.entrypoints.openai.api_server --model <your model> --served-model-name <name> \
  --host 127.0.0.1 --port 8001 --max-model-len 16384 --seed 0
export LADDER_VLLM=http://127.0.0.1:8001 LADDER_MODEL=<name>

# one block of 20 games x the five core arms (the block number is assigned in the issue thread)
python src/rule_agent.py batch --block 3 --arms none,placebo,retrieved_task,type_rule,type_rule_bare --out batch.jsonl
python src/rule_agent.py run --batch batch.jsonl --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1" --parallel 16
python src/rule_agent.py summary --records records.jsonl
```

`run` appends to `records.jsonl` and skips jobs that already have a record, so an interrupted run is resumed with
the same command. An episode that fails (server error, timeout) is printed to stderr and not written. Run the same
command again to retry it. For a new run, start the same command through `../guarded_run.py rule_v2 run …`: it also treats a server
outage after an empty answer as a failure, counts answers with several actions and restarts the workers
([why and how](../README.md#new-runs-start-the-runner-through-guarded_runpy)).

**`retrieved_self` (optional, two stages).**

```bash
# stage 1: arm none on the 350 bank games, 50 steps (--block 1..7 splits it into blocks of 50); won episodes keep their trajectory
python src/rule_agent.py batch --self-build --out build_batch.jsonl
python src/rule_agent.py run --batch build_batch.jsonl --out build_records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python src/rule_agent.py self-bank --records build_records.jsonl --out self_bank.jsonl
# stage 2: the main arms, with retrieved_self
python src/rule_agent.py batch --block 3 --out batch.jsonl          # all six arms
python src/rule_agent.py run --batch batch.jsonl --out records.jsonl --self-bank self_bank.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
```

`self-bank` prints how many stage-1 games were won within 20 steps. The lab required this share to lie in
[0.15, 0.85]. Outside that band the self bank is too small, or the games are too easy for the model, and the
comparison says little.

**Cost.** Qwen3-4B with `--prompt v6` took about 46 hours for both stages on one RTX 3060 (2,150 episodes). Each episode makes at most 50 model calls. In HARD mode the answers
are a few tokens long, so prompt processing dominates. Please report your own times. As a rough guide from the V6
run, a 4B model averaged about 84 s of batch time per episode on one RTX 3060 with longer, reasoning answers. That
puts one block of 20 games × 5 arms (100 episodes) at a few GPU hours, and all 300 games × 6 arms at a few days on a
single consumer card.

## Submitting

Comment on the issue first. Run only the block you are assigned (the issue says how blocks are given out). Then
open a pull request adding `data/contrib/rulev2-<model-slug>-<your-login>-b<block>/` with:

- `batch.jsonl` and `records.jsonl` (and `build_batch.jsonl`, `build_records.jsonl`, `self_bank.jsonl` for
  `retrieved_self`), unedited;
- `card.json` and `summary.json`, written by
  `python src/rule_agent.py summary --records records.jsonl --card-dir data/contrib/<your folder>`. The card records
  the model name, the vLLM version, the GPU (if `nvidia-smi` is present), the settings and the SHA-256 of every
  instrument file. Add the model's exact revision, the quantisation and the vLLM flags in a short `README.md`;
- every started run, including an interrupted one, marked as such.

Use relative paths only. The records hold the full action sequence of every episode, so the maintainer can replay
them on the CPU and recompute `won`, `won_step` and the retrieved entries, as for every volunteer cell
([how results are checked](../../../docs/research-map/VOLUNTEER_COMPUTE.md#how-results-are-checked)).

## Tests

`tests/test_alfworld_ladder_rule_v2.py` (CPU only, faked token counts) checks the pinned digests, the byte-identical
re-derivation of the rules, the game list, the block of every arm in both prompt modes, the self-bank trimming,
the job checks and the summary.

## Stale experience (#357)

`src/stale_agent.py` runs the #357 test on the same 300 games: `none`, `placebo` and `retrieved_task` as above,
plus two arms that change only the place where the shown walkthrough found its target object (P):

- `loc_masked` writes the symbol `P` instead of the name, and the block starts with one line that defines it;
- `loc_stale` writes another receptacle of the same room (R) that the bank never shows holding that object type.

The rules for P and R are in the docstring of `src/stale_blocks.py`. Both arms are padded with the V6 filler to the
`retrieved_task` length. `stale_agent.py` imports `rule_agent.py` unchanged. Its `run` restarts each worker after 20
episodes, because TextWorld keeps a 34.7 MB library copy for every loaded game until the process exits. It also
writes interrupted episodes to `<records>.errors.jsonl`.

```bash
cd tools/alfworld_ladder/rule_v2/src
python stale_agent.py batch --out batch.jsonl                    # 300 games x 5 arms, in blocks of 20 games
python stale_agent.py run --batch batch.jsonl --out records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1" --prompt v6
python stale_agent.py summary --records records.jsonl            # add --model-4b for the drift check
```

`data/stale_pr_table.csv` lists, before any episode, one row per game, shown walkthrough and P. Each row gives P and
R, and whether their types hold an object of the tested game's target type at the start. Those start states come
from the games' PDDL problems and are in `data/stale_initial_states.json`. `python stale_agent.py pr-table` and
`python stale_agent.py initial-states` rebuild both. `tests/test_alfworld_ladder_stale_357.py` (CPU only) checks the
rewrite, the rule for R, the table, the length match and the decision rule.

## Relevant, same type or any walkthrough?

`src/relevance_agent.py` plays the two random controls of @Yusyer174 (#332, #373) next to `placebo` and `retrieved_task`
on the same 300 games. The question, the predictions, the decision table and the commands are in
[`RELEVANCE_PLAN.md`](RELEVANCE_PLAN.md). The result on Qwen3-4B is in [RELEVANCE-4B](../../../data/lab/alfworld-relevance-v1/README.md). `tests/test_alfworld_ladder_relevance.py` (CPU only)
checks the frozen pairs, the handling of missing and double answers, resuming, and the analysis.

## Do the main results hold on games we never used?

`src/confirm_agent.py` plays four conditions (nothing, filler, random walkthroughs of the same task type, matching
walkthroughs) on 285 games that no study of ours has used, three times each, on Qwen3-4B and Qwen3.5-9B. The claims and
the rule for "confirmed" were fixed before the first game: [`CONFIRM_PLAN.md`](CONFIRM_PLAN.md). All four claims were
confirmed on both models: [Qwen3.5-9B](../../../data/lab/alfworld-confirm-285-qwen35-9b/README.md),
[Qwen3-4B](../../../data/lab/alfworld-confirm-285-qwen3-4b/README.md).
`tests/test_alfworld_ladder_confirm.py` (CPU only) checks the list of games, the safeguards and the analysis.

## Do they hold in new rooms, and can we predict which help is enough?

`src/unseen_agent.py` plays five conditions (the four above and the task-type rule) on the 134 `valid_unseen` games, which lie in
**four rooms** the memory bank never saw. The games were opened once on 19 December 2026. The claims and the frozen prediction
are in [`UNSEEN_PLAN.md`](UNSEEN_PLAN.md); [`UNSEEN_NOTES.md`](UNSEEN_NOTES.md), written before any result, corrects its simulated
chances and says how we read the result. Results, after two rounds of audit by a model of another family:
[Qwen3.5-9B](../../../data/lab/alfworld-unseen-134-qwen35-9b/README.md), [Qwen3-4B](../../../data/lab/alfworld-unseen-134-qwen3-4b/README.md),
[the prediction and what decided the games](../../../data/lab/alfworld-unseen-134-prediction/README.md). Short version: matching examples beat no
memory and filler within 20 steps on both models, and beat no memory within 50 steps (for Qwen3.5-9B the lead over 50 steps is carried by the kitchen: +39.4 there, +2.3 [−2.9, +7.6] in the other rooms); they beat the task-type rule
only on Qwen3.5-9B (+13.4 points; Qwen3-4B +6.7, open); they beat random examples of the same type only on Qwen3-4B (+12.4; Qwen3.5-9B +6.2, open).
The frozen prediction ("examples add most over the rule in cooling and heating") held within 20 steps (+20.0 points, in one kitchen) but not within 50 steps, and
random examples of the same type already give 79% of it. Over the whole game of 50 steps the rule is ahead of the examples for Qwen3-4B, so examples speed games up within 20 steps; they are not shown to be needed. Where neither shown example starts in the right kind of place, the lead over random examples disappears. Hypothesis: an example teaches the place. It is not shown causally here; the test that decides it gives the same game an example with the right place and an example with a wrong place (see also the independent audit in [#465](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/465)). The verdicts are about these 134 games, not about new rooms in general.
`tests/test_alfworld_ladder_unseen.py` (CPU only) uses invented games.

## Does the wording of the goal cause failures, and does memory help more there?

ALFWorld states the same kind of task as "clean some mug and put it in cabinet" or as "put a clean mug in cabinet". In our
285-game confirmation most of the extra wins with walkthroughs came from games of the second kind. `src/wording_agent.py`
plays the 137 games that need cleaning, heating or cooling in both wordings. The claims, the sentences we may write and the
rule for stopping are fixed before the first game: [`WORDING_PLAN.md`](WORDING_PLAN.md). Played on 22 and 23 December 2026.
[Result](../../../data/lab/alfworld-goal-wording-137/README.md): all claims confirmed on both models. Without memory
Qwen3-4B won 60.6% of the plays with the named action and 11.9% with the adjective, Qwen3.5-9B 47.0% and 20.7% (50 steps); two
walkthroughs add more points under the adjective, which starts lower and has more room to gain: of the games lost
without memory they save (net) 10.5% and 52.8% under the named action, 45.0% and 69.3% under the adjective. For heating
alone an effect of the wording without memory is not shown.
`tests/test_alfworld_ladder_wording.py` (CPU only) uses invented games.

## How should an agent write down a mistake: as a fact, a ban or advice?

The same real mistake (an object put down without cleaning or cooling it) is shown in three forms of equal length, next to
filler and to the card of steps, on 179 games that no study of ours has used. `src/failure_note_agent.py` plays them. The
claims, the sentences we may write and the rule for stopping are fixed before the first game:
[`FAILURE_NOTE_PLAN.md`](FAILURE_NOTE_PLAN.md). Played from 24 to 25 December 2026.
[Result](../../../data/lab/alfworld-failure-note-179/README.md): on both models the plain fact wins more games than filler and fewer than the
advice; the ban and the advice are close. For Qwen3.5-9B the lead of the advice needs the third repeat, which was finished
after the limit of money had been raised during the run.
`tests/test_alfworld_ladder_failure_note.py` (CPU only) uses invented games.

## Is part of the gain a format effect? (#466)

`src/repair_agent.py` runs `rule_agent.py`, unchanged and through `../guarded_run.py`, with a format repair: an answer
without an action tag that was not cut off is asked again with the same prompt and a new seed, at most N times
(`--format-repair N`, 0 to 3), the same way in every arm. `--format-repair 0` takes the same path without any repair, so
arms with and without repair can be compared. Each record keeps the counts before and after repair and the first
answers that were repaired, and a records file holds one setting and one version of the file only. Workers started
with fork, spawn or forkserver all have the repair. The plan, the pilot and the decision rule for the full run are in
#466.

```bash
python src/repair_agent.py run --format-repair 2 --batch batch.jsonl --out records.jsonl \
  --data-root "$ALFWORLD_DATA/json_2.1.1" --prompt v6 --parallel 16
```

`tests/test_alfworld_ladder_rule_v2_repair.py` (CPU only) checks the repair with a scripted model and runs the real
command end to end on a stand-in game, also with two workers started in each of those three ways.
