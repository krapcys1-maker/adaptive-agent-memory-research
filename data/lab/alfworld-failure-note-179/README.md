# One mistake, written into memory as a fact, a ban or advice

Played from 24 to 25 December 2026 on two rented RTX 3090 cards. Models: Qwen3-4B (weights in 8 bits, FP8) and Qwen3.5-9B (16 bits, BF16; without its thinking mode), each judged alone. Game: ALFWorld.
The [plan](../../../tools/alfworld_ladder/rule_v2/FAILURE_NOTE_PLAN.md) was public before the first game: 179 games that need an object cleaned or cooled and that no study of ours had used, five conditions, three repeats, 2,685 episodes per model.

An agent loses a game because it skipped a step. What should its memory say about that? We wrote the same real mistake in three ways of equal length:

| | The note |
|---|---|
| **Fact** | the fork was put in the sidetable without being cleaned in the sinkbasin first. |
| **Ban** | never put the fork in the sidetable without cleaning it in the sinkbasin first. |
| **Advice** | always clean the fork in the sinkbasin first, before putting it in the sidetable. |

The note is always about another object and another place than the game at hand. We compare with **filler**: neutral text without a lesson, so that every prompt has about the same length.

**Short answer.** On both models a note that only says what happened wins more games than filler of the same length: +6.0 points [3.0, 9.0] for Qwen3-4B and **+33.3 [26.5, 40.2]** for Qwen3.5-9B. The same mistake written as advice wins more than the plain fact: 9.5 points [5.3, 13.7] and 7.8 [1.3, 14.3] more.
A ban does about as well as advice on Qwen3.5-9B and slightly worse on Qwen3-4B. So for these models and these texts an instruction did better than the bare record of the mistake. How much better depends on the note: most of it on Qwen3-4B comes from one of the four notes, the one about a mug ([checks](#checks)).
For Qwen3.5-9B the lead of the advice is the weakest of these results. After the first two repeats it was 5.9 points [−1.2, 12.9], which leaves the comparison open; the 7.8 above needs the third repeat, which we could finish only because we [raised the limit of money](#one-change-of-the-rules-during-the-run) during the run. That the fact beats filler holds either way.
"Advice" here means the wording we tested: it also names the step with the game's own command word ("clean" or "cool"), so the run does not show which of the two makes the difference ([limits](#what-this-does-not-show)).

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of games won within 50 steps with filler, the three notes and the card of steps, for two models. The numbers are in the first table below.">
</picture>

## Share of games won

| | Filler | Fact | Ban | Advice | Card with all steps |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B, 50 steps | 1.3% | 7.3% | 12.8% | 16.8% | 57.2% |
| Qwen3.5-9B, 50 steps | 16.9% | 50.3% | 57.2% | 58.1% | 70.4% |
| Qwen3-4B, 20 steps | 0.0% | 1.7% | 1.7% | 3.5% | 21.6% |
| Qwen3.5-9B, 20 steps | 5.2% | 20.1% | 22.7% | 26.3% | 41.5% |

Each cell has 537 episodes. The card gives the commands and the order of all steps, so it says more than a note; it is a landmark, not a competitor of equal content.

## The planned claims, 50 steps

Unit: a game, its value the share of wins over three repeats. The three claims share a 5% error, so the intervals are 98.3%, the wider of two: games independent and games grouped by room (40 rooms).

| Claim | Qwen3-4B | Qwen3.5-9B |
|---|---|---|
| 1. fact − filler | **+6.0** [3.0, 9.0]: first wins more | **+33.3** [26.5, 40.2]: first wins more |
| 2. fact − advice | **−9.5** [−13.7, −5.3]: first wins fewer | **−7.8** [−14.3, −1.3]: first wins fewer |
| 3. ban − advice | **−3.9** [−7.8, −0.0]: first wins fewer | −0.9 [−6.1, 4.2]: about the same |

The plan fixed the sentences we may write for this outcome:

> **Qwen3-4B.** Writing down the mistake as a plain fact wins more games than filler. The plain fact wins fewer games than the advice. The ban wins fewer games than the advice. The difference between the ban and the advice is small (less than 10 points).
>
> **Qwen3.5-9B.** Writing down the mistake as a plain fact wins more games than filler. The plain fact wins fewer games than the advice. The ban and the advice win about the same number of games (less than 10 points apart).

**Claim 3 on Qwen3-4B is at the edge**: the interval ends 0.01 points below zero, and leaving out any one of 15 of the 40 rooms would make it contain zero. With the first two repeats alone the rule would say "about the same" (−3.1 [−8.2, 2.1]). We looked at this after the run; the verdict of the plan stays.

## What the agent does differently

Share of all episodes, from the replay:

| | Filler | Fact | Ban | Advice |
|---|---:|---:|---:|---:|
| **Qwen3-4B**: cleaned or cooled the object | 1.9% | 12.1% | 18.6% | 24.4% |
| put it at the goal without that | 73.4% | 61.8% | 56.4% | 50.1% |
| **Qwen3.5-9B**: cleaned or cooled the object | 18.2% | 53.8% | 59.8% | 60.7% |
| put it at the goal without that | 70.6% | 45.6% | 35.0% | 33.1% |

An episode can be in both rows: the agent puts the object down unprepared, and later takes it again, prepares it and wins. Qwen3.5-9B often does. With the fact it put the object down unprepared in 245 episodes and still won 121 of them; with filler it won 58 of 379.
In 24 of these 121 wins, and in 15 of the 58, the agent had only put the object back where it had just taken it. So for this model a part of what the notes add comes after the same mistake, not from avoiding it. Qwen3-4B rarely recovers: with the fact 7 of 332. This paragraph is a description made after the run.

**Cleaning and cooling** (50 steps):

| | Games | Filler | Fact | Ban | Advice |
|---|---:|---:|---:|---:|---:|
| Qwen3-4B, cleaning | 92 | 0.0% | 0.4% | 1.1% | 2.9% |
| Qwen3-4B, cooling | 87 | 2.7% | 14.6% | 25.3% | 31.4% |
| Qwen3.5-9B, cleaning | 92 | 27.9% | 58.3% | 63.8% | 64.1% |
| Qwen3.5-9B, cooling | 87 | 5.4% | 41.8% | 50.2% | 51.7% |

**In the cleaning games no form of the note helped Qwen3-4B much**: nearly all of its gain is in cooling. We asked why in a [later study](../alfworld-lesson-wording-50-qwen3-4b/README.md) with other games, 20 steps and the note inside a list of dated notes. The answers read there suggest two reasons: the model took the object to be clean already, or read the note as a rule about a fork.
A lesson that speaks of any object and corrects that belief won 50% there, against 2% for the advice used here.
On Qwen3.5-9B claim 1 holds for both kinds alone; that the fact trails the advice is shown for cooling (−10.0 [−19.3, −0.6]) and not for cleaning (−5.8 [−12.4, 0.8], both 95%).

## Checks

- **Each of the four notes.** On Qwen3.5-9B the fact beats filler with every note alone (+24.8 to +44.2). On Qwen3-4B it does so with the two cooling notes only. That the fact trails the advice comes on Qwen3-4B mostly from the mug note (−25.0 [−34.3, −15.7]; pot −4.8 [−11.6, 2.1]).
  Without the mug note (127 games, 98.3%) fact − advice is −3.1 [−6.3, −0.0] on Qwen3-4B, just below zero, and −6.0 [−13.0, 0.9] on Qwen3.5-9B, open; there the advice is ahead of the fact with each of the four notes.
  Ban − advice on Qwen3-4B is −10.9 with the mug note and −1.0 [−4.4, 2.3] without it: its verdict rests on that note. Added after the run.
- **Our change of the goal line.** All goals read "put a clean mug in cabinet"; in 96 games ALFWorld had written "clean some mug and put it in cabinet" and we rewrote it. Claim 1 holds in both groups on both models.
- **Games whose object starts in two places** (18). Without them all verdicts stay the same on Qwen3-4B. On Qwen3.5-9B claim 2 becomes open: −7.0 [−14.1, 0.1] (98.3%).
- **Wins that may not be real.** 17 (4B) and 42 (9B) episodes were won without the prepared object being put down (a known quirk of the game). Counted as losses, the claims are +5.8, −9.3 and −3.9 (4B) and +32.8, −7.6 and −1.1 (9B), with the same verdicts. Added after the run.
- **Same results on replay.** All 5,370 episodes were replayed without the model and gave the same result with the same prompts. No episode failed, was given up or was played twice.
- **Form of the answers.** Per step, 17 to 22% (4B) and 17 to 19% (9B) of the answers held no action that the game allowed, and 1 to 2% and 12 to 14% were cut at the length limit. Between filler and the three notes the shares differ by at most 5 points.

## One change of the rules during the run

**This is a deviation from the plan.** The plan says that the limit of money is set before the first episode, and that the full repeats count when it is reached. On 25 December 2026 at 06:38 UTC, while Qwen3.5-9B was playing its third repeat (53 of its 179 games were done), we raised that limit once, by about 5%, so that the repeat could be finished.
By our own account nobody had looked at the wins of Qwen3.5-9B; the results of Qwen3-4B were known. The files here cannot prove that. With the old limit the third repeat would most likely not have been finished, and the first two would have counted. Then the claims for Qwen3.5-9B would read:

| Claim, Qwen3.5-9B | Two repeats | Three repeats |
|---|---|---|
| 1. fact − filler | +33.5 [26.0, 41.0]: first wins more | +33.3 [26.5, 40.2]: first wins more |
| 2. fact − advice | −5.9 [−12.9, 1.2]: **open** | −7.8 [−14.3, −1.3]: first wins fewer |
| 3. ban − advice | +1.7 [−5.3, 8.7]: about the same | −0.9 [−6.1, 4.2]: about the same |

By repeat, the fact trails the advice by 2.2, 9.5 and 11.7 points. So claims 1 and 3 do not depend on the change, and claim 2 does. The run of Qwen3-4B was finished before it and is not touched.

## What this does not show

- One game, two small models, two kinds of skipped step, four mistakes. The notes were written by us and are correct. The run says nothing about whether an agent understands its own mistake.
- The filler alone has two entries in the prompt, every note or card is a third one. So claim 1 also contains the effect of a third entry.
- The notes contain the word "clean" or "cool" and name the device; the filler does not. A part of their gain may be a reminder of a word from the goal.
- The advice names the step as the game's command does ("clean the fork"), the ban says "cleaning", the fact "cleaned". The run cannot tell whether advice wins because it is an instruction or because it repeats that word.
- Every note fitted the game at hand. What such notes do where nothing has to be cleaned or cooled is not tested.
- The games are new, but not the rooms and kinds of task: other games of the same families were used before.

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode: model, game, repeat, condition, `note` (which of the four), `goal_line` (unchanged or rewritten), `two_places`, `solved` (within 20 steps), `won` (within 50), `won_step`, `steps`, the step at which the object was taken, the action offered, tried and done, and the object put down, token counts, invalid and truncated answers |
| `actions.jsonl.gz` | the actions of every episode; `None` means that our parser found no action in the answer |
| `report-qwen3-4b.json`, `report-qwen35-9b.json` | the output of `failure_note_analysis.py report` on the full records |
| `check.py` | recomputes the shares, claims, verdicts, groups, described comparisons and steps on the way, and stops if any differs from the reports or does not fit the actions; standard library only |
| `make_chart.py`, `chart-light.svg`, `chart-dark.svg` | the chart and the script that draws it |

```sh
python data/lab/alfworld-failure-note-179/check.py
```

The answers of the models were not saved, only short samples. Digest of the full records (SHA-256): Qwen3-4B `e81a409e5367bc582241f41201cd2f7343810974b6b5f46551cc9855aee15954`, Qwen3.5-9B `5dea44702ffa6d27b4944086cb70c9ea33a8be38234adf141db8f4d1ad780811`.
