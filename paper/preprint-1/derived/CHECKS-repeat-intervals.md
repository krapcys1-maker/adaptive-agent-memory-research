# Checks of the published intervals that are computed again from the public files

Written by `scripts/repeat_intervals.py`; not counted in `CHECKS.md`.

5 of 5 checks passed.

| Passed | Check | Detail |
|---|---|---|
| yes | process criterion: every interval whose count is in the public tables is repeated to the published four places | 484 of 487 in 13 programs; not in the public tables: {'min_tokens': 3}; different: [] |
| yes | EM7: every interval of the registered analysis is repeated to 1e-9 in the registered order of the games | 13 of 13; different: [] |
| yes | second confirmation: the prediction test on qwen3-4b alone equals prediction.json | +0.18199 [+0.01481, +0.34916] |
| yes | second confirmation: the prediction test on qwen3.5-9b alone equals prediction.json | +0.21734 [+0.04719, +0.38749] |
| yes | K1: the three planned intervals computed from the public eval files equal its README |  M - P  +2.7  [-6.0; 11.4] ;  M - X  +4.1  [-4.4; 12.5] ;  M - S  -0.2  [-8.1; 7.7]  |
