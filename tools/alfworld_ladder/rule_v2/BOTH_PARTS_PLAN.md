# Plan: do two short hints together give more than the sum of what each gives alone?

**Status:** plan and code, written on 27 December 2026, before any play of this study. Program `both-parts-v1`. Every
model is judged alone, by the same rules.

## Question

An agent in the text game ALFWorld has to cool a pan and put it on the counter. It may lack two things: **what to do**
(take it, cool it in the fridge, put it down) and **where to look** (pans are usually on the stove). A memory can give
the first, the second, or both.

**If both are given, does the agent win more games than the two separate gains added up?**

- **If yes,** a memory that fills only one gap wastes most of its value. It should find out what is missing and give all
  of it.
- **If the gains just add up,** each part can be stored, tested and dropped on its own.
- **If together they give less,** the parts replace each other, and the cheaper one may be enough.

## Why we ask

**An observation on old data, found after the fact.** In the public runs of Qwen3.5-9B by @kangtegong
([#403](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/403),
[#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404)) we looked at the 151 games that
need an object cleaned, cooled or heated. Three plays per game and arm:

| Won within | Filler | Places | Rule | Both | Sum of the two gains would give | Surplus, 95% |
|---|---:|---:|---:|---:|---:|---|
| 20 steps | 9.5% | 13.5% | 36.0% | **53.4%** | 40.0% | +13.5 points [+6.1, +20.8] |
| 50 steps | 24.3% | 26.0% | 55.8% | **64.5%** | 57.6% | +6.8 points [0.0, +13.7] |

We chose this group of games and this question after seeing the data. It is a reason to test, not a result.

**An observation against it.** With gpt-6-luna and two halves of a worked example the sign was the other way: −8.0
points [−14.8, −1.1], also after the fact
([study](../../../data/lab/alfworld-place-or-procedure-134-luna/README.md)). That model already won 61% of the games
within 20 steps without memory, and its two halves carried partly the same information.

**What others found.** Three papers report all four cases in ALFWorld, on about 134 games each. We found no interval or
test for the surplus in any of them. The last column is our calculation; it treats the four results as independent, with
one play per game.

| Paper | The two parts | Model | None / first / second / both | Surplus |
|---|---|---|---|---|
| [RPMS, 2603.17831](https://arxiv.org/abs/2603.17831), Table 3 | rules / memory of episodes | Llama 3.1 8B | 35.8 / 50.7 / 41.0 / 59.7 | +3.7 ± 17 |
| [NPM, 2606.29824](https://arxiv.org/abs/2606.29824), Table 1 | written workflows / steering of the model | MiniCPM3-4B | 23.9 / 32.8 / 31.3 / 38.8 | −1.5 ± 16 |
| same | same | Qwen3-4B | 30.6 / 53.0 / 40.3 / 61.2 | −1.5 ± 16 |
| same | same | Qwen3-8B | 39.6 / 62.7 / 56.7 / 66.4 | −13.4 ± 16 |
| [DuoMem, 2606.29961](https://arxiv.org/abs/2606.29961), Table 1 | a teacher's memories / fine-tuning; "none" is the model's own memories | four small models | in the paper | +4 to +7, each ± 14 to 16 |

[ReSpAct, 2411.00927](https://arxiv.org/abs/2411.00927) gave GPT-4o likely places without rules: 79.4% became 83.6%. It
has no case with both. RPMS is the closest work and asks the same question for rules and episodes; its authors suggest a
positive interaction. **So the question is not new. An answer that a single model's data can carry is still missing.**

## What is played

| Arm | What the agent sees in every step |
|---|---|
| `placebo` | neutral filler |
| `type_rule` | the steps for this type of task, from 350 solved games |
| `places_only` | one sentence: the up to three kinds of place where the solved games most often found this object |
| `rule_places` | the rule and the sentence |

All four texts are filled up to the same length with the same neutral lines, so length cannot make the difference. The
rule and the sentence are word for word those of #404.

- **Games:** the 137 games of the [confirmation](CONFIRM_PLAN.md) that need cleaning (65), cooling (46) or heating (26),
  in 37 rooms. None of them is among the 300 games in which we saw the pattern. Every object has a place list; the list
  is right in 112 games.
- **Plays:** 137 games × 4 arms × 3 repeats = **1,644 plays**, up to 50 steps each, in a mixed order.
- **Model:** any open model you can serve with vLLM. Settings are fixed in the code: the V6 prompt with the list of
  actions, temperature 0.7, 2,048 tokens per answer. If the model can reason at length before it answers, turn that off.

**Trial first.** 20 plays of five other games. If fewer than 2 of the 20 are won within 50 steps, the model cannot play
this game: stop and report that. The trial never enters the result.

## The main test, fixed now

For each game: **surplus = both − rule − places + filler**, in games won **within 20 steps**, averaged over the three
repeats. The value is the mean over the 137 games with a 95% interval; games of the same room are grouped (37 rooms).

The first row that fits is the verdict:

| If | Verdict |
|---|---|
| both − filler is not above 0 (95%) | **No help.** Nothing to add up in this model. |
| the sum of the two gains would already be above 90% of the games | **No room.** This model is too good for the question. |
| the interval of the surplus is above 0 | **More.** Together they win more games than the two gains added up. |
| the interval is below 0 | **Less.** They replace each other in part. |
| its upper end is below +8 points | **No large surplus.** A surplus of 8 points or more is excluded. |
| otherwise | **Open.** This run cannot tell. |

Eight points is our choice, the limit of [SHORT_PLAN](SHORT_PLAN.md). There is one main test per model. Models are
never added together. **A verdict needs all 1,644 plays.**

## Always reported next to it

1. **The same at 50 steps.** If the surplus is there at 20 steps and not at 50, the two hints together save time; they
   do not let the agent win games it could not win.
2. **Is it more than chance arithmetic?** Games won are shares, and shares do not add up neatly. Suppose a game is a
   chain: the agent has to find the object *and* do the step. Two hints that each repair one link, with no influence on
   each other, then multiply, and that alone gives a surplus in points. So we also show what `both` would win if each
   hint raised the *odds* of winning by the same factor with and without the other. In the old data this gives 45.5%
   against 53.4% measured: +7.9 points [−2.4, +19.0], **not shown**. If the verdict is "more" and this line is "not
   shown", we write: *together they win more games than the sum, but it is not shown that one hint makes the other work
   better.* The advice to fill all gaps stays the same; the explanation does not.
3. Each hint against filler, and both against each hint alone.
4. Clean, cool and heat apart; goals that name the step ("cool some pan …") and goals that only hint at it ("put a cool
   pan …"); games with a right and with a wrong place list; and the result without the seven games whose object is listed
   in two places at the start, because such a game can report a false win. These are descriptions, no verdicts.

## What we expect

Written before the first play. In a model that wins between 5% and 40% of the games with filler: a surplus above 0 with
probability 0.65, most likely +5 to +14 points, and smaller at 50 steps. In a model that wins more than 60% with filler: about 0 or below.

**What would prove us wrong:** two models with room to improve whose surplus is below 0, or for which 8 points or more
is excluded. Then we drop the idea that a partial memory wastes its value.

## How sure can one run be?

In the old data the standard error with three plays was 3.6 points at 20 steps. With the same error here:

| True surplus | Chance of the verdict "more" |
|---:|---:|
| +5 | 0.26 |
| +8 | 0.58 |
| +10 | 0.77 |
| +13.5 | 0.96 |

If there is no surplus at all, 8 points are excluded in about 6 of 10 runs. A smaller surplus of about 5 points
would mostly be missed, so "open" is a likely and honest outcome.

## What this cannot show

- **One game, two kinds of hints.** ALFWorld's places are predictable, and every game needs both an object and a step.
  Where only one thing is missing there is nothing to add up.
- The rule and the places come from an expert program, not from the agent's own games.
- The rule says "go to P, the place where O is found". The sentence fills in exactly that. Two hints that do not fit
  together so well may behave differently.
- Two models that differ in the verdict do not show *why* they differ.

## Run it

You need Linux or WSL, Python 3.12, the game (ALFWorld 0.4.2, TextWorld 1.7.0) and a vLLM server.
[SETUP_SAME.md](../v6/SETUP_SAME.md) shows the setup and an example of the server command.

```bash
python3.12 -m venv ~/both-parts && source ~/both-parts/bin/activate
python -m pip install alfworld==0.4.2 textworld==1.7.0
export ALFWORLD_DATA="$HOME/alfworld_data" && alfworld-download

export LADDER_VLLM=http://127.0.0.1:8001 LADDER_MODEL=<the name your server gives the model>
cd tools/alfworld_ladder/rule_v2/src

# 1. the trial: 20 plays
python both_parts_agent.py batch --trial --out ~/trial.jsonl
python both_parts_agent.py run --batch ~/trial.jsonl --out ~/trial-records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"

# 2. the full run: 1,644 plays; the same command continues after an interruption
python both_parts_agent.py batch --out ~/batch.jsonl
python both_parts_agent.py run --batch ~/batch.jsonl --out ~/records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1" --parallel 16

# 3. play every recorded action again on the CPU, then the verdict
python both_parts_agent.py replay --records ~/records.jsonl --data-root "$ALFWORLD_DATA/json_2.1.1"
python both_parts_analysis.py ~/records.jsonl --json ~/result.json
```

`run` refuses to start with other games, settings or code, and it writes `records.jsonl.card.json` with the model, the
vLLM version and the digests. A failed play is never counted as a loss: it goes to `records.jsonl.errors.jsonl` and is
played again when you start `run` again. **Exit code 6** means that plays are left.

**Time,** estimated from earlier runs: about 30 to 38 hours for a 4B model on one RTX 3060, about 12 hours for a 9B model
on two RTX 3090.

**Hand in** a pull request with `data/contrib/both-parts-<model>-<your login>/`: `records.jsonl`, its `.card.json`, its
`.errors.jsonl`, its `.replay.jsonl`, `result.json` and a short `README.md` with the exact model revision, the precision,
the server command, the GPU and the output of the trial. We replay every play before we use a number. **Every
started run is reported,** also one that was interrupted.
