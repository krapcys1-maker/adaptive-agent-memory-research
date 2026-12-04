# ALFWorld B07 display-gate transfer check

Status: frozen before the B07 gate replay

This is a small follow-up to ALFWORLD-MEMORY-GATE-CPU-V1. B07 is the independently verified
volunteer reference cell on different hardware and replicate seed. The aggregate B07 arm
counts were public and already known. The candidate rules and this input were fixed before
inspecting their conditional B07 outcomes.

Use the 20 no-memory and retrieved pairs at seed 1. Exclude every exact task family present
in any of the three fit series, before using that family's outcomes. Public input metadata
showed one such task. Keep the 19 other paired games. For each scoring fold, fit the frozen
ridge policy on the three original series outside that floor-plan fold. Use the same
128-token matching bands, exact-goal quotas and score tie rule. The original exact match
rule, mean-match rule and ridge policy are scored alongside uniform random, always and
never showing memory.

This check asks whether the previously observed budget effect appears on a small external
cell. Its sample size and number of switchable cases are explicit. It is an exploratory
transfer check and cannot qualify a GPU run by overturning the primary screen. There are
zero new model calls.
