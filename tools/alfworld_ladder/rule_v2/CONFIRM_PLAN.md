# Plan: do the main results hold on games we never used?

**Status:** plan, code and list of games, written on 17 December 2026, before any measured episode.

## Why

Most of our ALFWorld results come from the same 300 games. We looked at them many times and planned later runs after
seeing earlier ones. So a result could be a property of these 300 games. This run repeats the main comparisons on games
that no study of ours has played, shown or reserved.

## The decision

Each claim below gets one of three words, and the preprint uses that word:

- **confirmed**: the interval lies above 0;
- **contradicted**: the interval lies below 0;
- **not confirmed, open**: the interval contains 0. The earlier claim is then limited to the 300 games.

We publish the result whatever it is. No claim is dropped, added or reworded after the run.

## The four claims, tested together

| | First | Second | Won within |
|---|---|---|---|
| 1 | two walkthroughs with the most similar goals (`retrieved_task`) | nothing in memory (`none`) | 20 steps |
| 2 | `retrieved_task` | neutral filler of the same length (`placebo`) | 20 steps |
| 3 | `retrieved_task` | two random walkthroughs of the same task type (`random_same_type`) | 20 steps |
| 4 | `retrieved_task` | `none` | 50 steps, the whole game |

The four share a 5% error, so each interval has a 98.75% level. Each model is judged alone. The models are not pooled.

**What we expect.** Qwen3-4B: claims 1 to 3 confirmed; claim 4 is smaller and less certain (+7.3 points before).
Qwen3.5-9B: claims 1 and 2 confirmed; claim 3 open, because on the 300 games the difference was +2.0 points
(−5.2 to +9.2). **The rival view:** the gains came from games that happen to have close relatives in the memory bank.
Then claims 1 to 3 shrink here, because no game below shares its goal and room with a bank game.

## The games

The `train` split has 3,553 games in 1,465 families. A family is one goal in one room ("put a clean mug in the coffee
machine", room 30); its games differ in where things lie. We removed, in this order:

1. every game that appears in any published file of this repository, or in the game lists, reservations and pilots of
   our unpublished lab studies (2,741 games; 812 are left);
2. every family that has a game in the memory bank or among the 300 games;
3. `look_at_obj_in_light`, which had one family left.

From each of the 285 families left, one game was drawn at random. The list is
[`data/confirm_games.json`](data/confirm_games.json), and `confirm_agent.py pool` shows how it was drawn.

**Limits of "never used".**

- Other layouts of most of these goals and rooms did appear in some earlier file of ours, for example in studies with
  other models. The exact games did not, and neither did their goal and room in the bank or among the 300 games.
- The rooms themselves are the rooms of the `train` split. This run says nothing about new rooms.
- The mix of task types differs from the 300 games, because these are the games that were left. So we also show the
  result with every task type counted the same.
- ALFWorld is public. The models may have seen it in training. That would help all four conditions.

## What the agent is shown

All pairs were drawn before the run ([`data/confirm_blocks.csv`](data/confirm_blocks.csv)), with the method of the
relevance test. A matching example is less close here than on the 300 games, because families in the bank were removed:

| At least one of the two walkthroughs ... (games of 285) | `random_same_type` | `retrieved_task` |
|---|---:|---:|
| has the same object and destination | 9 | 149 |
| found its object in a kind of place that holds this game's object | 120 | 175 |
| comes from the same room | 12 | 27 |

In 43 games the random pair differs from the matching pair by more than 3% in length. The filler always has the length
of the matching pair. Nothing is removed for this.

## The runs

| | Qwen3-4B | Qwen3.5-9B |
|---|---|---|
| Model | `Qwen/Qwen3-4B-Instruct-2507-FP8`, as in our earlier runs | `Qwen/Qwen3.5-9B`, revision `c202236`, BF16, thinking off, as in the runs of @kangtegong |
| Repeats of each game and condition | 3 | 1 |
| Episodes | 3,420 | 1,140 |

Server: vLLM 0.33.0. Prompt `v6`, 50 steps, temperature 0.7, memory bank and placebo as before. The four conditions of a game
are played next to each other in random order, the games in random order. Repeats use other sampling seeds and show the
same walkthroughs. Every model runs on one machine from start to end.

**Chance to confirm a true difference** (simulated, 285 games, 25% wins without help):

| True difference | +5 points | +8 | +10 | +12 | +15 |
|---|---:|---:|---:|---:|---:|
| 1 repeat | 19% | 53% | 77% | 90% | 99% |
| 3 repeats | 62% | 98% | 100% | 100% | 100% |

So one repeat on Qwen3.5-9B can miss a difference of 8 points. "Open" there does not mean "no difference". The
simulation ignores that games in one room are related, so the real chances are a little lower.

## How it is counted

- The unit is a game. With three repeats its value is the share of wins.
- The interval is the wider of two: one treats games as independent, the other groups them by room.
- Every episode is replayed from its actions without a model. If one does not give the same result, there is no report.
- Some games start with the goal's object listed in two places and can report a win without the object being put down.
  They are marked before the run. They stay in the main result, and we also show it without them.
- Also shown, as description only: filler against nothing, random examples against nothing and filler, all at 20 and
  50 steps, and wins by task type.

**If a run has to stop early** (time, money or hardware, never because of the results): nobody looks at wins before it
stops. Only games with all four conditions in all planned repeats count. If the third repeat of Qwen3-4B is not
complete, the analysis uses the repeats that are. Below 150 complete games there is no verdict.

**An episode that fails for a technical reason** is played again, at most three times. A game that still lacks a
condition is left out of all comparisons, and we say how many there were.

## Run it

```sh
cd tools/alfworld_ladder/rule_v2/src
python confirm_agent.py batch --repeats 1 --out batch.jsonl
python confirm_agent.py card --batch batch.jsonl --out card.json          # with the server running
python confirm_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
# server on another machine: LADDER_SERVER_INFO=<json with its gpu, model, revision and weight digests>
python confirm_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
python confirm_analysis.py report --records records.jsonl --replay records.jsonl.replay.jsonl --repeats 1
```
