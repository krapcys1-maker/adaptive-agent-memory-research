# Does the true cause of a mistake, written in a note, help an agent win its next game?

Run from 29 to 31 December 2026 on one RTX 3060. Model: Qwen3-4B-Instruct-2507 (FP8). Game: TextCraft, 76 tasks, 1,140 whole games.
The [plan](../../../tools/textcraft_syntax/NEXT_GAME_PLAN.md) was fixed before the first game. It became public during the run, when 523 games were saved, not before it.

An agent gets a note from an earlier game about another item. The note shows a crafting command that was refused because its amounts were wrong, and a later one that worked. We changed only the last sentence of the note: a neutral sentence, the bare rule about amounts, the true cause of the mistake, or a false cause.

**Short answer.** We have not shown that the true cause helps. With it the agent won **43.4%** of its games, with the neutral sentence **36.4%**: **+7.0 points** [−1.8, 15.8]. The bare rule won **46.9%**, **+10.5 points** [2.3, 18.7] over the neutral sentence. By our plan that counts as shown, but it is a second-line result: if we correct over all seven comparisons instead of within its group, p is 0.096.
**Whether the rule or the true cause is better is open** (true cause − rule: −3.5 points [−11.5, 4.5]). A false cause gave no gain that we could see (−0.9 [−8.3, 6.6]).
So for this model we would store a short rule, because it is the only sentence with a shown gain, and not because we know that it beats the cause. This is one small model in one game.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Games won of 228 with each note: none 33%, neutral sentence 36%, false cause 36%, true cause 43%, bare rule 47%.">
</picture>

## The notes

All notes of a task begin with the same three lines. This is the first task on our list:

```text
Note from an earlier game:
The command 'craft 16 stone bricks using 64 stone' was answered 'Could not find a valid recipe for stone bricks'.
Later in that game the command 'craft 8 stone bricks using 8 stone' worked.
```

| Version | Last sentence |
|---|---|
| **none** | no note at all |
| **neutral** | "Both commands were written in the same earlier game, which was played some time before the one that you are playing now." |
| **rule** | "In every craft command, the amounts have to be those of the item's crafting command or a whole multiple of them." |
| **true cause** | "The first command was refused because its amounts were not those of the item's crafting command or a whole multiple of them." |
| **false cause** | "The first command was refused because the inventory did not hold enough of the ingredients yet, although all the amounts were right." |

## Results

| Version | Games won, of 228 | Wrong amounts per game | Answers cut off |
|---|---:|---:|---:|
| none | 75 (32.9%) | 13.9 | 8.3% |
| neutral | 83 (36.4%) | 13.2 | 19.6% |
| rule | 107 (46.9%) | 9.4 | 21.4% |
| true cause | 99 (43.4%) | 9.5 | 27.6% |
| false cause | 81 (35.5%) | 12.8 | 19.6% |

| Group | Planned comparison | Difference, 95% interval | p | p, corrected in its group | By the plan |
|---|---|---:|---:|---:|---|
| 1 | **Main:** true cause − neutral, games won | **+7.0** [−1.8, 15.8] | 0.144 | | not shown |
| 2 | true cause − rule, games won | −3.5 [−11.5, 4.5] | 0.449 | 0.898 | not shown |
| 2 | true cause − false cause, games won | +7.9 [0.5, 15.2] | 0.050 | 0.151 | not shown |
| 2 | true cause − rule, wrong amounts per game | +0.1 [−1.3, 1.5] | 0.852 | 0.898 | not shown |
| 2 | true cause − false cause, wrong amounts per game | **−3.3** [−4.9, −1.6] | 0.0003 | 0.001 | shown |
| 3 | rule − neutral, games won | **+10.5** [2.3, 18.7] | 0.016 | 0.032 | shown |
| 3 | false cause − neutral, games won | −0.9 [−8.3, 6.6] | 0.901 | 0.901 | not shown |

The plan corrects p for the number of comparisons within a group (Holm): four in group 2, two in group 3. Games won are in percentage points. The unit is a task: the mean of its three games in one version minus the mean in the other. The intervals that draw whole groups of tasks with the same source item are nearly the same ([`numbers.txt`](numbers.txt)). "Not shown" means undecided, not equal.

