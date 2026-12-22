# Test a model behind an API: 40 games, no GPU

You need an API key, a computer with Linux, macOS or WSL, and a few hours in the background. The program plays 40
household games (ALFWorld) with a model that you choose, each game three times:

| Arm | What the model sees before every step |
|---|---|
| `none` | only the game |
| `placebo` | the game and neutral filler text |
| `retrieved_task` | the game and two solved examples with a similar goal |

**What it can and cannot show.** This is a small check. 40 games, played once, cannot settle a claim: they can show
that a model behaves very differently from the ones we know. Results are listed separately from the
[285-game confirmation](CONFIRM_PLAN.md) and never added to it. A provider can change a hosted model without telling
anyone, so nobody can repeat your run exactly. **You pay your provider**; the project does not refund it.

## 1. What it costs

```sh
cd tools/alfworld_ladder/rule_v2/src
python api_cell.py estimate --price-in 0.10 --price-out 0.40      # USD per million tokens, from your provider's price page
```

It needs no key and no network. For these example prices it prints:

```text
One play of 40 games in 3 arms (120 episodes), if your model played like:
  Qwen3-4B                    3480 answers,   7.32M input x 0.1 +  1.04M output x 0.4 =     1.15 USD
  Qwen3.5-9B                  3135 answers,   7.01M input x 0.1 +  0.94M output x 0.4 =     1.08 USD
  Llama-3.1-8B                5019 answers,  10.43M input x 0.1 +  1.51M output x 0.4 =     1.64 USD
  every game lasts 50 steps   6000 answers,  16.06M input x 0.1 +  1.80M output x 0.4 =     2.33 USD
Input: the published token counts of these 40 games minus 300 per answer. Output: 300 tokens per answer (--answer-tokens). A reasoning model can write many times more.
Time: answers x 4.0 s / 4 games at a time = 0.9 to 1.7 hours; the seconds per answer are a guess, not a measurement (--seconds-per-answer).
```

**The calculation.** Every step is one request, and it sends the whole game so far. The published runs give the tokens
of every episode, prompt and answer together. For these 40 games and three arms, one play took Qwen3-4B 8.36 million
tokens in 3,480 answers. We take 300 tokens per answer as output (1.04 million) and the rest as input (7.32 million).
The 300 is our estimate: we rebuilt the prompts of six published Llama-3.1-8B episodes, and 318 tokens per answer were
left over. Use `--answer-tokens` for a model that writes more.

**The limit.** `--max-usd` is a hard stop. Before each request the program sets aside the most it can cost, and it sends
nothing that could pass the limit. This holds for the prices you type in; fees and taxes are not included. If an answer
is billed for more tokens than the request allowed, the run stops at once; the answers under way at that moment (at most
one per game being played) can then go over. Set a limit at your provider too.

## 2. Set up

```sh
python -m pip install alfworld==0.4.2 textworld==1.7.0
export ALFWORLD_DATA=$HOME/alfworld_data && alfworld-download     # the games
python api_cell.py prepare --dir ~/my-cell --base-url https://YOUR-PROVIDER/v1 --model MODEL-NAME \
    --price-in 0.10 --price-out 0.40 --max-usd 3
```

`prepare` sends nothing. It writes `card.json`: the model, the host, all settings, your prices and the digests of the
code and of the memory texts. Any endpoint with OpenAI-style `/chat/completions` works.

- The endpoint refuses `temperature`, `seed` or `max_tokens`: add `--no-temperature`, `--no-seed` or
  `--max-tokens-field max_completion_tokens`.
- The model reasons before it answers: turn that off if you can (`--reasoning-effort none`, or for example
  `--extra '{"reasoning": {"enabled": false}}'`), or give it room with `--max-tokens 8192`. Both are on the card.

One folder holds one cell. To change a setting, prepare a new folder.

## 3. Play

```sh
read -rs MY_KEY && export MY_KEY                                   # paste the key; it is not shown or kept in the history
python api_cell.py run --dir ~/my-cell --base-url https://YOUR-PROVIDER/v1 --key-env MY_KEY \
    --data-root $ALFWORLD_DATA/json_2.1.1 --limit 3
```

`--limit 3` plays the first game in its three arms and prints what all 120 episodes would cost at that rate. If that is
fine, run the same command without `--limit`. The three episodes count; nothing is played twice. After a stop, the
same command goes on. `--max-usd` on `run` changes the limit.

- The key is read from the environment only. It is not printed and not written to any file.
- To pause, create the file `records.jsonl.STOP` in the folder. Delete it to go on.
- The run stops by itself when the key is refused, when five games in a row fail, or when the first prompt is not the
  one of our runs (another version of the games). In that last case nothing is sent.

## 4. Check and send

```sh
python api_cell.py check --dir ~/my-cell --data-root $ALFWORLD_DATA/json_2.1.1     # no key, no cost
python api_cell.py summary --dir ~/my-cell
```

`check` looks for missing or double episodes and changed settings, and plays all recorded actions again without the
model. `summary` prints the wins within 20 and 50 steps for each arm, and a table of the games.

Open a pull request with a folder `data/contrib/api-cell-<model>-<your name>/` that holds `card.json`, `records.jsonl`,
`check.json`, `summary.json`, `per_game.csv` and a short `README.md`: the date, the provider, the output of `summary`,
and anything unusual. Send the result whatever it is. Keep `ledger.jsonl` and the folder `records.jsonl.answers`
(the full answers of the model) at home; we may ask for the answers.

What we can check: that the recorded actions give these wins, with our texts and games. What we cannot check: which
model answered. The records hold the name the endpoint sent back.

## The games, and what other models did on them

Of the [285 games](data/confirm_games.json) that no earlier study had used, 7 are left out because their object starts
in two places. From the rest, eight games of each of the five task types were drawn with a fixed seed, before any API run
and without looking at results. The list, the filler texts and the digest of every first prompt are in
[`data/confirm_api_cell.json`](data/confirm_api_cell.json). Prompt, 50-step limit, temperature 0.7 and the examples are
those of the 285-game run. Two things differ: the filler has the length measured with the Qwen3-4B tokenizer for every
model, and there is no minimum answer length, which most APIs do not offer.

Wins within 20 / 50 steps in the published runs, 120 plays per arm (40 games, three plays; yours has 40):

| Model | `none` | `placebo` | `retrieved_task` |
|---|---:|---:|---:|
| Qwen3-4B | 44 / 82 | 38 / 70 | 67 / 91 |
| Qwen3.5-9B | 49 / 79 | 51 / 72 | 92 / 98 |
| Llama-3.1-8B | 18 / 27 | 17 / 26 | 27 / 39 |

The mix of task types is not that of the 285 games, so compare only with this table.
