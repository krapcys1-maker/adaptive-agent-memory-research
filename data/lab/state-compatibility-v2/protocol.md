# State compatibility at route selection (SCOMP-2)

**Tier E prospective mechanism test.** The protocol and code are frozen before the first SCOMP-2 response. SCOMP-1's no-note pilot solved 0/12. Eleven failures joined actions from different routes, chiefly at step 2. Its main phase remained unrun under its frozen rule. SCOMP-2 tests the selection of complete procedures to reduce the need to reconstruct paths from scrambled action rows. All SCOMP-2 families use a fresh generator namespace. The installed model and scope remain the same.

## Intervention

The generated graph contains 3, 5 or 7 five-action routes, all leading from the same start to the same target. Each route requires one unique fixture at steps 2–4 as well as shared, available fixtures. The two versions of a graph swap one fixture, so only one route works in each world. The model sees the complete routes, including their required fixtures, but does not receive a feasibility label. It returns one route ID using the same structured output constraints in all arms. The executor replays all five actions to determine success. The verifier independently checks that matching the printed fixture list against the starting inventory identifies the same unique route as executor replay and graph traversal.

The possible notes are the complete five-action procedure and its route ID from the sibling pair of worlds. The goal and route catalog are identical across the two sibling worlds. Each note appears once where it is executable and once where a prerequisite is missing. Both notes have the same syntactic form and length. Within each world the three fresh requests use, respectively, the compatible note, incompatible note and no note. Pilot and main IDs are disjoint.

## Execution

- Local Ollama, `qwen3.5:9b-q4_K_M`, digest `56671c2ab9385f9cfcb404638e32cd62d88e3501d44822208363c010179a3c90`. Temperature 0, think disabled, 4,096 context tokens and up to 48 output tokens. Fresh chat and fixed common generation seed for each world's three arms. Requests are in fixed seeded random order within each family. No repair, hidden retry, paid calls or model judging.
- No-note pilot, six families with two worlds each, two families per route count. Proceed when the pilot has at least 2/12 solutions, at most one format error and no infrastructure error. Retain any ceiling as a finding. This version can estimate the effect of showing an incompatible note even when the baseline is near ceiling.
- Main, 36 families, 12 per route count, two worlds each and three arms, 216 attempts total. SCOMP-2 has a cap of 228 requests inclusive of pilot, and SCOMP-1 consumed 12 local requests. An infrastructure error stops the phase and its partial ledger is retained.

## Analysis and decision

Use the [SCOMP-1 analysis and decision rules](../state-compatibility-v1/protocol.md#frozen-analysis-and-decision-rule). The primary contrast is compatible minus incompatible note. Compare each arm with no note to distinguish benefits from distraction. Record route-model answer validity, chosen route readiness and exact copied-note route. Treat malformed responses as failures. Any compatible/incompatible prompt-token pair mismatch, or a gap over 5 percentage points in format failure rates across the three arms, blocks a practical pass. Each world is observed in all three arms. Resample whole families stratified by route count. The derived equal-display policy assumes one uniformly sampled candidate from the two notes per world. The result is a synthetic within-model route-choice comparison with fully observable preconditions. There is no separate training or policy deployment.

The primary contrast is practical at 20 pp or more with a positive lower bound and nonnegative point estimates at all three route counts. If the upper interval bound is below 20 pp, the practical threshold was not reached. Other complete and valid outcomes are inconclusive. The no-note pilot and the v1 run are excluded from the effect estimate.
