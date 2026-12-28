# Does a small model name the cause of its mistake more often when it reasons first, or copies the recipe first?

Run on 28 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: TextCraft. No new games were played: the model explains refused commands from lost games.
The [plan](../../../tools/textcraft_syntax/REASON_FIRST_PLAN.md) was public before the first counted answer.

An agent that stores its own explanation of a failure can store a wrong one. We took 219 places in lost games where the model repeated a command that the game refuses, and asked it why the game refused. Before the answer it did one of four things: nothing, reason step by step, copy the right recipe from the list, or copy an unrelated recipe.

**Short answer.** Asked at once, the model named a true cause in **24.7%** of its answers. When it reasoned first, in **39.3%**: **+14.6 points** [9.6, 20.0]. When it first copied the right recipe, in **59.9%**, against 13.4% after an unrelated recipe: **+46.5 points** [37.8, 55.6]. On the same places reasoning did **25.5 points** [16.1, 34.7] worse than copying the right recipe.
So looking at the right source helped more than thinking. But a program chose that recipe, and with the right recipe next to the refused command the answer is nearly given away. And even then 58% of the explanations (272 of 471) said something false or missed the cause.
This is one small model in one game, at places where it was stuck.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of explanations that name a true cause for four things the model does first. The numbers are in the tables below.">
</picture>

## Results

| Before the explanation the model ... | Places | Names a true cause | ... and says nothing false | The command it then gives repairs the mistake and is possible at once | Repeats the refused command |
|---|---:|---:|---:|---:|---:|
| does nothing (**at once**) | 219 | 24.7% | 18.7% | 13.5% | 34.9% |
| reasons step by step (**reasoning**) | 219 | 39.3% | 33.3% | 24.2% | 21.5% |
| copies the recipe of the item (**right line**) | 157 | 59.9% | 42.3% | 58.4% | 9.8% |
| copies an unrelated recipe (**other line**) | 157 | 13.4% | 8.9% | 12.5% | 37.2% |

The last two versions exist only where the right recipe is on the list that the player sees. On those 157 places "at once" named a true cause in 19.1% and "reasoning" in 34.4%.

| Planned comparison | Names a true cause, 98.33% interval | By the plan | Says nothing false, 98.33% interval |
|---|---:|---|---:|
| A. **reasoning − at once** (219 places) | **+14.6** [9.6, 20.0] | better | +14.6 [9.0, 20.4] |
| B. **right line − other line** (157) | **+46.5** [37.8, 55.6] | better | +33.3 [25.4, 41.7] |
| C. **reasoning − right line** (157) | **−25.5** [−34.7, −16.1] | worse | −13.6 [−22.8, −4.7] |

Unit: a place, mean of its three answers; the bootstrap draws whole tasks. *Better*: the interval is above zero and the difference is at least 10 points; *worse* is the reverse. Both had to hold for each of the two judges alone: A is +15.2 for one and +10.8 for the other, B +45.4 for both, C −22.5 and −27.2.

**What the plan lets us say**

- *It names the cause better*, and not only where the amount was wrong. In the 92 places where the amount was right, reasoning gained 8.0 points [1.9, 14.0] and the right line 19.6 [8.6, 31.4] (34 places); 95% intervals. The first of these gains is small.
- *Looking at the recipe helps*: the right line also beat the answer at once on the same places, +40.8 points [32.9, 48.5]. The unrelated recipe did a little harm (−5.7 [−10.0, −1.5]).
- The explanations without a false word improve too.

**A sentence that nobody had to think about does better than all four.** "The quantities in the command do not match the recipe" (or, for `get`, "this item does not exist in the game"), written without reading the task, names a true cause in 69.9% of the places, because the amount is wrong most of the time. So a high number here does not mean that the model understands its mistakes. Only the differences between the versions mean something.

## What it finds and what it never finds

All of this is a description, made after the run.

| What stopped the command (alone) | Places | At once | Reasoning | Right line | Other line |
|---|---:|---:|---:|---:|---:|
| wrong amount | 82 | 16 of 246 | 60 of 246 | 136 of 243 | 8 of 243 |
| the item does not exist | 26 | 51 of 78 | 72 of 78 | | |
| singular or plural of a name ("vines") | 21 | 1 of 63 | 1 of 63 | 3 of 30 | 0 of 30 |
| the item has to be crafted, not taken | 11 | 0 of 33 | 4 of 33 | 0 of 18 | 0 of 18 |
| two items in one `get` | 10 | 0 of 30 | 0 of 30 | | |
| missing in the inventory | 8 | 21 of 24 | 17 of 24 | 23 of 24 | 15 of 24 |
| form of a name ("dark_oak_log") | 7 | 0 of 21 | 0 of 21 | 1 of 18 | 0 of 18 |

