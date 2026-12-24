# Test a model behind an API: 40 games, no GPU

You need an API key, a computer with Linux or WSL (Windows), Python 3.12, and a few hours in the background. macOS is
untested. The program plays 40 household games (ALFWorld) with a model that you choose, each game three times:

| Arm | What the model sees before every step |
|---|---|
| `none` | only the game |
| `placebo` | the game and neutral filler text |
| `retrieved_task` | the game and two solved examples with a similar goal |

**What it can and cannot show.** This is a small check. 40 games, played once, cannot settle a claim: they can show
that a model behaves very differently from the ones we know. Results are listed separately from the
[285-game confirmation](CONFIRM_PLAN.md) and never added to it. A provider can change a hosted model without telling
anyone, so nobody can repeat your run exactly. **You pay your provider**; the project does not refund it.

**Before you start,** claim your model in the open issue with the label `api-key`
([CONTRIBUTING](../../../CONTRIBUTING.md) asks for an issue and a decision before anything calls a hosted model).

## 1. Set up

```sh
python3.12 -m venv ~/api-cell && source ~/api-cell/bin/activate    # activate it again in every new shell
python -m pip install alfworld==0.4.2 textworld==1.7.0
export ALFWORLD_DATA="$HOME/alfworld_data"                         # set it again in every new shell
alfworld-download                                                  # creates $ALFWORLD_DATA/json_2.1.1
git clone https://github.com/krapcys1-maker/adaptive-agent-memory-research ~/adaptive-agent-memory-research
cd ~/adaptive-agent-memory-research/tools/alfworld_ladder/rule_v2/src
```

## 2. What it costs

```sh
python api_cell.py estimate --price-in 0.10 --price-out 0.40      # USD per million tokens, from your provider's price page
```

It needs no key and no network. For these example prices it prints:

```text
One play of 40 games in 3 arms (120 episodes), if your model played like:
  Qwen3-4B                      3480 answers,   7.32M input x 0.1 +  1.04M output x 0.4 =     1.15 USD
  Qwen3.5-9B                    3135 answers,   7.01M input x 0.1 +  0.94M output x 0.4 =     1.08 USD
  Llama-3.1-8B                  5019 answers,  10.43M input x 0.1 +  1.51M output x 0.4 =     1.64 USD
  if every game took 50 steps   6000 answers,  16.06M input x 0.1 +  1.80M output x 0.4 =     2.33 USD
Input: the published token counts of these 40 games minus 300 per answer. Output: 300 tokens per answer (--answer-tokens). A reasoning model can write many times more.
The 50-step line: a scenario from the 50-step games among all 285 games, not an upper limit.
Time: answers x 4.0 s / 4 games at a time = 0.9 to 1.7 hours; the seconds per answer are a guess, not a measurement (--seconds-per-answer).
```

**The calculation.** Every step is one request, and it sends the whole game so far. The published runs give the tokens
of every episode, prompt and answer together. For these 40 games and three arms, one play took Qwen3-4B 8.36 million
tokens in 3,480 answers. We take 300 tokens per answer as output (1.04 million) and the rest as input (7.32 million).
The 300 is our estimate: we rebuilt the prompts of six published Llama-3.1-8B episodes, and 318 tokens per answer were
left over. Use `--answer-tokens` for a model that writes more.

The line "if every game took 50 steps" is a scenario, not an upper limit: it takes the average 50-step game of each arm
among all 285 games, for the model that used the most tokens.

**The limit.** `--max-usd` counts everything spent from one folder. Before each request the program sets aside the most
it can cost at your prices: every byte of the prompt as a token, and the whole output limit. If that could pass the
limit, the request is not sent and the whole run stops. If an answer comes back without usable token counts (timeout,
server error, counts that do not add up), the full amount set aside stays counted. So the run can stop although your
provider billed less. `summary` shows separately what is counted for requests that were never settled (timeout, server
error, interrupted). Answers that came without usable counts are in the total, but not in that number.

- Type the highest prices that can apply. There is one input price; a discount for cached input is not counted.
- Fees and taxes are not included.
- The limit relies on your provider to respect the output limit of a request. An answer billed above the amount set
  aside stops the run, but that answer and those under way (at most one per game being played) can go over the limit.
  Set a limit at your provider too.

Then write the card of your cell:

```sh
python api_cell.py prepare --dir ~/my-cell --base-url https://YOUR-PROVIDER/v1 --model MODEL-NAME \
    --price-in 0.10 --price-out 0.40 --max-usd 3
```

`prepare` sends nothing. It writes an empty `ledger.jsonl`, where `run` notes what is spent, and `card.json`: the model,
the host, all settings, your prices and the digests of the code and of the memory texts. Do not edit them. The endpoint
must offer OpenAI-style `/chat/completions`.

These settings may differ from the 285-game run. `summary` lists the ones you changed:

