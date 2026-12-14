# Heating and the baseline in four Haiku series (#376)

This is an independent CPU check of the heating comparison in Appendix B2 of the preprint draft (#342). It uses only
the standard library and makes no model calls. `analysis.py` writes `output.txt`. Heating was singled out after the
results were known, so everything here is descriptive.

```bash
python data/contrib/kangtegong-heating-baseline-2026-12/analysis.py > data/contrib/kangtegong-heating-baseline-2026-12/output.txt
```

The inputs are the per-game tables of the four Claude Haiku 5.5 series: HARD-V1, SELFBANK-V1, RULE-V2 and
REP-T20-V1B. They are pinned by SHA-256 and are the files at a6ab6eb, which are unchanged on main.
- Success means won by step 20. It is derived from `won_step`, not read from `solved`.
- Intervals are 95% and clustered by floor plan (CR1), with the formula in the draft.
- "Filler" is `placebo` and "expert" is `retrieved_task`.

## 1. Inputs

- Each series has 300 games and one seed, with one row per game and arm. There are no duplicates.
- HARD, SELFBANK and RULE-V2 ran the same 300 games, called pool A here. REP ran 300 other games, called pool B.
  That makes 600 distinct games, 99 of them heating: 49 in pool A and 50 in pool B.
- Success derived from `won_step` equals `solved` in every row of all four tables.

## 2. Each series on its own (heating games, by step 20)

| series | filler − none | expert − filler | expert − none |
|---|---|---|---|
| HARD (49) | −0.184 [−0.351, −0.017] | +0.245 [+0.101, +0.388] | +0.061 [−0.127, +0.249] |
| SELFBANK (49) | −0.265 [−0.406, −0.124] | +0.408 [+0.265, +0.551] | +0.143 [+0.007, +0.279] |
| RULE-V2 (49) | −0.184 [−0.307, −0.060] | +0.265 [+0.093, +0.438] | +0.082 [−0.078, +0.241] |
| REP (50) | −0.280 [−0.426, −0.134] | +0.200 [−0.007, +0.407] | −0.080 [−0.274, +0.114] |

`output.txt` also has the gains and losses, all games, and the other types for each series.

## 3. Pooled by distinct game

Repeats are averaged first, and then every distinct game counts once.

| | filler − none | expert − filler | expert − none |
|---|---|---|---|
| heating, 99 games on 26 plans | −0.246 [−0.345, −0.147] | +0.253 [+0.128, +0.377] | +0.007 [−0.103, +0.117] |
| other types, 501 games on 105 plans | +0.004 [−0.029, +0.037] | +0.134 [+0.096, +0.172] | +0.138 [+0.101, +0.175] |
| heating minus other types | −0.250 [−0.345, −0.154] | +0.119 [−0.007, +0.245] | −0.131 [−0.246, −0.016] |

The first two rows equal the draft's table to three decimals (`pooled/heat/*` and `pooled/other/*` in
`evidence.json`). The last row is new. The draft says its table does not test the difference between the groups, so
this row gives an interval for that difference: the slope on a heating indicator, with the same CR1 clustering. I
checked it against a separate numpy sandwich estimate, and the two agree to four decimals.

Heating minus other types, for each pool on its own:

| | filler − none | expert − filler | expert − none |
|---|---|---|---|
| pool A (HARD, SELFBANK, RULE-V2) | −0.203 [−0.315, −0.091] | +0.167 [+0.058, +0.275] | −0.036 [−0.146, +0.074] |
| pool B (REP) | −0.296 [−0.445, −0.147] | +0.072 [−0.143, +0.287] | −0.224 [−0.419, −0.029] |

## 4. What this says

- **The answer depends on the baseline, as the draft says.** On heating, the expert walkthroughs are +0.253 above
  the filler but only +0.007 above no memory.
- **The filler's harm on heating holds up.**
  - It is below zero in each of the four series and in both pools, which share no games.
  - Leaving out any one of the three pool-A series keeps it between −0.184 and −0.224.
  - Of the six task types, heating is the only one where the filler is clearly below no memory.
  - Its gap to the other types stays clear of zero with Bonferroni over all 18 type-by-contrast rows in `output.txt`
    (adjusted [−0.396, −0.104]).
- **The weak expert − none on heating does not hold up as well.**
  - In pool A it is +0.095 [−0.008, +0.199], close to the other types (gap −0.036). Most of the deficit comes from
    REP (−0.080; gap −0.224).
  - With the 18-row adjustment, its gap includes zero ([−0.307, +0.045]).
- **Cooling goes the other way.** There the filler is above no memory: +0.091, with a gap to the other types of
  +0.153 (adjusted [+0.018, +0.289]). So "the filler hurts the transform tasks" would be wrong. Across the four
  series the harm is largest and most consistent on heating. In RULE-V2 alone, though, the filler is also below no
  memory on the other types (−0.084 [−0.131, −0.036]), and there the gap to heating is −0.100 [−0.228, +0.027].

What these tables cannot settle:
- **Selection.** Heating was chosen after the types had been compared. The adjusted intervals cover the scan in this
  file, but not every earlier look.
- **One model, two game sets.** The three pool-A series rerun the same 49 heating games with the same model. Their
  agreement shows the harm is not one unlucky run, but every series used one model, and each pool used one set of
  heating games.
- **Cause.** The tables have no action logs, so they cannot say why the filler hurts heating. The cause could be the
  longer prompt, a step the filler crowds out, or something else.
