## Per arm

| arm | episodes | solved | success | mean score | mean best score | mean steps | invalid share | untagged share | ended early | step limit |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| none | 30 | 4 | 0.133 | -13.6 | 39.6 | 34.2 | 0.375 | 0.055 | 13 | 13 |
| placebo | 30 | 4 | 0.133 | -20.9 | 32.5 | 29.9 | 0.635 | 0.206 | 14 | 12 |
| mismatched | 30 | 2 | 0.067 | -22.5 | 34.2 | 31.9 | 0.508 | 0.065 | 14 | 14 |
| retrieved_task | 30 | 4 | 0.133 | 8.1 | 40.4 | 43.1 | 0.613 | 0.100 | 7 | 19 |

## Two-choice and other task types

Two-choice: the 10 task types that end with a pick between two boxes or two inclined planes (sciworld.TWO_CHOICE). A right pick scores 100 whether or not the measurement was done.

| arm | two-choice: solved | two-choice: mean best score | other: solved | other: mean best score |
|---|---:|---:|---:|---:|
| none | 2/10 = 0.200 | 32.2 | 2/20 = 0.100 | 43.3 |
| placebo | 0/10 = 0.000 | 8.9 | 4/20 = 0.200 | 44.2 |
| mismatched | 0/10 = 0.000 | 23.2 | 2/20 = 0.100 | 39.6 |
| retrieved_task | 3/10 = 0.300 | 45.8 | 1/20 = 0.050 | 37.7 |

## By ExpRAG difficulty (task-type grouping, not the `easy` preset)

| arm | easy: solved | easy: mean best score | hard: solved | hard: mean best score |
|---|---:|---:|---:|---:|
| none | 3/17 = 0.176 | 49.8 | 1/13 = 0.077 | 26.3 |
| placebo | 3/17 = 0.176 | 37.9 | 1/13 = 0.077 | 25.4 |
| mismatched | 2/17 = 0.118 | 41.5 | 0/13 = 0.000 | 24.6 |
| retrieved_task | 2/17 = 0.118 | 42.2 | 2/13 = 0.154 | 38.0 |

## Verdict (none arm only)

success 4/30 = 0.133: **middle** (floor below 0.1, ceiling above 0.85). Without the two-choice task types: 2/20 = 0.100.

## Invalid moves that copy a walkthrough

Invalid moves that name an action (not the "None" of an untagged answer), and how many of them are exactly an action of a walkthrough: of the block the episode was shown, and of the two walkthroughs retrieved_task shows for the same variation and seed. In the arms that do not see those two, the second count is the chance level.

| arm | invalid moves naming an action | copy a shown walkthrough | games | copy the retrieved walkthroughs | games |
|---|---:|---:|---:|---:|---:|
| none | - | - | - | - | - |
| placebo | - | - | - | - | - |
| mismatched | 424 | 29 | 6 | 63 | 7 |
| retrieved_task | - | - | - | - | - |

## Paired differences: exploratory, a first look (no interval, no verdict)

| comparison | task types | pairs | success difference | mean score difference | mean best score difference |
|---|---|---:|---:|---:|---:|
| retrieved_task - none | all | 30 | +0.000 | +21.6 | +0.8 |
| retrieved_task - none | two-choice | 10 | +0.100 | +19.5 | +13.6 |
| retrieved_task - none | other | 20 | -0.050 | +22.7 | -5.6 |
| retrieved_task - placebo | all | 30 | +0.000 | +28.9 | +7.9 |
| retrieved_task - placebo | two-choice | 10 | +0.300 | +50.4 | +36.9 |
| retrieved_task - placebo | other | 20 | -0.150 | +18.2 | -6.5 |
| retrieved_task - mismatched | all | 30 | +0.067 | +30.5 | +6.2 |
| retrieved_task - mismatched | two-choice | 10 | +0.300 | +32.5 | +22.6 |
| retrieved_task - mismatched | other | 20 | -0.050 | +29.6 | -1.9 |
| mismatched - placebo | all | 30 | -0.067 | -1.6 | +1.7 |
| mismatched - placebo | two-choice | 10 | +0.000 | +17.9 | +14.3 |
| mismatched - placebo | other | 20 | -0.100 | -11.3 | -4.6 |
| placebo - none | all | 30 | +0.000 | -7.3 | -7.1 |
| placebo - none | two-choice | 10 | -0.200 | -30.9 | -23.3 |
| placebo - none | other | 20 | +0.100 | +4.5 | +0.9 |

