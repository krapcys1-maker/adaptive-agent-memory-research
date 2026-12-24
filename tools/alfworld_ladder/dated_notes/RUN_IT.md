# Run the notes test with your model

**The question.** An agent has five notes about where an object has been. Four are old. What must the notes say so that the agent goes to the
right place first: a date, the order of the list, or a mark on the latest one? With one small model (Qwen3-4B), dates raised the share of correct
first moves from 15.6% to 86.7% ([first study](../../../data/lab/alfworld-dated-notes-217-qwen3-4b/README.md)). We do not know whether that holds for
other models. The versions, the comparisons and the rules are in [PLAN.md](PLAN.md); they are the same for every model.

You do not install the game. Every play is one question to the model, sometimes up to four, and the first place it goes to is the result.
The full test has 180 games, 8 versions of the notes and 2 repeats: 2,880 plays.

Say in the task on GitHub which model you take, so that two people do not take the same one.

## A. With your own graphics card

You need a vLLM server with your model. For a model of about 4 billion parameters a 12 GB card is enough.

```sh
export LADDER_VLLM=http://127.0.0.1:8000 LADDER_MODEL=<the name the server uses>
python tools/alfworld_ladder/dated_notes/first_move.py run trial.jsonl --games 3
python tools/alfworld_ladder/dated_notes/first_move.py run plays.jsonl
```

## B. With an API key, no graphics card

One full test sends about 2 to 3 million tokens and gets back about 3 million, because the model thinks before it answers; a model that reasons at length writes more. At 0.10 USD per
million tokens in and 0.40 USD per million out that is about 1 to 2 USD. This is an estimate: so far the program has run only against a stand-in and our own local server. You pay your provider. Set a limit there too.

Put the key into an environment variable, never into the command. Then try 3 games first:

```sh
export MY_KEY=...
python tools/alfworld_ladder/dated_notes/with_a_key.py run trial.jsonl --base-url https://<provider>/v1 --model <name> --key-env MY_KEY \
  --price-in 0.10 --price-out 0.40 --max-usd 0.10 --games 3
```

The program writes down what it spent and stops before it can pass `--max-usd`. For the full test use a new file, leave out `--games` and set `--max-usd` to what you are willing to pay.
If the provider refuses `seed`, add `--no-seed`. If the model spends its whole answer on reasoning, turn reasoning off with `--extra` or raise `--max-tokens`.
On Windows PowerShell, set the key with `$env:MY_KEY = "..."` and write the command on one line.

## When it stops

Start the same command again. It goes on where it stopped and never mixes two models in one file.

## Hand in

```sh
python tools/alfworld_ladder/dated_notes/with_a_key.py check plays.jsonl
python tools/alfworld_ladder/dated_notes/first_move.py report plays.jsonl
```

`check` works out every result again from the saved answers. `report` prints the numbers only when all 2,880 plays are there. Open a pull request with `plays.jsonl`, the output of
both commands, the exact model name, the date, and the server version or the provider, in a new folder `data/contrib/notes-<model>-<your name>/`. Look through the file first: your key should not be in it.

Send the result whatever it is. "Dates did not help my model" is as useful as "they did". Credit follows [AUTHORSHIP.md](../../../AUTHORSHIP.md).
We run `check` ourselves before the result is listed. It shows that the numbers follow from the answers; it cannot show which model gave them, so the result is listed under your name and as not repeated by us.
