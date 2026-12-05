# SCOMP-1 State compatibility crossover

**Status: pilot stopped at the frozen gate.** None of the 12 no-note attempts solved the task. Eleven failed with a wrong current part at the second action, one with an unavailable fixture at the third. All responses parsed and no infrastructure error occurred. The main phase did not run. The pilot measures feasibility of the instrument, with no causal memory comparison.

The [frozen protocol](protocol.md) and [run receipt](run-receipt.json) describe the test. [SCOMP-2](../state-compatibility-v2/) freezes a separate route-selection test with fresh family IDs. The first version required the model to assemble a route from action rows. The second version supplies complete routes for selection and still executes every chosen action against the world state.

Recompute coverage and the gate from the compact episode table with `python scripts/state_compatibility/run.py replay`.
