# Literature review for the experience-memory preprint (verified 2026-12-09)

Scope: LLM agents in ALFWorld and TextCraft given k=2 retrieved expert walkthroughs (goal-text Jaccard), compared with a
no-memory arm and a token-length-matched placebo block; content controls (mismatched type, `type_only`, `entity_only`);
own-success bank vs expert bank; paired per-game statistics; the placebo found not to be neutral.

Method: every entry below was checked on a landing page (arXiv abs page, arXiv/ar5iv HTML for specific tables,
OpenAlex work records, NISO page, NeurIPS proceedings page, GitHub README). No PDFs were downloaded. dblp blocked
automated access, so venues not on the arXiv page were taken from OpenAlex `locations`. Statements about a paper's
*content* beyond its abstract are marked when they come from HTML tables; statements taken from the repository's own
notes (`docs/research-map/corpus.json`, `full-read-notes/`) are marked "(repo note)" and were not re-verified by me.

---

## 1. Experience / trajectory memory for agents

**What is known.**
- Environments: ALFWorld (`shridhar2021alfworld`, built on TextWorld `cote2018textworld`); TextCraft was introduced by
  ADaPT (`prasad2024adapt`). Note that a different 2026 benchmark is also called "TextCraft" (arXiv 2611.41328, an RTS
  game; seen only in a search listing) - the preprint should name ADaPT's TextCraft explicitly.
- **Expert trajectories in the prompt are the default ALFWorld protocol, and they are already type-matched.** ReAct
  (`yao2023react`) "randomly annotate[s] three trajectories from the training set for each task type" and builds prompts
  from permutations of 2 of them (ar5iv HTML). So "k=2 same-type expert walkthroughs" is essentially the ReAct prompt;
  what the study adds is retrieval within type and the control arms, not the use of type-matched demonstrations.
