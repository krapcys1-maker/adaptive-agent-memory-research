# The Memory Remains

We tested whether Hindsight's archived evidence beats simpler alternatives when two common models answer the same questions. **At full length, Hindsight beat length-matched BM25 on LongMemEval-S with both models. On LoCoMo, reading the entire conversation without a memory engine did about as well as Hindsight.** At 8,000 memory tokens the dated hybrid had the highest count in all four comparisons. None of the four gaps between the hybrid and Hindsight established a winner. This is our own audit. We need an outside team to check the evidence conversion, try to falsify the grades and repeat the comparison independently.

| Same exposed questions | Memory | Haiku 5.5 · H / D / control | GPT-6 Luna · H / D / control |
|---|---|---:|---:|
| LoCoMo · 120 | All returned blocks | 94 / 94 / 97 | 90 / 86 / 89 |
| LoCoMo · 120 | 8k | 83 / 88 / 83 | 81 / 83 / 81 |
| LongMemEval-S · 280 | All returned blocks | 227 / 217 / 208 | 224 / 203 / 205 |
| LongMemEval-S · 280 | 8k | 211 / 220 / 212 | 207 / 212 / 203 |

Numbers count correct answers. **H** uses archived Hindsight evidence. **D** uses the original hybrid ranking with recovered dates. At full length **C** is the whole dated chat on LoCoMo and dated BM25 matched to H's memory allowance on LongMemEval-S. We did **not** test the entire history without a memory engine on LongMemEval-S. At 8k **B** is dated BM25 on both panels. The H+D combination was not tested.

