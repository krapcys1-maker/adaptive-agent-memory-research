# The Memory Remains

**Correction, 16 December 2026.** Our earlier short-context conversion could discard retrieved text before applying the memory limit. The problem affects the comparison in [closed issue 432](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/432). Do not use that contrast to rank the retrieval systems. Please keep that issue closed. The original rows are preserved here for error analysis. This is open-results material. Reading on exposes both outcomes and error locations.

## What changes with the full returned material?

All counts below are correct answers on the same questions in a panel. Parentheses are paired H-only and hybrid-only counts. The archive used a different pipeline. The follow-up gives the complete stored Hindsight display H and all 50 hybrid pieces D to each common reader with the same question clock, instructions and output allowance. We recover statement dates for D, leave unknown days unknown, strip operational identifiers and retain ordering, duplicates, partial fragments and native formatting. C is a separate elementary control.

| Exposed panel | Reading | H | D | H only / D only | C |
|---|---|---:|---:|---:|---:|
| LoCoMo, 120 | Archive | 110 | 92 | 22 / 4 | — |
| | Haiku 5.5 | 94 | 94 | 11 / 11 | 97 |
| | GPT-6 Luna | 90 | 86 | 9 / 5 | 89 |
| LongMemEval-S, 280 | Archive | 264 | 217 | 50 / 3 | — |
| | Haiku 5.5 | 227 | 217 | 27 / 17 | 208 |
| | GPT-6 Luna | 224 | 203 | 39 / 18 | 205 |

* **LoCoMo.** C is the entire dated conversation without a memory engine. The H−D differences are 0 and +4 questions. The 95% resampling intervals over ten whole conversations are [−8,7] and [−3,12] questions. Neither establishes a direction or equivalence across readers. Just 25 temporal questions accounted for 15 of the archive's 18 net wins. On them H/D went from 24/9 to 20/17 and 19/17.
* **LongMemEval-S.** C is dated turn-level BM25 matched to H's evidence budget within 14 o200k tokens. H leads C by 19 questions for each reader, 95% interval [5,33] on both. H leads D by 10 [−3,23] and 21 [6,36]. Only the latter H−D interval excludes zero. D has less text, with median memory lengths 23,398.5 for D and 42,555.5 for H. H's lead over C on 34 multi-day items is 11 and 9. On these items H/D goes from 33/6 to 30/26 and 29/20. Other readers or grades could change the findings.
* This is a new reading of known questions and archived evidence. No fresh holdout, ingestion run or test of the latest product. The transfer simultaneously changes several conditions. The gaps cannot be attributed to dates alone. Nothing here establishes intent. Do not mix the two definitions of C. N is the separate no-history control.

## Recount without a model

Run from the root of this checkout using Python 3.10+ without optimization. The default has no package, GPU, account, model, key or network requirement.

```sh
python -B -X utf8 scripts/memory_remains/recount.py
```

All observation files are pinned by SHA-256. Preserve their bytes. Use `--legacy` to print the old short tables as historical diagnostics. Add `--intervals` to compute paired 95% and 98.75% intervals with NumPy, PCG64 seed 20261216, 100,000 draws and empirical inverse CDF. Draw whole paired questions with replacement and, on LoCoMo, repeat on ten whole conversations, retaining the 12 questions within each. The same positions apply to both sides. The ten-cluster estimate is imprecise. Shared sessions and earlier exposure remain important. Intervals describe conditional variability and use **question counts**, including when resampling conversations. Multiply by 100 and divide by the number of questions to obtain percentage points. Require agreement of both readers and, on LoCoMo, both resamplings before declaring a stable direction. A practical tie requires the whole nominal interval within ±5 points. The wider interval is a multiplicity sensitivity.

A is Claude Haiku 5.5, O GPT-6 Luna. Graders first saw the question, reference and shuffled unique answers for one question without method or reader labels. GPT and Claude first agreed on 692/720 LoCoMo and 1,609/1,680 LongMemEval-S calls. Repeated answers within one question use one sign. An isolated third reading settled disputes, including three malformed second-judge rows. The last two graders share the Claude family. Graders also overlap with readers by model family. This is a project recount, without an external grading validation. No verified raw service outputs are distributed.

The new pair rows print both correct, left-only W, right-only L, both wrong, W−L, strict lower and upper, worst losses and two key-stress limits. The strict range allows either sign for a disputed or missing slot, coupled within a question. Stress also frees all slots on earlier key concerns. Worst losses count all possible right-only wins. Grade uncertainty and resampling uncertainty answer different questions.

## Rebuild the inputs

