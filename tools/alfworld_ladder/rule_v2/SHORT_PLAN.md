# Plan: does one sentence about usual places make a short memory as good as two worked examples?

**Status:** plan and code, written on 15 December 2026, before any measured episode. Program `short-v1`.

## Question

Two solved examples help an agent in ALFWorld. They add about 720 tokens to every step, a short rule about 100. Two findings
suggest that most of the long text is not needed:

- **Over the whole game, a short rule did about as well.** In our RULE-V2 run with Qwen3-4B, the rule without filler won
  185 of 300 games in 50 steps, two examples 187, no memory 154. The 97.5% interval of rule minus examples is −7.4 to +6.0
  points, so by the limit below the plain rule would already count as enough. But at step 20 the examples were far ahead, 142
  to 102: the rule gets there later.
- **The examples seem to help partly by showing where to look.** In [RELEVANCE-4B](RELEVANCE_PLAN.md) their lead over random examples was 15
  points larger in games where an example had found its object in the right kind of place.

**So does one sentence about usual places give the rule the early lead of the examples?** The second use of this run is to
repeat the result on the whole game with new random numbers.

This run follows the idea of @kangtegong in
[#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404) and uses the same place lists and the same
sentence. It differs in two points. #404 asks *why* examples help, so it pads every memory to the same length, on Qwen3.5-9B.
This run asks what to *use*, so the short memory stays short, on Qwen3-4B.

## Conditions

| Condition | What the agent sees in every step |
|---|---|
| `none` | no memory |
| `type_rule_bare` | the rule for the task type, from 350 solved bank games |
| `rule_places_bare` | the same rule and one sentence: the up to three kinds of place where the bank games most often found this object |
| `retrieved_task` | two solved bank games with the most similar goal |

**Why no filler.** The places are tested by two conditions that differ in one sentence. The comparison with the examples is
about use, where being short is part of the product. So it cannot say whether content or length makes a difference.

300 games (the RULE-V2 games), one play per condition, **50 steps**, 1,200 episodes in one mixed order. Model
`Qwen3-4B-Instruct-2507-FP8`, all settings as in RELEVANCE-4B. No tested game and none of its family is in the bank.

## Two tests, fixed now

They share a 5% error, so each interval has a 97.5% level. It is the wider one, on each side, of Newcombe's paired interval and
the interval clustered by floor plan.

1. **Does the place sentence help early?** `rule_places_bare` − `type_rule_bare`, games won within 20 steps. Yes if the interval
   is above 0. This tests the sentence as a whole: its names, its length and the hint to follow the expert.
2. **Is the short memory enough?** `rule_places_bare` − `retrieved_task`, games won within 50 steps. Enough if the whole interval
   is above **−8 points**, also when it lies below 0: such a small loss is accepted. If it is not enough: worse if the whole
   interval is below 0, otherwise open.

| Test 1 | Test 2 | Answer | What we do |
|---|---|---|---|
| yes | enough | the sentence helps, and the short memory can replace the examples | use rule and places as the default memory here. Next: build both from the agent's own wins |
| yes | worse | the sentence helps, the examples give more | keep the examples. Next: what else they show |
| yes | open | the sentence helps | keep the examples as default, no extra games |
| no | enough | the short memory can replace the examples, no early gain from the sentence shown | use a short memory, see below |
| no | worse | keep the examples | stop work on short memories for this model |
| no | open | this run cannot tell | report it, change nothing |

**Which short memory, if test 1 says no and test 2 says enough?** The sentence stays if it wins more games than the plain rule
over the whole game (95% interval above 0). It also stays if the plain rule itself is not shown to be enough by the limit of
test 2. Otherwise the plain rule is used and the lists are dropped.

**Why 8 points?** It is our choice, the same limit as in #415. A memory that is several times shorter may lose a little, but
not 1 game in 12.

**The run is not read** if `retrieved_task` − `none` at step 20 is not clearly above 0 (95%), or if a replay on the CPU does
not give the same result.

**Always reported, descriptive:** every condition against no memory, at 20 and at 50 steps. The four conditions in games
where the list is right (235) and where it is wrong or missing (65). Results by task type. Games in which the object was really
picked up. Tokens and steps per game. Format errors. The same arms against the earlier run. Every lost game is replayed and
sorted by how far it got (object never seen, seen but not taken, and so on) with a separate script after the run, as in
RELEVANCE-4B. That is a state, not a proven cause. A sample is read by hand with the full answers, and "not settled" is a valid result.

## Predictions

| Won, of 300 | `none` | rule | rule + places | examples |
|---|---:|---:|---:|---:|
| **our view:** places are a large part of what examples give, at step 20 | 79 | 102 | 120 to 138 | 142 |
| **our view,** at step 50 | 154 | 185 | 190 to 204 | 187 |
| **simplest rival:** the model knows usual places already, at step 20 | 79 | 102 | 102 | 142 |
| **rival,** at step 50 | 154 | 185 | 185 | 187 |

The upper ends are optimistic. At step 20 we assume that a right place is worth 15 points in the 235 games where the list is right:
about 12 points. The 15 come from [RELEVANCE-4B](../../../data/lab/alfworld-relevance-v1/README.md), where the lead of matching
over random examples was 17.9 points in 184 games with a right place and 2.6 in the other 116. But that number compares groups of games. It is not the measured effect of such a
sentence. Over the whole game, the rule lost 56 games in which the agent never tried to take the object. In 38 of them the list
is right. Saving half of them gives 19 games, and it counts no game that the sentence loses. The examples won only 14 of these
38. In all 300 games they won 41 that the rule lost, and lost 39 that the rule won.

**The smallest case.** "Put a cool pan on the countertop", room 7. With the rule, the first 14 places the agent went
to, in 30 steps, were 9 cabinets, 3 drawers, the fridge and a shelf. It lost. The pan stood on the stove. The list for a pan says: stove burner, countertop.

**The closest case where it should fail.** "Put a clean cup in the cabinet", room 6. The cup is in the fridge. The list says
countertop, sink, dining table.

## Power

From the same pairs of conditions in the earlier run (`python short_analysis.py power`), the standard error is 3.0 points.

| True gain from the places at step 20 | shown | | True difference to the examples, 50 steps | "enough" |
|---:|---:|---|---:|---:|
| +4 | 0.18 | | −8 | 0.01 |
| +6 | 0.41 | | −4 | 0.18 |
| +8 | 0.67 | | 0 | 0.67 |
| +12 | 0.96 | | +3 | 0.92 |

This is an approximation: the new condition has not been measured, so its error is taken from the rule and the examples. With
an error of 4 points, a gain of 12 is shown with 0.78 and "enough" at no difference with 0.40. A gain of half the size we
expect would often be missed. A "no" in test 1 is therefore no proof that places do not help.

## What could fool us

- **The label "list is right"** had an error until today: it also counted the destination. The corrected label is used, only for
  the descriptive split.
- **The list could leak the answer.** It is built from the 350 bank games only. Tests check that no tested game and no family of one is in the bank.
  Some games are still very similar: in 5 of them a shown example has exactly the actions that won the game in the earlier run.
  That can only favour the examples.
- **The sentence could be missing or about another object.** The runner records the list in every episode. Two games have no list.
  A test compares the shown block with the rule block: only the sentence may differ.
- **The short memory could win only because long prompts confuse this model.** Then it is still the better memory here, but for
  another reason. The comparison with the rule alone is not affected.

## What this cannot show

- One model, one environment, one play per condition. The 300 games were used before, and the idea comes from earlier runs on
  them. Test 2 needs a repeat elsewhere before it becomes general advice.
- The rule, the lists and the examples all come from an expert program, not from the agent's own games.
- Whether the same works where places are not predictable.

## Cost

About 22 hours on one RTX 3060, estimated from the earlier runs. No API costs.
