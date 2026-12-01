# Erratum: two rounding errors in the V6 addendum (the D8 sentence against the filler)

Added 2026-12-01. Document: the [V6 addendum](2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md), section 2,
"How to read it", the bullet "Transform games against the filler". The V6 package is not affected: its published bytes
are unchanged.

Reported by [@Yusyer174](https://github.com/Yusyer174) in
[#283](https://github.com/krapcys1-maker/adaptive-agent-memory-research/pull/283), a partial outside recheck of the
side-run numbers towards [#261](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/261). Thank you.

## What was wrong

Two printed values of a descriptive comparison across runs, on the 151 transform games:

| quantity | gains / losses | exact value | printed | correct |
|---|---:|---|---:|---:|
| D8 sentence − `placebo`, exact two-sided McNemar p | 31 / 17 | 0.059463… | 0.060 | 0.059 |
| `placebo` − `none` within V6 | 13 / 17 | −4 / 151 = −0.026490… | −0.027 | −0.026 |

The gains / losses, the difference +0.093 and the interval [+0.003, +0.180] on the same line were correct.

Both errors fit rounding twice, first to four decimals and then to three: 0.05946 → 0.0595 → 0.060, and
−0.02649 → −0.0265 → −0.027. The script that printed these values is not published, so this cause is inferred from
the numbers, not confirmed in its code.

The addendum now prints the correct values, with a note that links here.

## The exact p and the interval disagree at the margin

The exact McNemar p (0.059) is above 0.05. The paired Newcombe interval (method 10), [+0.003, +0.180], excludes zero,
with a lower bound of +0.0029. The two methods disagree at the margin. The addendum labels this comparison descriptive
and across runs, and draws no conclusion from either side of 0.05; that does not change.

## The same check on the other side-run documents

We recomputed the paired contrasts printed in the documents below from the public per-game tables
([`data/lab/side-runs-2026-11/`](../../../data/lab/side-runs-2026-11/README.md)) and the packages' `per_unit.csv`.
Each value was rounded once, half up, at the precision the document prints:
- the [V6 addendum](2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md): 17 contrasts;
- the [V5B seed-1 addendum](2026-11-23-alfworld-ladder-r4-v5b-seed1-addendum.md): 6;
- the [V5B secondary-contrast addendum](2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md): 1 (its difference
  and gains / losses; its sequential interval is reproduced by the command on that page);
- the [side-studies note](../side-studies-2026-11.md): 30, including the per-stratum differences and the two NEMO-1
  sensitivity rows.

For each of the 54 contrasts the check covers n and the difference, and, where printed, the gains / losses, the exact
McNemar p and the Newcombe interval. It also covers:
- the Holm-adjusted p of the two primary contrasts of DS-HARD-1, DS-HARD-2 and NEMO-1;
- the two same-game shifts between DS-HARD-1 and DS-HARD-2 on their 99 shared games;
- the solve rates of the D8 arm and the V6 arms on the transform and other games.

Only the two values above differ. The [evidence summary](../evidence-summary-2026-11.md) and the repository README do
not repeat either of them.

Not covered by this check: the two-seed t-intervals, the difference-of-differences intervals and the bootstrap
intervals. `tests/test_v6_seed1_d8_addendum.py` already recomputes the two-seed t-intervals. The output of #283 covers
all three and flags no other mismatch; its bootstrap intervals are new estimates, not a reproduction of ours.

`tests/test_side_run_rounding.py` repeats this check and fails if a printed value differs from the exact value
rounded once.

**Who computed it.** A session of the project's automated coordinator, a Claude model, recomputed both reported values
and ran the sweep with its own Python code. It did not reuse the code of #283 or the project's analysis code. This is
an internal check within one model family. The outside check is the one in #283: separate Node.js code, prepared with
OpenAI GPT-6.2 assistance, as its README discloses. We ran its `recheck.mjs --verify` on a clean clone of #283 at
`5d08561` (Node.js v24.13.0, `core.autocrlf=false`). It printed "Verified: pinned input blobs and reference JSON
match." and exited with 0.

## What does not change

- The D8 rule words: "memory adds beyond the convention" on transform games, "harmful" on the other games.
- Every other number in the V6 addendum and the other side-run documents.
- The V6 package, its three primary contrasts, its findings, its verdicts and its direction status.
