# SHORT-4B: can one sentence about usual places replace two worked examples?

**Short answer.** In this run, yes. The same AI agent got 300 household tasks in a text game. With a short rule and one sentence about where the object is usually found it solved **203**. With two full solved examples it solved **187**, with the rule alone **172**, without memory **154**.

Before the run we agreed to accept the short memory if it costs less than 8 percentage points against the examples. It met that limit. We did **not** show that it is better than the examples. Its text is about a quarter as long, and a whole game used 31% fewer tokens on average.

Measured on 15–16 December 2026. Model: Qwen3-4B-Instruct-2507 (FP8), run locally. Game: ALFWorld. n = 300 units (games), each played once in every condition, at most 50 steps.

## What was compared

| Condition | What the agent sees in every step | Memory, tokens per step | Won by step 20 | Won by step 50 |
|---|---|---:|---:|---:|
| `none` | no memory | 0 | 80 | 154 |
| `type_rule_bare` | a short rule for the task type | 198 | 99 | 172 |
| `rule_places_bare` | the same rule and one sentence: up to three kinds of place where this object was usually found | 227 | **153** | **203** |
| `retrieved_task` | two solved games with the most similar goal | 852 | 143 | 187 |

The rule, the places and the examples all come from the same bank of 350 games solved by an expert program. No tested game is in the bank. The [plan](../../../tools/alfworld_ladder/rule_v2/SHORT_PLAN.md) with both tests, the limit of 8 points and our predictions was public before the first game ([#430](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/430)).

## Results

| Planned test | Difference | 97.5% interval | Won only by the first / only by the second | Reading |
|---|---:|---:|---:|---|
| 1. Does the place sentence help early? Rule and places − rule, step 20 | **+18.0 points** | +11.6 to +24.4 | 64 / 10 | yes |
| 2. Is the short memory enough? Rule and places − two examples, step 50 | +5.3 points | −1.6 to +12.3 | 49 / 33 | enough: above −8 |

**Against an agent without memory, both time limits.** These are descriptive 95% intervals. This run had no filler condition, so it cannot say how much any longer text would change.

| Condition − no memory | Step 20 | Step 50 |
|---|---|---|
| rule | +6.3 (+1.3 to +11.3) | +6.0 (−0.7 to +12.7) |
| rule and places | **+24.3** (+18.2 to +30.4) | **+16.3** (+8.9 to +23.7) |
| two examples | +21.0 (+14.9 to +27.1) | +11.0 (+3.5 to +18.5) |

- **The sentence still helps over the whole game:** +10.3 points over the rule alone (+4.4 to +16.2).
- **The rule alone was not shown to be enough.** It won 172 games here and 185 in our earlier run. Against the examples it is at −5.0 points (95% interval −11.7 to +1.7), so a loss of more than 8 points is possible.
- **It uses fewer tokens.** One game took 53,357 tokens on average, with the examples 77,789: 31% less. In 67 of the 300 games it took more.
- **We predicted 120 to 138 wins at step 20 and 190 to 204 at step 50.** The first number came out higher than we expected. The simplest rival idea, that the model knows usual places already, predicted 102 at step 20.

## Where it helped and where it did not

**The gain over the plain rule is in games where the list was right.** At step 20, 53 of the 54 extra wins come from them. At step 50 they give 35 extra wins, and the other 65 games lose four.

| The list names a place where the object really was | Games | None | Rule | Rule and places | Examples |
|---|---:|---:|---:|---:|---:|
| yes, won by step 20 | 235 | 62 | 82 | **135** | 120 |
| yes, won by step 50 | 235 | 117 | 138 | **173** | 153 |
| no, or no list, won by step 20 | 65 | 18 | 17 | 18 | 23 |
| no, or no list, won by step 50 | 65 | 37 | 34 | 30 | 34 |

With a wrong list or none the agent won 30 games, with the plain rule 34. That gap is too small to call. Two of the 65 games have no list, so there both memories were the same.

| Task type, won by step 50 | Games | None | Rule | Rule and places | Examples |
|---|---:|---:|---:|---:|---:|
| cool an object, then place it | 49 | 20 | 27 | **41** | 35 |
| heat an object, then place it | 49 | 26 | 32 | **38** | 34 |
| clean an object, then place it | 53 | 17 | 32 | **36** | 31 |
| look at an object under a lamp | 50 | 23 | 22 | 25 | **31** |
| place an object | 46 | 41 | 41 | 43 | 44 |
| place two objects | 53 | **27** | 18 | 20 | 12 |

**With two objects, every memory won fewer games than none by step 50.** For the two examples the loss is −28.3 points (95% interval −46.2 to −9.9). For the two short memories the direction is the same, but the intervals include zero. The agents with memory usually found and took the first object. They more often failed to take the second one. This group was not a planned test.

## Why, as far as the records show

**The agent more often goes to a suggested place first and picks up the right object sooner.** The first place it visited was on the list in 196 games. With the rule alone this happened in 94. The first stop was not always the right one, but by step 20 the agent held the right object in 222 games, against 159.

- **An example.** "Cool a pan and put it on the counter." The list said stove, then counter. The agent saw the pan on the second stove burner at step 7, took it at step 9 and won at step 14. With the rule alone it opened one cabinet after another and lost.
- **An example against it.** "Put a clean cup in the cabinet." The list said counter, sink and dining table, but the cup was in the fridge. The agent with the list took a mug instead and lost. With the rule alone it looked into the fridge and won at step 16.

**How the lost games ended** (each one replayed and sorted by a script with rules fixed before the run). This is the state of the game, not a proven cause.

| State at step 50 | None | Rule | Rule and places | Examples |
|---|---:|---:|---:|---:|
| repeated the same command | 71 | 26 | 26 | 55 |
| never saw the object | 24 | 33 | 19 | 16 |
| took another object | 26 | 32 | 19 | 9 |
| had only one of two objects | 10 | 18 | 16 | 18 |
| a third of the steps without a command | 2 | 11 | 11 | 10 |
| other | 13 | 8 | 6 | 5 |
| **All lost games** | **146** | **128** | **97** | **113** |

Each game is counted in the first row that fits, in the order of the script. "Other" includes one game with examples in which the agent put an egg into the microwave but never heated it.

**Errors in the answers.** Share of all steps:

| | None | Rule | Rule and places | Examples |
|---|---:|---:|---:|---:|
| answer without an action tag | 1.3% | 7.0% | 7.1% | 5.0% |
| answer cut off at the token limit | 3.7% | 6.2% | 6.7% | 7.6% |
| action with no effect in the game (includes the two rows above) | 13.2% | 21.9% | 23.0% | 31.7% |

The rule with and without places makes about the same errors, so format does not explain the gain from the sentence. It may be a part of the difference to the examples and to no memory.

**The same conditions in our earlier run** on these games: no memory 79 wins by step 20 and 154 by step 50 (here 80 and 154), rule 102 and 185 (here 99 and 172), examples 142 and 187 (here 143 and 187). No difference is clear.

## Read this before you cite it

A second AI model (GPT) audited the raw records and tried to refute the result. It recomputed the main numbers, and both conclusions stayed. These limits remain:

1. **We tested the whole sentence, not only the place names.** It also adds a few words and says that the places come from expert solutions. A list for the wrong object, in the same form, would separate the two.
2. **"Enough" is not "better".** In 33 games the examples won and the short memory lost. The limit of 8 points is our own choice.
3. **The environment accepts a few odd wins.** In two games a mug is listed in the coffee machine and on the counter at the same time. Six episodes were counted as won although the prepared mug was never put down. Without these two games the tests give +17.8 and +5.4 points.
4. **The places come from an expert program,** not from the agent's own games.
5. **One model, one environment, one play per condition.** The same 300 games were used in earlier runs, and the idea came from them. Test 2 should be repeated elsewhere before it becomes general advice.
6. **Our script for the lost games had an error, now corrected.** It missed steps without a command, so it put some games in other rows. No win or loss changed.

## What we would test next

- A list for another object in the same form, to see whether the place names do the work.
- The same list built from the agent's own wins instead of an expert.
- Why agents with memory less often pick up the second object when two are needed.

@kangtegong tests the same sentence on a larger model, with all memories padded to one length, in [#404](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/404).

## Credit

The place lists and the sentence come from @kangtegong's proposal in #404 and the work on [#357](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/357).

## Files

- `per_unit.csv`: one row per game and condition. `list_right` says whether the list names a kind of place that holds the object at the start. `odd_win_game` marks the two games of point 3.
- `check.py`: recomputes the tables above. Run `python data/lab/alfworld-short-v1/check.py`; it needs only Python.

The two examples and the six odd wins come from the raw game logs, which are not public yet. All 1,200 episodes gave a result; none had to be repeated after a technical error. All were replayed twice from their recorded actions, with two separate scripts, and every result was the same.
