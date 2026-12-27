# Checks of the split of the place-or-procedure run (#584)

Written by `scripts/place_procedure.py`; not counted in `CHECKS.md`.

4 of 4 checks passed.

| Passed | Check | Detail |
|---|---|---|
| yes | place-or-procedure-v1: walkthroughs - empty layout, interval from the records equals result.json | +0.13820 +0.32449 |
| yes | place-or-procedure-v1: all heating and cooling games are in the kitchen | room 10 |
| yes | place-or-procedure-v1: walkthroughs - places alone, and - empty layout, are above 0 in the kitchen and in tasks with an extra step, and not shown elsewhere | kitchen proc +0.060; kitchen full-skel +0.232; others proc -0.017; others full-skel -0.050; extra proc +0.083; extra full-skel +0.221; noextra proc -0.033; noextra full-skel -0.030 |
| yes | place-or-procedure-v1: walkthroughs - places alone stays above 0 when games that share a walkthrough are one group | +0.0184 +0.1905 |
