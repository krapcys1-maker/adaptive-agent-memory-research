# Addendum: a vague message in our TextCraft game

Added 2026-12-17. It concerns four published studies. Their measurements and reported numbers are unchanged:
[TEXTCRAFT-M5-EM7](../../../data/lab/autolab-textcraft-m5-em7/README.md),
[TEXTCRAFT-LOOP-V1](../../../data/lab/textcraft-loop-v1/README.md),
[COMPOUND-V1B](../../../data/lab/autolab-textcraft-api-haiku-compound-v1b/README.md) and
[RT-SWAP-V1](../../../data/lab/autolab-textcraft-api-haiku-rt-swap-v1/README.md).

**What was wrong.** If the agent named the right ingredients in the wrong amounts, the game answered "Could not find a
valid recipe for X", although that recipe stood in the prompt. All conditions of a study had the same message, so it
favours none of them by design. But an agent with solved examples may have gained partly because it made this mistake less
often. The limits that each study already reports stay as they are, such as the registered verdict of EM7.

**What we measured.** In [TEXTCRAFT-CLEAR-V1](../../../data/lab/textcraft-clear-v1/README.md) Qwen3-4B continued games
of LOOP-V1 with a clearer answer. It solved 9.7 to 13.5 points more tasks in all three conditions we tested: no memory,
filler text and examples. The loop warning of LOOP-V1 was not tested again. The examples still led the
filler text by +9.7 points (95% interval +5.3 to +14.0) and no memory by +13.7 points (+9.0 to +18.3).

**How to read the four studies now.**

- They describe an agent in a game with a vague message. Say so when you cite them.
- Do not replace their numbers with the new ones. The new games start from recorded games of LOOP-V1 and are no
  replication.
- We have not shown how much of an earlier gain came from the message. In the new run the lead over the filler was
  3.8 points smaller with the clear answer, but the interval reaches zero (−7.7 to 0.0).
- For EM7, and for Claude Haiku 5.5 in COMPOUND-V1B and RT-SWAP-V1, nobody has measured the effect of the message.
