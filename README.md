# Does memory help LLM agents?

**Adaptive Agent Memory Research** lets the same model play the same games with no memory, with neutral filler of about the same length (a placebo) and with solved examples from earlier games. Then we count wins. The games are household tasks in ALFWorld, crafting in TextCraft and science tasks in ScienceWorld. We publish the results game by game, also when memory does not help.

<a href="https://codespaces.new/krapcys1-maker/adaptive-agent-memory-research?quickstart=1"><img src="assets/promo/button-check.svg" height="36" alt="Check a result in your browser"></a> <a href="https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84"><img src="assets/promo/button-task.svg" height="36" alt="Pick a task"></a> <a href="https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/179"><img src="assets/promo/button-gpu.svg" height="36" alt="Lend a GPU"></a> <a href="#what-we-have-learned"><img src="assets/promo/button-results.svg" height="36" alt="Read the results"></a>

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="assets/promo/front-dark.svg">
  <img src="assets/promo/front-light.svg" width="100%" alt="In six ALFWorld comparisons across four models, two solved examples with a similar goal raised the share of games won within 20 steps over both no memory and filler, with three plays per game. The exact shares are in the table below.">
</picture>

**The catch:** part of the gain is speed. With 50 steps instead of 20, the lead over no memory on the 285 games shrinks to 7 to 21 points. After 50 steps in the four new rooms, neither Qwen model showed a clear advantage over a short written rule (+5.7 and −4.5 points).

**New in December: how should a memory be written?** In each row a small model (Qwen3-4B) plays the same games, and only its memory changes.

| Change to the memory | Without it | With it |
| --- | --- | --- |
| [Say when a lesson applies](data/lab/alfworld-lesson-misfit-302-qwen3-4b/README.md): "when the task asks for a clean object" in front of it (108 cleaning games) | 54.6% won | **97.2% won** |
| [Delete old notes, but keep the lesson one of them holds](data/lab/alfworld-old-lesson-121-qwen3-4b/README.md) (121 games) | 7.4% won | **41.3% won** |
| [Put a date on every note](data/lab/alfworld-dated-notes-217-qwen3-4b/README.md) (180 games, first move only) | 15.6% went to the right place first | **86.7% did** |

One model, one game, 20 steps. In the second row almost all of the gain is in games where something has to be cooled. Whole games gained less from dates: 6.7 points. The details are in the list below.

<details>
<summary><strong>The numbers behind the chart, and seven limits</strong></summary>

The claims for each set of games in this table were fixed in public before its first game.

| Games | Model | No memory | Filler (placebo) | Random examples of the same task type | Two examples with a similar goal |
| --- | --- | --- | --- | --- | --- |
| 285 unused `train` games | [Qwen3.5-9B](data/lab/alfworld-confirm-285-qwen35-9b/README.md) | 46.8% | 48.7% | 67.8% | **75.9%** |
| 285 unused `train` games | [Qwen3-4B](data/lab/alfworld-confirm-285-qwen3-4b/README.md) | 34.3% | 33.1% | 39.1% | **53.8%** |
| 285 unused `train` games | [Llama-3.1-8B-Instruct](data/contrib/confirm-llama31-8b-hoyant-su/README.md), run by @Hoyant-Su | 22.2% | 19.5% | 21.9% | **31.2%** |
| 134 `valid_unseen` games, four new rooms | [Qwen3.5-9B](data/lab/alfworld-unseen-134-qwen35-9b/README.md) | 37.3% | 35.8% | 60.9% | **67.2%** |
| 134 `valid_unseen` games, four new rooms | [Qwen3-4B](data/lab/alfworld-unseen-134-qwen3-4b/README.md) | 28.9% | 25.4% | 37.1% | **49.5%** |
| 134 `valid_unseen` games, four new rooms | [gpt-6-luna](data/lab/alfworld-place-or-procedure-134-luna/README.md), second use of these games | 60.7% | 62.4% | not run | **87.3%** |

