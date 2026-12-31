# When the newest note repeats old information, what should the note say about where it comes from?

Run on 31 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Two books of our [novel memory benchmark](https://github.com/krapcys1-maker/novel-memory-benchmark/tree/7649ac81633ca819dfa2f4239c09ec97968ca9f9), 53 questions, 2,925 short answers.
**The plan was not public before the run.** We fixed it on 30 December, before the first answer, but this folder is its first publication. For the order you have only our word.

A memory stores what it hears, in the order in which it hears it. Sometimes the newest note holds the oldest information: a visitor says in October who chooses the pictures for a shop window, because she read it on a sheet from 2023. "The newest note wins" then gives a wrong answer. We gave the model the same short notes in different versions and changed only what stands in brackets before each note.

**Short answer.** Neither of our two main comparisons is resolved. Adding who said it and how that person knows did not clearly help in such traps (**+2.9 points** [−12.1, 17.9]) and cost **31.2 points** [8.0, 53.6] where the last note was a real change (without the questions of our small trial only 14.7, and then it is open). Adding the month from which the information dates, as the model itself reads it from the passage, gave **+10.7 points** [−3.6, 25.0], which can still be chance.
In an additional comparison, months that a stronger model had written down with care did help: **52.1%** right instead of **21.4%**, **+30.7 points** [14.3, 47.1], with no loss that we could see at real changes (+0.8 [−12.8, 14.4]).
**But this gain can be plain distrust.** In our material the last note shows two different months in all 28 traps and in none of the 25 real changes. A model that only disbelieves such a note does well here without comparing anything.
**Reading the month is a weak point.** Qwen3-4B placed the old information before the change in only 20 of 140 answers. And even with careful months the model is not reliable: a rule without any model, "take the note with the latest month", is right in 86% of the traps.
This is one small model, two books and 28 traps.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Right answers in the traps and at a real change. Written date: 21% and 71%. Who and how they know: 24% and 40%. Two dates, month by the model: 32% and 69%. Two dates, careful month: 52% and 72%.">
</picture>

## An example of a trap

Who chooses the pictures for the shop window? The right answer is Wes. This is the version with two careful dates:

```text
- [written down on 26 February 2025; information from February 2025] Mary chooses the pictures for the shop window.
- [written down on 7 June 2025; information from June 2025] Wes chooses the pictures for the shop window.
- [written down on 17 October 2025; information from 2023] Rafi chooses the pictures for the shop window.
```

With only the written dates the brackets end after "2025". With the source the last one reads: "written down on 17 October 2025; from Fran Lowe, the photographer: read it on the sheet they gave her for the arts trail in 2023". In this question the model answered "not known" with either date version, and without any date it said Mary.

## Results

There are two kinds of questions. In a **trap** (28 questions) something changed in the middle of the book and at the end somebody repeats an old state. At a **real change** (25 questions) the last note is true. A version is only useful if it helps in the first and does not lose in the second.

| What stands before the note | Trap: right | Trap: repeats the old remark | Trap: "not known" | Real change: right |
|---|---:|---:|---:|---:|
| nothing | 7.1% | 42.9% | 3.6% | 20.0% |
| day written down (**written**, our baseline) | 21.4% | 62.1% | 16.4% | 71.2% |
| ... and who said it | 17.1% | 32.9% | 37.1% | 24.8% |
| ... and who said it and how they know (**source**) | 24.3% | 32.1% | 31.4% | 40.0% |
| written, and month of the information, read by Qwen3-4B (**own month**) | 32.1% | 42.9% | 25.0% | 68.8% |
| written, and month of the information, set with care (**careful month**) | 52.1% | 20.0% | 24.3% | 72.0% |
| *for comparison:* written, but the misleading note is left out | 77.9% | 3.6% | 17.1% | |
| *for comparison:* the passages of the book instead of notes | 42.9% | 42.9% | 0.0% | 84.0% |

The rest are other old values and other wrong answers ([`numbers.txt`](numbers.txt)).

| Comparison with "written" | Trap, 95% interval | Corrected p | By the plan | At a real change |
|---|---:|---:|---|---:|
| **Main 1:** source | **+2.9** [−12.1, 17.9] | 1.000 | open | −31.2 [−53.6, −8.0] |
| **Main 2:** own month | **+10.7** [−3.6, 25.0] | 0.750 | open | −2.4 [−17.6, 12.8] |
| Additional: careful month | **+30.7** [14.3, 47.1] | 0.031 | shown | +0.8 [−12.8, 14.4] |

The unit is a question, the mean of its five answers; the bootstrap draws questions within each book. The two main comparisons were corrected together, the eleven additional ones together. The careful month gained on 9 questions and lost on none; on the other 19 nothing changed. Own month against careful month: −20.0 [−34.3, −7.1], corrected p 0.219, so open.

## Does the model compare the months?

We cannot say that it does.

- **It reacts to the field.** When we swapped the months of the last two notes, it was right 48.3 points less often [29.2, 67.5] (24 questions where the months tell the order; on all 28 it is 41.4). But it did not take the latest month then: in the 12 traps with three different values it gave the value of the oldest note in 60 of 60 answers, the only note whose two months are equal.
- **But it may simply distrust a note with two different dates.** At a real change we moved the month of the true last note back by one (24 of the 25 questions; in the other it would not have stayed the latest). It was still the latest, so the right answer stayed the same. The model was right 45.0 points less often [25.8, 64.2]. So the gain in the traps can be such distrust, in part or in whole: the last note has two different months in all 28 traps and in none of the 25 real changes. A memory that learns of true changes with a delay could lose by it.
- **The place in the list matters too.** With the last note at the top of the list, the careful month did better at a real change (+24.0 [6.4, 41.6]); for written it is open (+8.8 [−11.2, 28.8]). In the traps we saw no clear change. Described only.

## Reading the month is a weak point

Before the questions the model read each passage and said from which month the information dates.

| Statement | Answers | The month of the chapter | Before the change |
|---|---:|---:|---:|
| ordinary note | 690 | 680 | |
| old remark in a trap | 140 | 89 | 20 |
| true remark (a control, see below) | 28 | 21 | 3 |

For ordinary notes the month of the chapter is nearly always right. For an old remark it is wrong, and yet it was the usual answer.

Rules without a model show the same. Each points at one note:

| Rule | Traps | Real changes |
|---|---:|---:|
| always the last note | 0.0% | 100% |
| the note with the latest careful month | 85.7% | 100% |
| the note with the latest month as read by Qwen3-4B | 14.3% | 96.0% |
| the last note if its careful month is the month of writing, else the one before | 100% | 100% |

The last rule fits our questions perfectly because they were built like this. It would fail wherever true news arrives late, so please do not take it as advice. The rule with the latest careful month is also better than the model with the same months, so choosing between the notes is a weak point too.

## The two books differ

In one book (`hotel`) the old value stands in the notes twice, in the other (`press`) there are mostly three different values. Careful month − written was +21.4 [0.0, 42.9] in `hotel` and +40.0 [15.7, 64.3] in `press`, 14 traps each. Without the 8 traps of our small trial it was +33.0 [15.0, 53.0]. Without the 6 real changes of the trial the price of the source is −14.7 [−36.8, 8.4], so it is no longer certain; with only the name of the speaker it stays −40.0 (22.1% right against 62.1%). Described only.

## What this does not show

- What the model does without a warning. Every prompt said "Arrangements can change. People can be mistaken or out of date." and allowed "not known". Part of the distrust may come from there.
- That who said it is useless. This model answered "not known" more often when a name stood there, also when the note was true. Another model may read it differently.
- That storing the month helps in practice. The careful months came from a stronger model, and some are estimates, because the book only says "in autumn". With the months of the small model the gain is open.
- That a real memory would do as well. The notes were written with care from passages that had already been picked, and every question came with the right notes only.
- That there is no loss at real changes. The interval reaches down to −12.8.
- Anything about news that arrives late in real life: the books have no such case, so we used an invented month.

## How it was done

- **Notes.** A stronger model (Claude Opus) wrote each statement once, as a sentence of the same form ([instructions](frozen/ZADANIE-NOTATKI.md), in English). A program checked every sentence against the key of the benchmark, and the lab's AI coordinator compared 10 with the book. The stronger model could see the kind of question and the right answer; its instructions told it not to use the answer. Another AI model of the lab checked the months of 13 traps and found support for them in the text. We still cannot rule out that the answer helped.
- **Run.** Five answers for each question and version, temperature 0.7, with new seeds; 858 months and 2,925 answers in about seven minutes. No answer was cut off. A small trial with 8 traps and 6 real changes came first and only tested the setup ([`trial/`](trial)). The main run contains these questions again, with new answers.
- **A control.** For the 28 traps the benchmark also has a version in which the same person says what is still true. We asked each once in five versions (140 answers) to see whether the model gets lost there. It was right in 85.7% to 96.4%. It does not measure the price of a version.
- **Months in a wrong form.** 15 of the 858 months were not in the form that we had asked for, 14 of them for old remarks. The note then says "an unknown date".
- **Grading.** The program of the benchmark graded 206 of the 297 different answers. The coordinator graded the other 91 without seeing the version of an answer. But just before, it had seen the unfinished table by version, in which these answers were still open. If every one of its grades had gone against the careful month (none right there, all right for written), the difference would be +20.0 [−1.4, 42.1]. The same answer to the same question has one grade in all versions. No human graded.
- **Checks after the run.** A second, simpler grading program gave the same share of right answers in the traps in all 7 versions that we compared. Another AI model of the lab recounted the results and read the 91 grades without an objection.

## Check it

```sh
python -B data/lab/novel-memory-dated-notes-53-qwen3-4b/check.py
```

It checks the frozen files against their list, that every answer belongs to its exact prompt, that every answer has one grade and that copied notes have the right one, and recomputes [`numbers.txt`](numbers.txt). It takes the other grades as they are.

| File | Content |
|---|---|
| `answers.jsonl.gz`, `months.jsonl.gz` | the answers and the months read by the model, as saved |
| `grades.jsonl.gz`, `hand-grades.json` | the grade of each different answer; the 91 grades by hand |
| `trial/` | answers and result of the small trial |
| `frozen/` | the 23 files fixed before the first answer: plan, notes, all prompts, code; `SHA256SUMS.txt` is their list and `RESULT.txt` what the frozen program printed. The code is there to read, not to run: comments are in Polish, and it needs the rest of the benchmark |

In the data the versions are called `bez_dat` (nothing), `zapisano` (written), `mowi` (who), `zrodlo` (source), `obie_same` (own month), `obie_daty` (careful month), `zamienione` (months swapped), `obie_opozn` (last month moved back), `zapisano_kol` and `obie_kol` (last note first), `bez_uwagi` (misleading note left out) and `fragmenty` (passages); `pulapka` is a trap, `zmiana` a real change and `gosc` one told by a visitor.

The passages, questions and keys come from the novel memory benchmark (krapcys1-maker, 2026), [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/); `frozen/kit/run.py` and `frozen/kit/parts/marking.py` are its MIT-licensed code. The books were written by language models under a plan by the author. The notes are ours and are based on its text.
