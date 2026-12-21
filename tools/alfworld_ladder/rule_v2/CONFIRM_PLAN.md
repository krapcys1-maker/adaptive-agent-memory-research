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
| 2 | `retrieved_task` | neutral filler of about the same length (`placebo`) | 20 steps |
| 3 | `retrieved_task` | two random walkthroughs of the same task type (`random_same_type`) | 20 steps |
| 4 | `retrieved_task` | `none` | 50 steps, the whole game |

The four share a 5% error, so each interval has a 98.75% level. Each model is judged alone. The models are not pooled.

**What we expect.** Qwen3-4B: claims 1 to 3 confirmed; claim 4 is smaller and less certain (+7.3 points before).
Qwen3.5-9B: claims 1 and 2 confirmed; claim 3 open, because on the 300 games the difference was +2.0 points
(−5.2 to +9.2). **The rival view:** the gains depended on how close the bank is to the 300 games. A walkthrough with
the same object and destination was shown in 198 of those 300 games and in 149 of the 285 here. Then claims 1 to 3
shrink.

## The games

The `train` split has 3,553 games in 1,465 families. A family is one goal in one room ("put a clean mug in the coffee
machine", room 30); its games differ in where things lie. We removed, in this order:

1. every game that appears in any published file of this repository, or in the game lists, reservations and pilots of
   our unpublished lab studies (2,741 games). The 812 games left are in
   [`data/confirm_unused.txt`](data/confirm_unused.txt). The lists of the unpublished studies are not public, so this
   step can be checked from outside only for the published files;
2. every family that has a game in the memory bank or among the 300 games (286 families left);
3. `look_at_obj_in_light`, which had one family left.

From each of the 285 families left, one game was drawn at random. The list is
[`data/confirm_games.json`](data/confirm_games.json). `confirm_agent.py pool` draws it again from the 812 games.

**Limits of "never used".**

- Other layouts of most of these goals and rooms did appear in some earlier file of ours, for example in studies with
  other models. The exact games did not, and neither did their goal and room in the bank or among the 300 games.
- The rooms themselves are the rooms of the `train` split. This run says nothing about new rooms.
- The mix of task types differs from the 300 games, because these are the games that were left. So we also show the
  result with every task type counted the same.
- ALFWorld is public. The models may have seen it in training. That would help all four conditions.

## What the agent is shown

All pairs were drawn before the run ([`data/confirm_blocks.csv`](data/confirm_blocks.csv)), with the method of the
relevance test:

| At least one of the two walkthroughs ... (games of 285) | `random_same_type` | `retrieved_task` |
|---|---:|---:|
| has the same object and destination | 9 | 149 |
| found its object in a kind of place that holds this game's object | 120 | 175 |
| comes from the same room | 12 | 27 |

In 43 games the random pair differs from the matching pair by more than 3% in length (44 games in the Llama-3.1-8B-Instruct table, `confirm_blocks_llama31_8b.csv`). The filler is made of whole lines,
so its length is only close to that of the matching pair. The report shows the real differences for each model.
Nothing is removed for this.

## The runs

| | Qwen3-4B | Qwen3.5-9B |
|---|---|---|
| Model | `Qwen/Qwen3-4B-Instruct-2507-FP8`, revision `8591804`, as in our earlier runs | `Qwen/Qwen3.5-9B`, revision `c202236`, BF16, thinking off, as in the runs of @kangtegong |
| Repeats of each game and condition | 3 | 3 |
| Episodes | 3,420 | 3,420 |

Server: vLLM 0.33.0. Prompt `v6`, 50 steps, temperature 0.7, memory bank and placebo as before. The four conditions of
a game are played next to each other in random order, the games in random order, one repeat after the other. Repeats
use other sampling seeds and show the same walkthroughs. Each model runs on one machine from start to end. The program
refuses another model, other weights, other settings or, when a run is resumed, another GPU or server setting.

**Chance to confirm a true difference.** Simulated with the real 285 games and 91 rooms and the rule below. We assumed
25% wins for the second condition and a spread between games and rooms, so these are rough figures:

| True difference | +5 points | +8 | +10 | +12 | +15 |
|---|---:|---:|---:|---:|---:|
| 1 repeat | 20% | 48% | 68% | 87% | 97% |
| 3 repeats | 56% | 92% | 99% | 100% | 100% |

So the run can miss a difference of 5 points. "Open" does not mean "no difference".

## How it is counted

- The unit is a game. Its value is the share of wins over the repeats that count.
- The interval is the wider of two: one treats games as independent, the other groups them by room.
- The report takes one model at a time and checks every record against this plan. Every episode is replayed from its
  actions without a model. If one does not give the same result, there is no report.
- In 7 of the 285 games the start state lists one object of the goal's kind in two places. In earlier runs some games
  with this oddity reported a win although the object was never put down. The 7 games stay in the main result, and we
  also show each claim without them.
- We also show each claim with every task type counted the same.
- As description only, at 20 and 50 steps: filler − nothing, random − nothing, random − filler, matching − filler,
  matching − random, without the pairs that are claims; and wins by task type.

**Which repeats count.** The first ones, as long as each has at least 97% of the 285 games with all four conditions.
97% means at least 277 games. Only games that are complete in all of these repeats enter. A third repeat that stops
before 277 complete games is left out, and the first two are used. If not even the first repeat is that complete, its complete games are used. Below 150 games there
is no verdict.

**If a run has to stop early** (time, money or hardware, never because of the results): nobody looks at wins before it
stops, and the report names the reason.

**Technical failures.** An answer is requested up to four times. If that fails, the episode ends as an error and is
played again when the run is resumed. If the server answers its health check right after the error, the error uses up
one of three tries; after three the episode is given up. If the server does not answer, the try is not used up. The
report counts the episodes that were given up or never finished, and the interrupted starts.

## Run it

```sh
cd tools/alfworld_ladder/rule_v2/src
export LADDER_VLLM=http://127.0.0.1:8000 LADDER_MODEL=Qwen/Qwen3.5-9B      # or Qwen/Qwen3-4B-Instruct-2507-FP8
export LADDER_SERVER_INFO=server.json    # needed for Qwen3.5-9B, see make_card
python confirm_agent.py batch --out batch.jsonl
python confirm_agent.py card --batch batch.jsonl --out card.json           # once, with the server running
python confirm_agent.py run --batch batch.jsonl --card card.json --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
python confirm_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
python confirm_analysis.py report --records records.jsonl --card card.json
```

The same `run` command resumes. Its exit code is 0 when every job has a record, 7 when the only ones missing were given
up, 6 when it should be started again, 5 after a stop on request, and 3 when the server failed or many episodes failed
in a row. `server.json` has to be written again from the live server before every start. The run refuses a second process
on the same files, records of another card, and game files of another ALFWorld archive.
