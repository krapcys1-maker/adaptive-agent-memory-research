# Addendum: what TEXTCRAFT-M5-EM7 shows, where memory helped and why games were lost

Added 2026-12-14. Package: [`autolab-textcraft-m5-em7`](../../../data/lab/autolab-textcraft-m5-em7/README.md).
Its published bytes are unchanged. No number and no label changes: the registered label stays `measurement_problem`.

After publication we audited the result again. A second model tried to refute it, all 1,200 games were replayed with a
separately written simulator, and all four win counts matched.

## What you can conclude

- **Examples help.** Memory beats the filler text by +0.100 [+0.050, +0.150].
- **It is not shown that relevant examples are better than unrelated ones.** The difference is +0.040 [−0.010, +0.093].
  The registered check on answer format also failed for exactly this pair of arms (−0.0324 against a tolerance of 0.03).
  Against the filler it passed (+0.0017).
- **Do not credit the full +0.180 over no memory to the content of the memory.** The filler text alone gained +0.080
  [+0.030, +0.130] over no memory.

## Where memory helped

Solved games out of the same 300 tasks: no memory 189, filler 213, unrelated examples 231, memory 243.

| Group of tasks | Tasks | No memory | Filler | Unrelated examples | Memory |
|---|---:|---:|---:|---:|---:|
| Recipe depth 1 | 76 | 67 | 67 | 69 | 71 |
| Recipe depth 2 | 144 | 93 | 115 | 127 | 124 |
| Recipe depth 3 | 74 | 28 | 30 | 34 | 47 |
| Recipe depth 4 | 6 | 1 | 1 | 1 | 1 |
| Memory shows how to make an intermediate item the task needs | 146 | 78 | 92 | 96 | 116 |
| Memory does not show one | 154 | 111 | 121 | 135 | 127 |

Relevant examples beat unrelated ones only where they show a needed intermediate item (116 against 96) and not elsewhere
(127 against 135). We made this split after seeing the result. In a later run on the same tasks, with a new sample of the
memory arm, the gap between the two groups shrank from +0.189 to +0.089 [−0.005, +0.184]. Treat it as a hypothesis.

## Why the 57 games with memory were lost

| Cause | Games |
|---|---:|
| Right recipe, wrong quantity (the game accepts only whole batches) | 19 |
| Item name written wrong (underscore, singular or plural) | 12 |
| Collecting something the game does not have | 7 |
| Invented recipe | 5 |
| Several items in one `get` | 4 |
| Answer cut off | 3 |
| Repeating `inventory` | 3 |
| Missing ingredients | 3 |
| Ingredients counted wrong | 1 |

In 36 of the 57 games the model repeated one rejected command at least 20 times. A script assigned one main cause per
game; another way of counting gives 23 quantity errors instead of 19.

**Likely reason for the result.** The task text already lists every recipe. The model mostly loses because it does not
know how to write an accepted command, and the game does not say what is wrong. Examples show accepted commands, so even
unrelated ones help. If the recorded moves are scored with a lenient quantity rule, the gain of memory over the filler
falls from 0.100 to about 0.06.

## How to read four lines of the package README

- "Code audit verdict: **valid**" covers completeness and recomputation. It does not mean that the registered format
  check passed. It did not.
- "H2 refuted" means that the registered threshold was not reached. The interval goes up to +0.150, so a practically
  useful effect is not excluded. "H3 supported" refers to the category of the result. Its proposed mechanism, a harmful
  filler, contradicts the data.
- The row `neither` (176 tasks) means "neither of the two registered flags". In 81 of these tasks an example still shows
  how to make a needed intermediate item.
- The annotation file was written before the end of the measurement. That no result had been seen by then is the
  authors' statement; it cannot be checked from the files.

## Next test

Run the same tasks with one extra sentence in the instruction: use whole batches and copy item names exactly. If the
filler with this sentence matches memory, the gain is command syntax, not remembered experience.

Not checked: the prompts as received by the server, the 8,974 answers that were not stored, other models and other games.
