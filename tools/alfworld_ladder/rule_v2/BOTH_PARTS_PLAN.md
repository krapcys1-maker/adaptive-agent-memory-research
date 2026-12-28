# Plan: do two short hints together give more than the sum of what each gives alone?

**Status:** plan and code, written on 27 December 2026, before any play of this study. Program `both-parts-v1`. Every
model is judged alone, by the same rules.

## Question

An agent in the text game ALFWorld has to cool a pan and put it on the counter. It may lack two things: **what to do**
(take it, cool it in the fridge, put it down) and **where to look** (pans are usually on the stove). A memory can give
the first, the second, or both.

**If both are given, does the agent win more games than the two separate gains added up?**

- **If yes,** testing the parts of a memory one by one makes each look less useful than it is next to the other.
- **If the gains just add up,** each part can be stored, tested and dropped on its own.
- **If together they give less,** the parts replace each other in part.

This is a question about adding up. Whether an agent should *get* both parts is another question, with its own
comparison: both against each part alone. It is reported next to the main test.

## Why we ask

**An observation on old data, found after the fact.** In the public runs of Qwen3.5-9B by @kangtegong
([#399](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/399),
[#403](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/403),
[#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404)) we looked at the 151 games that
need an object cleaned, cooled or heated. Three plays per game and arm (453 plays):

| Won within | Filler | Places | Rule | Both | Sum of the two gains would give | Surplus, 95% |
|---|---:|---:|---:|---:|---:|---|
| 20 steps | 43 (9.5%) | 61 (13.5%) | 163 (36.0%) | **242 (53.4%)** | 40.0% | +13.5 points [+6.1, +20.8] |
| 50 steps | 110 (24.3%) | 118 (26.0%) | 253 (55.8%) | **292 (64.5%)** | 57.6% | +6.8 points [−0.03, +13.7], includes 0 |

We chose this group of games and this question after seeing the data. It is a reason to test, not a result. The plays
are the first ones per game, arm and seed in `data/contrib/`: `rulev2-…-b1-15/records.jsonl` (seed 0, filler and rule),
`rulev2-…-seeds-1-2/records-s1.jsonl` and `records-s2.jsonl` (seeds 1 and 2, filler and rule),
`places404-…/records.jsonl` and `places404-seed0-…/records.jsonl` (places and both). The 151 games lie in 40 rooms.

**An observation against it.** With gpt-6-luna and two halves of a worked example the sign was the other way: −8.0
points [−14.8, −1.1], also after the fact
([study](../../../data/lab/alfworld-place-or-procedure-134-luna/README.md)). That model already won 61% of the games
within 20 steps without memory, and its two halves carried partly the same information.

**What others found.** Three papers report all four cases in ALFWorld. We found no interval or test for the surplus in
any of them. The counts are ours, from the printed percentages (RPMS prints them). The last column is our rough
calculation, `both − first − second + none`, ± 1.96 standard errors if the four results were independent single plays.

| Paper | The two parts | Model | None, first, second, both | Surplus |
|---|---|---|---|---|
| [RPMS, 2603.17831](https://arxiv.org/abs/2603.17831), Table 3 | rules, memory of episodes | Llama 3.1 8B | 48, 68, 55, 80 of 134 | +3.7 ± 17 |
| [NPM, 2606.29824](https://arxiv.org/abs/2606.29824), Table 1 | written workflows, steering inside the model | MiniCPM3-4B | 32, 44, 42, 52 of 134 | −1.5 ± 16 |
| | | Qwen3-4B | 41, 71, 54, 82 of 134 | −1.5 ± 16 |
| | | Qwen3-8B | 53, 84, 76, 89 of 134 | −13.4 ± 16 |
| [DuoMem, 2606.29961](https://arxiv.org/abs/2606.29961), Table 1 | a teacher's memories, fine-tuning ("none" has the model's own memories) | Gemma4-E2B | 20, 23, 65, 78 of 140 | +7.1 ± 14 |
| | | Qwen3-4B | 77, 79, 101, 109 of 140 | +4.3 ± 15 |
| | | Qwen3-8B | 90, 86, 85, 90 of 140 | +6.4 ± 16 |
| | | Gemma3-12B | 58, 65, 79, 93 of 140 | +5.0 ± 16 |

(DuoMem's text says 134 test games; its percentages fit only 140.) RPMS is the closest work. It asks the same question
for rules and episodes, and its authors suggest a positive interaction. **So the question is not new.** What we did not
find is an answer precise enough to separate a surplus from none, and none for a rule together with places.

## What is played

| Arm | What the agent sees in every step |
|---|---|
| `placebo` | neutral filler |
| `type_rule` | the steps for this type of task, from 350 solved games |
| `places_only` | one sentence: the up to three kinds of place where the solved games most often found this object |
| `rule_places` | the rule and the sentence |

All four texts are filled up with the same neutral lines to the same target length. The program counts them with your
model's own tokenizer before the first play and refuses to start if one of them is more than 3% off. The rule and the
sentence are word for word those of #404.

- **Games:** the 137 games of the [confirmation](CONFIRM_PLAN.md) that need cleaning (65), cooling (46) or heating (26),
  in 37 rooms. None of them is among the 300 games in which we saw the pattern. Every object has a place list; the list
  is right in 112 games.
- **Plays:** 137 games × 4 arms × 3 repeats = **1,644 plays**, up to 50 steps each, in a mixed order.
- **Model:** any open model you can serve with vLLM. Settings are fixed in the code: the V6 prompt with the list of
  actions, temperature 0.7, 2,048 tokens per answer. If the model can reason at length before it answers, turn that off.

**Trial first.** 20 plays of five other games. With fewer than 2 wins in 50 steps the model has not passed, the program
refuses the full run, and that is the report. This is a stopping rule that saves a day, not proof that the model cannot
play: if the 20 plays were independent, a model that wins 10% of its games would fail about 4 times in 10, and they are
four plays each of five games, so it is more. The trial never enters the result.

## The main test, fixed now

For each game: **surplus = both − rule − places + filler**, in games won **within 20 steps**, averaged over the three
repeats. The value is the mean over the 137 games with a 95% interval; games of the same room are grouped (37 rooms, CR1
standard error, t with 36 degrees of freedom). The verdict depends on this interval and on nothing else. The first row
that fits:

| If | Verdict |
|---|---|
| the interval of the surplus is above 0 | **More.** Together they win more games than the two gains added up. |
| the interval is below 0 | **Less.** Together they win fewer. |
| its upper end is below +8 points | **No large surplus.** A surplus of 8 points or more is excluded. |
| otherwise | **Open.** This run cannot tell. |

Eight points is our choice, the limit of [SHORT_PLAN](SHORT_PLAN.md). There is one main test per model. Models are
never added together. **A verdict needs all 1,644 plays,** and a replay that confirms every one of them.

## Always reported next to it

These readings never change the verdict. All use 20 steps and 95% unless they say otherwise.

1. **Do both together help at all?** Both − filler above 0, or "not shown".
2. **Are both better than each part alone?** Shown only if both − rule *and* both − places are above 0. An agent should
   get both only if (1) holds too. A surplus alone does not say so: with 20% (filler), 60% (rule), 5% (places) and 55%
   (both) the surplus is +10 points and the rule alone is still better.
3. **Was there room?** If the sum of the two gains is above 90% of the games, a surplus can hardly show. We say so.
4. **The same surplus at 50 steps, and the difference between the two** (surplus at 20 − surplus at 50, with its
   interval). If it is shown at 20 and not at 50, we write exactly that. "Not shown at 50" does not mean "only faster".
5. **Two other yardsticks.** Games won are shares, and shares need not add up even when two hints do not influence each
   other. If a game is a chain (find the object *and* do the step) and each hint repairs one link, the *chances*
   multiply. Another common yardstick multiplies the *odds*. We show what `both` would win on each. In the old data the
   sum gives 40.0%, the odds 45.5%, the chances 51.0%, and 53.4% was measured; against the odds that is +7.9 points
   [−2.4, +19.0], **not shown**. So even a clear surplus in points can be what two independent repairs give. No
   yardstick shows how the hints work together, and we will not claim that one hint "makes the other work better".
6. Each hint against filler; clean, cool and heat apart; goals that name the step ("cool some pan …") and goals that
   only hint at it ("put a cool pan …"); games with a right and with a wrong place list; and the result without the
   seven games whose object is listed in two places at the start, because such a game can report a false win. These are
   descriptions without a verdict.

## What we expect

Written before the first play. In a model that wins between 5% and 40% of the games with filler: "more" or an estimate
above 0 with probability 0.85, most likely +5 to +14 points, and smaller at 50 steps. In a model that wins more than 60%
with filler: about 0 or below.

**What counts for or against it:** only models that win 5% to 40% with filler, in which both together are shown to help (1)
and there was room (3). **What would prove us wrong:** two such models with the verdict "less" or "no large surplus". Then
we drop the idea. The guess about strong models is weaker and has no such rule. Every model is listed with its verdict.

## How sure can one run be?

In the old data the standard error was 3.6 points at 20 steps, with three plays of 151 games. With 137 games that
becomes about 3.8 points. The approximate chance that the interval of the surplus lies above 0:

| True surplus | Chance |
|---:|---:|
| +5 | 0.24 |
| +8 | 0.53 |
| +10 | 0.72 |
| +13.5 | 0.93 |

If there is no surplus at all, 8 points are excluded in about 5 of 10 runs. A smaller surplus of about 5 points
would mostly be missed, so "open" is a likely and honest outcome. Another model can have a larger standard error.

## What this cannot show

- **One game, two kinds of hints.** ALFWorld's places are predictable, and every game needs both an object and a step.
  Where only one thing is missing there is nothing to add up.
- The rule and the places come from solved games of an expert program, not from the agent's own games.
- The rule says "go to P, the place where O is found". The sentence fills in exactly that. Two hints that do not fit
  together so well may behave differently.
- Two models that differ in the verdict do not show *why* they differ. The result holds for models that pass the trial.

## Run it

You need Linux or WSL, Python 3.12, the game (ALFWorld 0.4.2, TextWorld 1.7.0) and a vLLM server (0.33.0 is the
version we know). Use two terminals.

**Terminal 1: the server.** Replace the name, the commit and the memory share. The last line is for models that reason
on their own, such as Qwen3.5; other models have another switch or none. More in
[SETUP_SAME.md](../v6/SETUP_SAME.md).

```bash
vllm serve "Qwen/Qwen3-4B-Instruct-2507-FP8" --revision "<commit of the model repository>" \
  --host 127.0.0.1 --port 8001 --max-model-len 16384 --gpu-memory-utilization 0.80 --seed 0 \
  --default-chat-template-kwargs '{"enable_thinking": false}'
```

**Terminal 2: the games,** from the main folder of this repository.

```bash
python3.12 -m venv ~/both-parts && source ~/both-parts/bin/activate
python -m pip install alfworld==0.4.2 textworld==1.7.0
export ALFWORLD_DATA="$HOME/alfworld_data" && alfworld-download

export LADDER_VLLM="http://127.0.0.1:8001"
export LADDER_MODEL="Qwen/Qwen3-4B-Instruct-2507-FP8"            # the name the server offers
export SETUP="Qwen/Qwen3-4B-Instruct-2507-FP8 @ <commit>, FP8, own reasoning off"
export GAMES="$ALFWORLD_DATA/json_2.1.1"
cd tools/alfworld_ladder/rule_v2/src

# 1. the trial: 20 plays
python both_parts_agent.py batch --trial --out ~/trial.jsonl
python both_parts_agent.py run --batch ~/trial.jsonl --out ~/trial-records.jsonl --setup "$SETUP" --data-root "$GAMES"

# 2. only after "passed": the full run, 1,644 plays; the same command continues after an interruption
python both_parts_agent.py batch --out ~/batch.jsonl
python both_parts_agent.py run --batch ~/batch.jsonl --out ~/records.jsonl --trial ~/trial-records.jsonl \
  --setup "$SETUP" --data-root "$GAMES" --parallel 16

# 3. play every recorded action again on the CPU, then the verdict
python both_parts_agent.py replay --records ~/records.jsonl --data-root "$GAMES" && \
python both_parts_analysis.py ~/records.jsonl --json ~/result.json
```

- `run` refuses other games, settings, code or another server than in the trial. **It cannot see everything:** your
  server does not report its precision, its reasoning switch or, for a model it downloaded itself, the commit. We rely
  on what you write in `SETUP`. If you restart the server, use the same command.
- A failed play is never counted as a loss. It goes to `records.jsonl.errors.jsonl` and is played again when you start
  the same command again. If no play ends for two hours, the program stops by itself. **Exit code 6:** plays are left. **7:** the trial was not passed. **1:** refused, with the reason.
- **Time,** scaled from earlier runs: about 30 to 38 hours for a 4B model on one RTX 3060; about 12 hours for a 9B model on
  two RTX 3090 with `--parallel 32` ([#404](../../../data/contrib/places404-qwen35-9b-kangtegong/README.md): 1,280 plays in
  9.6 hours). Your trial tells you more: its 20 plays are about 1/82 of the full run, but with less running in parallel.

**Hand in** a pull request with `data/contrib/both-parts-<model>-<your login>/`:

- a complete run: `records.jsonl`, its `.card.json`, `.errors.jsonl` and `.replay.jsonl`, `result.json`, the trial's
  records and card, and a short `README.md` with the server command, the GPU and what the programs printed;
- a trial that was not passed, or a run you stopped: the same files as far as they exist, no verdict, and one sentence
  about why it ended. **Every started run is reported.**

Look through the error file and your server command first: they can hold a folder name of your computer. Shorten those. We replay every play
before we use a number.
