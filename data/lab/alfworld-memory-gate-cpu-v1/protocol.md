# ALFWorld memory display gate CPU screen

Status: frozen before this retrospective replay

The question is whether information available before the first action improves the decision
to display a retrieved memory at a comparable prompt cost. This is a developmental screen
for issue #201 and the P3 memory gate. All three source series were already published, and
the perfect-goal-match rule was inspected on these data before this screen. The method is
registered before the new replay. The evidence has public prior exposure.

## Inputs and comparison

- Use every unique, successfully recorded seed-0, cycle-1 pair from V5B, V6 and W2. The
  compared arms are no memory and the series' treatment, either retrieved_task or
  experience_memory. A signed outcome is the treatment solve flag minus the no-memory flag.
  The source hashes and expected pair counts are frozen in plan.json.
- Use only the best goal match, the mean goal overlap of the two retrieved walkthroughs,
  and their recorded memory-block token count. These describe the candidate note available
  before the first action. Action errors, trajectories, total runtime and eventual success
  are excluded from model features.
- The primary policy fits a ridge regression to signed outcomes. A fixed alpha of 10
  shrinks feature estimates. Include nuisance task-type indicators in the fit. Use the
  continuous slopes for ranking, centered on top and mean similarity of 0.5 and 800
  block tokens. Standardize the continuous inputs on the fit split only.
- Leave one whole source series out and exclude every floor plan present in the scored
  fifth of that series from the fit, even in the other series. The five partitions use a
  fixed SHA-256 hash of the floor-plan label. Every outcome is scored under a model fit
  on other series and other floor plans. The public starting artifacts retain one
  previously sampled outcome per arm.
- Compare to uniform random display within each series, task type and 128-token block
  band. Each selects as many notes in each cell as the previously examined perfect-goal
  rule. Expected solves and expected input-note tokens for random display are computed
  analytically. Break score ties using the fixed hash salt in plan.json. The registered
  primary policy is ridge. Ranking by the mean match alone and the original perfect
  match rule are descriptive comparators.
- Score a policy by taking the recorded outcome of the selected arm for each game. The
  intervals are conditional bootstrap summaries of the fixed policy decisions, resampling
  floor-plan groups 10,000 times. The pooled calculation resamples common floor labels
  jointly across series. Model fit uncertainty and repeated API sampling are outside these
  intervals.

## Decision before a new GPU run

The predictive route qualifies for an independent GPU pilot only if the primary policy beats
the matched random expectation in all three series, gains at least three percentage points
pooled, has a positive lower bound in the grouped 95% interval, and its mean note-token budget
is within three percent of random in every series.

Separately screen the original perfect-match rule against always showing memory. A proposed
efficiency route qualifies for an independent pilot if it saves at least 40% of inserted
memory tokens in every series, the point loss is at most three percentage points in each
series, and the pooled grouped 95% lower bound is above minus three percentage points.
The token metric covers the note block only. These qualification thresholds are design
choices for this developmental screen. Independent fresh data are required for an efficacy
claim.

The screen makes no model calls and spends no API credits. Any GPU follow-up requires a fresh
approved development cohort and a separate frozen execution plan. Existing sealed data,
prior instruments and prior result packages stay outside this run.