Other obstacles and combinations are in [`numbers.txt`](numbers.txt).

- **Mistakes in the form of the command stay invisible.** When only the form or the number of a name was wrong, or two items stood in one `get`, reasoning named the cause in 1 of 114 answers. The model says that an ingredient is missing or that there is no recipe. The right line did not help much either (4 of 48), although the right name stands in it.
- **A wrong reason often comes with a right command.** With the right line the next command was exactly that line in 224 of the 282 answers that named a true cause, and in 123 of the 189 that did not. So a repaired command does not show that the explanation is right, and copying alone can produce it.
- **Reasoning often quotes the recipe and still misses the point.** The ingredients and amounts of the right recipe stand in 244 of 471 reasonings; 99 of these answers named a true cause. Without them it was 63 of 227. One ends: "the failure is likely due to a system-level issue".

## How the answers were judged

- GPT-6.3 Astra and Claude Sonnet 5.6 graded every explanation separately, with a sheet of facts computed from the game. They did not see the version. They had the same grade as before for 57 and 59 of 60 old explanations (at least 54 were needed).
- They disagreed on 174 of 2,475 sentences (the answers and the ready-made ones). The coordinator of this lab, an AI model, resolved these without seeing the version, one rule for each kind of sentence. Before that it had seen the numbers on commands by version and had read 12 answers together with their version, but it had seen no grades by version. Then it read 40 random agreed answers without seeing the grade: all 40 came out the same in both measures.
- Many of the disputes were about one kind of sentence: "no recipe exists for 1 stone slab from 1 stone". It repeats the command and does not say what is wrong. We counted it as naming a cause only when it points at an ingredient or an amount that is wrong whatever the rest of the command says.
- No human graded the answers.

## How it was done

- **Places.** 219 places in 133 tasks from lost games of [TEXTCRAFT-LOOP-V1](../textcraft-loop-v1/README.md): 133 from an unpublished pilot and 86 new ones. The gain from reasoning was 17.3 points in the first and 10.5 [4.3, 17.0] in the new ones; for the right line 53.6 and 36.4.
- **The run.** 2,256 answers, temperature 0.7, in shuffled order, on 28 December between 13:46 and 14:24 (UTC+2). No answer was empty and no explanation was cut. The reasoning had a median of 145 tokens and was cut at its limit three times. The explanations are about equally long everywhere (median 10 to 13 words).
- **Copying.** The right line was copied in 449 of 471 answers, the other line in 463. Wrong copies stay in the result.
- **A first trial stopped the study** before any counted answer: after the tag `<think>` the model did not reason, and it often copied its own refused command in place of the recipe. We changed only that first step; the plan tells it in full. Both trials and the answers on which we chose the new form are in [`trial/`](trial).

## What this does not show

- One small model, one game, and places chosen because the model was stuck there. The new places come from the same tasks, so this is no independent confirmation.
- The model explains a move that we point at. Whether a better explanation in memory wins more of the next games was not tested.
- In the "right line" version a program picks the line. An agent on its own would have to find it. Where we counted it as right, the model often only had to compare two lines.
- Reasoning is also more text and more time. The short control line does not balance that.

## Check it

```sh
python -B data/lab/textcraft-reason-first-219-qwen3-4b/check.py
```

It compares the frozen files with the SHA-256 sums in the public plan, checks that the run is complete and that every grade belongs to its sentence and every dispute was resolved, and recomputes [`numbers.txt`](numbers.txt). It takes the outcome of the commands from `commands.jsonl`, which the frozen code computed with the game.

| File | Content |
|---|---|
| `questions.jsonl.gz` | the places: the refused command, inventory, obstacles, the two recipe lines and the full prompts of all versions |
| `answers.jsonl.gz` | the 2,256 answers with everything the model wrote in the three steps |
| `to-judge.jsonl.gz` | what the judges saw: the sentence and the sheet of facts |
| `judge-gpt.jsonl.gz`, `judge-sonnet.jsonl.gz` | their grades |
| `coordinator-disputes.jsonl`, `coordinator-blind-40.jsonl` | the resolved disputes and the 40 blind grades; the field `all` was not filled in there |
| `old-explanations.jsonl` | the 60 old explanations with a known grade |
| `commands.jsonl` | what the game does with each command |
| `frozen/` | the frozen code, unchanged, with comments and names in Polish; it expects the folders of our computer |

In the data the versions are called `odrazu` (at once), `mysl` (reasoning), `przepis` (right line) and `inna` (other line); `dlaczego` is the explanation, `krokA` the first step and `polecenie` the command.