- **Part of the gain is speed.** Over the whole game of 50 steps the lead over no memory on the 285 games is 21.4 points (Qwen3.5-9B), 10.8 (Qwen3-4B) and 7.4 (Llama). gpt-6-luna wins 93% of its plays without memory by then.
- **Which example helps depends on the model.** Any solved game of the right type gave Qwen3.5-9B most of its gain. Qwen3-4B and Llama needed a similar goal.
- **A short rule is a strong rival.** In the four new rooms the examples beat a rule for the task type within 20 steps only with Qwen3.5-9B (+13.4 points; Qwen3-4B +6.7, open). Over 50 steps neither model shows a lead, and with Qwen3-4B the rule is 4.5 points ahead (open).
- **Four rooms are few.** 77 of the 134 games are in one kitchen. Over 50 steps Qwen3.5-9B gained 39.4 points there and 2.3 (−2.9 to +7.6) in the other three rooms. Grouped by room, 4 of the 8 confirmed claims of the two Qwen models have an interval that contains 0.
- **The wording of the goal matters.** In 137 `train` games that need an object cleaned, heated or cooled, "clean some mug and put it in cabinet" was won far more often without memory than "put a clean mug in cabinet": 60.6% against 11.9% with Qwen3-4B and 47.0% against 20.7% with Qwen3.5-9B, within 50 steps. Two similar examples added more points under the second wording (a wording that starts lower has more room to gain; of the games lost without memory the examples saved, net, 10.5% and 52.8% under the first and 45.0% and 69.3% under the second) ([data](data/lab/alfworld-goal-wording-137/README.md)).
- **Place or procedure?** With gpt-6-luna the full examples beat their places alone by 10.4 points (97.5% interval 4.7 to 16.2). Which half matters more is open. Most of that lead is in one kitchen, 77 of the 134 games; in the other three rooms it was 4.7 points (−1.7 to 11.1) ([data](data/lab/alfworld-place-or-procedure-134-luna/README.md); [recounted from the raw records](data/contrib/yisuanwang-place-or-procedure-recount-2026-12/README.md) by @yisuanwang).
- **Do the examples have to stay in the prompt?** On 300 `train` games with Qwen3-4B, showing them only in the first five steps gave +9.7 points over no memory (2.9 to 16.4) within 50 steps. Whether that is as good as every step is open ([data](data/lab/alfworld-first-steps-300-qwen3-4b/README.md); [recounted from the raw records](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/518#issuecomment-8115624178) by @utjiachenli2001).
- **Is a date on a note enough?** In 180 `train` games Qwen3-4B got five notes about where each object had been, one of them current. With dates the first place it visited was the current one in 86.7% of the games, without them in 15.6%. Over whole games of 20 steps the dated list won 6.7 points more (2.2 to 11.4), and a list of only current notes about the same as the dated one (+0.8, −3.3 to +4.6). The plans were not public before these two runs ([first move](data/lab/alfworld-dated-notes-217-qwen3-4b/README.md), [whole games](data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/README.md)).
- **Is there a way without dates?** Same games and model, only the first place visited, plan public before the run. Listed from oldest to newest, the notes led to the current place in 24.7% of the plays, and in 81.4% once a sentence said how the list was ordered (+56.7 points, 49.4 to 63.9). Dates on that list gave 90.3%. Listed from newest to oldest, with a sentence that says so, it was only 51.1% ([data](data/lab/alfworld-note-order-180-qwen3-4b/README.md)).
- **What if the newest note repeats old information?** Two books, 53 questions, Qwen3-4B, no games; the plan was not public before the run. In 28 traps the newest note told how things had been long before. With the day of writing on every note the model was right in 21.4% of its answers. Adding who said it and how they know did not clearly help (+2.9 points, −12.1 to 17.9) and cost 31.2 points where the newest note was a real change. Adding the month from which the information dates gave +10.7 points (−3.6 to 25.0) when the model read that month itself, which is open, and +30.7 points (14.3 to 47.1) in an additional comparison with months that a stronger model had set with care. Whether the model compares the months we cannot say: the newest note showed two different months in every trap and in no real change, so plain distrust of such a note would be enough ([data](data/lab/novel-memory-dated-notes-53-qwen3-4b/README.md)).
- **Does deleting an old memory also delete what was learned from it?** In 121 `train` games Qwen3-4B got dated notes, one of them an old one that told of a mistake. With all old notes deleted, that one too, it won 7.4% of the plays; with the lesson kept and only the old places deleted 41.3% (+33.9 points, 25.6 to 42.6; plan public before the run). Keeping the whole dated history did about as well as keeping only the lesson. Almost all of the gain is in the cooling games; in the 58 cleaning games the lesson did not work ([data](data/lab/alfworld-old-lesson-121-qwen3-4b/README.md)).
- **How must a lesson be written so that the agent acts on it?** In 50 `train` games where something has to be cleaned, Qwen3-4B won 2.0% of the plays with the lesson "always clean the fork in the sinkbasin first". With "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean" it won 50.0% (+48.0 points, 34.8 to 59.7; plan public before the run). General words alone or the correction alone did little. Every lesson fitted the game ([data](data/lab/alfworld-lesson-wording-50-qwen3-4b/README.md)).
- **Does a lesson need its story?** In 90 `train` games where something has to be cooled, Qwen3-4B won 75.6% of the plays with a note about a lost game that ends in "always cool the mug in the fridge first, ...", 61.5% with that advice alone (14.1 points fewer, 5.2 to 23.1) and 13.3% with the same note and a neutral sentence in place of the advice. A note that only says there was a fridge did not help. Writing "solved" instead of "did not solve", with the same advice, made no large difference (+1.1, −5.2 to 7.8). The advice fitted every game. Plan public before the run ([data](data/lab/alfworld-lesson-story-90-qwen3-4b/README.md)).
- **Which part of the story helps a lesson?** Same 90 games, new answers of the model, plan public before the run. Qwen3-4B won 75.8% of the plays with the whole note and 60.8% with the bare advice. Two parts of the note made up the gap: the sentence "you played another game and did not solve it" (8.2 points, 3.3 to 13.2) and the line with the task of that game (6.5 points, 0.3 to 12.9). The second is less certain: in two checks its interval reaches 0. The word "Note:" alone made no large difference. Most of the gain is in one of the two lessons ([data](data/lab/alfworld-lesson-parts-90-qwen3-4b/README.md)).
- **Does a lesson do harm where it does not fit?** Qwen3-4B got the lesson about cleaning in 147 `train` games where something has to be heated and in 47 where nothing has to be done to the object. No large difference in games won: 42.9% of the heating plays with it, 43.2% without (−0.3 points, −8.8 to 11.1). In the other games there was no needless trip to the sink. A loss of up to about 9 points is not ruled out, 11 without 20 games that the model misread. In 108 cleaning games the same lesson won 54.6%, and 97.2% once "when the task asks for a clean object" stood in front of it (+42.6 points, 32.6 to 55.6); "always clean the object in the sinkbasin first" won 9.7%. Plan public before the run ([data](data/lab/alfworld-lesson-misfit-302-qwen3-4b/README.md)).
- **Which part of those words helps?** Same model, new plays of the same 108 cleaning games, plan public before the run. The gain came back: 95.4% of the plays won with "when the task asks for a clean object, ..." and 51.4% with the lesson alone (+44.0 points, 34.0 to 55.7). "Some tasks ask you for a clean object: ...", which states no condition, won 89.8%, 22.2 points (12.5 to 32.4) more than an opening of the same length that says nothing about the task. A condition in general words won 76.4%; whether it beats that opening is open. So the two openings that speak of a clean object worked best here; whether the shared words, the hint that the rule applies or the clearer object does it, we cannot say. In 127 heating games, where the lesson does not fit, the version with the condition made no large difference (−4.2 points, −9.6 to 1.0), but after the run we saw that it won fewer plays in the 99 games that do not end at a fridge (−8.8, 95% interval −13.1 to −4.2) ([data](data/lab/alfworld-lesson-condition-235-qwen3-4b/README.md)).
- **Does that hold in other games, and what does it cost where the lesson does not fit?** Qwen3-4B, 300 other `train` games; the plan was not public before the run. In 150 cleaning games 95.7% of the plays were won with openings such as "when the task asks for a clean object: ..." and 64.7% with openings of the same length that say nothing about the task (+31.0 points, 23.2 to 40.1; each kind in three wordings). Openings such as "some tasks ask you for a clean object: ..." won 93.7%; whether "when" is better is open (+2.0, −2.7 to 7.0). In 150 heating games, with one lesson about cleaning and one about cooling, the cost of the opening is open (−2.5 points, −9.0 to 3.9). There the lesson about cooling went with fewer wins than no lesson (46.7%): 31.7% with "when", 36.3% with the neutral openings. We had planned no verdict on that, so it needs its own test ([data](data/lab/alfworld-lesson-when-300-qwen3-4b/README.md)).
- **A mistake written down as a fact, a ban or advice.** In 179 new `train` games that need an object cleaned or cooled, a note that only says what went wrong in another game won more than filler: 7.3% against 1.3% with Qwen3-4B and 50.3% against 16.9% with Qwen3.5-9B, within 50 steps. Written as advice ("always clean the fork first") the same mistake won 16.8% and 58.1%. For Qwen3.5-9B the lead of the advice over the fact (7.8 points, 1.3 to 14.3) needs a third repeat that we could finish only after raising the limit of money during the run, when the results of Qwen3-4B were known; with two repeats it is open. Plan public before the run ([data](data/lab/alfworld-failure-note-179/README.md)).

In the earlier studies, agents solved more tasks with **two similar examples** than with the placebo. Over **no memory at all** the gain was often smaller. When Claude Haiku 5.5 could play the whole game, it was 5 to 7 points in ALFWorld and 2.5 points in a TextCraft study: in those two games, for that model, examples mostly saved steps. With the released memory package on fresh ALFWorld games (V6-W2), Qwen3-4B showed **no clear gain**. In ScienceWorld, one walkthrough of the same task raised Claude Haiku 5.5 from 44 to 57 solved of 72 test variations; that study had no placebo ([data](data/lab/scienceworld-walkthrough-haiku-v1/README.md)).

[Chart generator](scripts/make_front_chart.py)

</details>

## You can help with what you have

| You have | You can do | Open tasks |
| --- | --- | --- |
| 15 minutes and a browser | Check one published number against its source | [quick start](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3Aquick-start) |
| An evening and a laptop | Try to break one of our newest results | [no GPU needed](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3Ano-gpu-needed) |
| An API key and a few dollars | Test one more model on 40 games ([guide and cost](tools/alfworld_ladder/rule_v2/API_CELL.md)) | [API key](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3Aapi-key) |
| A 12 GB GPU | Ask for a placebo check of 20 games, about two hours | [GPU board](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/179) |
| A 24 GB GPU or more | Run a full study that fits your card | [long GPU jobs](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3Agpu-volunteer+label%3Aeffort%3AL) |

Useful work is credited by name, and it can make you a co-author of the next report ([the rules](AUTHORSHIP.md)). The first report takes new contributions until **6 January 2027, 23:59 UTC** ([what counts and where to start](https://github.com/krapcys1-maker/adaptive-agent-memory-research/discussions/605)). A mistake you find in our results counts as much as a new run.

**People behind the results**

| Who | What they did |
| --- | --- |
| [@kangtegong](https://github.com/kangtegong) | Full studies on Qwen3.5-9B: [rules or examples](data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md), [similar or random examples](data/contrib/relevance-qwen35-9b-kangtegong/README.md), [outdated places](data/contrib/stale357-kangtegong-2026-12/README.md) |
| [@Hoyant-Su](https://github.com/Hoyant-Su) | The 285-game confirmation on [Llama-3.1-8B-Instruct](data/contrib/confirm-llama31-8b-hoyant-su/README.md) |
| [@Yusyer174](https://github.com/Yusyer174) | Recomputed [V5B and V6](data/contrib/Yusyer174-final-interval-recheck-2026-12/README.md), [RULE-V2 and RT-SWAP](data/contrib/yusyer174-rule-v2-rt-swap-recheck-2026-12-13/README.md), [HARD and COMPOUND](data/contrib/yusyer174-hard-compound-interval-recheck-2026-12-13/README.md) with separate code |
| [@2018cx](https://github.com/2018cx) | A validated GPU cell and an outside [check of the retrieval package](data/contrib/2018cx-v5b-parity-recheck/README.md) |
| [@moxclaw](https://github.com/moxclaw) | Found that our "95%" interval label [was wrong](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231) |

[Everyone who helped](CONTRIBUTORS.md)

## Five questions, five short answers

| Question | What we found |
| --- | --- |
| [Can an LLM agent learn from its own successful runs?](docs/questions/own-experience.md) | Claude Haiku 5.5 did: +17.7 and +21.3 points over placebo in two studies. In Qwen3.5-9B its own runs helped less than expert ones (one run). |
| [Should agent memory store rules or worked examples?](docs/questions/rules-or-examples.md) | Two examples beat a short rule in Claude Haiku 5.5 and Qwen3-4B when games were scored at step 20. A run on Qwen3.5-9B agrees. |
| [Do irrelevant examples help an LLM agent?](docs/questions/irrelevant-examples.md) | Mostly not measurably, and less than relevant ones in four of five studies. In RELEVANCE-4B, random examples of another task type showed no clear gain. |
| [Why does an agent memory benchmark need a placebo?](docs/questions/placebo-control.md) | Filler is not neutral: in one study it went with 10 points fewer solved tasks. |
| [What happens when an agent's memory is out of date?](docs/questions/outdated-memory.md) | A stale note hurt three models in a crafting task, even with a reminder to check it. |

[Method](#how-we-work-the-ladder) · [Open problems](#open-problems) · [All results](#lab-tables) · [How to help](#where-to-help-now)

## What we have learned

Two walkthroughs of similar tasks raised the success rate by **about 13 to 26 percentage points over placebo** in most studies. That number alone flatters memory. In several ALFWorld studies the filler scored below no memory (clearly so in RULE-V2), and the studies with Claude Haiku were scored, or in COMPOUND ended, at an early step. [Against no memory at all, with the whole game to play](#the-same-games-against-no-memory), the gain is much smaller.

**One exception was V6-W2.** On fresh games, the released memory package scored **+4.4 points over placebo**. Its 95% interval **−2.5 to +11.3** includes zero and stays within the registered equivalence margin of 12 points in either direction.

<details>
<summary><strong>Chart of the earlier studies</strong> · nine studies, how to read the intervals</summary>

<img src="assets/promo/results.svg" width="100%" alt="Solve rate over placebo for similar expert examples. The V6-W2 interval crosses zero. See chart values and sources below.">

**Reading the chart.** Each dot shows the difference over placebo. Lines show intervals, and not all of them are 95% intervals. A study that compares several conditions with the placebo draws wider lines, so that the chance of any false finding stays near 5% for all its comparisons together.
Taken alone, the lines are 98.3% intervals in HARD, REP and RULE-V2, 97.5% in SELFBANK, and 95% in V6-W2. For COMPOUND and RT-SWAP the chart draws 95% intervals clustered by target, while their packages list 97.5% intervals that treat tasks as independent. [V5B](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md) (99.5%) and [V6](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md) (98.4%), marked \*, also allow for looking at the data early. Thanks to @moxclaw, whose [audit (#231)](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231) found that our "95%" label was wrong.

Rows cover different games, models and settings, so do not compare them as a ranking. The ALFWorld games with Claude Haiku were scored at step 20, so a gain there can mean finishing sooner. In RULE-V2 the placebo itself scored 10.0 points below no memory.

</details>

### The same games against no memory

| Study | As scored, over placebo | As scored, over no memory | Whole game, over no memory |
| --- | --- | --- | --- |
| V5B | +16.9 | +10.9 (+2.7 to +19.2) | same |
| V6 | +13.0 | +7.3 (+0.6 to +14.0) | same |
| V6-W2 | +4.4 | −1.9 (−9.3 to +5.4) | same |
| HARD | +13.3 | +10.3 (+4.4 to +16.3) | +6.7 (+1.9 to +11.4) |
| REP | +14.0 | +10.7 (+5.0 to +16.3) | +5.3 (−0.2 to +10.9) |
| SELFBANK | +14.3 | +15.0 (+9.0 to +21.0) | +5.0 (+0.5 to +9.5) |
| RULE-V2 | +22.3 | +12.3 (+6.8 to +17.8) | +6.0 (+1.6 to +10.4) |
| COMPOUND | +26.0 | +26.3 (+19.7 to +32.9) | not measured |
| RT-SWAP | +25.0 | +23.3 (+16.2 to +30.5) | +2.5 (+0.2 to +4.8) |

<details>
<summary>How this table is computed</summary>

Studies of the chart above, in percentage points, with plain paired 95% intervals that treat games as independent. They are descriptive: not corrected for several comparisons, for interim looks (V5B, V6) or for shared targets (COMPOUND, RT-SWAP). The scoring step was fixed before each run: step 20 in HARD, REP, SELFBANK and RULE-V2, and 1.25 times the length of the expert solution, rounded up, in COMPOUND and RT-SWAP. The last column counts every win up to and including the last allowed step: 50 in ALFWorld (30 in REP), twice the length of the expert solution in RT-SWAP. COMPOUND games ended at the scoring step, so we do not know how a longer game would have gone. Recompute it with `python scripts/memory_vs_no_memory.py`.

</details>

### The checks we ask of others, applied to us

<details>
<summary>Same text length, same scoring, strong baseline, every attempt reported: where we stand</summary>

| Check | Where we stand |
| --- | --- |
| Same amount of text? | Yes against placebo, matched in Qwen tokens. In Claude Haiku tokens the ALFWorld filler is about 14% longer. No memory has no added text. |
| Same information? | **No, on purpose.** Examples carry facts that filler does not. Wrong-task examples and short rules test which part helps. Most examples come from an expert script, not from the agent. |
| Same model, step limit and scoring? | Yes, within each study. The limits themselves were tight for Claude Haiku, which favours anything that saves steps. See the last column above. |
| Strong baseline? | **Partly.** A short rule is our strongest simple rival. With the whole game to play, the lead of examples over it was not established for Qwen3-4B. We have not tested our package against other memory systems. |
| Every attempt reported? | Every study of our automated lab that reached its planned analysis is on this page, also those without a gain. Small pilots used to set up studies have no package here. V5B stopped at 201 games as its rule allowed; 95 runs of 24 further games had already started and are not in its table. In our unpublished logs of those runs, memory solved 16 of 24, placebo 11 of 24, wrong-task examples 13 of 24 and no memory 11 of 23 (one game was never played). |
| Other models and tasks? | **Partly.** Three main models, two more in one study each (Llama-3.1-8B-Instruct, gpt-6-luna), and three game environments. Several studies share games. @kangtegong ran several full studies on their own computers (RULE-V2 on Qwen3.5-9B, similar or random examples, outdated places, usual places), and @Hoyant-Su ran the 285-game confirmation on Llama-3.1-8B-Instruct; the others were run by the lab. |

</details>

### Studies in detail

<details>
<summary><strong>Before you cite the chart</strong> · shared games, filler length, TextCraft intervals</summary>

**Shared games.** HARD, SELFBANK and RULE-V2 share 300 games. REP includes 180 of the 201 games from V5B.

**Filler.** We matched it to the examples in Qwen tokens. In Claude Haiku tokens the ALFWorld filler is about 14% longer.

**TextCraft.** The chart uses the registered intervals clustered by target for [COMPOUND](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md) and [RT-SWAP](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md).
In 16 of 240 RT-SWAP tasks an example contained the full solution for one target. Excluding them, the lead over placebo was +23.2 points (+11.0 to +35.1). The full sample's lower bound only just clears the registered threshold and is sensitive to the bootstrap seed.

</details>

<details>
<summary><strong>Chart values and sources</strong> · percentage points over placebo</summary>

| Study | Difference and interval |
| --- | --- |
| [V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | +16.9 (+5.3 to +28.5), sequential |
| [V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | +13.0 (+4.9 to +21.1), sequential |
| [V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) | +4.4 (−2.5 to +11.3) |
| [HARD](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | +13.3 (+6.7 to +19.9) |
| [REP](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | +14.0 (+6.7 to +21.3) |
| [SELFBANK](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | +14.3 (+7.9 to +20.8) |
| [RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | +22.3 (+15.5 to +29.2) |
| [COMPOUND](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | +26.0 (+15.5 to +36.6), clustered |
| [RT-SWAP](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | +25.0 (+12.1 to +38.1), clustered |

SELFBANK and RULE-V2 show expert examples here. The next sections also cover the agent's own examples.

[Chart generator](scripts/make_readme_figures.py) · [Reproduce the results](REPRODUCE.md)

</details>

<details>
<summary><strong>ALFWorld with Qwen3-4B</strong> · walkthroughs, actions and controls</summary>

In [V3](data/lab/autolab-alfworld-ladder-r4-v3/README.md), adding filler changed how often the model returned an empty answer. Later experiments tracked action-format failures alongside task success.

**[V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md)** · 201 games

Retrieved walkthroughs scored **+16.9 percentage points** against token-matched placebo. Walkthroughs from unrelated task types scored **+1.5 points** against placebo. That second contrast met the study's equivalence rule.

**[V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md)** · 300 games

Full walkthroughs scored **+13.0 points** and actions alone **+13.7 points** against placebo. Abstract plans also scored **+13.0 points**, with a flagged action-format imbalance. The study compared each form with placebo.

**[V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md)** · 206 games

The released memory package scored **+4.4 points** against placebo on fresh games (95% interval **−2.5 to +11.3 points**). The interval stayed inside the registered equivalence margin of 12 points in either direction.

**[RELEVANCE-4B](data/lab/alfworld-relevance-v1/README.md)** · 300 games, scored at step 20

Two examples with a similar goal won **138** games, random examples of the same task type **102**, random examples of other types **71**, filler **74**. The lead of matching over same-type examples is **+12.0 points** (98.3% interval **+5.1 to +18.7**). Against an agent without memory from an earlier run on the same games it is **+20.7 points** at step 20; over the whole game that earlier run showed **+7.3**. In 193 games the agent first went to a kind of place where an example had found its object, against 47 with filler. It did so in 57 of the 116 games where that hint was wrong, too.

**[SHORT-4B](data/lab/alfworld-short-v1/README.md)** · 300 games, scored at steps 20 and 50

A short rule plus one sentence about where the object is usually found won **203** games, two full examples **187**, the rule alone **172**, no memory **154** (50 steps). The sentence added **+18.0 points** at step 20 (97.5% interval **+11.6 to +24.4**). Against the examples the short memory is at **+5.3 points** (**−1.6 to +12.3**): not shown to be better, but within the planned limit of 8 points, with 31% fewer tokens per game. Against the plain rule, 53 of the 54 extra wins at step 20 come from the 235 games where the named places were right. In the 53 tasks with two objects every memory won fewer games than none by step 50.

**[K0P](data/lab/autolab-alfworld-ladder-r4-k0p/README.md#instrument-check-cycle-1-primary-measure)** · 36 games

Natural-prose filler increased the rate of non-truncated answers without a valid action tag by **0.055 per step** versus the old filler. The preregistered instrument decision was **not better**. Solve rate was descriptive.

</details>

<details>
<summary><strong>Rules and the agent's own examples</strong> · ALFWorld at step 20</summary>

The Haiku and Qwen runs used different prompts. SELFBANK and the Haiku run of RULE-V2 used the same games with fresh runs.

**[RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md)** · Claude Haiku 5.5 · 300 games, scored at step 20

Two retrieved walkthroughs scored **+22.3 points** and two of the model's own earlier successful runs **+21.3 points** against placebo. A short rule for the task type, derived from the same walkthroughs, scored **+6.7 points** (98.3% interval **−0.0 to +13.4 points**, inconclusive). The placebo alone scored **10.0 points** below no memory.

**[RULE-V2 on Qwen3-4B](data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md)** · 300 games, scored at step 20

Two expert walkthroughs scored **+15.7 points** against the short rule padded with filler (adjusted 95% interval **+8.1 to +23.3 points**) and **+23.3 points** against placebo. The rule without filler scored **+7.7 points** against no memory (**+1.8 to +13.6 points**).

With 50 steps the lead over the rule was not established (**+4.0 points**, **−1.7 to +9.7 points**, descriptive). Whether the model's own successful runs match the expert ones stayed **inconclusive**. Answer format exceeded the project's tolerance for two comparisons at step 20. These were expert walkthroughs versus the padded rule and the bare rule versus no memory. @kangtegong [rechecked this run](data/contrib/kangtegong-rulev2-qwen-recheck-2026-12/README.md) with separate code and replayed every episode; the numbers hold.

**[RULE-V2 on Qwen3-4B again with new seeds](data/contrib/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/README.md)** · the same 300 games played twice more, scored at step 20

Both questions were fixed before the run ([#403](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/403)). Two expert walkthroughs led the padded rule by **+13.0 points** (adjusted 95% interval **+7.2 to +18.8**). The lead was **27.7 points larger** where a walkthrough showed the right kind of place (**+17.2 to +38.2**, each game counted once per seed). With 50 steps the lead over the rule was not shown (**+4.2 points**, **−0.8 to +9.2**).

**[RULE-V2 on Qwen3.5-9B](data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/README.md)** · 300 games, scored at step 20

Run by @kangtegong on their own GPUs ([#399](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/399)). We recomputed the counts with separate code, replayed 120 randomly chosen episodes, and had a second AI model (GPT) audit the records. The numbers hold.

Two expert walkthroughs scored **+13.7 points** against the padded rule (adjusted 95% interval **+5.9 to +21.5 points**) and **+26.0 points** against placebo (**+15.6 to +36.4 points**). The rule without filler scored **+17.0 points** against no memory (**+10.0 to +24.0 points**). The model's own successful runs scored **11.3 points below** the expert ones (**−19.3 to −3.3 points**).

**Where the gain comes from (exploratory).** In the 184 games where a shown walkthrough pointed to the right kind of place to look, examples won 39 more games than the rule. In the other 116 games they won 2 more. Qwen3-4B shows the same pattern (40 and 7). This split was chosen after seeing the data, so it is a lead to test, not a proven cause.

With 50 steps the lead over the padded rule was **+7.7 points** (**+2.9 to +12.5 points**, descriptive). Between 10% and 15% of the answers were cut off at the token limit, more often with memory than without.

**[Outdated places](data/contrib/stale357-kangtegong-2026-12/README.md)** · Qwen3.5-9B and Qwen3-4B · 300 games each, scored at step 20

Designed and run by @kangtegong ([#431](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/431)). The agent saw two solved games with the place of the object shown, hidden, or replaced by a wrong one. Wins in that order: **212, 196 and 150** on Qwen3.5-9B, **142, 103 and 101** on Qwen3-4B. Filler gave 116 and 76, no memory 104 and 76.

Hiding the place cost Qwen3-4B **13.0 points** (adjusted 95% interval **6.3 to 19.7**) and Qwen3.5-9B **5.3 points** (**−1.2 to +11.9**, read as equivalent). Naming a wrong place instead of hiding it cost Qwen3.5-9B a further **15.3 points** (**8.7 to 22.0**). On Qwen3-4B it made almost no difference. Examples with a wrong place still beat filler on both models. We recounted the results with separate code and replayed all 3,000 games.

**[Similar or random examples](data/contrib/relevance-qwen35-9b-kangtegong/README.md)** · Qwen3.5-9B · 300 games, scored at step 20

Run by @kangtegong ([#434](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/434)), same plan as RELEVANCE-4B above. Examples with a similar goal won **203** games, random examples of the same task type **197**, random examples of other types **124**, filler **114**. The lead of similar over same-type examples was **+2.0 points** (98.3% interval **−5.2 to +9.2**), so on this model it was not shown, while Qwen3-4B gained 12.0 points. Examples of the right task type were what mattered: **+24.3 points** over other types (**+16.8 to +31.8**). This run had no arm without memory. We recounted the results with separate code and replayed all 1,200 games.

**[RULE-V2 again with new seeds](data/contrib/rulev2-qwen35-9b-kangtegong-seeds-1-2/README.md)** · Qwen3.5-9B · 300 games played twice, scored at step 20

Run by @kangtegong ([#446](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/446)), with both tests fixed before the run. Two expert walkthroughs led the padded rule by **+15.7 points** (97.5% interval **+10.0 to +21.3**). The lead was **19.5 points larger** where a walkthrough showed the right kind of place (**+7.6 to +31.5**). In a small follow-up on 54 games, hiding the place removed its effect on the first move ([#448](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/448)).

**[Rule plus usual places](data/contrib/places404-qwen35-9b-kangtegong/README.md)** · Qwen3.5-9B · 300 games played twice, scored at step 20

Designed and run by @kangtegong ([#447](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/447)), every memory of the same length. Of 600 plays the rule won **329**, the rule plus one sentence about usual places **395**, two expert walkthroughs **423**, the sentence alone **269**, filler **233**. The sentence added **+11.0 points** to the rule (98.3% interval **+4.9 to +17.1**). Whether it closes more than half of the gap to the walkthroughs stays open.

**[SELFBANK](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md)** · Claude Haiku 5.5 · 300 games, scored at step 20

The model's own successful runs scored **+17.7 points** and expert walkthroughs **+14.3 points** against placebo.

</details>

<details>
<summary><strong>TextCraft</strong> · memory or a short hint, a loop warning, wrong targets and a clearer game</summary>

**[Memory or a short hint about commands](data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c1/README.md)** · Qwen3-4B · 1,016 TextCraft plays per condition

Run by @kangtegong in eight parts, with the test fixed before the run ([plan](tools/textcraft_syntax/PLAN.md), [#427](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/427)). The hint is one sentence and two invented examples of commands. Two solved games won **902** plays, the hint **892**, filler **823**, no memory **836**. Memory led the hint by only **+1.0 points** (95% interval **−1.3 to +3.3**), so by the rule of the plan (a margin of 5 points) **the hint is enough here**. The sentence alone was not tested. The hint beat filler by **+6.8 points** (**+4.4 to +9.1**). Each task lists every recipe it needs, which may leave little to remember. This result does not show that memory is useless elsewhere.

**[CLEAR](data/lab/textcraft-clear-v1/README.md)** · Qwen3-4B · 300 TextCraft tasks

The game used to answer "Could not find a valid recipe" when only the amounts were wrong. We continued recorded LOOP games from the first such mistake, twice with the old and twice with a clearer answer, and averaged the two (hence the halves). With the clearer sentence the agent solved **230** tasks instead of **191.5** without memory, **242** instead of **201.5** with filler and **271** instead of **242** with two solved examples. The examples still led the filler by **+9.7 points** (95% interval **+5.3 to +14.0**) and no memory by **+13.7 points** (**+9.0 to +18.3**). The TextCraft studies below used the old message ([note](docs/11-research-laboratory/errata/2026-12-17-textcraft-game-message.md)).

**[Can the model say why its command failed?](data/lab/textcraft-reason-first-219-qwen3-4b/README.md)** · Qwen3-4B · 219 places in lost LOOP games

We asked the model why the game had refused its command; the plan was public before the run. Asked at once, it named a true cause in 24.7% of its answers, after reasoning in 39.3% (**+14.6 points**, 98.33% interval **+9.6 to +20.0**). Reasoning clearly helped only with wrong amounts. For items that do not exist it depends on how "not available in inventory" is graded; in the strictest grading we tried, the +14.6 falls to +7.6 (+2.9 to +12.5). Asked to copy the right recipe first, it named a true cause in 59.9%, with an unrelated one in 13.4% (**+46.5 points**, **+37.8 to +55.6**; 157 places). But a program picked that recipe, and 58% of those explanations still said something false or missed the cause. A simple rule that blames the amount for every `craft` and a missing item for every `get` is right in 69.9% of the places. Whether better explanations win more games was not tested.

**[Does the true cause of a mistake help in the next game?](data/lab/textcraft-next-game-76-qwen3-4b/README.md)** · Qwen3-4B · 76 TextCraft tasks, 1,140 games

A note from another game showed a command with wrong amounts and one that worked; only its last sentence changed. The plan became public during the run. With the true cause of the mistake the agent won 43.4% of its games, with a neutral sentence 36.4% (**+7.0 points**, 95% interval **−1.8 to +15.8**), so a gain is not shown. The bare rule about amounts won 46.9% (**+10.5 points** over the neutral sentence, **+2.3 to +18.7**), which by the plan counts as shown, but not if we correct over all seven comparisons (p 0.096). Whether the rule or the true cause is better is open. A false cause showed no gain (−0.9, −8.3 to +6.6).

**[LOOP](data/lab/textcraft-loop-v1/README.md)** · Qwen3-4B · 300 TextCraft tasks

Two solved examples scored **+15.3 points** against filler text (97.5% interval **+9.7 to +21.0 points**): 246 against 200 solved tasks. One line warning the agent that its last action changed nothing scored **+6.0 points** (**+0.8 to +11.2 points**), but in 18 of the 34 games won only with the line it was never shown. The examples seem to teach mostly how to write a valid command.

**[RT-SWAP](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md)** · Claude Haiku 5.5 · 240 TextCraft tasks

Retrieved solutions of similar tasks scored **+25.0 points** against placebo (registered 95% interval, clustered by target: **+12.1 to +38.1 points**). Solutions for the wrong targets scored **+2.9 points**. That met the equivalence rule when tasks are treated as independent, but not when they are clustered by target (**−11.4 to +17.1 points**, [addendum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)).

</details>

### What the project has built

<details>
<summary>A package for retrieving examples, checkable results, rechecks and volunteer cells</summary>

**A package for retrieving examples.** It selects and formats earlier walkthroughs. An external CPU check by @2018cx reproduced the V5B retrieval and rendering certificate, including a negative control.

[Package and parity certificate](tools/experience_memory/README.md) · [External check](data/contrib/2018cx-v5b-parity-recheck/README.md)

**Results you can check.** Lab packages include per-game tables, sources, decisions and errata. The verifier runs on a CPU from the public files.

[Reproduction guide](REPRODUCE.md) · [Research lab](docs/11-research-laboratory/README.md)

**Rechecks by contributors.** People outside the lab recomputed the published comparisons of eight packages with their own code: @Yusyer174 ([V5B and V6](data/contrib/Yusyer174-final-interval-recheck-2026-12/README.md), [RULE-V2 and RT-SWAP](data/contrib/yusyer174-rule-v2-rt-swap-recheck-2026-12-13/README.md), [HARD and COMPOUND](data/contrib/yusyer174-hard-compound-interval-recheck-2026-12-13/README.md)) and @kangtegong ([V6-W2](data/contrib/kangtegong-w2-package-recheck-2026-12/README.md), [RULE-V2 on Qwen3-4B](data/contrib/kangtegong-rulev2-qwen-recheck-2026-12/README.md)).

**Volunteer replication.** Volunteers run frozen batches. The lab replays actions on a CPU and spot-checks results. Two volunteer cells passed every check and are in the results table: a sensitivity cell by @2018cx and a reference cell by @kangtegong.

[Volunteer protocol](docs/research-map/VOLUNTEER_COMPUTE.md) · [Volunteer results](docs/challenges/RESULTS.md) · [Everyone who helped](CONTRIBUTORS.md)

</details>

## How we work: the ladder

In [ALFWorld](https://github.com/alfworld/alfworld) the agent finds, moves, cleans, heats or cools objects. In TextCraft it makes items from recipes. We run Qwen3-4B and Qwen3.5-9B locally and Claude Haiku 5.5 through its API.

<img src="assets/promo/experiment-design.svg" width="100%" alt="The same model plays the same games with no examples, neutral filler or earlier walkthroughs. We compare how often it solves them.">

We change how the agent gets examples while keeping the games, model and budget fixed within each comparison. Most published memory experiments select examples **by task**.

<details>
<summary>See each step from no memory to retrieval by current state</summary>

![The ladder starts with no memory, then adds fixed examples, random examples, random examples of the same type, retrieval by task and retrieval by current state.](assets/promo/ladder.svg)

[Roadmap](ROADMAP.md) · [Research map](docs/research-map/README.md)

</details>

We write decision rules before measuring, retain run fingerprints and used ALFWorld's `valid_unseen` split twice, each time with a plan and prediction frozen before the first game: for a confirmation ([plan](tools/alfworld_ladder/rule_v2/UNSEEN_PLAN.md)) and, on the same 134 games, for the place-or-procedure test ([result](data/lab/alfworld-place-or-procedure-134-luna/README.md)).
[See what the public files let you verify](REPRODUCE.md#the-autolab-result-packages-recompute-the-published-numbers-from-the-package-alone).

## Open problems

<details>
<summary>Why do retrieved walkthroughs show no clear net gain for Qwen3-4B in <code>pick_two</code> games?</summary>

Unexplained. This type is 122 of V6-W2's 206 games, which is enough to account for its smaller effect. Compare gained and lost games, then check the episode records. [Task-type note](docs/11-research-laboratory/2026-12-13-w2-task-type-mix.md) · [W2 per-game table](data/lab/autolab-alfworld-ladder-r4-v6-w2/per_unit.csv) · [process-balance erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-w2-process-balance.md)

</details>

<details>
<summary>When is a similar example better than a random one of the same task type?</summary>

It depends on the model, and we do not know why. On the same 300 ALFWorld games, similar examples won 138 and random ones 102 with Qwen3-4B, but 203 and 197 with Qwen3.5-9B. A larger model may need only the right type of game. [Qwen3-4B](data/lab/alfworld-relevance-v1/README.md) · [Qwen3.5-9B, by @kangtegong](data/contrib/relevance-qwen35-9b-kangtegong/README.md)

</details>

<details>
<summary>Do these results hold for another open model family?</summary>

For Llama-3.1-8B-Instruct, yes: @Hoyant-Su ran the 285-game confirmation and all four planned claims held, with smaller gains than on the Qwen models ([data](data/contrib/confirm-llama31-8b-hoyant-su/README.md)). In the 136 games without an example of the same object and destination, its lead over no memory is not shown. A Gemma or Mistral run is missing. [The frozen plan](tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md) · [What two Qwen models did](data/lab/alfworld-confirm-285-qwen35-9b/README.md)

</details>

<details>
<summary>When does an outdated memory cost more than it gives, and can a check at the moment of action prevent it?</summary>

Two runs are done. In ALFWorld a wrong place in the walkthrough cost Qwen3.5-9B 15 points against the same walkthrough with the place hidden, and cost Qwen3-4B nothing measurable. A memory that mixes valid and outdated entries, and a check before acting, are still open. [Wrong places in ALFWorld, by @kangtegong](data/contrib/stale357-kangtegong-2026-12/README.md) · [Stale notes](data/lab/stale-notes-v1/README.md) · P9 and P10 in the [catalogue](docs/research-map/OPEN_PROBLEMS.md)

</details>

<details>
<summary>Does an example teach the place to look, or something else?</summary>

In RULE-V2 on Qwen3.5-9B (300 games), examples won 39 more games than the rule where a shown walkthrough pointed to the right kind of place, and 2 more elsewhere (Qwen3-4B: 40 and 7). On `valid_unseen`, where neither shown example starts in the right kind of place, the lead over random examples of the same type disappears. Both splits were chosen after seeing the data, so the cause is not shown. A test on the same game with the right and with a wrong place, planned on a CPU first, is on the [status board](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84). Background: [Wrong places in ALFWorld, by @kangtegong](data/contrib/stale357-kangtegong-2026-12/README.md)

</details>

<details>
<summary>Can the best method hold up on reserved tasks?</summary>

So far yes, in four rooms: on 134 `valid_unseen` games in rooms the memory bank never saw, matching examples beat no memory on both Qwen models, with the plan and the prediction frozen before the games were opened ([Qwen3.5-9B](data/lab/alfworld-unseen-134-qwen35-9b/README.md), [Qwen3-4B](data/lab/alfworld-unseen-134-qwen3-4b/README.md), [plan](tools/alfworld_ladder/rule_v2/UNSEEN_PLAN.md)). Open: whether this holds in rooms beyond these four, and with games no study has used; keeping a record of which games each study has used is a task on the [status board](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84). [Where this stands](ROADMAP.md)

</details>

[Open-problem catalogue](docs/research-map/OPEN_PROBLEMS.md) · [Ideas from contributors](docs/research-map/DIRECTIONS.md#9-open-ideas-from-contributors) · [Technical report scope and status](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/274)

## Where to help now

New here? Open a [CPU-only Codespace](https://codespaces.new/krapcys1-maker/adaptive-agent-memory-research?quickstart=1) in your browser and run `python scripts/verify_autolab_packages.py` to recheck our published numbers, or follow [Start here](START_HERE.md). To take a task, comment on its issue, so that two people do not do the same work.

**[Open tasks](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84)**: every free task with its size, from a few minutes in a browser to several sessions, and who works on the rest.

**Have a GPU?** The [cell board](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/179) has the jobs that are ready to run.

[Contribution guide](CONTRIBUTING.md) · [Contributors](CONTRIBUTORS.md) · [Credit and authorship](AUTHORSHIP.md) · [How to cite](CITATION.cff)

## Side studies (outside the lab pipeline)

<details>
<summary>Stale notes, early exploratory runs and the archive</summary>

In a [controlled study of stale notes](data/lab/stale-notes-v1/README.md), an outdated note lowered correct first choices in the three models of its confirmation runs, even with a reminder to check.

An instruction that named the note's weak spot repaired this in Claude Haiku and only partly or not at all in two small models. The small models tested that spot, wrote that the item was missing and in about one of five stale tasks still took the step that needs it.

The study covers one synthetic task family. The [preprint, doi:10.5281/zenodo.25143782](https://doi.org/10.5281/zenodo.25143782) has not been peer reviewed.

See the [exploratory ALFWorld studies](docs/11-research-laboratory/side-studies-2026-11.md) and their [evidence summary](docs/11-research-laboratory/evidence-summary-2026-11.md) for early tests across models, modes and seeds. The earlier preregistered [K1 study](data/lab/aamr-k1/README.md) used BFCL tool-use tasks. [Earlier research and negative results](docs/ARCHIVE_INDEX.md) remain available in the archive.

</details>

## Lab tables

<details>
<summary><strong>Before you cite the tables</strong> · which intervals to use</summary>

**Before citing TextCraft**, use the registered intervals for [COMPOUND](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md) and [RT-SWAP](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md).
The generated tables below show them. The two package READMEs print other intervals, which treat the tasks as independent. With clustering by target, RT-SWAP leaves equivalence inconclusive for both wrong targets versus placebo and placebo versus no memory.

**Interval levels.** The package READMEs call most intervals "95%". That is exact only for V3, V4, V6-W2 and K0P. Taken alone, the intervals of HARD, REP and RULE-V2 are 98.3% intervals, and those of SELFBANK, COMPOUND, RT-SWAP and EM7 are 97.5% intervals. The tables below mark such rows "not 95%". The registered intervals of COMPOUND and RT-SWAP are 95% intervals. Each verdict was computed with the interval its row shows, so no verdict changes ([#231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231)).

</details>

**This block covers only the studies of our automated lab.** The last of them was published on 9 December. For newer results see the [top of this page](#does-memory-help-llm-agents) and the [status board](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/84).

<details>
<summary><strong>Current findings</strong> · expand all comparisons, gains, losses and caveats</summary>

<!-- aamr-findings:start (generated by the lab's code from the published packages in data/lab/autolab-*; manual edits here are replaced on the next update) -->
## Current findings

The latest published lab result is **[TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md)** (n = 240 units).
Its question: Does retrieved_task (two goal-similar expert TextCraft solutions inserted by the instrument, the package rule of experience_memory 0.1.0, k = 2) raise the solve rate of Claude Haiku 5.5 on COMPOUND TextCraft units (2 depth-3/4 targets at once, >= 30 distractor recipes, solved = both targets by step ceil(1.25 x the expert path)) over the token-matched placebo (lower 95% bound > 0), not being worse than none by more than 0.05, with the roles of bank and test SWAPPED against study B (targets = the former bank side, bank = solutions of the former test side), and is it the content of the retrieved solutions (retrieved_task - mismatched_target lower bound > 0, TEXTCRAFT-CONTENT-R)?

| comparison (primary) | difference | interval (not 95% where marked: [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-rt-swap-v1-interval-level.md)) | gains / losses | state | direction status |
|---|---|---|---|---|---|
| [`retrieved_task` − `placebo`](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | +0.250 | [+0.121, +0.381] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)) | 74 / 14 | practical | open |
| [`mismatched_target` − `placebo`](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | +0.029 | [-0.114, +0.171] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)) | 41 / 34 | inconclusive | open |

### Every published lab program

| program | units | primary comparison | primary measure | difference | interval (not 95% where marked: [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-rt-swap-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rule-v2-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-selfbank-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rep-t20-v1b-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-hard-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-compound-v1b-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-m5-em7-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md)) | state | direction status | read before citing |
|---|---|---|---|---|---|---|---|---|
| [TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | 240 | `retrieved_task` − `placebo` | solve rate | +0.250 | [+0.121, +0.381] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)) | practical | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-rt-swap-v1-interval-level.md) |
| [TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | 240 | `mismatched_target` − `placebo` | solve rate | +0.029 | [-0.114, +0.171] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)) | inconclusive | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-rt-swap-v1-interval-level.md) |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.223 | [+0.155, +0.292] (not 95%) | practical | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rule-v2-interval-level.md) |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | 300 | `retrieved_self` − `placebo` | solve rate | +0.213 | [+0.140, +0.287] (not 95%) | practical | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rule-v2-interval-level.md) |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | 300 | `type_rule` − `placebo` | solve rate | +0.067 | [-0.000, +0.134] (not 95%) | inconclusive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rule-v2-interval-level.md) |
| [ALFWORLD-API-HAIKU-SELFBANK-V1](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | 300 | `retrieved_self` − `placebo` | solve rate | +0.177 | [+0.111, +0.242] (not 95%) | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-selfbank-v1-interval-level.md) |
| [ALFWORLD-API-HAIKU-SELFBANK-V1](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.143 | [+0.079, +0.208] (not 95%) | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-selfbank-v1-interval-level.md) |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.140 | [+0.067, +0.213] (not 95%) | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rep-t20-v1b-interval-level.md) |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | 300 | `type_only` − `placebo` | solve rate | +0.137 | [+0.068, +0.205] (not 95%) | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rep-t20-v1b-interval-level.md) |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | 300 | `entity_only` − `placebo` | solve rate | +0.070 | [+0.003, +0.137] (not 95%) | positive | open | [caveats (2)](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rep-t20-v1b-interval-level.md) |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | 300 | `experience_memory` − `placebo` | solve rate | +0.150 | [+0.080, +0.220] (not 95%) | positive | open | [caveats (3)](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-hard-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-16-alfworld-api-haiku-hard-v1-floor-plans.md) |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.133 | [+0.067, +0.199] (not 95%) | positive | open | [caveats (3)](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-hard-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-16-alfworld-api-haiku-hard-v1-floor-plans.md) |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | 300 | `mismatched_type` − `placebo` | solve rate | +0.083 | [+0.017, +0.150] (not 95%) | positive | open | [caveats (3)](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-hard-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-16-alfworld-api-haiku-hard-v1-floor-plans.md) |
| [TEXTCRAFT-API-HAIKU-COMPOUND-V1B](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | 300 | `experience_memory` − `placebo` | solve rate | +0.260 | [+0.155, +0.366] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md)) | practical | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-compound-v1b-interval-level.md) |
| [TEXTCRAFT-API-HAIKU-COMPOUND-V1B](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | 300 | `mismatched_target` − `placebo` | solve rate | +0.060 | [-0.050, +0.173] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md)) | inconclusive | open | [caveats (2)](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-compound-v1b-interval-level.md) |
| [TEXTCRAFT-M5-EM7](data/lab/autolab-textcraft-m5-em7/README.md) | 300 | `experience_memory` − `placebo` | solve rate | +0.100 | [+0.043, +0.157] (not 95%) | positive | open | [**registered verdict `measurement_problem`**](data/lab/autolab-textcraft-m5-em7/README.md#registered-analysis--binding-verdict) (binding; the row is the automatic analysis), [caveats (3)](data/lab/autolab-textcraft-m5-em7/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-m5-em7-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-m5-em7-result-audit.md) |
| [TEXTCRAFT-M5-EM7](data/lab/autolab-textcraft-m5-em7/README.md) | 300 | `mismatched_target` − `placebo` | solve rate | +0.060 | [+0.005, +0.115] (not 95%) | positive | positive_below_sesoi | [**registered verdict `measurement_problem`**](data/lab/autolab-textcraft-m5-em7/README.md#registered-analysis--binding-verdict) (binding; the row is the automatic analysis), [caveats (3)](data/lab/autolab-textcraft-m5-em7/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-m5-em7-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-m5-em7-result-audit.md) |
| [ALFWORLD-LADDER-R4-K0P](data/lab/autolab-alfworld-ladder-r4-k0p/README.md) | 36 | `placebo_v2` − `placebo` | `untagged_not_truncated` per step (instrument check) | +0.0551 | [+0.0220, +0.0890] | not_better (decision); imbalanced (criterion) | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-k0p/README.md#caveats) |
| [ALFWORLD-LADDER-R4-V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) | 206 | `experience_memory` − `placebo` | solve rate | +0.044 | [-0.025, +0.113] | equivalent | closed | [caveats (2)](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-w2-process-balance.md) |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | 300 | `retrieved_steps` − `placebo` | solve rate | +0.137 | [+0.055, +0.219] (not 95%) | positive | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v6/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md) |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | 300 | `retrieved_plan` − `placebo` | solve rate | +0.130 | [+0.060, +0.200] (not 95%) | positive | measurement_problem | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v6/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md) |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.130 | [+0.049, +0.211] (not 95%) | positive | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v6/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-d8-addendum-rounding.md) |
| [ALFWORLD-LADDER-R4-V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | 201 | `retrieved_task` − `placebo` | solve rate | +0.169 | [+0.053, +0.285] (not 95%) | positive | open | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v5b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md) |
| [ALFWORLD-LADDER-R4-V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | 201 | `mismatched_type` − `placebo` | solve rate | +0.015 | [-0.067, +0.097] (not 95%) | equivalent | closed | [caveats (5)](data/lab/autolab-alfworld-ladder-r4-v5b/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md), [erratum](docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md) |
| [ALFWORLD-LADDER-R4-V4](data/lab/autolab-alfworld-ladder-r4-v4/README.md) | 300 | `retrieved_task` − `placebo` | solve rate | +0.240 | [+0.177, +0.303] | practical | measurement_problem | [caveats (3)](data/lab/autolab-alfworld-ladder-r4-v4/README.md#caveats), [erratum](docs/11-research-laboratory/errata/2026-11-19-alfworld-ladder-r4-v4-h3-verdict.md) |
| [ALFWORLD-LADDER-R4-V3](data/lab/autolab-alfworld-ladder-r4-v3/README.md) | 100 | `retrieved_task` − `placebo` | solve rate | +0.070 | [-0.042, +0.182] | inconclusive | measurement_problem | [caveats (2)](data/lab/autolab-alfworld-ladder-r4-v3/README.md#caveats) |

### The control itself: placebo against no memory

| program | placebo − none | interval (not 95% where marked: [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-rt-swap-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rule-v2-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-selfbank-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-rep-t20-v1b-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-alfworld-api-haiku-hard-v1-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-api-haiku-compound-v1b-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-12-14-textcraft-m5-em7-interval-level.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v6-interval-cutoff.md), [erratum](docs/11-research-laboratory/errata/2026-11-30-alfworld-ladder-r4-v5b-interval-cutoff.md)) | state |
|---|---|---|---|
| [TEXTCRAFT-API-HAIKU-RT-SWAP-V1](data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md) | -0.017 | [-0.144, +0.113] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md)) | inconclusive |
| [ALFWORLD-API-HAIKU-RULE-V2](data/lab/autolab-alfworld-api-haiku-rule-v2/README.md) | -0.100 | [-0.162, -0.038] (not 95%) | negative |
| [ALFWORLD-API-HAIKU-SELFBANK-V1](data/lab/autolab-alfworld-api-haiku-selfbank-v1/README.md) | +0.007 | [-0.057, +0.070] (not 95%) | equivalent |
| [ALFWORLD-API-HAIKU-REP-T20-V1B](data/lab/autolab-alfworld-api-haiku-rep-t20-v1b/README.md) | -0.033 | [-0.101, +0.034] (not 95%) | equivalent |
| [ALFWORLD-API-HAIKU-HARD-V1](data/lab/autolab-alfworld-api-haiku-hard-v1/README.md) | -0.030 | [-0.097, +0.037] (not 95%) | equivalent |
| [TEXTCRAFT-API-HAIKU-COMPOUND-V1B](data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) | +0.003 | [-0.101, +0.103] ([registered analysis](docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md)) | equivalent |
| [TEXTCRAFT-M5-EM7](data/lab/autolab-textcraft-m5-em7/README.md) | +0.080 | [+0.024, +0.136] (not 95%) | positive |
| [ALFWORLD-LADDER-R4-K0P](data/lab/autolab-alfworld-ladder-r4-k0p/README.md) | -0.028 | [-0.149, +0.094] | inconclusive |
| [ALFWORLD-LADDER-R4-V6-W2](data/lab/autolab-alfworld-ladder-r4-v6-w2/README.md) | -0.063 | [-0.131, +0.004] | inconclusive |
| [ALFWORLD-LADDER-R4-V6](data/lab/autolab-alfworld-ladder-r4-v6/README.md) | -0.057 | [-0.122, +0.009] (not 95%) | inconclusive |
| [ALFWORLD-LADDER-R4-V5B](data/lab/autolab-alfworld-ladder-r4-v5b/README.md) | -0.060 | [-0.157, +0.037] (not 95%) | inconclusive |
| [ALFWORLD-LADDER-R4-V4](data/lab/autolab-alfworld-ladder-r4-v4/README.md) | -0.023 | [-0.071, +0.024] | equivalent |
| [ALFWORLD-LADDER-R4-V3](data/lab/autolab-alfworld-ladder-r4-v3/README.md) | withheld | withheld | withheld |

Every number above, except in rows that link a registered analysis, is copied by code from the results table of the package README it links to. The primary comparisons are also cross-checked against the package's `knowledge.jsonl`, both files' SHA-256 against `PUBLISHED_FILES.json`, and the whole package against the digest the maintainer approved for publication. Each package lists its caveats and the scope of its conclusions; a result applies only to that program's tasks, model and scale. For an instrument-check program the primary row comes from the package's instrument-check table and is cross-checked against `result.instrument_check` in `knowledge.jsonl`. Where a row links a registered analysis, its interval, state and direction status come from that addendum, which also states the interval's level: the package README shows the automatic analysis, the addendum the binding one. A row marked `withheld` has no number here because the lab's record marks the comparison as not valid evidence, or because the addendum and the record do not agree yet. A row marked `descriptive` shows only the difference: its automatic interval relies on an assumption that the addendum corrects for this program. Recompute the numbers yourself with `python scripts/verify_autolab_packages.py`.

Related: [the preregistered placebo study K1](data/lab/aamr-k1/README.md); [the placebo check you can run on your own model](docs/challenges/placebo-check.md); [the public results table of the placebo check](docs/challenges/RESULTS.md).

<sub>Updated 2026-12-16 from `main` at 5c7e8a8.</sub>
<!-- aamr-findings:end -->

</details>

## License

Code under Apache-2.0, documentation and data under CC BY 4.0, as before (see [LICENSE](LICENSE), `LICENSES/`, [REUSE.toml](REUSE.toml) and [NOTICE](NOTICE)). Third-party code will carry its own licence and attribution. All participants are expected to follow the [Code of Conduct](CODE_OF_CONDUCT.md).
