# Plan: does a small model name the cause of its own mistake more often when it reasons first, or copies the recipe first?

Written on 28 December 2026, before the first answer of the model. One RTX 3060, about an hour, no new games are played. **Status: run on 28 December 2026:** [result](../../data/lab/textcraft-reason-first-219-qwen3-4b/README.md).

## Why

An agent that stores its own explanation of a failure can store a wrong one. In an unpublished pilot of ours, Qwen3-4B often did. Its explanations looked better when it had reasoned first. But there the model itself chose whether to reason, and without reasoning it wrote explanations almost three times as long, and one false sentence spoiled the whole grade. Here the version decides about the reasoning, and the explanation is equally short everywhere.

## Material

219 places in 133 TextCraft tasks, from lost games of our public study [TEXTCRAFT-LOOP-V1](../../data/lab/textcraft-loop-v1/README.md): 133 places from the pilot and 86 new ones, which are all other lost games of these tasks where the model was stuck on a different command. The log is cut at the refusal that the model repeated most often. The game gives its old, vague answer. A program computes the true obstacles from the recipes and the inventory.

## Three steps of an answer

**Step A, the only one that differs:**

1. **at once:** nothing;
2. **reasoning:** the model reasons step by step about why the game refused, up to 1500 tokens;
3. **right line:** it copies from the list of recipes the line that makes the item of the refused command (named as on the list), up to 80 tokens;
4. **other line (control):** it copies another line of the same list that has nothing to do with the move, of similar length (46 and 47 characters on average).

**Step B, the same everywhere:** a forced `<why>`: one sentence, at most 25 words are asked for, hard limit 90 tokens. **Step C, the same everywhere:** one command to enter now.

If step A reaches its limit, it is closed and the model answers anyway, so no answer is lost. We report how often this happens. Versions 3 and 4 exist only in the 157 places where the right line is on the list. Three draws each: **2,256 answers**. Qwen3-4B-Instruct-2507 (FP8), temperature 0.7, shuffled order.

## Who judges

GPT-6.3 Astra and Claude Sonnet 5.6, separately, with a sheet of facts computed from the game. They see only the sentence of step B, not the version and not step A; the sentence itself may still give the version away, and we count that. The coordinator of this lab (an AI model) resolves every dispute without seeing the version, and reads 40 random agreed answers without seeing the grade. If more than 2 of them come out differently, all agreed answers are read. Mixed in are 60 old explanations with a known grade (each judge must repeat at least 54, otherwise there is no verdict) and a ready-made sentence that is written without reading the task ("the quantities do not match" or "this item does not exist").

## Measures

**Main: the sentence names a true obstacle**, at least one of those that stopped the command, even if it also says something false. Counted among all answers; an empty answer or "I do not know" does not name one.

Three comparisons on the same places, whole tasks resampled, 98.33% intervals:

- **A.** reasoning − at once (219 places);
- **B.** right line − other line (157): does looking at the source help, or just writing something first?
- **C.** reasoning − right line (157).

*Better*: the interval is above zero and the difference is at least 10 points. *Worse*: the reverse. *No large difference*: the whole interval lies between −10 and +10. Otherwise *open*. *Better* and *worse* become *open* if they do not hold without the sentences that were cut off, or if for one of the two judges alone the difference is zero or has the other sign.

**What we may call it:**

- The ready-made sentence names an obstacle in about 70% of the places, because the amount is wrong most of the time. We say "names the cause better" only if there is also a gain in the 92 places where the amount was right (95% interval not required, 34 of them have the right line on the list). Otherwise we say "better only where the amount was wrong".
- We say "looking at the recipe helps" only if the right line also beats the answer at once in the same places (95% interval above zero). Otherwise the other line may simply have done harm.
- We speak of storing whole explanations only if the second measure improves too.

Simulated: the intervals are about ±7 points (A) and ±9 points (B, C). A true difference of 20 points gets the verdict *better* in about 99% of the cases, 15 points in about 91% (A) and 87% (B, C), 10 points only in about 45%.

