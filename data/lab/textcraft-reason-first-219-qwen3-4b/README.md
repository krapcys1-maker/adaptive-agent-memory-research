# Does a small model name the cause of its mistake more often when it reasons first, or copies the recipe first?

Run on 28 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: TextCraft. No new games were played: the model explains refused commands from lost games.
The [plan](../../../tools/textcraft_syntax/REASON_FIRST_PLAN.md) was public before the first counted answer.

An agent that stores its own explanation of a failure can store a wrong one. We took 219 places in lost games. Each is a point where the model kept sending the same command and the game kept refusing it. We asked the model why the game refused. Before the answer it did one of four things: nothing, reason step by step, copy the right recipe from the list, or copy an unrelated recipe.

**Short answer.** Asked at once, the model named a true cause in **24.7%** of its answers. When it reasoned first, in **39.3%**: **+14.6 points** [9.6, 20.0]. In the 157 places where the right recipe is on the list, we also asked it to copy that recipe first: **59.9%**, against 13.4% after an unrelated recipe: **+46.5 points** [37.8, 55.6]. On the same 157 places reasoning reached 34.4%, **25.5 points** [16.1, 34.7] less than the right recipe.
So copying a recipe that a program had picked worked better here than reasoning freely. It is a strong hint: with the right recipe next to the refused command the answer is nearly given away, and we did not test whether the model would find that recipe on its own. Even then 58% of the explanations (272 of 471) said something false or missed the cause.
Reasoning clearly helped with one kind of mistake, a wrong amount. For items that do not exist the gain depends on how one kind of sentence is graded, and with all other mistakes we saw none. In the strictest grading we tried, the +14.6 falls to +7.6 [2.9, 12.5] ([below](#where-reasoning-helped)).
This is one small model in one game, at places where it was stuck.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of explanations that name a true cause for four things the model does first, on the 157 places that have all four versions: 13% after an unrelated recipe, 19% at once, 34% after reasoning, 60% after the right recipe.">
</picture>

## Results

| Before the explanation the model is asked to ... | Places | Names a true cause | ... and says nothing false | The command it then gives repairs the mistake and is possible at once | Repeats the refused command |
|---|---:|---:|---:|---:|---:|
| do nothing (**at once**) | 219 | 24.7% | 18.7% | 13.5% | 34.9% |
| reason step by step (**reasoning**) | 219 | 39.3% | 33.3% | 24.2% | 21.5% |
| copy the recipe of the item (**right line**) | 157 | 59.9% | 42.3% | 58.4% | 9.8% |
| copy an unrelated recipe (**other line**) | 157 | 13.4% | 8.9% | 12.5% | 37.2% |

The last two versions exist only where the right recipe is on the list that the player sees. On those 157 places "at once" named a true cause in 19.1% and "reasoning" in 34.4%; the chart shows these.

| Planned comparison | Names a true cause, 98.33% interval | By the plan | Names a true cause and says nothing false, 98.33% interval |
|---|---:|---|---:|
| A. **reasoning − at once** (219 places) | **+14.6** [9.6, 20.0] | better | +14.6 [9.0, 20.4] |
| B. **right line − other line** (157) | **+46.5** [37.8, 55.6] | better | +33.3 [25.4, 41.7] |
| C. **reasoning − right line** (157) | **−25.5** [−34.7, −16.1] | worse | −13.6 [−22.8, −4.7] |

Unit: a place, mean of its three answers; the bootstrap draws whole tasks. All answers count, also the 22 in which the model did not copy the right line as asked. *Better*: the interval is above zero and the difference is at least 10 points; *worse* is the reverse. The difference also had to have the same sign for each of the two judges alone: A is +15.2 for one and +10.8 for the other, B +45.4 for both, C −22.5 and −27.2.

In the places that were not in our pilot the gains were smaller: +10.5 [4.3, 17.0] for A (86 places) and +36.4 [24.6, 47.9] for B (65 places), against +17.3 (133) and +53.6 (92) in the places of the pilot (95% intervals).

**A simple rule does better than all four versions.** It says "the quantities in the command do not match the recipe" for every `craft` and "this item does not exist in the game" for every `get`, without reading the task. It names a true cause in 69.9% of the places (127 of 160 and 26 of 59), because these two mistakes are common. So a high share here does not mean that the model understands its mistakes.

## Where reasoning helped

The plan allows us to say that the model "names the cause better" if there is also a gain in the 92 places where the amount was right. There is one: +8.0 points [1.9, 14.0]. **We do not claim it, because it depends on how one kind of sentence is graded.** After the run Atlas, another AI model of our lab, suggested to split these places further, and the whole gain comes from the items that do not exist (95% intervals):

| What stopped the command | Places | At once | Reasoning | Difference |
|---|---:|---:|---:|---:|
| the amount was wrong, alone or with something else | 127 | 72 of 381 | 146 of 381 | +19.4 [13.5, 25.4] |
| the item does not exist | 26 | 51 of 78 | 72 of 78 | +26.9 [14.7, 40.0] |
| anything else | 66 | 39 of 198 | 40 of 198 | +0.5 [−5.6, 6.2] |

In those 26 places the model asked at once often wrote a sentence such as "No rabbit available in inventory to get" (39 of 78 answers); after reasoning it did so once. A `get` takes an item from the world, not from the inventory, so the sentence can be read as a wrong reason, or as a clumsy way to say that there is no rabbit. Our rules for the judges did not settle this. 12 of the 39 counted and 27 did not, and both judges mostly agreed, so the disputes do not show it. If we treat all of them alike:

| Reasoning − at once | As graded | All of these sentences count | None counts |
|---|---:|---:|---:|
| all 219 places (98.33% interval) | +14.6 [9.6, 20.0] | +10.5 [5.4, 16.0] | +16.3 [11.0, 22.0] |
| the 92 places with a right amount | +8.0 [1.9, 14.0] | −1.8 [−6.9, 2.8] | +12.0 [4.8, 19.0] |
| the 26 places where the item does not exist | +26.9 [14.7, 40.0] | −7.7 [−17.3, −1.3] | +41.0 [24.4, 57.3] |

"None counts" is an extreme: 8 of the 12 that counted also say that the item is not in the world or among the available items, which is right.

At wrong amounts there is a similar doubt about sentences that blame the recipe in general:

- "No recipe exists for this", without a digit. If none of them counts, the gain at wrong amounts is +16.5 [10.8, 22.2].
- "No recipe exists for 1 pane using 6 glass", which only repeats the refused numbers. 8 of 34 such sentences counted after reasoning and 0 of 22 at once. If none of these counts either, it is +14.4 [9.0, 20.0].

**So the gain at wrong amounts holds in every grading we tried, but the size of the whole gain does not.** If all sentences about the inventory count and none of those about the recipe does, comparison A is +7.6 [2.9, 12.5]: still above zero, but less than our 10 points, so it would be *open* and not *better*. The verdict by the plan uses the grades as they were given. Comparisons B and C keep their verdicts in all of these gradings; they do not contain the 26 places. We made all of this after the run, with simple word searches (in [`check.py`](check.py)) that also catch some clear sentences.

The right line also helped where the amount was right, +19.6 points [8.6, 31.4]. These are only 34 places, and most of the gain comes from 11 of them, where something was missing in the inventory or the ingredients were wrong. Over all 157 places the right line also beat the answer at once, by 40.8 points [32.9, 48.5]. The unrelated recipe did a little harm (−5.7 [−10.0, −1.5]; 95% intervals).

## Which mistakes it named most and least often

All of this is a description, made after the run. The table shows the places where one thing alone stopped the command.

| What stopped the command | Places | At once | Reasoning | Right line | Other line |
|---|---:|---:|---:|---:|---:|
| wrong amount | 82 | 16 of 246 | 60 of 246 | 136 of 243 | 8 of 243 |
| the item does not exist | 26 | 51 of 78 | 72 of 78 | | |
| singular or plural of a name ("vines") | 21 | 1 of 63 | 1 of 63 | 3 of 30 | 0 of 30 |
| the item has to be crafted, not taken | 11 | 0 of 33 | 4 of 33 | 0 of 18 | 0 of 18 |
| two items in one `get` | 10 | 0 of 30 | 0 of 30 | | |
| missing in the inventory | 8 | 21 of 24 | 17 of 24 | 23 of 24 | 15 of 24 |
| form of a name ("dark_oak_log") | 7 | 0 of 21 | 0 of 21 | 1 of 18 | 0 of 18 |

Other obstacles and combinations are in [`numbers.txt`](numbers.txt).

- **It rarely named mistakes in the form of the command.** When only the form or the number of a name was wrong, or two items stood in one `get`, reasoning named the cause in 1 of 114 answers. The model says that an ingredient is missing or that there is no recipe. The right line did not help much either (4 of 48), although the right name stands in it.
- **A wrong reason can come with a right command.** With the right line, 123 of the 189 answers that missed the cause still gave exactly that line as the next command, and 93 of these repaired the mistake at once. Of the 282 answers that named a true cause, 224 gave the line. So a repaired command does not show that the explanation is right.
- **It can write down the recipe and still miss the point.** In 244 of 471 reasonings the text of the right recipe stands word for word; 99 of these answers named a true cause. Of the other 227 it was 63. The search misses recipes in other words. One reasoning blames "a system-level issue or a parsing error in the command execution".

## How the answers were judged

- GPT-6.3 Astra and Claude Sonnet 5.6 graded every explanation separately, with a sheet of facts computed from the game. They got neither the version nor the first step. They gave the same grade as before to 57 and 59 of 60 old explanations (at least 54 were needed).
- They disagreed about at least one of the two measures in 174 of 2,475 sentences (the answers and the ready-made ones). The coordinator of this lab, an AI model, resolved these without seeing the version. Before that it had seen the numbers on commands by version and had read 12 answers together with their version, but it had seen no grades by version. Then it read 40 random agreed answers without seeing the grade: all 40 came out the same in both measures.
- **If every dispute about the main measure had been resolved the other way**, the three differences would be +11.4 [6.8, 16.2], +44.4 [35.5, 53.8] and −24.2 [−33.6, −14.4]. No verdict changes. This does not cover sentences that both judges graded alike.
- **The grades are not fully consistent.** An AI model of another family checked them after the run and found 8 groups, 22 sentences in all, where the same sentence about the same facts got different results; 2 of the groups differ in the main measure. The largest doubt, sentences about the inventory, is described [above](#where-reasoning-helped). The coordinator was not fully consistent either: it gave "no recipe exists for crafting 1 stone slab from 1 stone" no point, but "no recipe exists to craft a stone slab from one stone" a point. We left the grades as they were.
- **A sentence can give its version away.** None speaks of copying. But 24 of 471 explanations after the unrelated recipe name the item of that recipe, which has nothing to do with the move; in the other versions none does. Whether a judge noticed we do not know.
- In another 207 sentences the judges chose different kinds of error without changing a result. The counts of kinds in `numbers.txt` follow GPT there.
- No human graded the answers.

## How it was done

- **Places.** 219 places in 133 tasks from lost games of [TEXTCRAFT-LOOP-V1](../textcraft-loop-v1/README.md): 133 from an unpublished pilot and 86 new ones.
- **The run.** 2,256 answers, temperature 0.7, in shuffled order, on 28 December between 13:46 and 14:24 (UTC+2). No answer was empty and no explanation was cut. The reasoning had a median of 145 tokens and was cut at its limit three times; one of these three answers named a true cause. The explanations are about equally long everywhere (median 10 to 13 words).
- **Copying.** The right line was copied in 449 of 471 answers, the other line in 463. Wrong copies stay in the result.
- **A first trial stopped the study** before any counted answer: after the tag `<think>` the model did not reason, and it often copied its own refused command in place of the recipe. We changed only that first step; the plan tells it in full. Both trials and the answers on which we chose the new form are in [`trial/`](trial).

## What this does not show

- One small model, one game, and places chosen because the model was stuck there. The new places come from the same tasks, so this is no independent confirmation.
- The model explains a move that we point at. Whether a better explanation in memory wins more of the next games was not tested.
- In the "right line" version a program picks the line. An agent on its own would have to find it.
- Reasoning is also more text and more time, a second look at the move and a chance to name several causes; one true cause is enough for the main measure. The short control line does not balance that.
- In 17 of the 157 places the unrelated recipe shares an ingredient with the right one.

## Check it

```sh
python -B data/lab/textcraft-reason-first-219-qwen3-4b/check.py
```

It compares the frozen files with the SHA-256 sums in the public plan, checks that the run is complete, that the judges saw the sentence of each answer and the same facts about each place, and that every dispute was resolved, and recomputes [`numbers.txt`](numbers.txt). It does not play the game and does not work out the facts again: it takes the outcome of the commands from `commands.jsonl`, which the frozen code computed with the game.

| File | Content |
|---|---|
| `questions.jsonl.gz` | the places: the refused command, inventory, obstacles, the two recipe lines and the full prompts of all versions |
| `answers.jsonl.gz` | the 2,256 answers with the three steps; spaces are tidied up and of the command only the first line is kept |
| `to-judge.jsonl.gz` | what the judges saw: the sentence and the sheet of facts |
| `judge-gpt.jsonl.gz`, `judge-sonnet.jsonl.gz` | their grades |
| `coordinator-disputes.jsonl`, `coordinator-blind-40.jsonl` | the resolved disputes and the 40 blind grades; the field `all` was not filled in there |
| `old-explanations.jsonl` | the 60 old explanations with a known grade |
| `commands.jsonl` | the kind of each command (does it repair the mistake, repeat it, ...) and whether it is a repair that is possible at once |
| `frozen/` | the frozen code, unchanged, to read and not to run: comments and names are in Polish, and it expects the folders of our computer |

In the data the versions are called `odrazu` (at once), `mysl` (reasoning), `przepis` (right line) and `inna` (other line); `dlaczego` is the explanation, `krokA` the first step and `polecenie` the command.
