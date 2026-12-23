# Does the wording of the goal cause failures, and does memory help more there?

Played on 22 and 23 December 2026 on two rented RTX 3090 cards. Models: Qwen3-4B (FP8) and Qwen3.5-9B (BF16, thinking
off), each judged alone. Game: ALFWorld. The [plan](../../../tools/alfworld_ladder/rule_v2/WORDING_PLAN.md) (#516) was
merged before the first game: 137 games that need an object cleaned, heated or cooled, each in **both** wordings, four
conditions, three repeats, 3,288 episodes per model. These games are not new: they were part of the
[285-game confirmation](../alfworld-confirm-285-qwen35-9b/README.md), where the difference was first seen.

| Wording | Example of the goal |
|---|---|
| named action | clean some mug and put it in cabinet |
| adjective | put a clean mug in cabinet |

**Short answer.** All claims of the plan are confirmed on both models. The same games are won far less often when the
goal says "put a clean mug" instead of "clean some mug": without memory within 50 steps 11.9% against 60.6% (Qwen3-4B)
and 20.7% against 47.0% (Qwen3.5-9B). Two solved examples with a similar goal add more where the action is left unsaid. With a
short rule card that lists the steps of the task type, no gap between the wordings is shown within 50 steps (+2.9
[−2.7, 8.5] and −1.0 [−5.7, 3.8]).

The models differ in one thing. With the named action, Qwen3-4B gains little from the examples (+4.1 points over no
memory, 95% interval −3.6 to +11.9), while Qwen3.5-9B still gains 28.0 points (19.2 to 36.8). So for
Qwen3.5-9B the examples do more on these games than fill in an unsaid action; for Qwen3-4B this is not shown. This paragraph is a description,
not one of the planned claims.

## Share of games won

| Within 50 steps | Goal | No memory | Filler | Rule card | Two similar examples |
|---|---|---:|---:|---:|---:|
| Qwen3-4B | named action | 60.6% | 55.2% | 60.6% | 64.7% |
| Qwen3-4B | adjective | 11.9% | 7.3% | 57.7% | 51.6% |
| Qwen3.5-9B | named action | 47.0% | 45.7% | 62.8% | 74.9% |
| Qwen3.5-9B | adjective | 20.7% | 16.3% | 63.7% | 75.7% |

| Within 20 steps | Goal | No memory | Filler | Rule card | Two similar examples |
|---|---|---:|---:|---:|---:|
| Qwen3-4B | named action | 30.7% | 30.9% | 31.1% | 52.8% |
| Qwen3-4B | adjective | 4.9% | 3.4% | 26.0% | 38.4% |
| Qwen3.5-9B | named action | 27.3% | 28.5% | 43.1% | 65.5% |
| Qwen3.5-9B | adjective | 6.8% | 4.9% | 43.1% | 58.6% |

Each cell has 411 episodes. Filler, card and examples have nearly the same length in every game (within 3%).

## The planned claims, 50 steps

Unit: a game, its value the share of wins over three repeats. Intervals are 97.5%, the wider of two: games independent
and games grouped by room (37 rooms).

| Claim | Qwen3-4B | Qwen3.5-9B | Verdict |
|---|---:|---:|---|
| 1. without memory: named action − adjective | **+48.7** [39.3, 58.0] | **+26.3** [17.5, 35.1] | confirmed on both |
| 2. (examples − no memory): adjective − named action | **+35.5** [23.7, 47.3] | **+27.0** [17.8, 36.2] | confirmed on both |
| 3. examples − no memory, adjective | **+39.7** [31.9, 47.4] | **+55.0** [46.3, 63.7] | confirmed on both |
| 4a. examples − filler, adjective | **+44.3** [36.3, 52.3] | **+59.4** [51.2, 67.6] | confirmed on both |
| 4b. (examples − filler): adjective − named action | **+34.8** [24.2, 45.3] | **+30.2** [21.6, 38.7] | confirmed on both |

The plan fixed the sentences we may write for this outcome. In them "walkthroughs" are the two solved examples:

> The wording changes the result: the named action wins more often. In percentage points of games won, the effect of the
> walkthroughs is more positive under the adjective than under the named action. Under the adjective, the walkthroughs
> win more games than no memory. The walkthroughs also win more often than filler of about the same length under the
> adjective, and their lead over filler is larger there.
>
> **Qwen3-4B.** Without memory 60.6% of the games are won under the named action and 11.9% under the adjective; the
> wording that starts higher has less room to gain points. Of the games lost without memory, the walkthroughs save 10.5%
> (net) under the named action and 45.0% (net) under the adjective.
>
> **Qwen3.5-9B.** Without memory 47.0% of the games are won under the named action and 20.7% under the adjective; the
> wording that starts higher has less room to gain points. Of the games lost without memory, the walkthroughs save 52.8%
> (net) under the named action and 69.3% (net) under the adjective.

## What the agent does differently

From the replay of every episode, as a share of all episodes without memory:

| | 4B, named | 4B, adjective | 9B, named | 9B, adjective |
|---|---:|---:|---:|---:|
| the object was taken | 75.2% | 78.8% | 73.5% | 75.2% |
| it was cleaned, heated or cooled | 69.6% | 15.6% | 48.7% | 22.1% |
| it was put into the goal place without that | 6.3% | 63.0% | 24.6% | 66.4% |

The agent finds the object about as often in both wordings. With the adjective it mostly carries the object to the
goal place without preparing it. With the rule card this happens in 1.0 to 9.0% of the episodes, with the examples in
2.0 to 26.0%. The rows follow the text of the game; they do not prove the state of the object.

## Checks

- **Which task.** Claim 1 by action (95%): cleaning +61.0 (4B) and +43.1 (9B), cooling +50.7 and +12.3, both above zero
  on both models. **Heating is not shown on either model**: +14.1 [−2.8, 31.0] and +9.0 [−5.9, 23.9], with 26 games.
- **Did our change of the sentence do it?** No sign of that. Every game was written by ALFWorld in one of the two wordings and changed by
  us into the other. Claims 1 and 2 are above zero both in the 75 games written with the named action and in the 62
  written with the adjective, on both models.
- **The earlier gap was the wording.** Without memory at 50 steps the two groups of games differ by 43.5 points (4B)
  and 25.3 (9B), each in its own wording. The wording accounts for 49.0 and 25.9 of these; the games themselves for
  −5.5 [−15.7, 3.9] and −0.6 [−10.4, 8.0].
- **Without the 7 games whose object starts in two places**, and leaving out any single room, all claims stay above zero.
- **Wins that may not be real.** 42 (4B) and 43 (9B) episodes were won without the object being put down, in 3 and 4
  games with a coffee machine (a known quirk of the game). Counting them as losses, all claims stay above zero; the
  smallest is +24.8 (9B, claim 1). This check was added after the run.
- **Other scales.** Claim 2 also holds for the share of losses saved and for log odds, on both models, within 50 steps. Within
  20 steps a difference in the share of losses saved is not shown on either model (+3.4 points [−4.9, 10.8] and +3.1
  [−2.6, 8.9]); on the log-odds scale it is.
- **Same results on replay.** All 6,576 episodes were replayed without the model and gave the same result, with the
  same prompts. No episode failed, was given up or was played twice.

## Our earlier results for these tasks, by wording

The plan promised this split if claim 1 is confirmed. Same 137 games, each in the wording ALFWorld gave it: 75 games
with the named action, 62 with the adjective. From the published files of the 285-game confirmation; share won within
50 steps, in brackets within 20. Different games are compared here, so this is a description.

| Model | Goal | No memory | Filler | Random examples of the same type | Two similar examples |
|---|---|---:|---:|---:|---:|
| Qwen3-4B | named action | 61.3% (31.6%) | 60.4% (30.2%) | 64.9% (42.2%) | 66.7% (52.0%) |
| Qwen3-4B | adjective | 10.8% (3.2%) | 11.8% (7.0%) | 35.5% (21.0%) | 52.2% (40.9%) |
| Qwen3.5-9B | named action | 49.8% (28.0%) | 45.3% (32.0%) | 72.4% (57.3%) | 76.9% (70.7%) |
| Qwen3.5-9B | adjective | 20.4% (6.5%) | 20.4% (7.5%) | 77.4% (53.8%) | 74.7% (60.8%) |
| Llama-3.1-8B-Instruct, [run by @Hoyant-Su](../../contrib/confirm-llama31-8b-hoyant-su/README.md) | named action | 29.8% (18.2%) | 30.2% (15.6%) | 36.0% (21.8%) | 43.1% (34.2%) |
| Llama-3.1-8B-Instruct, run by @Hoyant-Su | adjective | 4.8% (2.2%) | 2.7% (0.0%) | 14.5% (8.6%) | 24.2% (12.4%) |

## What this does not show

- anything about the other ALFWorld tasks, other games, other models or other ways of stating a goal. The two wordings
  were not varied further;
- that the card is better or worse than the examples in general. Qwen3-4B: examples − card is +4.1 [−4.0, 12.3] with
  the named action and −6.1 [−14.2, 2.1] with the adjective, both open. Qwen3.5-9B: +12.2 [5.9, 18.4] and
  +11.9 [5.2, 18.7]. These are descriptions. We wrote the card for each task type from expert solutions, so it names the missing step directly;
- that the wording of a goal is a new problem. [2611.07599](https://arxiv.org/abs/2611.07599) and
  [2610.01834](https://arxiv.org/abs/2610.01834) (arXiv preprints) looked at it without memory;
- that an agent learns from its own experience: it is shown fixed examples.

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode: model, game, repeat, wording, condition, `solved` (within 20 steps), `won` (within 50), `won_step`, `steps`, `written_as` (`own`: the wording ALFWorld gave this game; `changed`: ours), `two_places`, the step at which the object was taken, the action tried and done, and the object put down, the two shown examples, token counts, invalid and truncated answers |
| `report-qwen3-4b.json`, `report-qwen35-9b.json` | the output of `wording_analysis.py report` on the full records |
| `check.py` | recomputes the shares, the claims with their verdicts, the described comparisons, the main groups of games and the steps on the way, and stops if any differs from the reports; standard library only |

```sh
python data/lab/alfworld-goal-wording-137/check.py
```

The actions and answers of each episode are not published. Digest of the full records (SHA-256): Qwen3-4B
`7d1eacfe625f54054e97be188880b781d9283b8c2a2767bc434d40f66adee564`, Qwen3.5-9B
`1f62c8a1c2d1477b8015748fffc0055a12405c77952d33690e12bb821c56489b`.