By the reading table of the plan this is its second row: a short rule is enough. The plan reads it from "the rule beats the neutral sentence, and the true cause is not shown to beat the neutral sentence".

**Against no note** (in points; described only, no correction): rule +14.0 [5.7, 22.4], true cause +10.5 [1.3, 19.8], neutral +3.5 [−3.8, 10.8], false cause +2.6 [−5.3, 10.6].

## What we saw in the games

All of this is a description, made after the run.

- **Most wrong amounts are the same command again.** Of all commands with wrong amounts, 81% to 88% repeat, word for word, a command that the game had already refused in that game for its amounts. The rule and the true cause go with fewer such commands, but they do not stop the repeating. In one lost game with the rule in its note, the same command with wrong amounts was sent 37 times.
- **A note makes the model write more.** Its answers hit the limit of 2,048 tokens in 8% of the steps without a note and in 20% to 28% with one, most often with the true cause. An answer that is cut off before it holds a command costs a step. This may have cost the true cause some games; we cannot say how many.
- **The false cause changes the language.** 36 of its 228 first answers contain Chinese characters, against 0 to 3 in the other versions. We do not know why.
- **The main comparison without 8 notes** in which the ingredients would also have run short, for the number asked for or for the later good command: +6.4 [−3.2, 16.0].

## What this does not show

- That causes are useless. The main difference is positive and its interval reaches +15.8. We planned to find about 10 points with a chance of about 80%, so a smaller gain can easily be missed.
- That a false cause is safe. We only did not see a loss. In most notes the two commands themselves speak against it.
- That knowing the cause matters. The rule and the true cause repeat a sentence that already stands in the rules of the game, so a gain may be a reminder. The sentences also differ in more than truth.
- Anything about causes that an agent writes itself. Here a program that knows the rules wrote them. The same model named a true cause in only 25% to 39% of its own explanations ([our study](../textcraft-reason-first-219-qwen3-4b/README.md)).
- Anything about other models, games or kinds of mistake. The tasks were chosen because earlier games on them had been lost.

## How it was done

- 76 tasks × 5 versions × 3 games, temperature 0.7, at most 50 steps, up to 16 games at a time. The seeds are the same for all five versions. The run was not repeated.
- A power cut on 30 December stopped 16 games. They were played again from their start with the same seeds: 1, 3, 5, 3 and 4 in the order of the table.
- Before it counted anything, the frozen program replayed all 1,140 games and compared every step.
- After the run the lab's AI coordinator counted the wins and five of the differences again with other code and read 15 games, 3 of each version. Another AI model of the lab counted all games again. No human checked the games.
- **One deviation from the plan.** During the run we were to look only at the number of games and at failures. In technical checks the coordinator also saw the version and the number of steps of 14 single games, so the outcome of several of them was visible. The [public plan](../../../tools/textcraft_syntax/NEXT_GAME_PLAN.md#what-we-had-seen-by-then) tells what it had seen by 30 December. Nothing in the study was changed after that.
- The games up to the public snapshot of 30 December are unchanged: the first 96,316,616 bytes of our file still have the SHA-256 in the plan. That file holds the full answers (207 MB) and is not here; ask if you need it.

## Check it

```sh
python -B data/lab/textcraft-next-game-76-qwen3-4b/check.py
```

It compares the frozen files with the public plan, checks that every game is there once and that each outcome follows from the last reply of the game, and recomputes [`numbers.txt`](numbers.txt). It does not play the game: which commands have wrong amounts comes from the frozen code.

| File | Content |
|---|---|
| `games.jsonl.gz` | the 1,140 games: every command, the reply of the game, whether its amounts were wrong, tokens, and whether the answer was cut off |
| `starts.csv` | every start of a game, also the 16 that were interrupted |
| `frozen/` | the 19 files of this study as listed in the plan, with the tasks and notes in `zadania.jsonl`; `SHA256SUMS.txt` is the whole frozen list and `RESULT.txt` what the frozen program printed. The code is there to read, not to run: comments are in Polish, and it expects the folders of our computer |

In the data the versions are called `brak` (none), `obojetna` (neutral), `regula` (rule), `prawdziwa` (true cause) and `falszywa` (false cause).
