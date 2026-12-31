# Plan: does writing down the true cause of a mistake help an agent win its next game?

**Status: finished on 31 December 2026:** [result](../../data/lab/textcraft-next-game-76-qwen3-4b/README.md). **This plan became public while the games were being played, not before.** The rest of this page is as it was then. The original, in Polish, was frozen on 29 December 2026 before the first game, which started that day at 15:40 UTC. This page is an English account of it, written on 30 December, when 523 of 1140 games were saved. We should have published it before the first game. [What we had already seen](#what-we-had-seen-by-then) is listed below, with one deviation from the plan. Whether the result and the data are published was then a separate decision, not yet made.

One run, no repetition, on one RTX 3060: about 37 hours. The study is not part of our first report.

## Question

In a recorded game an agent wrote a crafting command with wrong amounts, and later one for the same item that worked. We put both commands into a note and give it to an agent that starts another task, about another item. Does it help to add the true cause of the mistake? We compare it with (a) a neutral sentence, (b) the bare rule, without a word about the mistake, and (c) a false cause.

## Game and model

In TextCraft the agent gets a target item and a list of recipes. It types commands to get and combine ingredients, and it wins when it holds the target item within 50 steps. When the amounts in a command are wrong, the game only answers "Could not find a valid recipe". This is the old, vague answer, as in [TEXTCRAFT-LOOP-V1](../../data/lab/textcraft-loop-v1/README.md). The model is Qwen3-4B-Instruct-2507 (FP8) at temperature 0.7. The note is in the prompt at every step, always at the same place. The random seeds are new, and the same for all five versions.

## Five versions

Version 1 has no note. The notes of versions 2 to 5 begin with the same three lines. This is the note for the first task on our list:

```text
Note from an earlier game:
The command 'craft 16 stone bricks using 64 stone' was answered 'Could not find a valid recipe for stone bricks'.
Later in that game the command 'craft 8 stone bricks using 8 stone' worked.
```

Only the sentence after them differs:

1. **none:** no note at all
2. **neutral:** "Both commands were written in the same earlier game, which was played some time before the one that you are playing now."
3. **rule:** "In every craft command, the amounts have to be those of the item's crafting command or a whole multiple of them."
4. **true cause:** "The first command was refused because its amounts were not those of the item's crafting command or a whole multiple of them."
5. **false cause:** "The first command was refused because the inventory did not hold enough of the ingredients yet, although all the amounts were right."

In each task the notes 2 to 5 have the same number of tokens.

## Tasks and notes

- **76 tasks.** 96 tasks of TEXTCRAFT-LOOP-V1 qualified: in at least one lost game, without memory or with filler, the model had sent at least three commands for a listed recipe in which only the amounts were wrong. 20 of the 96 were used in our pilot and are not counted here. We play all the others.
- **The two commands of a note** come from those recorded games. The first is a command in which only the amounts were wrong, although the inventory held everything it named. The second is the first command for the same item that worked.
- **No answers in the note.** The note comes from another task, with no recipe in common, and its item is not needed in the new task. The numbers of either command, taken together, would not make anything that is needed there.
- **"Not enough ingredients" is false in both senses:** the inventory held enough for the command as written and for one full batch of the recipe.
- **39 items serve as sources,** 37 of them for two tasks each and 2 for one. A program with a fixed seed assigned them and spread them evenly. Because items are shared, we also give an interval that resamples whole groups of tasks with the same source item.
- In 41 of the 76 notes both commands use exactly the same ingredients and amounts, and only the number of items to make differs.

## Games

76 tasks × 5 versions × 3 games = **1140 games**, up to 16 at a time. All tasks get their first game, then the second, then the third; the order of tasks and of versions is random. A short technical test (2 tasks, 4 steps per game) came first and is not counted.

An answer may have at most 2048 tokens, as in the pilot. An answer that is cut off before it holds a full command costs the agent a step, so we report how many were cut off in each version. The limit cannot change after the first game.

An interrupted game is played again from its start with the same seeds. We report how many starts were lost this way in each version. Totals and comparisons are computed only when all 1140 games are complete. The program first replays every game and stops if one step differs.

## What we count

One number per task: the mean of its 3 games in one version minus the mean in the other. We average these over the 76 tasks. Each comparison gets a 95% t interval over tasks. The comparisons in the first three groups below also get a 95% interval that draws whole groups of tasks sharing a source item (4,000 draws). P values are two-sided and come from random sign changes (20,000 draws).

- **Main comparison:** games won, **true cause − neutral**. It is shown to be better if both intervals lie above zero, and worse if both lie below. Otherwise we write "not shown". We give both intervals in any case.
- **Second group, four comparisons with one Holm correction:** true cause − rule and true cause − false cause, each for games won and for wrong amounts. A wrong amount is a craft command with the right ingredients and wrong numbers; we count them per game, and small typing errors in names do not matter.
- **Third group, two comparisons with their own Holm correction:** rule − neutral and false cause − neutral, games won.
- In the second and third group a comparison is shown if its corrected p is below 0.05 and the interval that draws source groups lies on the same side of zero as the difference.
- **Description only, no verdict:** every note against no note; answers cut off; how often the first attempt with the right ingredients also had the right amounts; the 41 tasks named above and the other 35; the main comparison without 8 notes (see the limits).

**What this size can find.** Judging by the spread in the pilot, a true main difference of about 10 points would be found with a chance of about 80%. This is a rough estimate from 20 tasks. The other differences may be smaller. If we do not show one, we call it undecided, not equal.

## How we will read the result

The program picks the first row that fits, from the top. The table uses games won only. "Beats" means shown to be better, as defined above. "Within 10 points" means that the whole t interval of true cause − rule lies between −10 and +10; that is not a proof that the two are equal.

| Result | What follows |
|---|---|
| 1. The true cause beats the neutral sentence and the rule | Store the sentence with the cause. Next question: does a cause written by the agent itself help? |
| 2. The rule beats the neutral sentence, and at least one of these holds: the true cause is worse than the rule, it is within 10 points of the rule, or it does not beat the neutral sentence | A short rule is enough |
| 3. The true cause beats the neutral sentence but is worse than the rule, and the rule is not shown to beat the neutral sentence | No change in our advice; we report both |
| 4. The true cause beats the neutral sentence, and no row above fits | No change in our advice |
| 5. Of the three, only the false cause beats the neutral sentence | No advice; we read the games first |
| 6. None of the three is shown to beat the neutral sentence | We end this line of work for this model |

Whatever the row, we add:

| Result | What we write |
|---|---|
| The false and the true cause both beat the neutral sentence, and the true one is not shown to beat the false one | A sentence about the amounts helps; we have not shown that it must be true. We then have no ground to demand that causes are checked, but this does not prove that truth does not matter. |
| Both beat it, and the true one also beats the false one | A sentence about the mistake helps, and a true one helps more. |
| The false cause is worse than the neutral sentence | A cause may be stored only after the game has confirmed it. |

We say that the false cause does harm only in that last case, not when it merely does worse than the true one. If the intervals show the main difference but its p value is 0.05 or more, we add a warning that the result depends on the method.

We compare particular sentences, so we will write "the sentence with the true cause", not "knowing the cause".

## What we had seen by then

- **The pilot, before the plan was written** (28 December, 20 other tasks, two games per task and version, not published). It served to check the notes and to choose the number of games, not to say which note is better. It had no rule version.

  | Pilot | Games won, of 40 | Wrong amounts per game | Answers cut off |
  |---|---:|---:|---:|
  | none | 11 | 20.7 | 4% |
  | neutral | 11 | 16.0 | 19% |
  | true cause | 19 | 10.9 | 24% |
  | false cause | 17 | 18.9 | 15% |

- **A deviation from the plan.** During the run we were to look only at the number of games and at failures. In technical checks the lab's AI coordinator also saw the version and the number of steps of 14 single games, some of their steps, and the share of answers cut off over all versions together (20 to 21%). A game that ends before step 50 was won, so the outcome of several of these games was visible.
- The program stores the outcome of each game. To our knowledge nobody has added up wins, in total or by version.
- The tasks, the notes, the rules of this plan and the token limit have not changed since the first game. The program compares its files with the frozen list and refuses to play or to compute the result if they differ.
- Before the first game we dropped the restriction to night hours. On 30 December at about 08:12 UTC a power cut stopped 16 games; they start again from the beginning.

## Limits

- One small model, one game, one kind of mistake. A program that knows the rules wrote the cause; the agent itself often gives a wrong one ([our study](../../data/lab/textcraft-reason-first-219-qwen3-4b/README.md)).
- The rule and the true cause repeat a sentence that is already in the rules of the game. A gain may be a reminder.
- The sentences differ in more than truth. The rule does not mention the mistake. The false cause says two things: that ingredients were missing and that the amounts were right. The true cause also states the rule. So "true cause − false cause" compares whole sentences, not truth alone.
- In 65 of the 76 notes the two commands have different proportions, so a careful model could notice that "all the amounts were right" cannot be true. If the false cause does no harm here, that does not make false causes safe.
- In notes 6, 7, 13, 17, 39, 60 and 68 the ingredients would not have been enough for the number of items the agent asked for. In note 64 the later good command needed more than the agent had at the time of the mistake. In all eight the game refused the first command because of its amounts. We also report the main comparison without these 8 tasks.
- Fewer wrong amounts can simply mean fewer craft commands. We therefore also report how many commands with the right ingredients there were and how many games had none. A drop alone is not better understanding.
- In the pilot, answers were cut off more often with a note than without one. That is why comparisons with "none" are description only.
- The tasks were chosen because earlier games on them were lost, so "none" is played again. The result is about such tasks.
- After the result is computed we read at least 15 recorded games by hand, 3 of each version, drawn with a fixed seed.

## Frozen files

The frozen set has 43 files. Its identifier, `bab377d9ee6880d4`, is the start of the SHA-256 of the full list (`bab377d9ee6880d42da982c7b5829978a419ffd3fea6804312cd3ec751a7c58e`). The 19 files below belong to this study; `PLAN.md` is the Polish original. The other 24 are the code of the game, the prompt and the memory, the pool of tasks, and the tasks and games of the pilot. This page is not part of the set.

```text
38109331dec71c59d1ff4187bea2e7bec049177623744533aeff9bcd6bb7bc16  PLAN.md
e3b5cbfd9a1f91182b31f3a78e0b2e369ad34a06ed2fc2a79348830abce18e9e  NOTATKI.md
c08951d7da9946a9ff48e3db1e51b837c6d23ce6fd95532a1b3379eed97207f6  zadania.jsonl
22a44b447426920eb33a239593ee8094d3860da4737a809e197d00b091339830  przyczyny.py
9c1539e5e36466006cb2459f7f6890fd5716174c429e1c6a2044e70efc5166ac  zrodla.py
3d5745b16534fe67703cf47fcc45970b1d94c7e3120dbed0c9a97c60695ff355  material.py
2c0e6e2cd59fd5eb1d94ab0dd0163a31a744c9a766a184202e933d41618f0336  zetony.py
8c9324459a68ad80317a0d580de68057da44f5f4d57ed5836d8b08e90560998f  gry.py
1d2aee0417b0ac480d904d6f6e1b795758922e701db190122fb2df363cea0e8a  limit.py
f1f285b018f0506fe9b5d60286cb3ee80414a0e9b2f560aed3cbc259b2eccf1f  ilosci.py
4c9659392af67b67444aa2436da0594b6b18d8b8fad7b70aa346a0d9cc7ac1c1  analiza.py
d5d8bb7626a8e38c3bd37de5c3ed8a5e280de10b6a88d46b7ac98cfea9d8ef58  sprawdz_probe.py
d27e688dc280cfa7618e2699afd18976e8eacdfb22a582317c3ebcebcd8599dd  zestaw.py
c0823336094d1a691dd2e826602bb0ee02fde33c3b02b7b013329926f8613a28  calosc.sh
162b0f684f3a488f6b403075680199f176087d6d3294ad97a4048d6057d8ae3c  model.sh
f4c7ee1ece89814b8bc10cd616532615fe8762e07d8140318c98dc05adf356db  serwer.sh
ee482e70bfa975335daaeffc51e04f4220c03000f8bc52daabea25bb19634ce2  noc.sh
3ed26e56eb4e40cb4d731e5e170955b7d03de05ec5486ef291e950aa119ba250  LIMIT
aaeb5c204b99aad2b4dcec0961d8e4481cabb8fda35081ecad210d6c4de86164  MODEL.txt
```

**Games saved so far.** This is a snapshot, not part of the frozen set: at 09:32 UTC on 30 December the file with the games of this study held 523 games in 96,316,616 bytes. The SHA-256 of these bytes is `3b43a16d4a82a0aa6a0283da2e16b11717fc34b6b3c8fe31d37b83cdcdb8a175`. New games are only added at the end.
