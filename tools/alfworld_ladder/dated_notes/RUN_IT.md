# Run the notes test with your model

**The question.** An agent has five notes about where an object has been. Four are old. What must the notes say so that the agent first goes to the
place of the latest note: a date, the order of the list, or a mark on the latest one? With one small model (Qwen3-4B), dates raised that share
from 15.6% to 86.7% of the games ([first study](../../../data/lab/alfworld-dated-notes-217-qwen3-4b/README.md)). This test has been played with that model
([result](../../../data/lab/alfworld-note-order-180-qwen3-4b/README.md)); you may prefer to look at it only after your own run. We do not know whether that holds for
other models. The versions, the comparisons and the rules are in [PLAN.md](PLAN.md); they are the same for every model.

You do not install the game. Each play asks the model for its next move, at most four times, until it names a place to go to. That first place is the
result. The test does not measure whether the agent would win.
The full test has 180 games, 8 versions of the notes and 2 repeats: 2,880 plays.

Say in the task on GitHub which model you take, so that two people do not take the same one. The task is our decision to have this run, with paid models
too: you need no other approval.

## Before you start

Python 3.11 or newer and a clone of this repository. No packages are needed for the test itself. Run every command from the main folder of the repository:

```sh
git clone https://github.com/krapcys1-maker/adaptive-agent-memory-research
cd adaptive-agent-memory-research
```

## A. With your own graphics card

You need a [vLLM](https://docs.vllm.ai) server on Linux or WSL. We use vLLM 0.33.0 and a 12 GB card for Qwen3-4B with FP8 weights. A larger model, or the same one with
unquantized weights, may need more memory. For example, in one terminal:

```sh
vllm serve Qwen/Qwen3-4B-Instruct-2507-FP8 --host 127.0.0.1 --port 8001 --max-model-len 16384 --gpu-memory-utilization 0.80
```

and in another one, with the name of **your** model in both places:

```sh
export LADDER_VLLM=http://127.0.0.1:8001 LADDER_MODEL=Qwen/Qwen3-4B-Instruct-2507-FP8
python tools/alfworld_ladder/dated_notes/first_move.py run trial.jsonl --games 3
```

This is a trial with 24 plays. Look at a few answers in `trial.jsonl`: does the model name a place in the form `<action>go to ...</action>`? If it does, start the full test:

```sh
python tools/alfworld_ladder/dated_notes/first_move.py run plays.jsonl
```

## B. With an API key, no graphics card

One full test sends about 2 to 3 million tokens and gets back about 3 million, because the model thinks before it answers; a model that reasons at length writes more. At 0.10 USD per
million tokens in and 0.40 USD per million out that is about 1 to 2 USD. This is an estimate: so far the program has run only against a stand-in and our own local server. You pay your provider.

The provider must offer OpenAI-style `/chat/completions`. Put your key into an environment variable. These lines ask for it without showing it or keeping it in the history:

```sh
read -rs MY_KEY && export MY_KEY
```

```powershell
$env:MY_KEY = [Net.NetworkCredential]::new("", (Read-Host "Key" -AsSecureString)).Password
```

Then a trial with 3 games. Replace the address, the model and the two prices (USD per million tokens, the highest that can apply):

```sh
python tools/alfworld_ladder/dated_notes/with_a_key.py run trial.jsonl --base-url https://YOUR-PROVIDER/v1 --model MODEL-NAME --key-env MY_KEY --price-in 0.10 --price-out 0.40 --max-usd 0.10 --games 3
```

The full test is 120 times as large as the trial, so multiply the cost of the trial by 120. Look at a few answers in `trial.jsonl`, too: the model should name a place in the form `<action>go to ...</action>`.
Then use a new file, leave out `--games 3` and set `--max-usd` to what you are willing to pay:

```sh
python tools/alfworld_ladder/dated_notes/with_a_key.py run plays.jsonl --base-url https://YOUR-PROVIDER/v1 --model MODEL-NAME --key-env MY_KEY --price-in 0.10 --price-out 0.40 --max-usd 3
```

**About the limit.** Before each request the program sets aside the most it can cost and does not send it if that could pass `--max-usd`. This relies on your prices and on a provider that respects
the output limit. An answer billed above it stops the run, but that answer and those under way can go over. Fees and taxes are not counted, and the trial has its own limit. **Set a limit at your provider too.**

The provider must accept `temperature`, because the plan fixes it at 0.7. Some providers need another option:

- it refuses `seed`: `--no-seed`;
- it wants another name for the output limit: `--max-tokens-field max_completion_tokens`;
- the model spends its whole answer on reasoning: turn that off, for example with `--extra '{"reasoning": {"enabled": false}}'` (the name differs between providers; in Windows PowerShell write `'{\"reasoning\": {\"enabled\": false}}'`), or give it room with `--max-tokens 8192`.

## When it stops

| What happened | What to do |
|---|---|
| The server or the provider was down, or you closed the program | Start the same command again. It goes on where it stopped. |
| "the spending limit" | The same command with a higher `--max-usd`. It counts everything spent on this file. |
| You want another model, `--max-tokens` or `--extra` | Start a new file. One file holds plays of one model with one set of settings. |
| You want to pause | Create an empty file `STOP` in the folder of `plays.jsonl`. Delete it to go on. |
| "a filter of the provider" | Tell us in the task. Asking again until an answer passes would change the result. |

Keep `plays.jsonl.spent` next to `plays.jsonl` and do not delete it or put an older copy back. The program counts your money from it, and it cannot always notice that something is missing.

## Hand in

```sh
python tools/alfworld_ladder/dated_notes/with_a_key.py check plays.jsonl
python tools/alfworld_ladder/dated_notes/first_move.py report plays.jsonl
```

`check` works out every result again from the saved answers and must end with "good and complete". `report` prints the numbers only when all 2,880 plays are there. Open a pull request with `plays.jsonl`, the output of
both commands, the exact model name, the date, and the server version or the provider, in a new folder `data/contrib/notes-MODEL-YOURNAME/`. Look through the file first: your key should not be in it.

If you cannot finish, send what you have and say why it stopped. We list it as a description, not as a result of the plan.

Send the result whatever it is. "Dates did not help my model" is as useful as "they did". Credit follows [AUTHORSHIP.md](../../../AUTHORSHIP.md).
We run `check` ourselves before the result is listed. It shows that the numbers follow from the answers; it cannot show which model gave them, so the result is listed under your name and as not repeated by us.