The CPU-only `verify_source.py` starts with actual public source turns and archived outputs. It reconstructs the benchmark question order and the H and D displays, checks source offsets even inside broken JSON, reconstructs the D, J and Q short conversions, and checks their positions, memory tokens and canonical request hashes. It verifies all 20,000 target hybrid pieces, 1,200 historical request identities and 2,514 full and corrected request identities. The latter include the shorter protocol's prepared inputs. A hash of a canonical request does not authenticate that a provider processed it. Source coverage uses dataset annotations after selection. A quote can be absent while a fact contains the answer.

Use Python 3.11 with tiktoken 0.7.0 and its o200k_base resource available. The first tokenizer initialization may fetch a vocabulary. Use the same original files as the source projects. Keep source data local. Use the paths below or substitute absolute paths.

```sh
python -B -X utf8 scripts/memory_remains/verify_source.py --amb /path/to/agent-memory-benchmark --locomo /path/to/locomo10.json --longmem /path/to/longmemeval_s_cleaned.json
```

Either dataset argument alone suffices for its own panel. Use these upstream data locations.

* [Pinned LoCoMo data](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json) and [cleaned LongMemEval-S](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/blob/main/longmemeval_s_cleaned.json). The script checks exact source hashes.
* [LoCoMo RAG outputs](https://github.com/hindsightai/agent-memory-benchmark/tree/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/outputs/locomo) and [LongMemEval-S RAG outputs](https://github.com/hindsightai/agent-memory-benchmark/tree/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/outputs/longmemeval) at that revision. Use the four paths in `verify_source.FILES` relative to the `outputs` directory. Pair by `query_id`. Real compressed files are required.

## Audit our error

The old hybrid adapter kept only uniquely matching complete message objects in a single piece. It dropped at least one partially returned annotated object before the cap on 30/280 and 22/120 questions. Those numbers include 25 and 14 cases respectively in which fragments together covered a whole object. On LoCoMo the narrower criterion of cut message **text** affects 10/120. Separately, introducing Hindsight assertions into a limited joint display dropped at least one marked quotation from the available H pool on 66/280 and 51/120. Overlap is 6 and 15. Never add those counts as disjoint, credit or exclude the affected cases. A split, a cap and a failed search describe different mechanisms.

The repaired H and D limits retain the largest leading sequence of untouched archived memory blocks that fits 8,000 o200k tokens. A block can already contain part of a message. The concurrent B control uses dated whole-turn BM25. J is a drift check on 40 fixed questions per panel. On 34 multi-day items U zeros only the leading date digits in D at unchanged token count. The prepared requests are public hashes. Corrected main outcomes are pending independent verification.

## Data dictionary

- `long-*.csv` gives the original two votes, any third vote, missing flag, slot and exact decoded answer hash for each method and reader in the long transfer. Slots are local to a question and study. `request-map.csv` lists the memory length and SHA-256 of each canonical target request. `coverage-items.csv`, `coverage-turns.csv` and `legacy-positions.csv` give original annotations, character coverage metrics and zero-based chronological positions, without the conversations. LoCoMo has 167 mapped turns, LongMemEval-S 526.
- `observations/room-120.csv` and `day-target.csv` have one record per question ordinal `q`, reader and arm. `slot` is an answer identity within that question, shared across readers and conditions. `first` and `second` use plus, minus or question mark. `lost` marks an absent return. `risk` flags earlier key concerns. `broken` indicates a question touched by a missing call. LoCoMo `period` records delivery tranches and `group` a dialogue index. LongMemEval-S `later` indicates a session after the question minute and `group` the diagnostic stratum. `category` is the dataset type. `memory` counts displayed memory only. `complete` tracks exact annotated quotation coverage, which can miss facts. The final fields record measured input and output tokens and milliseconds.
- `published-*.csv` joins q to the public benchmark question identifier. H and D are the original binary verdicts for Hindsight and hybrid. The stored token field and the number of o200k_base tokens in the archived context string are different measurements. We recomputed the latter with tiktoken 0.7.0 using encode_ordinary, without answer wrappers.
- `clarification-day-target.csv` adds a second-grader vote for the named question and slot only in the sensitivity. The initial votes are never overwritten.

For the historical tables only, D and Q were dated whole-turn extractions from hybrid and Hindsight outputs. F used Hindsight assertions, J mixed Q and F, P was a tuned lexical method and K fused P and D. U and V mask leading days on D and Q. Suffixes 2 and 8 denote 2,000 and 8,000 tokens. The old 120 included nine missing returns among 3,596 sends and four malformed verification rows. The earlier 280 included 18 incomplete or malformed rows and were all previously observed in archival outputs. Subsequent limited clarifications are separate. Do not compare historical J against D as an intact retrieval contest. The new reader exercise is described separately after review.