## Per variation

Gold steps: the length of the variation's gold path in 1.2.3. It can be over the step budget, because the gold path measures temperatures or watches the inclined plane one step at a time, where `wait` skips ahead.

| variation | difficulty | preset | max steps | gold steps | arm | seed | end | score | steps | invalid | memory shown (train) | block tokens |
|---|---|---|---:|---:|---|---:|---|---:|---:|---:|---|---:|
| boil/18 | easy | easy | 120 | 123 | none | 0 | step_limit | 35 | 120 | 3 |  | 0 |
| boil/18 | easy | easy | 120 | 123 | placebo | 0 | ended | -100 | 1 | 0 | filler for boil/3, boil/12 | 4055 |
| boil/18 | easy | easy | 120 | 123 | mismatched | 0 | step_limit | 35 | 120 | 7 | chemistry-mix-paint-tertiary-color/13, inclined-plane-friction-named-surfaces/390 (other topics, for boil/3, boil/12) | 4054 |
| boil/18 | easy | easy | 120 | 123 | retrieved_task | 0 | step_limit | 35 | 120 | 80 | boil/3, boil/12 | 4055 |
| change-the-state-of-matter-of/18 | easy | easy | 70 | 91 | none | 0 | step_limit | 68 | 70 | 15 |  | 0 |
| change-the-state-of-matter-of/18 | easy | easy | 70 | 91 | placebo | 0 | step_limit | 71 | 70 | 26 | filler for change-the-state-of-matter-of/5, change-the-state-of-matter-of/10 | 1705 |
| change-the-state-of-matter-of/18 | easy | easy | 70 | 91 | mismatched | 0 | step_limit | 68 | 70 | 1 | chemistry-mix-paint-tertiary-color/6, chemistry-mix-paint-tertiary-color/7 (other topics, for change-the-state-of-matter-of/5, change-the-state-of-matter-of/10) | 1706 |
| change-the-state-of-matter-of/18 | easy | easy | 70 | 91 | retrieved_task | 0 | step_limit | 71 | 70 | 17 | change-the-state-of-matter-of/5, change-the-state-of-matter-of/10 | 1707 |
| chemistry-mix/17 | hard | easy | 50 | 18 | none | 0 | ended | -100 | 9 | 1 |  | 0 |
| chemistry-mix/17 | hard | easy | 50 | 18 | placebo | 0 | step_limit | 33 | 50 | 39 | filler for chemistry-mix/2, chemistry-mix/1 | 1415 |
| chemistry-mix/17 | hard | easy | 50 | 18 | mismatched | 0 | ended | -100 | 12 | 4 | test-conductivity/235, test-conductivity/380 (other topics, for chemistry-mix/2, chemistry-mix/1) | 1399 |
| chemistry-mix/17 | hard | easy | 50 | 18 | retrieved_task | 0 | step_limit | 25 | 50 | 18 | chemistry-mix/2, chemistry-mix/1 | 1416 |
| chemistry-mix-paint-secondary-color/19 | hard | easy | 50 | 22 | none | 0 | ended | -100 | 17 | 10 |  | 0 |
| chemistry-mix-paint-secondary-color/19 | hard | easy | 50 | 22 | placebo | 0 | step_limit | 10 | 50 | 38 | filler for chemistry-mix-paint-secondary-color/15, chemistry-mix-paint-secondary-color/14 | 1019 |
| chemistry-mix-paint-secondary-color/19 | hard | easy | 50 | 22 | mismatched | 0 | ended | -100 | 1 | 0 | test-conductivity/380, find-non-living-thing/14 (other topics, for chemistry-mix-paint-secondary-color/15, chemistry-mix-paint-secondary-color/14) | 1022 |
| chemistry-mix-paint-secondary-color/19 | hard | easy | 50 | 22 | retrieved_task | 0 | step_limit | 30 | 50 | 44 | chemistry-mix-paint-secondary-color/15, chemistry-mix-paint-secondary-color/14 | 1023 |
| chemistry-mix-paint-tertiary-color/26 | hard | easy | 50 | 32 | none | 0 | ended | -100 | 13 | 1 |  | 0 |
| chemistry-mix-paint-tertiary-color/26 | hard | easy | 50 | 32 | placebo | 0 | step_limit | 3 | 50 | 31 | filler for chemistry-mix-paint-tertiary-color/13, chemistry-mix-paint-tertiary-color/17 | 1977 |
| chemistry-mix-paint-tertiary-color/26 | hard | easy | 50 | 32 | mismatched | 0 | ended | -100 | 2 | 0 | grow-plant/9, test-conductivity/448 (other topics, for chemistry-mix-paint-tertiary-color/13, chemistry-mix-paint-tertiary-color/17) | 1979 |
| chemistry-mix-paint-tertiary-color/26 | hard | easy | 50 | 32 | retrieved_task | 0 | step_limit | 13 | 50 | 29 | chemistry-mix-paint-tertiary-color/13, chemistry-mix-paint-tertiary-color/17 | 1980 |
| find-animal/214 | easy | easy | 50 | 12 | none | 0 | step_limit | 25 | 50 | 17 |  | 0 |
| find-animal/214 | easy | easy | 50 | 12 | placebo | 0 | step_limit | 83 | 50 | 34 | filler for find-animal/94, find-animal/124 | 682 |
| find-animal/214 | easy | easy | 50 | 12 | mismatched | 0 | ended | -100 | 21 | 4 | chemistry-mix/11 (other topics, for find-animal/94, find-animal/124) | 680 |
| find-animal/214 | easy | easy | 50 | 12 | retrieved_task | 0 | ended | -100 | 4 | 0 | find-animal/94, find-animal/124 | 683 |
| find-living-thing/221 | easy | easy | 50 | 10 | none | 0 | step_limit | 67 | 50 | 23 |  | 0 |
| find-living-thing/221 | easy | easy | 50 | 10 | placebo | 0 | ended | -100 | 3 | 1 | filler for find-living-thing/11, find-living-thing/131 | 870 |
| find-living-thing/221 | easy | easy | 50 | 10 | mismatched | 0 | ended | -100 | 1 | 0 | chemistry-mix-paint-secondary-color/5, power-component-renewable-vs-nonrenewable-energy/5 (other topics, for find-living-thing/11, find-living-thing/131) | 866 |
| find-living-thing/221 | easy | easy | 50 | 10 | retrieved_task | 0 | ended | -100 | 2 | 0 | find-living-thing/11, find-living-thing/131 | 869 |
| find-non-living-thing/210 | easy | easy | 50 | 7 | none | 0 | step_limit | 75 | 50 | 10 |  | 0 |
| find-non-living-thing/210 | easy | easy | 50 | 7 | placebo | 0 | step_limit | 83 | 50 | 18 | filler for find-non-living-thing/30, find-non-living-thing/120 | 557 |
| find-non-living-thing/210 | easy | easy | 50 | 7 | mismatched | 0 | step_limit | 58 | 50 | 35 | chemistry-mix-paint-secondary-color/5, lifespan-longest-lived/2 (other topics, for find-non-living-thing/30, find-non-living-thing/120) | 555 |
| find-non-living-thing/210 | easy | easy | 50 | 7 | retrieved_task | 0 | step_limit | 58 | 50 | 46 | find-non-living-thing/30, find-non-living-thing/120 | 556 |
| find-plant/188 | easy | easy | 50 | 14 | none | 0 | step_limit | 25 | 50 | 30 |  | 0 |
| find-plant/188 | easy | easy | 50 | 14 | placebo | 0 | solved | 100 | 24 | 8 | filler for find-plant/38, find-plant/8 | 1062 |
| find-plant/188 | easy | easy | 50 | 14 | mismatched | 0 | step_limit | 75 | 50 | 37 | measure-melting-point-known-substance/54, lifespan-longest-lived/32 (other topics, for find-plant/38, find-plant/8) | 1061 |
| find-plant/188 | easy | easy | 50 | 14 | retrieved_task | 0 | step_limit | 75 | 50 | 44 | find-plant/38, find-plant/8 | 1062 |
| freeze/15 | easy | easy | 90 | 68 | none | 0 | step_limit | 48 | 90 | 77 |  | 0 |
| freeze/15 | easy | easy | 90 | 68 | placebo | 0 | ended | -100 | 3 | 0 | filler for freeze/4, freeze/5 | 2827 |
| freeze/15 | easy | easy | 90 | 68 | mismatched | 0 | ended | -100 | 8 | 3 | chemistry-mix-paint-tertiary-color/7, inclined-plane-friction-named-surfaces/154 (other topics, for freeze/4, freeze/5) | 2822 |
| freeze/15 | easy | easy | 90 | 68 | retrieved_task | 0 | step_limit | 0 | 90 | 73 | freeze/4, freeze/5 | 2823 |
| grow-fruit/88 | hard | easy | 80 | 69 | none | 0 | ended | -100 | 15 | 0 |  | 0 |
| grow-fruit/88 | hard | easy | 80 | 69 | placebo | 0 | ended | -100 | 12 | 4 | filler for grow-fruit/51, grow-fruit/33 | 3627 |
| grow-fruit/88 | hard | easy | 80 | 69 | mismatched | 0 | ended | -100 | 5 | 0 | test-conductivity/213, inclined-plane-friction-unnamed-surfaces/30 (other topics, for grow-fruit/51, grow-fruit/33) | 3622 |
| grow-fruit/88 | hard | easy | 80 | 69 | retrieved_task | 0 | step_limit | 27 | 80 | 9 | grow-fruit/51, grow-fruit/33 | 3623 |
| grow-plant/74 | hard | easy | 50 | 39 | none | 0 | step_limit | 27 | 50 | 13 |  | 0 |
| grow-plant/74 | hard | easy | 50 | 39 | placebo | 0 | step_limit | 27 | 50 | 15 | filler for grow-plant/18, grow-plant/37 | 2134 |
| grow-plant/74 | hard | easy | 50 | 39 | mismatched | 0 | step_limit | 27 | 50 | 21 | chemistry-mix-paint-tertiary-color/11, chemistry-mix-paint-tertiary-color/13 (other topics, for grow-plant/18, grow-plant/37) | 2135 |
| grow-plant/74 | hard | easy | 50 | 39 | retrieved_task | 0 | step_limit | 36 | 50 | 3 | grow-plant/18, grow-plant/37 | 2137 |
| identify-life-stages-1/7 | hard | easy | 50 | 27 | none | 0 | ended | -100 | 15 | 1 |  | 0 |
| identify-life-stages-1/7 | hard | easy | 50 | 27 | placebo | 0 | ended | -100 | 15 | 2 | filler for identify-life-stages-1/3, identify-life-stages-1/2 | 2134 |
| identify-life-stages-1/7 | hard | easy | 50 | 27 | mismatched | 0 | ended | -100 | 14 | 2 | use-thermometer/142, boil/3 (other topics, for identify-life-stages-1/3, identify-life-stages-1/2) | 2131 |
| identify-life-stages-1/7 | hard | easy | 50 | 27 | retrieved_task | 0 | ended | -100 | 32 | 13 | identify-life-stages-1/3, identify-life-stages-1/2 | 2132 |
| identify-life-stages-2/4 | hard | easy | 50 | 14 | none | 0 | ended | -100 | 5 | 0 |  | 0 |
| identify-life-stages-2/4 | hard | easy | 50 | 14 | placebo | 0 | solved | 100 | 16 | 8 | filler for identify-life-stages-2/3, identify-life-stages-2/1 | 1194 |
| identify-life-stages-2/4 | hard | easy | 50 | 14 | mismatched | 0 | step_limit | 4 | 50 | 49 | power-component-renewable-vs-nonrenewable-energy/1, power-component-renewable-vs-nonrenewable-energy/9 (other topics, for identify-life-stages-2/3, identify-life-stages-2/1) | 1190 |
| identify-life-stages-2/4 | hard | easy | 50 | 14 | retrieved_task | 0 | step_limit | 0 | 50 | 35 | identify-life-stages-2/3, identify-life-stages-2/1 | 1192 |
| inclined-plane-determine-angle/117 | easy | easy | 70 | 69 | none | 0 | solved | 100 | 14 | 2 |  | 0 |
| inclined-plane-determine-angle/117 | easy | easy | 70 | 69 | placebo | 0 | ended | -100 | 9 | 3 | filler for inclined-plane-determine-angle/73, inclined-plane-determine-angle/77 | 12191 |
| inclined-plane-determine-angle/117 | easy | easy | 70 | 69 | mismatched | 0 | step_limit | 10 | 70 | 64 | measure-melting-point-unknown-substance/16, measure-melting-point-unknown-substance/28, measure-melting-point-unknown-substance/51, measure-melting-point-unknown-substance/57 (other topics, for inclined-plane-determine-angle/73, inclined-plane-determine-angle/77) | 12193 |
| inclined-plane-determine-angle/117 | easy | easy | 70 | 69 | retrieved_task | 0 | ended | -100 | 44 | 21 | inclined-plane-determine-angle/73, inclined-plane-determine-angle/77 | 12191 |
| inclined-plane-friction-named-surfaces/846 | easy | easy | 50 | 51 | none | 0 | ended | -100 | 43 | 31 |  | 0 |
| inclined-plane-friction-named-surfaces/846 | easy | easy | 50 | 51 | placebo | 0 | step_limit | 0 | 50 | 42 | filler for inclined-plane-friction-named-surfaces/94 | 2062 |
| inclined-plane-friction-named-surfaces/846 | easy | easy | 50 | 51 | mismatched | 0 | step_limit | 5 | 50 | 44 | grow-fruit/54, lifespan-longest-lived-then-shortest-lived/28 (other topics, for inclined-plane-friction-named-surfaces/94) | 2056 |
| inclined-plane-friction-named-surfaces/846 | easy | easy | 50 | 51 | retrieved_task | 0 | solved | 100 | 7 | 1 | inclined-plane-friction-named-surfaces/94 | 2057 |
| inclined-plane-friction-unnamed-surfaces/83 | easy | easy | 70 | 181 | none | 0 | step_limit | 5 | 70 | 33 |  | 0 |
| inclined-plane-friction-unnamed-surfaces/83 | easy | easy | 70 | 181 | placebo | 0 | step_limit | 0 | 70 | 49 | filler for inclined-plane-friction-unnamed-surfaces/29 | 8629 |
| inclined-plane-friction-unnamed-surfaces/83 | easy | easy | 70 | 181 | mismatched | 0 | step_limit | 5 | 70 | 57 | grow-fruit/16, chemistry-mix/5, measure-melting-point-known-substance/11, measure-melting-point-known-substance/137 (other topics, for inclined-plane-friction-unnamed-surfaces/29) | 8619 |
| inclined-plane-friction-unnamed-surfaces/83 | easy | easy | 70 | 181 | retrieved_task | 0 | step_limit | 0 | 70 | 70 | inclined-plane-friction-unnamed-surfaces/29 | 8626 |
| lifespan-longest-lived/69 | easy | easy | 50 | 3 | none | 0 | solved | 100 | 3 | 0 |  | 0 |
| lifespan-longest-lived/69 | easy | easy | 50 | 3 | placebo | 0 | solved | 100 | 3 | 0 | filler for lifespan-longest-lived/21, lifespan-longest-lived/20 | 443 |
| lifespan-longest-lived/69 | easy | easy | 50 | 3 | mismatched | 0 | solved | 100 | 3 | 0 | power-component-renewable-vs-nonrenewable-energy/5 (other topics, for lifespan-longest-lived/21, lifespan-longest-lived/20) | 491 |
| lifespan-longest-lived/69 | easy | easy | 50 | 3 | retrieved_task | 0 | step_limit | 50 | 50 | 49 | lifespan-longest-lived/21, lifespan-longest-lived/20 | 442 |
| lifespan-longest-lived-then-shortest-lived/91 | easy | easy | 50 | 8 | none | 0 | ended | -100 | 8 | 1 |  | 0 |
| lifespan-longest-lived-then-shortest-lived/91 | easy | easy | 50 | 8 | placebo | 0 | ended | -100 | 11 | 4 | filler for lifespan-longest-lived-then-shortest-lived/33, lifespan-longest-lived-then-shortest-lived/48 | 623 |
| lifespan-longest-lived-then-shortest-lived/91 | easy | easy | 50 | 8 | mismatched | 0 | ended | -100 | 6 | 0 | chemistry-mix/4 (other topics, for lifespan-longest-lived-then-shortest-lived/33, lifespan-longest-lived-then-shortest-lived/48) | 620 |
| lifespan-longest-lived-then-shortest-lived/91 | easy | easy | 50 | 8 | retrieved_task | 0 | step_limit | 17 | 50 | 48 | lifespan-longest-lived-then-shortest-lived/33, lifespan-longest-lived-then-shortest-lived/48 | 623 |
| lifespan-shortest-lived/80 | easy | easy | 50 | 5 | none | 0 | solved | 100 | 4 | 0 |  | 0 |
| lifespan-shortest-lived/80 | easy | easy | 50 | 5 | placebo | 0 | solved | 100 | 11 | 5 | filler for lifespan-shortest-lived/37, lifespan-shortest-lived/23 | 393 |
| lifespan-shortest-lived/80 | easy | easy | 50 | 5 | mismatched | 0 | solved | 100 | 4 | 0 | power-component-renewable-vs-nonrenewable-energy/5 (other topics, for lifespan-shortest-lived/37, lifespan-shortest-lived/23) | 491 |
| lifespan-shortest-lived/80 | easy | easy | 50 | 5 | retrieved_task | 0 | step_limit | 50 | 50 | 48 | lifespan-shortest-lived/37, lifespan-shortest-lived/23 | 396 |
| measure-melting-point-known-substance/308 | easy | easy | 50 | 35 | none | 0 | ended | -100 | 8 | 3 |  | 0 |
| measure-melting-point-known-substance/308 | easy | easy | 50 | 35 | placebo | 0 | ended | -100 | 7 | 3 | filler for measure-melting-point-known-substance/60, measure-melting-point-known-substance/122 | 1763 |
| measure-melting-point-known-substance/308 | easy | easy | 50 | 35 | mismatched | 0 | ended | -100 | 11 | 1 | grow-plant/49, chemistry-mix/14 (other topics, for measure-melting-point-known-substance/60, measure-melting-point-known-substance/122) | 1760 |
| measure-melting-point-known-substance/308 | easy | easy | 50 | 35 | retrieved_task | 0 | solved | 100 | 12 | 2 | measure-melting-point-known-substance/60, measure-melting-point-known-substance/122 | 1761 |
| measure-melting-point-unknown-substance/183 | easy | easy | 50 | 95 | none | 0 | ended | -100 | 28 | 1 |  | 0 |
| measure-melting-point-unknown-substance/183 | easy | easy | 50 | 95 | placebo | 0 | ended | -100 | 4 | 0 | filler for measure-melting-point-unknown-substance/75, measure-melting-point-unknown-substance/86 | 3669 |
| measure-melting-point-unknown-substance/183 | easy | easy | 50 | 95 | mismatched | 0 | ended | -100 | 6 | 0 | grow-plant/44, inclined-plane-friction-named-surfaces/487 (other topics, for measure-melting-point-unknown-substance/75, measure-melting-point-unknown-substance/86) | 3664 |
| measure-melting-point-unknown-substance/183 | easy | easy | 50 | 95 | retrieved_task | 0 | ended | -100 | 14 | 0 | measure-melting-point-unknown-substance/75, measure-melting-point-unknown-substance/86 | 3665 |
| melt/16 | easy | easy | 70 | 42 | none | 0 | step_limit | 70 | 70 | 14 |  | 0 |
| melt/16 | easy | easy | 70 | 42 | placebo | 0 | ended | -100 | 7 | 3 | filler for melt/3, melt/0 | 2637 |
| melt/16 | easy | easy | 70 | 42 | mismatched | 0 | step_limit | 73 | 70 | 32 | chemistry-mix-paint-tertiary-color/14, inclined-plane-friction-named-surfaces/155 (other topics, for melt/3, melt/0) | 2639 |
| melt/16 | easy | easy | 70 | 42 | retrieved_task | 0 | step_limit | 2 | 70 | 48 | melt/3, melt/0 | 2637 |
| mendelian-genetics-known-plant/78 | hard | easy | 150 | 126 | none | 0 | solved | 100 | 3 | 0 |  | 0 |
| mendelian-genetics-known-plant/78 | hard | easy | 150 | 126 | placebo | 0 | ended | -100 | 3 | 0 | filler for mendelian-genetics-known-plant/57, mendelian-genetics-unknown-plant/156 | 8668 |
| mendelian-genetics-known-plant/78 | hard | easy | 150 | 126 | mismatched | 0 | ended | -100 | 3 | 0 | inclined-plane-friction-named-surfaces/128, inclined-plane-friction-named-surfaces/201 (other topics, for mendelian-genetics-known-plant/57, mendelian-genetics-unknown-plant/156) | 8669 |
| mendelian-genetics-known-plant/78 | hard | easy | 150 | 126 | retrieved_task | 0 | solved | 100 | 4 | 2 | mendelian-genetics-known-plant/57, mendelian-genetics-unknown-plant/156 | 8670 |
| mendelian-genetics-unknown-plant/270 | hard | easy | 150 | 135 | none | 0 | ended | -100 | 12 | 3 |  | 0 |
| mendelian-genetics-unknown-plant/270 | hard | easy | 150 | 135 | placebo | 0 | step_limit | 1 | 150 | 144 | filler for mendelian-genetics-unknown-plant/81, mendelian-genetics-unknown-plant/87 | 8790 |
| mendelian-genetics-unknown-plant/270 | hard | easy | 150 | 135 | mismatched | 0 | ended | -100 | 6 | 0 | inclined-plane-determine-angle/6, inclined-plane-friction-named-surfaces/142 (other topics, for mendelian-genetics-unknown-plant/81, mendelian-genetics-unknown-plant/87) | 8790 |
| mendelian-genetics-unknown-plant/270 | hard | easy | 150 | 135 | retrieved_task | 0 | ended | -100 | 10 | 2 | mendelian-genetics-unknown-plant/81, mendelian-genetics-unknown-plant/87 | 8791 |
| power-component/12 | hard | easy | 50 | 10 | none | 0 | ended | -100 | 6 | 0 |  | 0 |
| power-component/12 | hard | easy | 50 | 10 | placebo | 0 | step_limit | 63 | 50 | 38 | filler for power-component/5, power-component/8 | 913 |
| power-component/12 | hard | easy | 50 | 10 | mismatched | 0 | step_limit | 63 | 50 | 40 | identify-life-stages-2/0, lifespan-longest-lived/55 (other topics, for power-component/5, power-component/8) | 908 |
| power-component/12 | hard | easy | 50 | 10 | retrieved_task | 0 | solved | 100 | 9 | 0 | power-component/5, power-component/8 | 909 |
| power-component-renewable-vs-nonrenewable-energy/14 | hard | easy | 50 | 25 | none | 0 | step_limit | 43 | 50 | 19 |  | 0 |
| power-component-renewable-vs-nonrenewable-energy/14 | hard | easy | 50 | 25 | placebo | 0 | ended | -100 | 11 | 3 | filler for power-component-renewable-vs-nonrenewable-energy/6, power-component-renewable-vs-nonrenewable-energy/4 | 1829 |
| power-component-renewable-vs-nonrenewable-energy/14 | hard | easy | 50 | 25 | mismatched | 0 | step_limit | 43 | 50 | 11 | use-thermometer/195, use-thermometer/223 (other topics, for power-component-renewable-vs-nonrenewable-energy/6, power-component-renewable-vs-nonrenewable-energy/4) | 1824 |
| power-component-renewable-vs-nonrenewable-energy/14 | hard | easy | 50 | 25 | retrieved_task | 0 | step_limit | 48 | 50 | 9 | power-component-renewable-vs-nonrenewable-energy/6, power-component-renewable-vs-nonrenewable-energy/4 | 1825 |
| test-conductivity/510 | hard | easy | 50 | 46 | none | 0 | step_limit | 0 | 50 | 37 |  | 0 |
| test-conductivity/510 | hard | easy | 50 | 46 | placebo | 0 | step_limit | 0 | 50 | 47 | filler for test-conductivity/140, test-conductivity/125 | 1943 |
| test-conductivity/510 | hard | easy | 50 | 46 | mismatched | 0 | step_limit | 0 | 50 | 47 | grow-plant/53, freeze/6 (other topics, for test-conductivity/140, test-conductivity/125) | 1943 |
| test-conductivity/510 | hard | easy | 50 | 46 | retrieved_task | 0 | step_limit | 0 | 50 | 46 | test-conductivity/140, test-conductivity/125 | 1944 |
| test-conductivity-of-unknown-substances/309 | hard | easy | 50 | 36 | none | 0 | step_limit | 5 | 50 | 39 |  | 0 |
| test-conductivity-of-unknown-substances/309 | hard | easy | 50 | 36 | placebo | 0 | ended | -100 | 12 | 4 | filler for test-conductivity-of-unknown-substances/204, test-conductivity-of-unknown-substances/134 | 2373 |
| test-conductivity-of-unknown-substances/309 | hard | easy | 50 | 36 | mismatched | 0 | step_limit | 60 | 50 | 26 | lifespan-longest-lived/30, inclined-plane-friction-named-surfaces/520 (other topics, for test-conductivity-of-unknown-substances/204, test-conductivity-of-unknown-substances/134) | 2370 |
| test-conductivity-of-unknown-substances/309 | hard | easy | 50 | 36 | retrieved_task | 0 | step_limit | 5 | 50 | 36 | test-conductivity-of-unknown-substances/204, test-conductivity-of-unknown-substances/134 | 2371 |
| use-thermometer/270 | easy | easy | 50 | 13 | none | 0 | ended | -100 | 3 | 1 |  | 0 |
| use-thermometer/270 | easy | easy | 50 | 13 | placebo | 0 | ended | -100 | 4 | 0 | filler for use-thermometer/211, use-thermometer/253 | 1662 |
| use-thermometer/270 | easy | easy | 50 | 13 | mismatched | 0 | ended | -100 | 3 | 1 | grow-plant/55, chemistry-mix-paint-tertiary-color/14 (other topics, for use-thermometer/211, use-thermometer/253) | 1665 |
| use-thermometer/270 | easy | easy | 50 | 13 | retrieved_task | 0 | ended | -100 | 6 | 0 | use-thermometer/211, use-thermometer/253 | 1666 |