- The endpoint refuses `temperature`, `seed` or `max_tokens`: add `--no-temperature`, `--no-seed` or
  `--max-tokens-field max_completion_tokens` (the last one is only another name for the same limit).
- The model reasons before it answers: turn that off if you can (`--reasoning-effort none`, or for example
  `--extra '{"reasoning": {"enabled": false}}'`), or give it room with `--max-tokens 8192`.

One folder holds one cell. To change a setting, or after an update of the program, prepare a new folder.

## 3. Play

```sh
read -rs MY_KEY && export MY_KEY                                   # paste the key; it is not shown or kept in the history
python api_cell.py run --dir ~/my-cell --base-url https://YOUR-PROVIDER/v1 --key-env MY_KEY \
    --data-root "$ALFWORLD_DATA/json_2.1.1" --limit 3
```

`--limit 3` plays the first game in its three arms and prints what all 120 episodes would cost at that rate. If that is
fine, run the same command without `--limit`. The three episodes count; a finished episode is never played again.

- The key is read from the environment only. The program removes it from everything it prints or saves, also when the
  provider sends it back. Error messages of the provider appear on the screen only; the files hold the error code and
  our own words for it. To an address on your own computer the program connects directly, never through a proxy.
- To pause, create the file `records.jsonl.STOP` in the folder. Delete it to go on. Do not press Ctrl-C: if a game has
  just been finished, its record can be lost. `run` then refuses to go on, because no finished game may be played twice.
- `run` ends with exit code 0 when all 120 episodes have a record, 5 when it was stopped (limit, STOP file, failing
  endpoint) and 6 when episodes are left to play. **6 is normal after `--limit`.**
- The run also stops when the provider refuses the key, the credit, the model or the address; when a game fails before
  any has worked; when five games in a row fail; or when a first prompt is not the one of our runs (another version of
  the games). Nothing is sent for a game with a wrong first prompt.
- After a stop, the same command goes on. After a stop at the spending limit it needs a higher `--max-usd`.
- An episode that fails (the provider is down, for example) is not tried again in the same run. Start `run` again to
  play the failed ones. Failed tries stay in `records.jsonl`, and `summary` counts them.
- Keep `ledger.jsonl`. Without it, or with an older copy that does not cover the recorded episodes and the stored
  answers, `run` refuses to go on.

## 4. Check and send

```sh
python api_cell.py check --dir ~/my-cell --data-root "$ALFWORLD_DATA/json_2.1.1"     # no key, no cost
python api_cell.py summary --dir ~/my-cell
```

`check` looks for missing, double or damaged records and changed settings. It plays all recorded actions again without
the model: a win must come at the recorded step, and a lost game must have used all 50 steps, unless the game itself
ended earlier. On your computer it also compares the cost of each finished episode with the ledger, looks for finished
games without a record, and reads every action again from the stored answers of the model. `summary` prints the wins
within 20 and 50 steps for each arm, the failed tries, all costs, and a table of the games.

Open a pull request with a folder `data/contrib/api-cell-<model>-<your name>/` that holds `card.json`, `records.jsonl`,
`check.json`, `summary.json`, `per_game.csv` and a short `README.md`: the date, the provider, the output of `summary`,
and anything unusual. Send the result whatever it is. Keep `ledger.jsonl` and the folder `records.jsonl.answers`
(the full answers of the model) at home; we may ask for them.

**What a check of the pull request shows:** the recorded actions give these wins, with our texts and games.
**What it cannot show:** that the actions came from the model, or from which model; that no step was left out of a game;
or that no episode was played more often than the records say. The costs, the token counts and the name of the model in
the records are what your computer reported; `check` does not prove them. We trust you on these points.

## The games, and what other models did on them

Of the [285 games](data/confirm_games.json) that no earlier study had used, 7 are left out because their object starts
in two places. From the rest, eight games of each of the five task types were drawn with a fixed seed, before any API run
and without looking at results. The list, the filler texts and the digest of every first prompt are in
[`data/confirm_api_cell.json`](data/confirm_api_cell.json). Prompt, 50-step limit, temperature 0.7 and the examples are
those of the 285-game run, unless you changed a setting. Three things always differ:

- the filler has the length measured with the Qwen3-4B tokenizer, for every model;
- there is no minimum answer length, which most APIs do not offer;
- a request that fails is tried up to 12 times, and a failed episode only when you start `run` again.

Wins within 20 / 50 steps in the published runs, 120 plays per arm (40 games, three plays; yours has 40):

| Model | `none` | `placebo` | `retrieved_task` |
|---|---:|---:|---:|
| Qwen3-4B | 44 / 82 | 38 / 70 | 67 / 91 |
| Qwen3.5-9B | 49 / 79 | 51 / 72 | 92 / 98 |
| Llama-3.1-8B | 18 / 27 | 17 / 26 | 27 / 39 |

The mix of task types is not that of the 285 games, so compare only with this table.
