# Can another reader reproduce the 8k comparison?

A volunteer with a local model can take **one block of 40 questions** or the entire panel. Both use the same frozen inputs as the [corrected study](../README.md). A counterexample or a failed run is useful. This is a new reader on archived evidence. It does not install a memory system.

* **CPU only, no downloads beyond this checkout.** Run the first command below to check the workflow on fictional responses. To verify the original numbers, use [the separate recount](../README.md).
* **Local inference.** A complete allocation is 1,234 generations for one reader. A block takes 123 or 124. Read the [protocol](PLAN.md) before choosing. Reserve a scope in [#436](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/436). Post your plan digest before generating answers.
* **No graders available?** An operational report without accuracy is welcome. Scored returns need independent, masked readings. No service key is needed. The scripts do not upload anything.

Use Bash from the checkout root and Python 3.11+ without `-O`. Use a private local directory outside the checkout for every file except the three-file return. Keep your original return there too. This example starts a new workspace.

```bash
KIT=scripts/memory_remains/local
python -B -X utf8 "$KIT/checks.py"
umask 077
LAB=$(mktemp -d "$HOME/remains.XXXXXXXX")
SRC="$LAB/source"
mkdir -p "$SRC"
printf '%s\n' "$LAB"
```

Record the path to resume later. In a new shell restore `KIT`, `LAB`, `SRC` and your model path. The synthetic test opens no socket, requests no model and deletes its own temporary fixtures. Passing it says nothing about reader accuracy.

## 1. Prepare once on CPU

Use an existing [pinned source checkout](../README.md#rebuild-the-inputs) or fetch these six public files directly. Each upstream source retains its own terms. See the [LoCoMo notice](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/LICENSE.txt), [LongMemEval data card](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned) and [AMB archive](https://github.com/hindsightai/agent-memory-benchmark/tree/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1). Do not redistribute these inputs. The archive's redistribution terms are unclear.

```bash
(
  set -eu
  AMB=https://raw.githubusercontent.com/hindsightai/agent-memory-benchmark/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1
  for f in locomo/{locomo-hindsight,hybrid-search}/rag/locomo10.json.gz longmemeval/{hindsight,hybrid-search}/rag/s.json.gz
  do
    curl -fL --create-dirs "$AMB/outputs/$f" -o "$SRC/amb/outputs/$f"
  done
  curl -fL https://raw.githubusercontent.com/snap-research/locomo/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json -o "$SRC/locomo10.json"
  curl -fL https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/resolve/main/longmemeval_s_cleaned.json -o "$SRC/longmemeval_s_cleaned.json"
)
```

Use a separate CPU environment for the archive tokenizer. The initial vocabulary lookup can require network access. The builder checks source bytes, question keys, selected texts through request digests, and every memory token count. It aborts on changed source data. Keep the original compressed archives intact.

```bash
python3.11 -m venv "$LAB/cpu"
"$LAB/cpu/bin/python" -m pip install tiktoken==0.7.0
"$LAB/cpu/bin/python" -B -X utf8 "$KIT/build.py" --amb "$SRC/amb" \
  --locomo "$SRC/locomo10.json" --longmem "$SRC/longmemeval_s_cleaned.json" --out "$LAB/data"
python -B -X utf8 "$KIT/checks.py" --data "$LAB/data"
```

Expect 360 matching LoCoMo inputs and 874 matching LongMemEval-S inputs. The last command exercises all 1,234 with **invented outputs**. For just one dataset supply only its source argument and its two archives, skip that last command and set `--scope room` or `--scope day` below.

## 2. Register a reader before seeing answers

Use the Python environment that serves your model, including its torch, transformers, tokenizers and safetensors packages. Use an existing full, unquantized BF16 checkpoint on disk with a chat template and safetensors. No remote model code. The example uses the [Qwen3.5-9B model](https://huggingface.co/Qwen/Qwen3.5-9B) and two-card setup from [an earlier contribution on a different task](https://github.com/krapcys1-maker/adaptive-agent-memory-research/blob/dddc3b57734df0dce0e700f37b1e94a554203059/data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md#setup). This workflow has been tested with simulated replies on CPU. A live model check is still needed.

Change the snapshot path and hardware declarations to match your machine. Use `--blocks all` for the whole study or a sorted list such as `--blocks 1,4` by prior agreement. The example reserves only block 1. Do not select blocks on the basis of observed results.

```bash
MODEL=/absolute/path/to/local/Qwen3.5-9B
git rev-parse HEAD
python -B -X utf8 "$KIT/reader.py" plan --work "$LAB/run" --data "$LAB/data" \
  --model-dir "$MODEL" --name Qwen/Qwen3.5-9B --revision c202236235762e1c871ad0ccb60c8ee5ba337b9a \
  --device "NVIDIA GeForce RTX 3090" --tp 2 --engine 0.33.0 --window 16384 \
  --scope both --blocks 1 --workers 4
```

**Post the printed plan SHA-256**, checkout commit, model and revision, device class, scope, blocks, expected grading method and any project connection in #436. The digest covers canonical plan JSON without the file's trailing newline. Do not post the printed launch command, which contains a local path. Keep every earlier plan if the hardware or plan changes. Record the reason for a change before a new launch.

## 3. Check and run locally

Launch the printed `vllm serve` command in another shell on your own machine with the same environment. Use the printed flags unchanged. Keep it on loopback only. No API credentials, tunnels, exposed ports or external inference endpoints are needed. Start with a trusted machine and no other users of that server. Use local files throughout. The client never connects to a named remote host. See [settings](PLAN.md#reader-contract).

```bash
PLAN=replace_with_the_64_hex_digits_you_registered
RUN=(--work "$LAB/run" --data "$LAB/data" --model-dir "$MODEL" --registered-sha "$PLAN")
python -B -X utf8 "$KIT/reader.py" check "${RUN[@]}"
```

The check rehashes the checkpoint, checks the server version, model ID and window, and tokenizes every assigned input. It cannot generate answers. Stop on any mismatch. If every input fits with 360 tokens to spare, proceed.

```bash
python -B -X utf8 "$KIT/reader.py" run "${RUN[@]}"
```

The run repeats the preflight. If interrupted, inspect the counts and local diagnostics, fix the service without changing the registered configuration, then repeat **the same run command**. Started requests remain final, including errors. Only unstarted requests can be issued. Keep the complete ledger. Stop the local server when finished. Do not choose the best attempt.

## 4. Seal, grade and verify

```bash
REVIEW=(--work "$LAB/run" --data "$LAB/data")
python -B -X utf8 "$KIT/review.py" mask "${REVIEW[@]}"
```

Masking seals the run against further inference. Add `--incomplete` only to close a permanently unfinished run with every missing slot recorded. If your goal is an **operational return only**, skip grading.

```bash
python -B -X utf8 "$KIT/review.py" export "${REVIEW[@]}" --counts-only --out "$LAB/technical"
python -B -X utf8 "$KIT/verify.py" "$LAB/technical"
```

For scores use the two separate offline files `$LAB/run/first/review.html` and `$LAB/run/second/review.html`. Each grader sees only their own version in the local environment. They work independently, with no ledger, method names or original scores. Use **Save ratings** periodically and **Resume** after reopening the file. Put the final downloads at the paths below. Use distinct public aliases with permission or local model identifiers as specified in the [grading rules](PLAN.md#masked-grading). Replace the example names.

```bash
PAIR=(--first "$LAB/one.json" --by-first human:readerA --second "$LAB/two.json" --by-second human:readerB)
python -B -X utf8 "$KIT/review.py" resolve "${REVIEW[@]}" "${PAIR[@]}"
```

If disagreements exist, a separate adjudicator grades only `$LAB/run/third/review.html` locally and must resolve each to pass or fail. If there are none set `THIRD=()` instead of the first command below. If a credible decision is unavailable, submit only operational counts and explain the limitation.

```bash
THIRD=(--third "$LAB/three.json" --by-third human:readerC)
python -B -X utf8 "$KIT/review.py" export "${REVIEW[@]}" "${PAIR[@]}" "${THIRD[@]}" --out "$LAB/result"
python -B -X utf8 "$KIT/verify.py" "$LAB/result"
```

## 5. Return the evidence

Inspect the export. Share **only** `plan.json`, `receipt.json` and `ledger.csv` from the verified output directory, with a short report in [#436](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/436) following the [contribution guide](../../../CONTRIBUTING.md). Include failures, deviations, whether the registered scope was completed, grader independence, environment changes and conflicts. Keep all other artifacts local, including HTML, model text, source data, logs and keys.

Anyone with this checkout can run `python -B -X utf8 "$KIT/verify.py" /path/to/return` using only the standard library. The printed digest must match the one posted before launch. The verifier checks the table and recomputes scores. Public files alone cannot prove which machine ran the model or whether a grade was deserved. Independent reruns matter for that reason.
