# Plan: one mistake, written into memory as a fact, a ban or advice

**Status:** plan and code, written on 23 December 2026, before any episode of this run.

## Why

An agent loses a game and keeps a note about it. How should the note be written? As what happened ("the fork was put in
the sidetable without being cleaned in the sinkbasin first"), as a ban ("never ...") or as advice ("always ...")? Memory systems do all
three. We want to know whether the form matters when everything else is the same.

What we found before writing this plan:

- [arXiv 2611.36670](https://arxiv.org/abs/2611.36670): robots try the **same** scene again after a failure. Being told
  only that it failed gave 43.3% (Opus 5.5), the hidden cause 93.3%, the cause with a ready repair 83.3%. For Sonnet the
  last two were 61.1% and 58.3%, for GPT-6 Astra 71.4% and 85.7%, all on few scenes. No ban was tested on its own, and
  the length of the texts is not compared.
- [arXiv 2604.11088](https://arxiv.org/abs/2604.11088): general rules for a coding agent, 35 tasks. The three rules that
  helped were bans, the four that hurt were instructions. The rules differ in content, and the authors call the result
  suggestive.
- [arXiv 2608.27924](https://arxiv.org/abs/2608.27924): memory for questions without an answer. A description of the
  event and a one-sentence rule gave similar scores, numbered or titled steps mostly the best ones. The content was not
  the same across the forms.
- [arXiv 2610.33029](https://arxiv.org/abs/2610.33029): a lesson written after an unlucky failure made readers name the
  worse tool in 11.6% of the next runs, against 0.4% with an unrelated note. The author calls a note with the bare fact
  the most direct next control.

We did not find a study that writes the same failure as a fact, a ban and advice of about equal length and then measures
finished **new** tasks. That does not prove that there is none.

## The three claims, for each model alone

Unit: a game. Value: its share of wins within **50 steps** over the repeats. All three are two-sided and share a 5%
error, so each interval has a level of 98.3%.

1. The plain fact against filler.
2. The plain fact against the advice.
3. The ban against the advice.

An interval above or below 0 shows a difference, however small it is. If it contains 0, claims 2 and 3 have two more
outcomes: **about the same**, if the whole interval lies within 10 points of 0, and otherwise **open**. "Open" does not
mean "no difference". Models are not pooled.

Three more sentences follow a verdict on claim 2 or 3 where they apply. The program adds them, so nobody can forget them.
For claim 3 they say "the ban" instead of "the plain fact":

- about the same, and neither of the two notes beats filler (same kind of interval as in claim 1): "Neither the plain fact
  nor the advice is shown to win more games than filler."
- about the same, and both win at least 85% of the games: "With the plain fact and the advice at least 85% of the games are
  won, so there was little room for a difference."
- a difference is shown, but the whole interval lies within 10 points of 0: "The difference between the plain fact and the
  advice is small (less than 10 points)."

### What we will write

| | First wins more | First wins fewer | About the same | Open |
|---|---|---|---|---|
| 1 | Writing down the mistake as a plain fact wins more games than filler. | Writing down the mistake as a plain fact wins fewer games than filler. | | It is not shown that writing down the mistake as a plain fact wins more games than filler. |
| 2 | The plain fact wins more games than the advice. | The plain fact wins fewer games than the advice. | The plain fact and the advice win about the same number of games (less than 10 points apart). | Whether the plain fact or the advice wins more games stays open. |
| 3 | The ban wins more games than the advice. | The ban wins fewer games than the advice. | The ban and the advice win about the same number of games (less than 10 points apart). | Whether the ban or the advice wins more games stays open. |

Without a verdict we write "No verdict on claim 1." (or 2, or 3). The table is in the code too
([`failure_note_analysis.py`](src/failure_note_analysis.py)), and a test compares the two. We publish the result whatever
it is. No claim is added, dropped or reworded after the run.

**What follows for a memory.** If the fact beats filler and wins about as many games as the advice, or more, the plain
record is enough here and nothing has to be rewritten. If it wins fewer than the advice, a recorded failure should be
turned into an instruction before it is shown, unless the difference is small as defined above. If claim 2 stays open,
this run gives no reason to change anything.

**The interval** is the one of [WORDING_PLAN.md](WORDING_PLAN.md): the wider of two, games independent and games grouped
by room. There are 40 rooms.

**What we expect** (not part of the test): the fact helps against filler; ban and advice are within 10 points of each
other. For the fact against the advice we have no strong expectation.

## The notes

Every note has the same three lines. Only the words after "Note:" differ, and they have the same number of words:

> An earlier game of yours, not solved.
> Task: put a clean fork in sidetable.
> Note: ...

| | Fact | Ban | Advice |
|---|---|---|---|
| clean-1 | the fork was put in the sidetable without being cleaned in the sinkbasin first. | never put the fork in the sidetable without cleaning it in the sinkbasin first. | always clean the fork in the sinkbasin first, before putting it in the sidetable. |
| clean-2 | the bowl was put in the fridge without being cleaned in the sinkbasin first. | never put the bowl in the fridge without cleaning it in the sinkbasin first. | always clean the bowl in the sinkbasin first, before putting it in the fridge. |
| cool-1 | the mug was put in the sidetable without being cooled in the fridge first. | never put the mug in the sidetable without cooling it in the fridge first. | always cool the mug in the fridge first, before putting it in the sidetable. |
| cool-2 | the pot was put in the diningtable without being cooled in the fridge first. | never put the pot in the diningtable without cooling it in the fridge first. | always cool the pot in the fridge first, before putting it in the diningtable. |

- **The mistakes are real.** They come from four games of our earlier run ([CONFIRM_PLAN.md](CONFIRM_PLAN.md)). In each,
  both models, in all three episodes without memory, held the object, put it into the asked place without having cleaned
  or cooled it, never did so later, and lost. In all six episodes with the mug, and in three of the six with the pot, the
  object already stood in the asked place: the agent took it from there and soon put it back. The counts are in
  [`data/failure_notes.json`](data/failure_notes.json). The published files of that run confirm the losses and the put-down
  objects; the order of the steps comes from the full records, which are not published.
- **The words are ours.** We chose what matters in the failure. The game never tells the agent that the fork was dirty.
  Nor does it tell which device does it. So this run is about how to write down a mistake that was understood. It says
  nothing about whether an agent understands it by itself.
- **All three forms speak of that one object.** A general ban beside a specific fact would test how general a note is,
  not its form.
- **All three forms name the device** (sinkbasin or fridge). Without it they would say no more than the goals of the form
  "cool some mug and put it in cabinet", and those are not enough for Qwen3.5-9B: without memory it won 13 of 69 such
  plays in our earlier run. In the 48 where it took the object it cooled it 15 times; it often went to the sinkbasin or
  the microwave instead. With matching walkthroughs it cooled the object in 51 of 53. For cleaning the word was enough
  (89 of 96).
- **The note is always about another game, another object and another place.** A ban on "the fridge" could otherwise keep
  the agent away from the very place it has to use. For the same reason we avoid a note about a kind of place where the
  object of the game lies at the start; in five games no other note is left. Where two notes are left, a hash of the game
  picks one. All three forms get the same one, in every repeat.

## Conditions

| | What the prompt gets |
|---|---|
| `placebo` | filler |
| `note_fact`, `note_ban`, `note_advice` | filler, then the note |
| `type_rule` | filler, then the card of steps of the earlier runs |

All five have about the length of the two walkthroughs that `retrieved_task` would show for the game (within 3%), and
the same words around them. The filler alone has two entries, all others a third one with the note or the card, so claim 1
also contains the effect of a third entry. The amount of filler before the three notes follows from that length; it can
differ by a line if the notes differ by a few tokens.

The card is a landmark, described only. It also gives the commands and the order of all steps, which the notes do not. A note that
wins fewer games than the card may do so because it says less, not because of its form.

## Games

**179 games** of ALFWorld's training set, 92 that need cleaning and 87 that need cooling. None was played, shown or
reserved in a study of ours, and no game of `valid_unseen` is used. They are the unused games of
[`data/confirm_unused.txt`](data/confirm_unused.txt), one from each family (same kind, object, place and room), drawn by
`failure_note_agent.py pool`. So the games are new, but not the rooms and tasks: another game of **every** one of these
families was used before (17 in the 285 games, 77 in the 300 games, 85 in the bank of walkthroughs). The models do not
learn from one run to the next, and no walkthrough is shown here.

- **All goals have the same form:** "put a clean mug in cabinet". The agent has to infer the step that the note is about.
  ALFWorld writes about half of these games as "clean some mug and put it in cabinet"; there the goal line is rewritten,
  with the code of [WORDING_PLAN.md](WORDING_PLAN.md). The result is also shown separately for the two groups.
- **The step is really needed.** Before the list was fixed, the solution that ships with each game was played twice, once
  whole and once without the cleaning or cooling. All 179 games were won the first time and not the second; no game was
  refused for this.
- **Heating is left out.** In our earlier runs Qwen3.5-9B often put the object into the microwave and did not use the
  command "heat". That is another mistake, and these notes would not repair it.

## Models and settings

`Qwen/Qwen3-4B-Instruct-2507-FP8`, then `Qwen/Qwen3.5-9B` (thinking off), with the revisions, prompt, server and settings
of [WORDING_PLAN.md](WORDING_PLAN.md), on the same kind of machine (two RTX 3090).

179 games × 5 conditions × 3 repeats = **2,685 episodes per model**. The five cells of a game stand next to each other in
random order, the games in random order, one repeat after the other.

9B is started whenever the 4B run is technically correct, whatever its result.

**What we already knew.** The run of WORDING_PLAN.md uses other games, but the same card and filler. When this plan was
written, its 4B part was closed and we had read it; its 9B part was still running and nobody had counted its wins. In
the published earlier run, with filler, goals of this form (cleaning, heating and cooling together) were won in 11.8% of
the episodes by 4B and 20.4% by 9B. The kinds differ much: cleaning 0 of 78 and cooling 2 of 69 by 4B, cleaning 30 of 78
and cooling 2 of 69 by 9B. With matching walkthroughs 9B won 69 of 78 of these cleaning games. So the notes may all reach the
ceiling there and tie for that reason. The results by kind will show it.

## Chance to find a difference

`failure_note_analysis.py power`, 1,000 simulated runs per line, with the real games and rooms. The spread between games
is an assumption: the difference between two notes varies between games with a standard deviation of about 0.35.

| Case, 3 repeats | Fact beats filler | Fact wins fewer than advice | Fact and advice about the same | Ban and advice about the same |
|---|---:|---:|---:|---:|
| none of the three notes helps | 1% | 0% | 95% | 96% |
| all three notes help the same, 45% wins | 100% | 1% | 70% | 64% |
| all three notes help the same, 60% wins | 100% | 0% | 70% | 70% |
| fact 8 points behind | 100% | 65% | 4% | 64% |
| fact 10 points behind | 100% | 82% | 1% | 69% |
| fact 12 points behind | 100% | 95% | 0% | 66% |
| the fact adds 8 points to filler | 56% | 100% | 0% | 66% |
| the fact adds 12 points to filler | 91% | 100% | 0% | 68% |

So a true difference of 10 points is found in about 8 of 10 runs, and a true tie is shown in about 2 of 3. With two
repeats these fall to 72% and to a little under half.

## Besides the claims, described only

With 95% intervals that are not adjusted for their number: every condition against filler and against the card, ban
against fact, all at 20 and 50 steps; the three claims by cleaning and cooling, by note, by goal line (own or rewritten)
and without the games whose object starts in two places. Without intervals: the steps on the way (object taken, action
offered, tried, done, object put down before or after it); losses after a skipped step; form of the answers, steps and
tokens.

## Rules for running

Those of WORDING_PLAN.md, with these numbers and one other check before the run:

- **Before the first episode**, `failure_note_agent.py check` plays the shipped solution of every game on the machine of
  the run, without a model, in the raw game and in the version with our goal line. Both must win and show the same apart
  from that line, and the solution without the step must not win. It also notes the digest of the memory text of every
  game and condition; the run and the analysis accept no other text. One problem and nothing is started.
- A repeat counts with at least 174 of the 179 games complete in all five conditions, and a game counts if it is complete
  in all of these repeats. Below **164** games there is no verdict.
- A technical test of 2 games (10 episodes, other sampling seeds) is played first and never counted.
- Nobody looks at wins before the run of that model is closed. It is closed when every job is played or given up after
  three errors, or when the limit of money set before the first episode is reached. In that case the full repeats count.
  If the machine is lost and the run cannot go on, we close it before anybody looks at wins, and say so. The program gives
  no report for a run with jobs left unless one of these two reasons is given, and 9B is not started before 4B is closed.
- Every episode is replayed without the model, and every prompt is rebuilt and compared. One difference and there is no
  report.
- The digests of this plan and of the analysis are on the card of the run.

## What this run cannot say

One game, two small models, two kinds of skipped step, four mistakes. The notes were written by us and are correct; a
wrong note may do more harm as a ban or as advice than as a fact. The notes contain the word "clean" or "cool", which the
filler does not, so a part of what they add over filler may be a reminder of a word from the goal.

The three forms are not equal in every word either. The advice names the step as the game's command does ("clean the
fork"), the ban says "cleaning" and the fact "cleaned". That belongs to the form: advice says what to do. But if the advice
wins more games, this run cannot tell whether that is because it is an instruction or because it repeats the word of the
command. The sentences above are about these texts.

## Run it

Each of the four runs (technical test and main run, 4B and 9B) gets **its own folder**: a second card in the same folder
would overwrite the first, and then its records can no longer be checked. This is one of them; `check.json` is made once per
model.

```sh
cd tools/alfworld_ladder/rule_v2/src
export LADDER_VLLM=http://127.0.0.1:8000 LADDER_MODEL=Qwen/Qwen3-4B-Instruct-2507-FP8
export LADDER_SERVER_INFO=server.json LADDER_EQUIV=check.json          # as in WORDING_PLAN.md
D=$ALFWORLD_DATA/json_2.1.1
python failure_note_agent.py check --data-root $D --tokenizer $MODEL_FOLDER/tokenizer.json --out check.json
python failure_note_agent.py batch --out batch.jsonl                    # with --test: the technical test
python failure_note_agent.py card --batch batch.jsonl --out card.json --parallel 40                     # 32 for 9B
python failure_note_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root $D --parallel 40
python failure_note_agent.py replay --records records.jsonl --data-root $D
python failure_note_analysis.py technical --records records.jsonl --card card.json
python failure_note_analysis.py report --records records.jsonl --card card.json --json report.json
```