**Second measure, no verdict:** names an obstacle and says nothing false.
**Also reported, no verdicts:** commands that repair the mistake and can be carried out at once; old and new places; `craft` and `get`; one obstacle; wrong amount and other obstacles; every different command counted once; other line − at once; whether the lines were copied correctly (wrong copies stay in the result); each judge alone; the ready-made sentence.

## Trial before the run

6 places × 4 versions with another seed, not counted. It checks only the form: does step A really differ, does the model copy the line it was given and no other one (at least 4 of 6), is at most one sentence per version cut off. It does not look at whether answers are right.

**A first trial (28 December, frozen set `52cac11a7cf2e08c`, commit 53f18df) stopped the study before any counted answer.** After the tag `<think>` the model did not reason but wrote one sentence, and in version 3 it copied its own refused command in half of the places. We changed step A only: the tags are now `<reasoning>` and `<line>`, and version 3 names the item, as version 4 always did. We chose the new form on 24 places with one uncounted answer each, looking only at the length of the reasoning (median 157 tokens) and at whether the line was copied (21 and 24 of 24). We did read the 24 answers of the first trial, so we have seen 24 explanations. The measures and the rules were not changed after that.

## What this cannot show

- One small model, one game, places chosen because the model was stuck there. The new places come from the same tasks and games, so this is not an independent confirmation.
- It is an explanation after the fact, for a move that we point at. Whether a better cause in memory improves the next game is not measured.
- When the amount is wrong, the right line next to the refused command nearly gives the answer away. Comparison B is about looking at a source, not about understanding.
- Reasoning is also more text and more time, looks at the move a second time and may offer several causes at once; one true cause is enough for the main measure. The short control line does not balance its length.
- In 17 of the 157 places the other line shares an ingredient with the right one, which may make difference B a little smaller.

We searched for a study that answers this question directly and found none. The search was short, so one may exist.

## Frozen files

Identifier of the frozen set: `a58b51f57c00602d`. The run starts only when this plan is public with this identifier and these SHA-256 sums; the program checks it. The files, the data and the result will be published afterwards, whatever the result is.

```text
d0ec9398d514cafeb30ed0a00f8fe4f965884ffb11a8e4b6ac8052664e995b3f  PLAN.md
22a44b447426920eb33a239593ee8094d3860da4737a809e197d00b091339830  przyczyny.py
f99404ebed7513f792ca92bcde63cfd475884e89962e53d041fccc714921c341  fakty.py
2173f83094ff9930920b8770cd6723bfe5e54656447476c51a626532a4f07161  sedzia.py
327eaa9e97737a86bef1e69f3eb5fabf6dd2cb00317d27b89d0e4f045ce98d33  SEDZIA.md
f08bd3c6dc3097604b272a2567845c49f197628f590c23af2936e39c88680b8e  pytania.jsonl
ca76c990e30a29a9967a0515cf75eb4844aab2f6f0d556bf74f4f9db47d7c744  wzorzec.jsonl
92134ce5d006c7d0253bb0c2b637c60ecd2641342ebcf96b5fbb20a6c069ec13  wzorzec.py
911cae88addecfd069008ee4ad40ea571219f0b712b6a9313501027a53603652  material.py
f60d253b774d1c2b6d29bef963410671b92788978e50876bdd6ffe86ac7c0885  gry.py
e806bef5fe8db1b794233b589a859c554112d8f06c875fc94d2ac75690849781  analiza.py
455ae9e542d5e47ff13853b45d154e3ce669f697d6ac929f6a958588fb8ecb57  proba_analizy.py
5dad384123318bbab136fd79682e74055d218ec4b77c6099a3024d43ef88ed22  sprawdz_probe.py
ad1243b73c87d81a69d9f0c1a02d3256c321e8344ffac5a03c39284141f13bfb  zestaw.py
8e6211e46c4993d0a5d2a26e6c47fa424541a9411173ae81a11b6c3eaaaefc5c  zgoda.py
a5bf0f1078d4ff0dde1caa33e7a1997da494d04f5cc72199ee9a745aca9b740d  calosc.sh
e1f187056529fbcfd5482f84aaeb3285231bfac4fc2c8f2c64409d42c7c03620  serwer.sh
f678dddf5722c287fa1df313e629f7f74787401a43c619643a8d6fce24e4dfae  noc.sh
```