Run this from the checkout root with Python 3.10+ and no optimization. It takes about a second here. It needs no package, GPU, account, model, key or network. A separate [source check](#rebuild-the-inputs) takes a few minutes on CPU after obtaining the upstream files. [How to help](HANDOFF.md).

```sh
python -B -X utf8 scripts/memory_remains/recount.py
```

**Correction, 16 December 2026.** Our earlier short conversion could discard retrieved text before applying the memory limit. We withdraw that comparison for ranking retrieval systems. [Issue 432](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/432) stays closed. The code preserves the earlier measurements for inspection. This is an open-results study. Both outcomes and error locations are visible.

## Where the difference changes

The same readers receive the same question clock, instructions and output allowance. We preserve order, duplicates, partial fragments and native formatting, strip operational identifiers and recover statement dates for D where identifiable. At 8k we stop at the first whole memory block that would overflow the cap. This can leave different amounts of unused space. The cap excludes the wrapper and question. A full record of the retrieved blocks can be much shorter than the source history.

The original pipeline scored 110 H and 92 undated hybrid on these 120 LoCoMo questions (22 H-only and 4 hybrid-only). The corresponding archive counts were 264 and 217 on 280 LongMemEval-S questions (50/3). The table gives paired wins that a difference in totals would hide. Positive nets favor the first method. The brackets are 95% resampling intervals in **question counts**, using ten whole conversations for LoCoMo and paired questions for LongMemEval-S.

| Panel | Pair | Haiku · wins / losses · net [limits] | Luna · wins / losses · net [limits] |
|---|---|---|---|
| LoCoMo full | H−D | 11 / 11 · 0 [−8,7] | 9 / 5 · +4 [−3,12] |
| | H−C | 9 / 12 · −3 [−12,5] | 7 / 6 · +1 [−4,6] |
| LoCoMo 8k | H−D | 12 / 17 · −5 [−15,6] | 12 / 14 · −2 [−12,8] |
| | H−B | 14 / 14 · 0 [−14,14] | 14 / 14 · 0 [−14,13] |
| LongMemEval-S full | H−D | 27 / 17 · +10 [−3,23] | 39 / 18 · +21 [6,36] |
| | H−C | 36 / 17 · +19 [5,33] | 34 / 15 · +19 [5,33] |
| LongMemEval-S 8k | H−D | 20 / 29 · −9 [−23,5] | 25 / 30 · −5 [−19,9] |
| | H−B | 19 / 20 · −1 [−13,11] | 22 / 18 · +4 [−8,16] |

* **Date intervention.** On the 34 pre-identified multi-day time questions, masking only the leading date digits in D at 8k leaves the rank, words and memory token count intact. The dated versus masked totals were 25 vs 7 (18 gains and no losses) and 19 vs 4 (16 gains and one loss). Net 95% intervals were [12,24] and [9,21]. Dates inside the text stay visible. A zero date can be an unusual input. This specific contrast does not estimate the fraction of the historical lead caused by dates.
* The same 34 scored 33/6 for H and the archived hybrid, 30/26 and 29/20 in the full transfer and 24/25 and 23/19 at 8k. On LoCoMo, 25 time questions accounted for 15 of 18 net archive wins. On them H/D went from 24/9 to 20/17 and 19/17 at full length and 18/16 and 19/17 at 8k.
* On LongMemEval-S the full H median was 42,555.5 memory tokens versus 23,398.5 for D. C was within 14 tokens of H per question. Under the 8k rule, medians were 7,661.5 for H and 7,739.5 for D. On the 74 multi-session questions at 8k H/D scored 44/53 and 40/50. These subgroup counts are diagnostic.
* The historical archive, long transfer and 8k transfer change multiple conditions or reading occasions. These are known questions and archived search results. They cannot establish generalization, intent, or current end-to-end product performance. Other readers and grades could change the findings. We did not re-index Hindsight.

## How to read the output

All observation files are pinned by SHA-256. Preserve their bytes. Use `--legacy` to print the old short tables as historical diagnostics. Add `--intervals` to compute paired 95% and 98.75% intervals with NumPy, PCG64 seed 20261216, 100,000 draws and empirical inverse CDF. Draw whole paired questions with replacement and, on LoCoMo, repeat on ten whole conversations, retaining the 12 questions within each. The same positions apply to both sides. The ten-cluster estimate is imprecise. Shared sessions and earlier exposure remain important. Intervals describe conditional variability and use **question counts**, including when resampling conversations. Multiply by 100 and divide by the number of questions to obtain percentage points. Require agreement of both readers and, on LoCoMo, both resamplings before declaring a stable direction. A practical tie requires the whole nominal interval within ±5 points. The wider interval is a multiplicity sensitivity.

A is Claude Haiku 5.5, O GPT-6 Luna. Graders first saw the question, reference and shuffled unique answers for one question without method or reader labels. GPT and Claude first agreed on 692/720 LoCoMo and 1,609/1,680 LongMemEval-S calls. Repeated answers within one question use one sign. An isolated third reading settled disputes, including three malformed second-judge rows. The last two graders share the Claude family. Graders also overlap with readers by model family. This is a project recount, without an external grading validation. No verified raw service outputs are distributed.

The pair rows show the two successes together, each side's unshared wins, neither correct, the difference between wins and losses, grade limits, the maximum number of losses and limits after freeing earlier key concerns. The strict range allows either sign for a disputed or missing slot, coupled within a question. Stress also frees all slots on earlier key concerns. Worst losses count all possible right-only wins. Grade uncertainty and resampling uncertainty answer different questions.

The corrected 8k first two grades agreed on 771/800 and 1,767/1,828 assignments before arbitration. A missing call to Luna on D (ID `1faac195`, HTTP 504) counts as zero, with either sign allowed in grade bounds. An additional correct answer for D would only move its observed Luna lead from five to six. No missing item occurs in the 34-question date check. The first and second graders agreed on 641 of 667 and 1,615 of 1,673 different returned answers respectively. We count one more slot in the formal LongMemEval-S gate for the missing assignment. Three malformed second-judge rows in this panel sent 18 distinct answers to arbitration. Both the full and short transfers met the declared checks. No grade was inferred from the neighboring row.

We also checked each identical question ID plus byte-identical decoded answer across the full and 8k main transfers. **0/125** LoCoMo and **0/203** LongMemEval-S pairs had different final signs. First votes differed on two LoCoMo answers. The separate 20-question calibrations had one reversal in 19 LoCoMo overlaps and zero in 15 LongMemEval-S overlaps. Exact repeats cannot detect semantic errors on differently worded answers. The calibration data are outside the public target tables.

Use [LoCoMo's source convention](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/task_eval/evaluation.py#L203-L217) for categories. ID 1 means multi-hop (21 questions), 2 temporal (25), 3 open-domain (9) and 4 single-hop (65). The historical archive instead calls 1 single-hop, 3 multi-hop and 4 open-domain. Renaming changes the interpretation by category, leaving the total intact.

## Rebuild the inputs

The CPU-only `verify_source.py` starts with actual public source turns and archived outputs. It reconstructs the benchmark question order and the H and D displays, checks source offsets even inside broken JSON, reconstructs the D, J and Q short conversions, and checks their positions, memory tokens and canonical request hashes. It verifies all 20,000 target hybrid pieces, 1,200 historical request identities and 2,514 full and corrected request identities. The latter include every corrected target request. A hash of a canonical request does not authenticate that a provider processed it. Source coverage uses dataset annotations after selection. A quote can be absent while a fact contains the answer.

Use Python 3.11 with tiktoken 0.7.0 and its o200k_base resource available. The first tokenizer initialization may fetch a vocabulary. Use the same original files as the source projects. Keep source data local. Use the paths below or substitute absolute paths.

```sh
python -B -X utf8 scripts/memory_remains/verify_source.py --amb /path/to/agent-memory-benchmark --locomo /path/to/locomo10.json --longmem /path/to/longmemeval_s_cleaned.json
```

Either dataset argument alone suffices for its own panel. Use these upstream data locations.

* [Pinned LoCoMo data](https://github.com/snap-research/locomo/blob/3eb6f2c585f5e1699204e3c3bdf7adc5c28cb376/data/locomo10.json) and [cleaned LongMemEval-S](https://huggingface.co/datasets/xiaowu0162/longmemeval-cleaned/blob/main/longmemeval_s_cleaned.json). The script checks exact source hashes.
* [LoCoMo RAG outputs](https://github.com/hindsightai/agent-memory-benchmark/tree/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/outputs/locomo) and [LongMemEval-S RAG outputs](https://github.com/hindsightai/agent-memory-benchmark/tree/d0c47a0b5d84e06ffe4df0ebba1bee13d04c04b1/outputs/longmemeval) at that revision. Use the four paths in `verify_source.FILES` relative to the `outputs` directory. Pair by `query_id`. Real compressed files are required.

## Audit our error

The old hybrid adapter kept only uniquely matching complete message objects in a single piece. It dropped at least one partially returned annotated object before the cap on 30/280 and 22/120 questions. Those numbers include 25 and 14 cases respectively in which fragments together covered a whole object. On LoCoMo the narrower criterion of cut message **text** affects 10/120. Separately, introducing Hindsight assertions into a limited joint display dropped at least one marked quotation from the available H pool on 66/280 and 51/120. Overlap is 6 and 15. Never add those counts as disjoint, credit or exclude the affected cases. A split, a cap and a failed search describe different mechanisms.

The repaired H and D limits retain the largest leading sequence of untouched archived memory blocks that fits 8,000 o200k tokens. A block can already contain part of a message. The concurrent B control uses dated whole-turn BM25. J is a drift check on 40 fixed questions per panel. On 34 multi-day items U zeros only the leading date digits in D at unchanged token count. We distribute only derived rows, IDs and hashes. The main 8k outcomes are included.

## Data dictionary

- `long-*.csv` and `repair-*.csv` give the original two votes, any third vote, missing flag, slot and exact decoded answer hash for each method and reader in the full and 8k transfers respectively. Slots are local to a question and study. `request-map.csv` lists the memory length and SHA-256 of each canonical target request. `coverage-items.csv`, `coverage-turns.csv` and `legacy-positions.csv` give original annotations, character coverage metrics and zero-based chronological positions, without the conversations. LoCoMo has 167 mapped turns, LongMemEval-S 526.
- `observations/room-120.csv` and `day-target.csv` have one record per question ordinal `q`, reader and arm. `slot` is an answer identity within that question, shared across readers and conditions. `first` and `second` use plus, minus or question mark. `lost` marks an absent return. `risk` flags earlier key concerns. `broken` indicates a question touched by a missing call. LoCoMo `period` records delivery tranches and `group` a dialogue index. LongMemEval-S `later` indicates a session after the question minute and `group` the diagnostic stratum. `category` is the dataset type. `memory` counts displayed memory only. `complete` tracks exact annotated quotation coverage, which can miss facts. The final fields record measured input and output tokens and milliseconds.
- `published-*.csv` joins q to the public benchmark question identifier. H and D are the original binary verdicts for Hindsight and hybrid. The stored token field and the number of o200k_base tokens in the archived context string are different measurements. We recomputed the latter with tiktoken 0.7.0 using encode_ordinary, without answer wrappers.
- `clarification-day-target.csv` adds a second-grader vote for the named question and slot only in the sensitivity. The initial votes are never overwritten.

For the historical tables only, D and Q were dated whole-turn extractions from hybrid and Hindsight outputs. F used Hindsight assertions, J mixed Q and F, P was a tuned lexical method and K fused P and D. U and V mask leading days on D and Q. Suffixes 2 and 8 denote 2,000 and 8,000 tokens. The old 120 included nine missing returns among 3,596 sends and four malformed verification rows. The earlier 280 included 18 incomplete or malformed rows and were all previously observed in archival outputs. Subsequent limited clarifications are separate. Do not compare historical J against D as an intact retrieval contest. Separate independent readings would add evidence to this audit.