- Retrieval of whole trajectories as exemplars: Synapse (`zheng2024synapse`, Mind2Web/MiniWoB++); AdaMEM's `synapse` mode
  re-implements this for ALFWorld (`adamem2026`, `adamem2026code`; the study's harness). Step-level retrieval: RAP
  (`kagaya2024rap`), TRAD (`zhou2024trad`).
- Experience with extracted insights/rules: Reflexion (`shinn2023reflexion`), ExpeL (`zhao2024expel`), CLIN
  (`majumder2023clin`), Voyager skill library (`wang2024voyager`), Generative Agents (`park2023generative`), MemGPT
  (`packer2023memgpt`), A-MEM (`xu2025amem`), G-Memory (`zhang2025gmemory`), CFGM (`yang2025cfgm`), ExpHarness
  (`feng2026expharness`), ReasoningBank (`ouyang2026reasoningbank`), TraceRetain (`kumbam2026traceretain`).
- Effects reported on ALFWorld are large: Memp GPT-4o no memory 42.1 -> trajectories 74.3 (repo note);
  AdaMEM Qwen3-4B seen 45.2 -> 54.0 (repo note); Sarukkai et al. 73 -> 89 (abstract); TraceRetain 39/50 -> 47-49/50
  (abstract). None of these, per their abstracts or the repo's full-read notes, has a length-matched placebo arm.
- 2026 skeptical/diagnostic work: retrieval quality and memory format can make memory harmful - MATE
  (`li2026mate`: outdated action syntax in a bank collapses success; action normalisation is the main gain; checked in
  the arXiv HTML on 2026-12-13),
  Anti-Persistence (`wang2026antipersistence`), "Useful memories become faulty" (`zhang2026faulty`: raw episodes
  competitive, consolidation harmful), experience-following (`xiong2025experiencefollowing`), SeqMem-Eval
  (`dong2026seqmem`), MemDelta (`wang2026memdelta`), budget-matched web-agent study (`hajimiri2026worth`), scaffolding
  interference (`liu2026interference`).
- Surveys: `zhang2025memorysurvey` (ACM TOIS), `hu2025memoryage` (Dec 2025).

**Keys:** shridhar2021alfworld, cote2018textworld, prasad2024adapt, yao2023react, shinn2023reflexion, zhao2024expel,
wang2024voyager, zheng2024synapse, kagaya2024rap, zhou2024trad, majumder2023clin, park2023generative, packer2023memgpt,
xu2025amem, zhang2025gmemory, yang2025cfgm, feng2026expharness, ouyang2026reasoningbank, adamem2026, adamem2026code,
li2026mate, wang2026antipersistence, zhang2026faulty, xiong2025experiencefollowing, dong2026seqmem, wang2026memdelta,
hajimiri2026worth, liu2026interference, kumbam2026traceretain, ferraz2026exprag, liu2026imaginethenplan,
dutta2024adaptive, li2026hsl, zhang2025memorysurvey, hu2025memoryage.

## 2. Procedural memory, rules and manuals

**What is known.** Abstracted procedures are a mainstream design: AWM induces workflows with task-specific values
abstracted into variables (`wang2025awm`); Memp distils trajectories into step instructions and scripts
(`fang2026memp`); AutoManual builds rule manuals reaching 97.4% ALFWorld (`chen2024automanual`); ReMe
(`cao2026reme`); Dynamic Cheatsheet (`suzgun2026dynamic`); ICAL abstractions (`sarch2024ical`). Direct evidence that
*procedure rather than objects* is what transfers:
- Kohar & Krishnan (`kohar2025procedural`) build an ALFWorld benchmark of retrieving "equivalent procedures that involve
  different objects"; LLM-generated procedural abstractions transfer more reliably than embedding retrieval, which treats
  procedures as bags of words.
- Hu et al. (`hu2026experiencereuse`, ALFWorld/BabyAI): abstract procedural memories transfer more reliably than
  detailed trajectories.
- Xing et al. (`xing2026agentsreaddemos`): subgoal grouping is the active ingredient; parameter annotations add nothing
  (web tasks).
- Counter-evidence: `zhang2026faulty` and `wang2026antipersistence` find raw episodes competitive with or better than
  abstractions, so "procedure carries the gain" is not the same as "abstraction is better".

**Keys:** wang2025awm, fang2026memp, chen2024automanual, cao2026reme, suzgun2026dynamic, sarch2024ical,
kohar2025procedural, hu2026experiencereuse, xing2026agentsreaddemos, zhang2026faulty, wang2026antipersistence.

## 3. Self-generated vs expert exemplars

**What is known.** Sarukkai et al. (`sarukkai2025selfgen`, NeurIPS 2025) is the closest prior art: an agent's own
successful trajectories as retrieved in-context examples raise ALFWorld 73 -> 89% (93% with curation). Their baseline is
a fixed human-written bank, not no memory, and (repo note) there is no random-bank or placebo control. ICAL
(`sarch2024ical`) turns the agent's own imperfect trajectories into examples. ExpRAG (`ferraz2026exprag`, EMNLP 2026)
compares a "Self-Experience" index (the agent's own first attempt, success or failure) with matched expert and
strong-LLM banks: helpful on ALFWorld (with ExpRAG-LoRA), harmful on ScienceWorld (HTML). ExpeL, ReasoningBank, AdaMEM
and Memp all build banks from own successes. Gupta et al. (`gupta2025leveraging`) show demonstrations from larger models
help smaller ones. HSL (`li2026hsl`) relabels own failed trajectories, but for fine-tuning, not in context.
**Implication:** "own-success bank works" is known; an own-vs-expert comparison under a placebo-controlled, paired design
with the same retrieval key is less common but not unique (ExpRAG has matched-expert vs self arms).

**Keys:** sarukkai2025selfgen, sarch2024ical, ferraz2026exprag, zhao2024expel, ouyang2026reasoningbank, adamem2026,
fang2026memp, gupta2025leveraging, li2026hsl.

## 4. Retrieval of demonstrations

**What is known.** Similarity-based selection beats random selection for ICL (`liu2022makes`); learned retrievers do
better still (`rubin2022learning`). For agents: ExpeL Table 3 (ar5iv) - ReAct 40.0, random sampled 42.5, reasoning
similarity 48.5, task similarity 59.0 (gpt-3.5, ALFWorld). TRAD Table 1 (arXiv HTML, GPT-4) - ReAct (Random) 0.898 vs
Synapse trajectory retrieval 0.8955 vs TRAD 0.968; the paper text says only that the random baseline "randomly samples
trajectories from the memory" - the repo note says the code samples within task type, which I could not confirm from the
page. If that holds, **random same-type examples already equal task-similarity retrieval in TRAD**, which anticipates the
study's "type carries the gain" finding. Gupta et al. (`gupta2025leveraging`): selecting trajectories from similar tasks
improves agents. k: ReasoningBank and SWE-Exp find k=1 best (repo notes). Experience-following (`xiong2025experiencefollowing`)
and "From Harm to Help" (`wang2025harmtohelp`) show similar demonstrations can be copied to the agent's detriment.

**Keys:** liu2022makes, rubin2022learning, zhao2024expel, zhou2024trad, zheng2024synapse, gupta2025leveraging,
xiong2025experiencefollowing, wang2025harmtohelp, ouyang2026reasoningbank.

## 5. Controls in ICL/RAG/agent-memory evaluation: placebo, content-free, irrelevant context, filler tokens

**What is known.**
- *Content-free and label-scrambled controls in ICL.* Min et al. (`min2022rethinking`): random labels barely hurt;
  format, label space and input distribution drive ICL. Zhao et al. (`zhao2021calibrate`): content-free input ("N/A") to
  estimate and correct bias. These are the conceptual ancestors of the placebo arm.
- *Irrelevant context hurts.* `shi2023distracted` (GSM-IC); `levy2024same` (padding with irrelevant text lowers reasoning
  well below max length); `du2025context` (length alone hurts, even whitespace or masked tokens); `liu2024lost` (position
  effects); OEDD (`george2024oedd`: agents with long experiential histories and a red herring fall below chance).
- *Irrelevant context can help.* `cuconasu2024power`: random documents raised RAG accuracy by up to 35%.
- *Filler tokens.* `pfau2024dot`: filler tokens give hidden computation only with dense supervision; `goyal2024pause`:
  pause tokens help when trained in. Neither shows off-the-shelf instruction models benefit from filler, so a placebo
  helping (V3 decoder artefact) or hurting (Haiku heating) is not predicted by this line of work, but both directions
  have precedents (Cuconasu: help; Levy/Du/Shi: harm).
- **Token-matched filler controls in agent-memory evaluation already exist.** Jia & Li (`jia2026drivingmemory`, ACML 2026,
  arXiv 2610.27714, submitted 2026-10-20) evaluate experience memory for closed-loop LLM driving agents (HighwayEnv)
  against "fixed, explicitly irrelevant, non-advisory filler" matched to the memory's token footprint, with a
  four-content filler suite, ten resampled warm-up pools, McNemar tests with Holm correction and Wilson intervals. They
  find no retrieval design beats token-matched filler and that a single-pool comparison without filler would have
  shown spurious memory gains. Their related-work section states that no prior work measured agent memory against
  token-matched filler; they do not cite the AAMR repository and do not use the word "placebo".
- Adjacent length-matched controls: StateMem (`fan2026statemem`: a length- and cost-matched control attributes +15..+32
  points to structure rather than added context, conversational state tracking); `hajimiri2026worth` (token-matched
  vanilla baseline that spends the budget on extra actor steps; matches or beats AWM/ASI/ReasoningBank on WebArena);
  `yang2026taskutility` (identical filler in both arms; the authors say they ran no length-matched irrelevant-content
  placebo). ExpRAG has a mismatched expert index (easy-only bank on hard tasks: 33.88 -> 5.47 at K=1) but no
  length-matched or placebo arm (HTML).
- Search outcome on "placebo": arXiv full-text search for "placebo memory agent" returned only a trading-agent paper
  (placebo risk feedback) and MMA's "Visual Placebo Effect" (a finding, not a control); OpenAlex search found no
  agent-memory paper with a placebo arm.

**Keys:** min2022rethinking, zhao2021calibrate, shi2023distracted, levy2024same, du2025context, liu2024lost,
george2024oedd, cuconasu2024power, pfau2024dot, goyal2024pause, jia2026drivingmemory, fan2026statemem,
hajimiri2026worth, yang2026taskutility, ferraz2026exprag.

## 6. Evaluation statistics

**What is known.** Treat evals as experiments, report standard errors, use paired analysis and clustered standard errors
when items share structure (`miller2024errorbars`; clustered standard errors for questions drawn in related groups are a
recommendation in the paper body and its Appendix A, read in the arXiv HTML on 2026-12-13). CLT/Wald intervals understate
uncertainty below a few hundred items; use Bayesian or exact/score alternatives (`bowyer2025clt`). Report expected
validation performance vs budget (`dodge2019show`); seed variance and reporting practice in deep RL
(`henderson2018deep`); interval estimates, IQM and performance profiles for few-run comparisons
(`agarwal2021precipice`). **Direct consequence:** the preprint's Wald intervals on per-type subsets (tens of games) are
exactly the regime Bowyer et al. warn about; paired Wilson/Newcombe or exact McNemar intervals (as used by
`jia2026drivingmemory`) or a Bayesian paired model would pre-empt reviewer objections.

**Keys:** miller2024errorbars, bowyer2025clt, dodge2019show, henderson2018deep, agarwal2021precipice.

## 7. Authorship and credit conventions

BIG-bench (`srivastava2022bigbench`, 450 authors) operationalised a contribution-based authorship rule; its docs state
"All submitters of accepted tasks will be invited to be co-authors on this paper", and contributors of external-model
results were likewise invited (`bigbench2021docs`). CRediT (`brand2015beyond`; formalised as ANSI/NISO Z39.104-2022,
14 roles, `niso2022credit`) is the standard for recording contributions. For a study with an autonomous lab pipeline and
community re-analyses, a CRediT statement plus an explicit rule for community contributors (BIG-bench style) is the
established precedent; AI systems cannot hold CRediT roles under most publisher policies (not verified here; check the
target venue's policy).

**Keys:** srivastava2022bigbench, bigbench2021docs, brand2015beyond, niso2022credit.

---

## Novelty assessment

**Already known (cite; do not claim as new).**
1. Retrieved expert/own trajectories raise ALFWorld success substantially for many models (`zheng2024synapse`,
   `zhao2024expel`, `fang2026memp`, `adamem2026`, `sarukkai2025selfgen`, `kumbam2026traceretain`). The +0.13..+0.17 over
   placebo is a smaller, better-controlled estimate of a known effect, not a discovery of the effect.
2. Same-type demonstrations are the standard ALFWorld prompt (`yao2023react`); task-similarity retrieval beats random
   (`zhao2024expel`) and (if within-type) random same-type equals retrieval (`zhou2024trad`). "Type carries the gain" is
   therefore strongly anticipated.
3. Procedures transfer across objects; abstract procedures transfer better than object-specific detail
   (`kohar2025procedural`, `hu2026experiencereuse`, `wang2025awm`, `xing2026agentsreaddemos`).
4. Own successful trajectories work as exemplars (`sarukkai2025selfgen`, `ferraz2026exprag`, `zhao2024expel`).
5. Added context changes behaviour in both directions: irrelevant text can hurt (`shi2023distracted`, `levy2024same`,
   `du2025context`, `george2024oedd`) or help (`cuconasu2024power`). A non-neutral placebo is expected, not surprising.
6. **Token-matched irrelevant-filler controls for agent experience memory were published before this preprint**
   (`jia2026drivingmemory`, ACML 2026, Oct 2026), with the same headline lesson (memory-vs-no-memory overstates memory).
   Length-matched controls also appear in `fan2026statemem` and budget-matched baselines in `hajimiri2026worth`.
   The study must not claim to be the first to use a token-matched control arm for agent memory. Whether the AAMR
   repository's public placebo result predates 2610.27714 is a priority question the authors can document from their
   own commit history, but the paper should cite Jia & Li regardless.

**Plausibly new (state carefully, with scope).**
1. A token-matched placebo arm *in the same wrapper as the memory* for retrieved-trajectory memory in ALFWorld and
   TextCraft, across two model families (local 4B and an API model). I found no ALFWorld/TextCraft paper with such an arm.
2. The factorial content decomposition `type_only` (same type, no shared objects) vs `entity_only` (other type, shared
   objects) vs length-matched wrong-type walkthroughs, each against placebo. Existing work varies abstraction or
   retrieval key; I found no paper that crosses type and entity overlap with length matching in ALFWorld.
3. Documentation that the placebo itself is non-neutral and task-type dependent (e.g. harming heating tasks for Haiku),
   and that a decoder artefact (empty first-token replies) made a placebo *help* a 4B model - a concrete warning about
   placebo design that `jia2026drivingmemory` does not report (their filler is described as neutral, with a content suite).
4. Paired per-game analysis with floor-plan clustering, sequential looks, pre-registration with public errata, and an
   own-vs-expert bank comparison inside the same placebo-controlled design - methodological rigour unusual in this
   literature, though each element has precedent in evaluation-statistics work.

**Would be overclaiming.**
- "First placebo-controlled / token-matched evaluation of agent memory" (contradicted by `jia2026drivingmemory`; partly
  by `fan2026statemem`, `hajimiri2026worth`).
- "Memory gains in prior work are largely artefacts": the study shows a placebo can move success by ~13 points in one
  configuration and ~0 after a decoding fix; it does not re-run prior papers' setups. Say "memory-vs-no-memory can
  overstate the effect" with the specific evidence.
- "Procedure, not entities, drives memory benefits" as a general law: shown for two text environments with templated
  goals, one retrieval key (Jaccard on goal text), k=2, and two models; prior work already points the same way.
- "Own-experience banks are as good as expert banks" beyond the tested environments and bank sizes; ExpRAG finds the
  sign flips between ALFWorld and ScienceWorld.
- Any claim that the placebo is a neutral baseline; the study's own data say it is not, so memory-minus-placebo is an
  estimate relative to *a* control, and should be reported alongside memory-minus-none.
- Precision claims from Wald/CLT intervals on small per-type subsets (`bowyer2025clt`).

---

## Source table

Status: VERIFIED = bibliographic details read on the URL given. NOT FOUND = could not be located. NOT CHECKED = present in
repo notes but not verified this session. "(listing)" = seen only in a search-result listing.

| # | Source | Key | Status | URL read |
|---|---|---|---|---|
| 1 | Shridhar et al. 2021, ALFWorld, ICLR | shridhar2021alfworld | VERIFIED | https://arxiv.org/abs/2010.03768 |
| 2 | Côté et al. 2018, TextWorld, CGW@IJCAI | cote2018textworld | VERIFIED | https://arxiv.org/abs/1806.11532 |
| 3 | Yao et al. 2023, ReAct, ICLR | yao2023react | VERIFIED | https://arxiv.org/abs/2210.03629 ; https://ar5iv.labs.arxiv.org/html/2210.03629 |
| 4 | Prasad et al. 2024, ADaPT (TextCraft), Findings NAACL | prasad2024adapt | VERIFIED | https://arxiv.org/abs/2311.05772 |
| 5 | Shinn et al. 2023, Reflexion (venue not shown) | shinn2023reflexion | VERIFIED (arXiv) | https://arxiv.org/abs/2303.11366 |
| 6 | Zhao et al. 2024, ExpeL, AAAI-24 | zhao2024expel | VERIFIED | https://arxiv.org/abs/2308.10144 ; https://ar5iv.labs.arxiv.org/html/2308.10144 |
| 7 | Wang et al. 2023/2024, Voyager, TMLR | wang2024voyager | VERIFIED | https://arxiv.org/abs/2305.16291 ; OpenAlex |
| 8 | Wang et al. 2024/2025, Agent Workflow Memory, ICML 2025 | wang2025awm | VERIFIED | https://arxiv.org/abs/2409.07429 ; OpenAlex (PMLR v267) |
| 9 | Zheng et al. 2024, Synapse, ICLR | zheng2024synapse | VERIFIED | https://arxiv.org/abs/2306.07863 |
| 10 | Kagaya et al. 2024, RAP | kagaya2024rap | VERIFIED (arXiv) | https://arxiv.org/abs/2402.03610 |
| 11 | Zhou et al. 2024, TRAD, SIGIR | zhou2024trad | VERIFIED | https://arxiv.org/abs/2403.06221 ; https://arxiv.org/html/2403.06221 ; OpenAlex |
| 12 | Chen et al. 2024, AutoManual, NeurIPS | chen2024automanual | VERIFIED | https://arxiv.org/abs/2405.16247 |
| 13 | Majumder et al. 2023, CLIN | majumder2023clin | VERIFIED (arXiv) | https://arxiv.org/abs/2310.10134 |
| 14 | Sarch et al. 2024, ICAL, NeurIPS | sarch2024ical | VERIFIED | https://arxiv.org/abs/2406.14596 ; OpenAlex |
| 15 | Sarukkai et al. 2025, Self-Generated ICE, NeurIPS | sarukkai2025selfgen | VERIFIED | https://arxiv.org/abs/2505.00234 ; NeurIPS proceedings page |
| 16 | Ouyang et al. 2025/2026, ReasoningBank, ICLR 2026 | ouyang2026reasoningbank | VERIFIED | https://arxiv.org/abs/2509.25140 |
| 17 | Fang et al. 2025/2026, Memp, Findings ACL 2026 | fang2026memp | VERIFIED | https://arxiv.org/abs/2508.06433 |
| 18 | Suzgun et al. 2025/2026, Dynamic Cheatsheet, EACL 2026 | suzgun2026dynamic | VERIFIED | https://arxiv.org/abs/2504.07952 ; OpenAlex |
| 19 | Park et al. 2023, Generative Agents, UIST | park2023generative | VERIFIED | https://arxiv.org/abs/2304.03442 ; OpenAlex |
| 20 | Packer et al. 2023, MemGPT | packer2023memgpt | VERIFIED (arXiv) | https://arxiv.org/abs/2310.08560 |
| 21 | Xu et al. 2025, A-MEM, NeurIPS | xu2025amem | VERIFIED | https://arxiv.org/abs/2502.12110 |
| 22 | Zhang et al. 2024/2025, memory survey, ACM TOIS | zhang2025memorysurvey | VERIFIED | https://arxiv.org/abs/2404.13501 ; OpenAlex |
| 23 | Hu et al. 2025, Memory in the Age of AI Agents (survey) | hu2025memoryage | VERIFIED | https://arxiv.org/abs/2512.13564 |
| 24 | Min et al. 2022, Rethinking demonstrations, EMNLP | min2022rethinking | VERIFIED | https://arxiv.org/abs/2202.12837 |
| 25 | Zhao et al. 2021, Calibrate Before Use, ICML | zhao2021calibrate | VERIFIED | https://arxiv.org/abs/2102.09690 |
| 26 | Liu et al. 2022, Good in-context examples, DeeLIO | liu2022makes | VERIFIED | https://arxiv.org/abs/2101.06804 ; OpenAlex |
| 27 | Rubin et al. 2022, Learning to retrieve prompts, NAACL | rubin2022learning | VERIFIED | https://arxiv.org/abs/2112.08633 |
| 28 | Shi et al. 2023, Distracted by irrelevant context, ICML | shi2023distracted | VERIFIED | https://arxiv.org/abs/2302.00093 |
| 29 | Liu et al. 2024, Lost in the Middle, TACL | liu2024lost | VERIFIED | https://arxiv.org/abs/2307.03172 ; OpenAlex |
| 30 | Cuconasu et al. 2024, Power of Noise, SIGIR | cuconasu2024power | VERIFIED | https://arxiv.org/abs/2401.14887 |
| 31 | Goyal et al. 2024, Pause tokens, ICLR | goyal2024pause | VERIFIED | https://arxiv.org/abs/2310.02226 |
| 32 | Pfau et al. 2024, Dot by Dot | pfau2024dot | VERIFIED (arXiv; venue not verified) | https://arxiv.org/abs/2404.15758 |
| 33 | Miller 2024, Error bars | miller2024errorbars | VERIFIED | https://arxiv.org/abs/2411.00640 |
| 34 | Bowyer et al. 2025, CLT position, ICML | bowyer2025clt | VERIFIED | https://arxiv.org/abs/2503.01747 |
| 35 | Dodge et al. 2019, Show Your Work, EMNLP | dodge2019show | VERIFIED | https://arxiv.org/abs/1909.03004 ; OpenAlex |
| 36 | Henderson et al. 2018, Deep RL that matters, AAAI | henderson2018deep | VERIFIED | https://arxiv.org/abs/1709.06560 |
| 37 | Agarwal et al. 2021, Statistical precipice, NeurIPS | agarwal2021precipice | VERIFIED | https://arxiv.org/abs/2108.13264 |
| 38 | Srivastava et al., BIG-bench, TMLR (year shown as May 2022 on arXiv) | srivastava2022bigbench | VERIFIED | https://arxiv.org/abs/2206.04615 |
| 39 | BIG-bench authorship rule (docs) | bigbench2021docs | VERIFIED | https://raw.githubusercontent.com/google/BIG-bench/main/docs/doc.md |
| 40 | Brand et al. 2015, Learned Publishing | brand2015beyond | VERIFIED | https://api.openalex.org/works/doi:10.1087/20150211 |
| 41 | ANSI/NISO Z39.104-2022 CRediT | niso2022credit | VERIFIED | https://www.niso.org/publications/z39104-2022-credit |
| 42 | Levy et al. 2024, Same Task More Tokens, ACL | levy2024same | VERIFIED | https://arxiv.org/abs/2402.14848 |
| 43 | Du et al. 2025, Context length alone hurts, Findings EMNLP | du2025context | VERIFIED | https://arxiv.org/abs/2510.05381 |
| 44 | Palmeira Ferraz et al. 2026, ExpRAG, EMNLP 2026 | ferraz2026exprag | VERIFIED | https://arxiv.org/abs/2603.18272 ; https://arxiv.org/html/2603.18272v2 |
| 45 | Zhang et al. 2026, AdaMEM, ICML 2026 | adamem2026 | VERIFIED | https://arxiv.org/abs/2606.05684 |
| 46 | AdaMEM code (Apache-2.0; `synapse` mode) | adamem2026code | VERIFIED | https://github.com/yunx-z/AdaMEM |
| 47 | Li et al. 2026, MATE | li2026mate | VERIFIED | https://arxiv.org/abs/2609.35808 |
| 48 | Wang et al. 2026, Anti-Persistence | wang2026antipersistence | VERIFIED | https://arxiv.org/abs/2610.27406 |
| 49 | Hu et al. 2026, Experience reuse (abstraction transfers) | hu2026experiencereuse | VERIFIED | https://arxiv.org/abs/2604.27003 |
| 50 | Dong et al. 2026, Is One Score Enough? (SeqMem-Eval) | dong2026seqmem | VERIFIED (repo title differs) | https://arxiv.org/abs/2605.15384 |
| 51 | Xing et al. 2026, How should agents read demonstrations, DL4C@ICML | xing2026agentsreaddemos | VERIFIED | https://arxiv.org/abs/2606.20978 |
| 52 | Zhang et al. 2026, Useful memories become faulty | zhang2026faulty | VERIFIED | https://arxiv.org/abs/2605.12978 |
| 53 | Xiong et al. 2025, Experience-following | xiong2025experiencefollowing | VERIFIED | https://arxiv.org/abs/2505.16067 |
| 54 | Wang et al. 2025, From Harm to Help (repo calls it "semantic misguidance") | wang2025harmtohelp | VERIFIED (repo title wrong) | https://arxiv.org/abs/2509.23196 |
| 55 | Feng et al. 2026, ExpHarness | feng2026expharness | VERIFIED | https://arxiv.org/abs/2605.30712 |
| 56 | Yang et al. 2025, CFGM, EMNLP | yang2025cfgm | VERIFIED | https://arxiv.org/abs/2508.15305 |
| 57 | Liu et al. 2026, Imagine-then-Plan, EMNLP 2026 | liu2026imaginethenplan | VERIFIED | https://arxiv.org/abs/2601.08955 |
| 58 | Jia & Li 2026, driving agents with token-matched fillers, ACML | jia2026drivingmemory | VERIFIED | https://arxiv.org/abs/2610.27714 ; https://arxiv.org/html/2610.27714 |
| 59 | Wang 2026, MemDelta | wang2026memdelta | VERIFIED | https://arxiv.org/abs/2606.29914 |
| 60 | Yang et al. 2026, Task-conditioned memory utility | yang2026taskutility | VERIFIED | https://arxiv.org/abs/2611.03930 |
| 61 | Hajimiri et al. 2026, Worth their tokens?, EMNLP 2026 | hajimiri2026worth | VERIFIED | https://arxiv.org/abs/2606.15017 |
| 62 | Fan et al. 2026, StateMem (length/cost-matched control) | fan2026statemem | VERIFIED | https://arxiv.org/abs/2608.19652 |
| 63 | Kohar & Krishnan 2025, Procedural memory retrieval benchmark | kohar2025procedural | VERIFIED | https://arxiv.org/abs/2511.21730 |
| 64 | Zhang et al. 2025, G-Memory | zhang2025gmemory | VERIFIED | https://arxiv.org/abs/2506.07398 |
| 65 | Gupta et al. 2025, Leveraging ICL for LM agents | gupta2025leveraging | VERIFIED | https://arxiv.org/abs/2506.13109 |
| 66 | Zhang et al. 2026, Revisiting LLMs as context engineers | zhang2026contextengineers | VERIFIED (low relevance) | https://arxiv.org/abs/2611.30494 |
| 67 | George et al. 2024, OEDD, Findings EMNLP | george2024oedd | VERIFIED | https://arxiv.org/abs/2411.12828 |
| 68 | Li et al. 2026, HSL (hindsight relabeling), ICLR 2026 | li2026hsl | VERIFIED | https://arxiv.org/abs/2607.04235 |
| 69 | Dutta & Hsiao 2024, Adaptive-planning | dutta2024adaptive | VERIFIED | https://arxiv.org/abs/2408.06458 |
| 70 | Cao et al. 2025/2026, ReMe, Findings ACL 2026 | cao2026reme | VERIFIED | https://arxiv.org/abs/2512.10696 |
| 71 | Liu 2026, Cross-component interference | liu2026interference | VERIFIED | https://arxiv.org/abs/2605.05716 |
| 72 | Kumbam 2026, TraceRetain, ICML 2026 | kumbam2026traceretain | VERIFIED | https://arxiv.org/abs/2606.29178 |
| 73 | Rada, Lisý et al. 2026, Experience memory for sequential decision-making (games), IJCAI-26 workshop | - | PARTIAL (3 of 5 authors not captured; no BibTeX; low relevance) | https://arxiv.org/abs/2608.03420 |
| 74 | Kim & Koch 2026, How much conversation history (token-matched recency) | - | (listing) only | arXiv search listing, id 2611.09662 |
| 75 | EffectMem (EMNLP 2026 Findings) | - | NOT CHECKED (no id in repo) | - |
| 76 | SWE-ContextBench 2602.08316; SWE-Exp 2507.23361; HiPlan 2508.19076; CTIM-Rover 2505.23422; R2A 2022 | - | NOT CHECKED (repo notes only; off-topic for ALFWorld controls) | - |

NOT FOUND: none of the requested items. Caveats instead: Reflexion's venue (NeurIPS 2023) and Pfau et al.'s venue were
not verifiable from the pages read; BIG-bench's TMLR year is shown as May 2022 on arXiv; RAP, CLIN, MemGPT, G-Memory
show no venue.

Corrections to the repo's `docs/research-map/corpus.json`: `semantic-misguidance-2025` (2509.23196) has the title
"From Harm to Help: Turning Reasoning In-Context Demos into Assets for Reasoning LMs"; `seqmem-eval-2026` (2605.15384)
is titled "Is One Score Enough? Rethinking the Evaluation of Sequentially Evolving LLM Memory"; TRAD's random baseline
is described in the paper only as sampling "from the memory" (the within-type claim rests on the repo's code check).

Note on search hits that are not independent: GitHub forks of the study's own repository (e.g. users 2018cx,
Paramesh-Aennam, doge-th) surfaced in web search; they are copies of this project, not prior art.

## Searches run (all 2026-12-09)
1. Web (extended): "LLM agent memory evaluation placebo control length-matched filler text baseline" -> 2610.27714, 2611.03930, 2606.29914.
2. Web (extended): "ALFWorld retrieved trajectories ablation task type versus objects ..." -> 2511.21730, 2505.00234.
3. Web: "survey memory LLM agents 2025 arXiv" -> 2512.13564 (+ 2504.15965, 2505.00675, 2602.06052, 2603.07670 listed, not verified).
4. Web (extended): "TextCraft LLM agent experience memory retrieved trajectories" -> no TextCraft memory paper found; 2603.18272.
5. Web (extended): "agent's own successful trajectories versus expert demonstrations ..." -> 2505.00234, 2603.18272.
6. Web (extended): "irrelevant or random memory injected into prompt ... ALFWorld WebShop" -> 2606.29178, 2605.12978 (+2607.17621, 2607.28272 not verified).
7. arXiv search "placebo memory agent" -> no placebo-arm agent-memory paper.
8. arXiv search "\"token-matched\" memory" -> 2610.27714, 2606.15017, 2611.09662.
9. arXiv search "length-matched control in-context agent memory" -> 2608.19652.
10. Web (extended): "which part of retrieved demonstrations helps ... procedure vs objects" -> 2511.21730, 2606.20978.
11. Web (extended): "sham OR placebo prompt control in-context learning ..." -> no agent-memory placebo; ICL length-matched controls in other settings (2610.12942, 2608.18379, not verified).
12. OpenAlex search "placebo control memory language model agent" (2024+) -> nothing relevant.
13. Web: "irrelevant context added to LLM agent prompt ... text game" -> 2411.12828.

## Supplement to the 9 December review (13 December 2026)

The four additional entries bring the bibliography to 83. These sources motivate future controls.
None contributes observations to the pooled estimates.

| BibTeX key | Source checked | Relevance to the appendix |
|---|---|---|
| wang2026metadecomp | [MetaDecomp](https://arxiv.org/abs/2611.33822) | Revise a plan after feedback. |
| kim2026bmem | [B-MEM](https://arxiv.org/abs/2612.16400) | Check skill applicability against inferred state. |
| zhou2026spem | [SPEM](https://arxiv.org/abs/2610.26995) | Account for tokens and runtime of composed skills. |
| teodorowski2026stale | [Tested, Empty, Built Anyway](https://doi.org/10.5281/zenodo.25143782) | Separate observations, acknowledgements and subsequent actions. This preprint covers a single synthetic task family. |

## Supplement of 19 December 2026

Added after a wider search (OpenAlex, arXiv, citations in both directions). The bibliography now has 87 entries.

| BibTeX key | Source checked | Use in section 2 |
|---|---|---|
| liang2026upliftmem | [UpliftMem](https://arxiv.org/abs/2609.36805), method and tables | On `valid_unseen` an agent without memory scored above BM25 retrieval with Qwen3-8B. |
| yuan2026rpms | [RPMS](https://arxiv.org/abs/2603.17831), full text | Hand-written rules above episodic memory, where every arm already had a demonstration. |
| yang2026signalnoise | [Signal or Noise?](https://arxiv.org/abs/2608.23067), method and tables | An equally long irrelevant skill caused most of the loss in two of four models. |
| wang2022scienceworld | [ScienceWorld](https://arxiv.org/abs/2203.07540), abstract page | The environment of the run in section 5. |

Two sources already cited are now quoted with numbers: SkillRSI (placebo, a trajectory cut to the budget of a procedure, a
random trajectory of the same type next to the procedure) and Gupta et al. (a random trajectory on AppWorld).
No sentence says that a comparison of this paper is the first of its kind.

## Second supplement of 19 December 2026: citations sentence by sentence

Every claim about method, control, result and novelty was compared with published work. OpenAlex search without a key had
used up its daily limit, so the search ran on a local OpenAlex corpus of 13,961 works, the arXiv API and a web search; each
new entry was then looked up in OpenAlex by DOI or on its arXiv page. The bibliography now has 114 entries.

| BibTeX key | Source checked | Use |
|---|---|---|
| he2026memorytax (already cited) | [Memory Tax](https://arxiv.org/abs/2610.34073), Table 16 and Appendix C.6.1 | Contradicts our cost per win (section 5). |
| sarukkai2025distillation | [Inference-Time Distillation](https://arxiv.org/abs/2512.02543), Table 4, Appendix C.3.4 | Agrees with our cost per win; counts the demonstrations separately. |
| wang2026evomembench | [EvoMemBench](https://arxiv.org/abs/2605.18421), Tables 6, 10 | 13 of 13 memory methods use more tokens per ALFWorld game than no memory, BM25 2.5 times as many (93.1 against 37.2 thousand). The building cost cannot explain the BM25 result. Per win we get 55.1 thousand without memory and 52.5 (MemEvolve) to 138.0 with it, 12 of 13 above 55.1: success by type from Table 6, weighted by 19/46/37/28/25/45 games, sizes inferred from the percentages; they reproduce every weighted token average of Table 10. |
| zhu2026uce | [UCE](https://arxiv.org/abs/2606.02304), section 4, Tables 2, 3, Appendices E, G | With stored procedures only, 97.0% (best cycle chosen by result); ExpeL with retrieved trajectories 85.1%; the agent's prompt already had few-shot examples. Speaks against a general "rules do not help". |
| narashiman2026workflows | [From Trajectories to Workflows](https://doi.org/10.18653/2026.realm-1.78), Table 1 | Workflows about as good as trajectory-level memory, with fewer memory tokens. |
| lei2026skillevolbench | [SkillEvolBench](https://arxiv.org/abs/2605.24117), abstract, introduction | Raw trajectories often used better than skills distilled from them. |
| allard2026erl | [ERL](https://arxiv.org/abs/2603.24639), results | On Gaia2 heuristics helped and raw trajectories did not, also at equal length. |
| zhang2026faulty, wang2026antipersistence, zhao2024expel (already cited) | [Table 21](https://arxiv.org/abs/2605.12978), [Table 1](https://arxiv.org/abs/2610.27406), [Table 2](https://arxiv.org/abs/2308.10144) | Now quoted with numbers: trajectories against lessons, choosing the form per task, the lead after repeated attempts. |
| zhao2026faithful | [Faithful Self-Evolvers](https://arxiv.org/abs/2601.22436), Appendix D.5 | Multi-agent system: irrelevant reference trajectories hurt; filler in place of insights hardly matters. |
| chen2026compliance | [Compliance Trap](https://arxiv.org/abs/2607.10608), introduction, Tables 1-3 | Agents adopt conflicting memory. |
| dong2026memarbiter | [MemArbiter](https://arxiv.org/abs/2608.02113), Table 3 | The lead of a memory of the current game grows with the step limit. |
| sclar2024quantifying, atil2024nondeterminism, zhu2025abc | arXiv abstracts | Prompt format, variance between runs, flaws of benchmark tasks. |
| lu2024aiscientist, schmidgall2025agentlaboratory, vanmiltenburg2021preregistering | abstracts | Research run by language models; preregistration. |
| kwon2023vllm, yang2025qwen3 | abstracts | Tools and model. No report for Qwen3.5 was found; the text gives its revision. |
| newcombe1998improved, mcnemar1947note, efron1979bootstrap, owen2012bootstrapping, dunn1961multiple, holm1979simple, obrien1979multiple, cochran1954combination, bassler2010stopping, lakens2017equivalence | OpenAlex records | Statistical methods used but not cited before. |

**The estimate in section 5.** Memory Tax, Table 16, ALFWorld, Qwen3.5-4B: 75.9 thousand tokens per task and 52.2% without memory,
234.8 thousand and 73.1% with naive RAG, so 75.9/0.522 = 145 and 234.8/0.731 = 321 thousand per win. The table includes the cost of
building the library, spread over the test tasks (300 experience tasks, 134 test tasks), and does not split it off. If building means playing the
experience tasks once without memory, it is 300/134 x 75.9 = 170 thousand per task; the rest, 64.9 thousand, gives 64.9/0.731 = 89
thousand per win. The size of the other numbers is compatible with the assumption: the rest per step is then 0.9 to 2.0 times the no-memory cost per step in the five
benchmarks of the table where it can be computed (ALFWorld 1.2, WebShop 1.6, AppWorld 1.1, tau2-Bench 0.9, BigCodeBench 2.0),
against 1.4 to 8.7 times with the building cost left in. Two cases fit less well: in tau2-Bench a step would be cheaper than without memory although two
trajectories are shown, so the estimate may be too high there, and in Mind2Web, where the number of steps is fixed, the ratio is about 2.2. The authors do not say this, so the text calls it our estimate.

Softened on the same day: the filler result of Jia & Li holds for the strongest of several fillers, not for every filler; the set in SkillRSI also holds
statistics; "our design adds" became "our design combines"; the section on rules says that the result is about our cards.

## Third supplement, 20 December 2026: the search repeated in OpenAlex

The search of the second supplement was repeated with full access to OpenAlex: 38 queries on the claims of sections 1 to 7, five
sweeps (all works since June 2026 that name ALFWorld; placebo, length-matched and token-matched controls with language models), and the
works that cite 25 of the closest papers. Seven papers were read in the parts used here and added; 18 entries that the text never cited were removed
(they stay described above). The bibliography now has 103 entries, all cited.

| BibTeX key | Source checked | Use |
|---|---|---|
| schwalb2026controlled | [Controlled Evaluation](https://arxiv.org/abs/2612.21549), Table I, section VII-A | `valid_unseen`, Qwen3-14B: 11.4% without memory, 50.5% with notes, 33.8% when the ranked places are removed; a procedural memory reached 21.9%. Agrees with C29; memory helps in new rooms there. |
| lu2026experiencereader | [ExperienceReaderBench](https://arxiv.org/abs/2612.16090), results | Stated rule 78.9%, past cases 34.6% (GPT-5.2, the largest gap of nine models; three models do about as well with cases). Speaks against a general "examples beat rules". |
| huang2026skills | [LLM-Generated Skills](https://arxiv.org/abs/2607.07504), section 4.3 | Skill, irrelevant text of the same length and no skill alike. |
| iscan2026scaffold | [Scaffold, Not Vocabulary?](https://arxiv.org/abs/2606.06454), abstract | Pre-registered, with a length-matched placebo. |
| dwivedi2026ideagap | [The Idea Gap](https://arxiv.org/abs/2612.08999), results on 146 levels | Same-length text recovered about 38% of the gain (91 against 81 levels, p 0.12; with the idea 107). |
| vaccaro2026preregistration | [Preregistration for Experiments with AI Agents](https://arxiv.org/abs/2606.11217) | Preregistration proposed for agents. |
| lee2026wikitrace | [WikiTrace](https://arxiv.org/abs/2611.14320), section 3.2 | 52% of the failures on tasks solved without memory were traced to an entry the agent followed (judged by a model). |

No work was found that makes a sentence of the text about what is new wrong; the text claims no first. Length-matched placebos are by now common, which the text says.
