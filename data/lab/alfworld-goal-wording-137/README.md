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

The models differ in one thing. With the named action and 50 steps, Qwen3-4B gains little from the examples (+4.1 points over
no memory, 95% interval −3.6 to +11.9), while Qwen3.5-9B still gains 28.0 points (19.2 to 36.8). **This depends on the step
limit:** within 20 steps Qwen3-4B gains 22.1 points (14.2 to 30.1) with the named action too. So with a clear goal the
examples help it to win sooner; with 50 steps to play, a gain is no longer shown. For Qwen3.5-9B the examples do more on
these games than fill in an unsaid action at both limits. This paragraph is a description, not one of the planned claims.

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="chart-dark.svg">
  <img src="chart-light.svg" width="100%" alt="Share of games won within 50 steps with the named action and with the adjective, for two models and four conditions. The numbers are in the first table below.">
</picture>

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

Each cell has 411 episodes. In every game, filler and card are each within 1% of the length of the two examples. Filler
alone does not help: against no memory it is at −4.6 [−7.7, −1.6] and −4.4 [−8.4, −0.4] points with the adjective and −5.4
[−11.9, 1.2] and −1.2 [−4.9, 2.5] with the named action (4B and 9B, 50 steps, 95%).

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
1.9 to 26.0%. The rows count whether something happened at any time, so an episode can be in the last two rows: of the
episodes with the adjective in which the object was put down unprepared, 13 of 259 (4B) and 54 of 273 (9B) were still won. The rows
follow the text of the game; they do not prove the state of the object. This reading was tested before the run on 274
recorded episodes: it read all 258 pick-ups, all 156 actions and all 212 put-downs of the object.

**Cleaning, heating and cooling differ, and so do the models.** Share of games won within 50 steps, without memory → with two examples
(a split made after the run, no intervals):

| | Games | 4B, named | 4B, adjective | 9B, named | 9B, adjective |
|---|---:|---:|---:|---:|---:|
| clean | 65 | 61.5 → 67.2% | 0.5 → 37.9% | 78.5 → 89.7% | 35.4 → 85.1% |
| heat | 26 | 66.7 → 79.5% | 52.6 → 75.6% | 23.1 → 47.4% | 14.1 → 56.4% |
| cool | 46 | 55.8 → 52.9% | 5.1 → 57.2% | 15.9 → 69.6% | 3.6 → 73.2% |

Even when the goal names the action "cool", Qwen3.5-9B cooled the object in only 18.1% of the episodes without memory,
and with the examples in 71.7%. So the lead it keeps with the named action comes mostly from cooling. In 32 of the 78
heating episodes with the named action and without memory it put the object into the microwave and never used the command `heat` on it (counted from the actions, which are not published). A
possible reading, not tested: for this model the examples show *how*, not only *that*.

## Checks

- **Which task.** Claim 1 by action (95%): cleaning +61.0 (4B) and +43.1 (9B), cooling +50.7 and +12.3, both above zero
  on both models. **For heating, an effect of the wording without memory is not shown on either model**: +14.1
  [−2.8, 31.0] and +9.0 [−6.0, 23.9], with 26 games. Claim 2 for heating is +10.3 [−10.4, 30.9] and +17.9 [2.1, 33.8].
  Without the heating games all five claims stay above zero on both models (97.5%).
- **Did our change of the sentence do it?** No sign of that. Every game was written by ALFWorld in one of the two wordings and changed by
  us into the other. Claims 1 and 2 are above zero both in the 75 games written with the named action and in the 62
  written with the adjective, on both models.
- **The earlier pattern came back, and here it goes with the wording.** Without memory at 50 steps the two groups of
  games, each in its own wording, differed by 50.6 points (4B) and 29.3 (9B) in the 285-game confirmation, and by 43.5
  and 25.3 in this run. Of the gap in this run the wording accounts for 49.0 [41.6, 57.3] and 25.9 [18.7, 33.7] points, the games
  themselves for −5.5 [−15.7, 3.9] and −0.6 [−10.4, 8.0]. A part that belongs to the games is not shown, but not ruled
  out either.
- **Examples that state the goal word for word.** In 61 games a shown example has exactly the goal of one or both
  wordings, which could make it easier to follow. In the other 76 games claim 1 is +49.6 [39.0, 60.2] and +28.5 [17.8,
  39.2], claim 2 +26.3 [14.0, 38.6] and +27.6 [16.3, 39.0].
- **Without the 7 games whose object starts in two places**, and leaving out any single room, all claims stay above zero.
- **Wins that may not be real.** 42 (4B) and 44 (9B) episodes were won without the prepared object being put down, almost all in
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
- which part of the sentence matters. The two wordings differ in more than the named action: the first word, the order,
  the length (2 tokens per mention; the goal stands in the prompt once at the first step and twice later) and "and put it". For heating the word changes too, and only the named action uses the
  verb of the game's own command (`heat`, not `hot`);
- how examples would do if they were chosen by the sentence shown. They were chosen by the game's own goal and are the
  same in both wordings;
- that the card is better or worse than the examples in general. Qwen3-4B: examples − card is +4.1 [−4.0, 12.3] with
  the named action and −6.1 [−14.2, 2.0] with the adjective, both open. Qwen3.5-9B: +12.2 [5.9, 18.5] and
  +11.9 [5.2, 18.7]. On Qwen3-4B the examples lose more from the adjective than the card does: with them the wording still costs 13.1
  [6.5, 19.7] points, with the card 2.9 [−2.7, 8.5], a difference of 10.2 [1.9, 18.6]. On Qwen3.5-9B that difference is
  0.2 [−6.0, 6.5]. These are descriptions. We wrote the card for each task type from expert solutions, so it names the missing step directly;
- that the wording of a goal is a new problem. [2611.07599](https://arxiv.org/abs/2611.07599) and
  [2610.01834](https://arxiv.org/abs/2610.01834) (arXiv preprints) looked at it without memory;
- that an agent learns from its own experience: it is shown fixed examples.

## Files

| File | What it is |
|---|---|
| `per_episode.csv` | one row per episode: model, game, repeat, wording, condition, `solved` (within 20 steps), `won` (within 50), `won_step`, `steps`, `written_as` (`own`: the wording ALFWorld gave this game; `changed`: ours), `two_places`, `goal_in_examples` (which wording of the goal a shown example states word for word), the step at which the object was taken, the action tried and done, and the object put down, the two shown examples, token counts, invalid and truncated answers |
| `report-qwen3-4b.json`, `report-qwen35-9b.json` | the output of `wording_analysis.py report` on the full records |
| `check.py` | recomputes the shares, the claims with their verdicts, the described comparisons, the main groups of games and the steps on the way, and stops if any differs from the reports; also checks that steps, tokens and the shown examples fit; standard library only |
| `make_chart.py`, `chart-light.svg`, `chart-dark.svg` | the chart and the script that draws it from `per_episode.csv` |

```sh
python data/lab/alfworld-goal-wording-137/check.py
```

The actions and answers of each episode are not published. Digest of the full records (SHA-256): Qwen3-4B
`7d1eacfe625f54054e97be188880b781d9283b8c2a2767bc434d40f66adee564`, Qwen3.5-9B
`1f62c8a1c2d1477b8015748fffc0055a12405c77952d33690e12bb821c56489b`. A model of another family recomputed the shares, the
claims and the checks from `per_episode.csv` with its own code and tried to refute the result; it did not open the full
records.
