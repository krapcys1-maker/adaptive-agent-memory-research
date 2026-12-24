# Checks of the goal-wording run (#516, #533)

Written by `scripts/goal_wording.py`; not counted in `CHECKS.md`.

8 of 8 checks passed.

| Passed | Check | Detail |
|---|---|---|
| yes | goal-wording: the package's check.py recomputes both reports from per_episode.csv | check.py |
| yes | goal-wording, Qwen3-4B: shares of wins and of unprepared objects counted from per_episode.csv equal the report | named/none 60.6; named/placebo 55.2; named/card 60.6; named/rt 64.7; adj/none 11.9; adj/placebo 7.3; adj/card 57.7; adj/rt 51.6 |
| yes | goal-wording, Qwen3-4B: all five planned claims (97.5%) are confirmed and equal the README | +48.7 [39.3, 58.0]; +35.5 [23.8, 47.3]; +39.7 [31.9, 47.4]; +44.3 [36.3, 52.3]; +34.8 [24.2, 45.4] |
| yes | goal-wording, Qwen3-4B: answers without a tag, walkthroughs against placebo within 0.03 per step; against no memory outside | {'none': 0.059899999999999995, 'placebo': 0.024400000000000005} |
| yes | goal-wording, Qwen3.5-9B: shares of wins and of unprepared objects counted from per_episode.csv equal the report | named/none 47.0; named/placebo 45.7; named/card 62.8; named/rt 74.9; adj/none 20.7; adj/placebo 16.3; adj/card 63.7; adj/rt 75.7 |
| yes | goal-wording, Qwen3.5-9B: all five planned claims (97.5%) are confirmed and equal the README | +26.3 [17.5, 35.1]; +27.0 [17.8, 36.2]; +55.0 [46.3, 63.7]; +59.4 [51.2, 67.6]; +30.2 [21.6, 38.7] |
| yes | goal-wording, Qwen3.5-9B: answers without a tag, walkthroughs against placebo within 0.03 per step; against no memory within | {'none': 0.0002, 'placebo': 0.00020000000000000004} |
| yes | goal-wording: for heating alone the effect of the wording is not shown on either model |  |
