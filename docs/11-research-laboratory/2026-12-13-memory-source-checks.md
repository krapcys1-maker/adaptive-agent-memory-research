# Which memory effects survive a change of comparator?

**13 December 2026** · [Search scope and proposed study](2026-12-13-memory-literature.md) · [AAMR deadline analysis](2026-12-13-budget-controls.md)

The most useful control for the next AAMR comparison is to keep the retrieved evidence fixed and vary its presentation. In the MERIT replay below, order matters most when the reader sees two versions of the same fact. A separate study, MemCryst, shows why a procedure should be tested both with and without supporting facts. Neither result predicts the size of an effect in AAMR.

## Evidence by paper

These are targeted checks against the full texts of 22 selected sources, including three ACL Anthology papers. Page numbers refer to the PDF. Differences use published rounded cells unless counts are given. One percentage point (pp) is .01 on a 0–1 proportion. Scores, success rates and retrieval metrics use different scales. No pooled effect, new model runs or independent regrading of labels.

| Source and location | What the numbers show | Limit or check to carry forward |
|---|---|---|
| [Procedural retrieval](https://arxiv.org/abs/2511.21730) · Tables 1–2, pp. 11–12 | ALFWorld summary MAP falls from .754 to .671 across two 18-query sets. The drop is .083 MAP or 11.0% relative. On 40 other queries, adding state yields .7945 vs .7231 for actions alone. | Actions alone win on medium queries (.802 vs .746). Check task composition before inferring an effect on actions. |
| [AdaMEM](https://arxiv.org/abs/2606.05684) · Tables 1, 3, pp. 6–9 | Qwen3-4B on unseen ALFWorld scores 58.2% vs 46.8% with no memory and 52.2% with Synapse. | On seen tasks the strategy without trajectories scores 34.8% vs 45.2% without memory. Match read count and tokens before crediting timing. |
| [MemCredit](https://arxiv.org/abs/2611.15600) · Tables 1, 5–6, pp. 5–10 | On 134 unseen games, the 500-token setting scores 86.57% vs 65.67% for BM25 and 82.84% for MemArbiter. At 750 the gap to BM25 falls from 20.90 to 8.96 pp. | Removing explicit cues adds 2.24 pp in the ablation, within the reported scale of execution variation. Compare against a strong rival at each budget. |
| [MetaDecomp](https://arxiv.org/abs/2611.33822) · Tables 1, 4, pp. 5–9 | On ALFWorld the three-run score is 86.3% vs 69.4% for ReAct. Within the separate ablation it is 88.81% vs 81.34% without state binding. | The latter 7.47 pp comes from one run. Keep its own reference row and test incomplete matches. |
| [B-MEM](https://arxiv.org/abs/2612.16400) · Tables 2, 4, 6, 10, pp. 5–14 | Full vs no adaptation averages 82.1% vs 79.3%. The difference is −2.9 pp on GPT-6-luna and +10.0 pp on fine-tuned Qwen2.5-7B. | Each fine-tuned variant uses a separately trained student. Hold the student fixed to isolate the filter. |
| [BeliefMem](https://arxiv.org/abs/2605.05583) · Tables 2, 4–5 and setup, pp. 8, 13–16 | Increasing the pool from 1,500 to 3,000 raises seen success by 5.00 pp and lowers unseen success from 61.19% to 53.75%. | At a stated 134 unseen episodes, 53.75% cannot be a rounded single integer count. Request the averaging rule and resample the pool before inferring harm from size. |
| [EffectMem](https://aclanthology.org/2026.findings-emnlp.859/) · Tables 1–2, 7, pp. 4–7, 13–14 | On ScienceWorld with Qwen3-8B, base, combined without correction and full score 15%, 62% and 65%. The last increment is 3 pp. | Cost the monitor. On ALFWorld, 93.8% also needs an aggregation explanation if using 134 games. |
| [Driving with resampled pools](https://arxiv.org/abs/2610.27714) · Table 2 and controls, pp. 7–11 | In merge-v0 on 100 shared seeds, collision avoidance is .66 for TG-Mem vs .51 without memory and .80 with filler. TG-Mem and filler use 1,038 and 1,037 tokens. | Another filler scores .59. Control the content and resample the bank. This is a different task from ALFWorld. |
| [SkillRSI](https://arxiv.org/abs/2612.07398) · Figure 5 and Table 3, pp. 8–10, 23 | ALFWorld selection scores are 63.9 for ReAct, 66.1 for placebo, 86.7 for procedure and 97.8 for full. Removing rules gives 98.3. | Demonstrations were attached in 0/180 cases here. On WebShop placebo trails ReAct by 6.8 score units. Report what actually reached the reader. |
| [MemCryst](https://arxiv.org/abs/2610.32295) · Tables 4b, 7, pp. 7–8, 19 | Serving skills changes success by −2.50 pp without facts and +2.84 pp with facts from rounded cells. The implied counts on 600 games give an interaction of 32/600, or +5.33 pp. | Construction continues with serving disabled. Five released manifests contain the same 600 game IDs in different orders. Keep the game as the repeated unit. |
| [MemP](https://aclanthology.org/2026.findings-acl.866/) · Table 1 and TravelPlanner, pp. 5–7 | GPT-4o ALFWorld Test scores 77.86 vs 74.29 with trajectories and 42.14 with no memory. TravelPlanner #HC falls from 12.88 without memory to 9.76. | Of 3,119 public trajectory records, 2,849 have a query string seen more than once. Group related examples before splitting. Repetition alone does not establish leakage. |
| [TaskWF](https://aclanthology.org/2026.realm-1.78/) · Table 1, p. 3 | Across 12 corresponding cells the mean MemP/TaskWF ratio is 3.53. The ratio of sums is 440,079/177,598 = 2.48. Both measure stored tokens. | On difficult ScienceWorld with GPT-5.1-mini and validation, TaskWF scores 19.9 vs 29.3 for MemP and 23.5 without memory. Measure total serving and writing cost separately. |
| [SPEM](https://arxiv.org/abs/2610.26995) · Tables 1–2, pp. 5–6 | On 140 ALFWorld dev tasks, SPEM vs SkillDAG gives 87.1% vs 85.7%, 15.07 vs 11.73 steps and 66.01 vs 169.10 seconds. | Vector Skills uses slightly fewer tokens than SPEM (47,357.3 vs 47,409.1). Pick the cost endpoint in advance and compare on the same eligible tasks. |
| [Selection vs extraction](https://arxiv.org/abs/2609.34227) · Tables 1, 4, 9 and replication, pp. 7, 11, 17–18 | On 778 LoCoMo questions the judge scores Turns + Jev 77.0% vs engram v2 77.5% at 265 vs 251 tokens. In a separate 610-question replication at k=3 against cosine, gains/losses are 116/15. | At k=20 the replication gap is 0.4 pp. Non-inferiority within 5 pp against extraction and superiority over cosine are different questions. |
| [Value of memory](https://arxiv.org/abs/2610.31303) · Tables 4, 10, pp. 11, 31 | DeepSeek on LoCoMo, history minus ledger plus recovery, scores +.019 on 1,540 answerable questions and −.146 on 446 adversarial questions. Weighting all five rounded types gives −.0177 overall. | The ranking reverses with the mix. Report results separately for answerable and unanswerable inputs, with the intended workload weights. |
| [LongMemEval](https://arxiv.org/abs/2410.10813) · Tables 3–4, pp. 9–10 | For round-level retrieval at k=5, appending facts to the key raises recall from .582 to .644 and GPT-4o QA from .615 to .657. Using facts alone gives .588 QA. | Keep original evidence available. Check coverage of all required records and then whether the action changes. |
| [STALE](https://arxiv.org/abs/2605.06527) · Tables 2–3, 7, pp. 7, 9, 30 | In 400 conflicts LightMem retrieves the update in 77.5% of both direct and misleading-premise probes. Failure given visibility rises from 56.1% to 99.0%. | The older evidence still ranks first in 84.5% of premise probes. Hold position fixed before attributing the gap to reasoning. |
| [Stale, Misattributed, or Late](https://arxiv.org/abs/2610.10265) · Tables 1–2, 4, 7, pp. 5, 7, 16 | For 1,200 synthetic queries, adding validity to BM25 with participant names raises clean retrieval from .195 to .873 but wrong-person exposure rises from .007 to .128. | Open-domain key merging reaches only about 2/32. Check identity and snapshot age alongside validity. |
| [Provenance sensitivity](https://arxiv.org/abs/2607.20827) · Tables 5, 9, pp. 5–7 | Across 6,750 model–target rows a source policy cuts untrusted-competition errors from 14.9% to 9.5%. Mistral improves 18.1 pp while DeepSeek-V2 loses 0.9 pp. | A changed action can be right or wrong. Score direction and cluster related targets within the 450 underlying tasks. |
| [MERIT](https://arxiv.org/abs/2609.05441) · Tables 1–2, pp. 6–7, 10 | Released logs reproduce 45/45 dependent success entries and 27/27 hard-tier means. In phase B hard, 55/60 retrieval probes contain the latest fact and only 30/55 use it. | The hybrid gains 4 and loses 20 against the summary on those 60 probes. Check the order of identical chunks before adding another memory store. |
| [Evo-Memory](https://arxiv.org/abs/2511.20857) · Tables 2–3, pp. 9–10 | With failures retained, ScienceWorld success for ReMem vs ExpRecent is .69 vs .34 for Claude 3.7 and .50 vs .59 for Gemini 2.5 Flash. | The sign depends on the reader. Reverse the order of the same histories and evaluate on fixed held-out queries. |
| [Tested, Empty, Built Anyway](https://doi.org/10.5281/zenodo.25143782) · Tables 1, 4, pp. 3, 8, 11–12 | After recording that a required item was unavailable, Gemma and Qwen still took the corresponding route in 43/192 and 38/188 cases with the package. Qwen had 191 package episodes overall. | These are conditional descriptions. Qwen’s −17.7 pp completion contrast fails a measurement check. Haiku’s 0/156 uses a different criterion and tasks. |

## What was checked below the paper level

- [Retrieval benchmark](https://github.com/qpiai/Proced_mem_bench/tree/080487521) has 336 trajectories and 40 queries split 15/14/11. Weighting the printed strata recovers the overall MAPs within rounding.
- [MemCryst manifests](https://github.com/tianyi0216/Memcryst/tree/0cb936e01/data/manifests/alf_order) match on game identity. The paper’s four reordered win counts give a mean of 61.08% and sample SD of 2.96 pp. The manifests alone cannot identify displaced wins.
- [MemP trajectories](https://github.com/zjunlp/MemP/blob/3066a1b28/ProcedureMem/Alfworld/alfworld_format_traj.json) have 945 distinct literal query strings. [LongMemEval](https://github.com/xiaowu0162/LongMemEval/blob/9e0b455f4/src/retrieval/eval_utils.py) distinguishes finding any evidence from finding all required evidence. [STALE](https://github.com/icedreamc/STALE/blob/ea7d39110/STALE/data/ontology_seeds.json) lists 104 distinct seed attributes. These checks cover inputs and scoring definitions.
- The [public stale-notes claim register](https://github.com/krapcys1-maker/stale-notes-llm-agents/blob/cbd9da5/claims.json) was checked against reported estimates, intervals and flags for 16 entries. Preserve the final validity flag even when the point estimate looks large.

## MERIT replay on matched probes

The following analysis uses a [separate released follow-up](https://github.com/smshweta/merit-bench/blob/6ba67055d62400115fcfeff31691d2152408b49b/scripts/run_position_intervention.py) to the [paper](https://arxiv.org/abs/2609.05441). In the [log](https://github.com/smshweta/merit-bench/blob/6ba67055d62400115fcfeff31691d2152408b49b/runs/intervention/results.jsonl), each of 540 probe keys has four variants. Original means similarity order. Chronological means oldest first. Gains and losses compare the two recorded success flags for each key. The state label comes from the release.

| Evidence in the retrieved block | Probes | Both succeed | Gained by chronological | Lost by chronological | Neither succeeds |
|---|---:|---:|---:|---:|---:|
| Current and obsolete values | 451 | 275 | 158 | 4 | 14 |
| Other states combined | 89 | 41 | 1 | 0 | 47 |

With both values present, chronological order scores 433/451 against 279/451 for similarity order. Newest first scores 204/451. Session labels without reordering score 364/451. The chronological gains/losses are 51/1 for GPT-4.1, 28/0 for Haiku 4.5 and 79/3 for GPT-4.1-mini.

These 451 observations span 90 distinct domain–seed–arc combinations across models. They are dependent. Ten of the 540 original-order replays disagree with their earlier grid outcomes. Total prompt tokens can differ over the episode. Restricting to equal reported prompt tokens after the fact leaves 45 gains and one loss in 225 pairs. This restriction can select on the consequences of the action. All contrasts here are descriptive.

**Unresolved distinction.** A reader that always follows the final item also benefits when the newest fact comes last. Keep dates, source identities and contents fixed and swap positions. Count lost correct actions as well as recovered ones. If the reader follows position, first compare against a simple rule selecting the latest valid fact for the same object. If it follows dates in either position, test whether the valid fact actually changes the action.

### Recount the two rows

Use the linked raw `results.jsonl` as a local file with this standard-library Python snippet. The digest pins the input. No repository code from the study is needed.

```python
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

raw = Path("results.jsonl").read_bytes()
assert hashlib.sha256(raw).hexdigest() == "77979c7eb05356fdb26d6a04fa07c4de29f678fabde57c95dbd885426d9f3444"
pairs = defaultdict(dict)
for line in raw.splitlines():
    row = json.loads(line)
    key = tuple(row[k] for k in ("slice", "domain", "seed", "arc_id", "task_id"))
    assert row["variant"] not in pairs[key] and type(row["success"]) is bool
    pairs[key][row["variant"]] = row

assert len(pairs) == 540
counts = Counter()
for arms in pairs.values():
    assert set(arms) == {"original", "chrono", "antichrono", "stamped"}
    assert len({r["state"] for r in arms.values()}) == 1
    old, new = arms["original"], arms["chrono"]
    counts[old["state"] == "both", new["success"], old["success"]] += 1
for both in (True, False):
    print([counts[both, a, b] for a, b in [(1, 1), (1, 0), (0, 1), (0, 0)]])
```
