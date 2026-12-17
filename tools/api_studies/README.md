# The code, prompts and memories of our six Claude Haiku 5.5 studies

These are the files with which the laboratory ran six paid studies of an agent with a memory. Use them to read the exact
text a model saw, to repeat a study, or to try another model.

| Study | Game | Conditions | Results |
|---|---|---|---|
| HARD-V1 | ALFWorld | nothing, placebo, two similar solved games, our memory package, games of another type | [page](../../data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) |
| REP-T20-V1B | ALFWorld | nothing, placebo, similar games, same type with no shared object or place, other types with the most shared objects and places (none shared in 5 of 300 games) | [page](../../data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) |
| SELFBANK-V1 | ALFWorld | nothing, placebo, similar games of an expert, similar games of the agent itself | [page](../../data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) |
| RULE-V2 | ALFWorld | the four above, a short rule per task type with filler, the rule alone | [page](../../data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) |
| COMPOUND-V1B | TextCraft | nothing, placebo, our memory package, recipes of other targets | [page](../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) |
| RT-SWAP-V1 | TextCraft | nothing, placebo, two similar solved games, recipes of other targets | [page](../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) |

## What we checked

- **ALFWorld, all memory texts.** The files here build 6,000 texts (every game under every condition of the four studies).
  Each has the number of tokens that the study recorded. Their digests are in `blocks_sha256.csv`.
- **ALFWorld, 100 recorded games.** We sent the recorded actions to the real game again. Every prompt of every step had the
  recorded digest, and the results were the same.
- **TextCraft, 200 recorded games.** Results, steps, memory sources and memory lengths were the same. These two studies did
  not record digests of the prompts, so we cannot show that the prompts are equal to the last character.

Raw answers of the model and the recorded token counts stay private, so you cannot repeat these comparisons with the
records. You can build the ALFWorld memory texts again and compare them with `blocks_sha256.csv`.

## Read the memory texts (no model, no cost)

You need Python 3.12 and `pip install tokenizers`. The studies counted tokens with the tokenizer of
[Qwen3-Embedding-0.6B](https://huggingface.co/Qwen/Qwen3-Embedding-0.6B/blob/97b0c614be4d77ee51c0cef4e5f07c00f9eb65b3/tokenizer.json)
(Apache-2.0 according to its page, 11 MB; not copied here). Create the two `instrument` folders and save that file as `alfworld/instrument/qwen3_tokenizer.json` and, for TextCraft, also as
`textcraft/instrument/qwen3_tokenizer.json`. The code checks its SHA-256,
`def76fb086971c7867b829c23a26261e38d9d74e02139253b38aeb9df8b4b50a`.

```bash
cd tools/api_studies
python play.py blocks --study HARD-V1 --out blocks.csv
python play.py blocks --study HARD-V1 --check blocks_sha256.csv
```

## Play ALFWorld games (costs money)

Use Linux or WSL with ALFWorld 0.4.2 and its data. `--python` names a Python that has ALFWorld, if it is not the same one.

```bash
export ANTHROPIC_API_KEY=...
python play.py run --study RULE-V2 --arm type_rule --games 5 --data-root ~/alfworld_data/json_2.1.1 --max-usd 1 --out records.jsonl
```

A game counts as solved when it is won within 20 steps. The games come from the `train` part of ALFWorld. The model name is
`MODEL` in `agent.py`. `anthropic_client.py` holds the prices; change them together with the model.

`--max-usd` is a local limit for one run. It counts with those prices, and every run starts from zero. Set a spending limit
in your API account as well. Each study needs its own Python process.

## Play TextCraft games (costs money)

The recipes are Minecraft 1.16.5 game data by Mojang. The repository below has no licence, so we do not copy the files. Our
copy had Windows line endings and the code checks its digest, so `core.autocrlf` must be `true` here:

```bash
(
git init -q ~/mc-1.16.5-crlf && cd ~/mc-1.16.5-crlf
git config core.autocrlf true
git remote add origin https://github.com/InventivetalentDev/minecraft-assets
git sparse-checkout set data/minecraft/recipes data/minecraft/tags/items
git fetch --depth 1 --filter=blob:none origin 1b7a1d48b0343c0b8da80604598707df428dc32a
git checkout -q FETCH_HEAD
)
```

`jobs.jsonl` has one line per game, for example
`{"unit": "tccomp/main_R2b1.25/R2b1.25/000", "arm": "placebo", "seed": 0}`.

Start in the root folder of this repository:

```bash
cd tools/api_studies/textcraft
export ANTHROPIC_API_KEY=... AAMR_API_MODEL=claude-haiku-5-5 AAMR_USD_CAP_BATCH=1 AAMR_SPEND_FILE=$PWD/spend.jsonl
python -m textcraft_api.compound_agent --model claude-haiku-5-5 --batch jobs.jsonl --out records.jsonl \
  --data-dir data --recipes ~/mc-1.16.5-crlf/data/minecraft --units data/compound/units_main_R2b1.25.json
```

For RT-SWAP-V1 use `textcraft_api.swap_agent`, `--data-dir data_swap` and the units file there. Its games have other names,
for example `{"unit": "tcswap/main_R2b1.25/R2b1.25/000", "arm": "retrieved_task", "seed": 0}`.

## What differs from the originals

`MANIFEST.json` lists the 114 files of the studies with two digests: of the file that the study used, and of the file here.
Only `README.md`, `play.py`, `blocks_sha256.csv`, `.gitignore` and the manifest itself are new.

- 92 of 114 files are identical. In the other 22 we replaced paths of our computers with `<lab>`, or removed
  spending figures or a mention of another project.
  The code that builds prompts and plays games is the same.
- Because of this, the `main` programs of HARD-V1, SELFBANK-V1 and RULE-V2 refuse to start: they check the original
  digests. `play.py` calls the same episode code without those checks.
- REP-T20-V1B ran with its own copy of `agent.py`. It is in `alfworld/rep_t20/`, and its `main` program does not work
  with the shared `agent.py`. `play.py` puts the right copy in place.
- The published `knowledge.jsonl` of each study names files without their folders. Two files called `agent.py` shared one
  entry there, so the main program is missing from that list. The list here comes from the jobs that ran.
- We left out the laboratory's job wrappers, cost estimates, tests and review notes. No prompt depends on them. Four files
  that the jobs pinned are also missing. `not_here` in `MANIFEST.json` names them and says why.

The licence of the ALFWorld material is in [NOTICE](../../NOTICE).
