"""Registry of the lab programs the preprint uses, with their evidential role.

Everything here is a pointer to a published package (``data/lab/autolab-*``) or a
statement of how the paper treats it. No result is typed in here: every number is
computed by ``build_evidence.py`` from the package's ``per_unit.csv`` and
cross-checked against the package's ``knowledge.jsonl`` result object.

A program whose package is not (yet) in the repository is PENDING: the build
script leaves every number for it as ``PENDING`` and fills it automatically once
the lab's export lands under the listed ``package`` path.

Evidential classes (see the manuscript, Section "Evidence classes"):
  instrument   – a check of the instrument, not a test of memory
  invalid      – a memory test that the lab's own pre-registered criteria flag
                 (measurement problem); reported, never used as support
  development  – valid, pre-registered inside the lab, but the design was
                 iterated on the same game pools and is not a confirmation
  acceptance   – a pre-registered test of the released package on fresh games
  replication  – a pre-registered re-test of an earlier contrast
  extension    – a pre-registered new question on an established instrument
"""

ROOT_PACKAGES = "data/lab"

# Keys are short ids used in tables and macros (letters only, LaTeX-safe).
PROGRAMS = [
    dict(key="VthreeQ", program="ALFWORLD-LADDER-R4-V3", package="autolab-alfworld-ladder-r4-v3",
         env="ALFWorld", model="Qwen3-4B", mode="normal, T=50", role="invalid",
         memory_arms=["retrieved_task"], placebo="placebo",
         binding_note="measurement problem: decoder returned empty answers in 94/100 no-memory episodes; "
                      "erratum CORR-V3 marks placebo−none invalid"),
    dict(key="VfourQ", program="ALFWORLD-LADDER-R4-V4", package="autolab-alfworld-ladder-r4-v4",
         env="ALFWorld", model="Qwen3-4B", mode="normal, T=50", role="invalid",
         memory_arms=["retrieved_task"], placebo="placebo",
         binding_note="measurement problem: pre-registered format criterion exceeded "
                      "(invalid_no_action_tag per step +0.034 > 0.03)"),
    dict(key="KzeroP", program="ALFWORLD-LADDER-R4-K0P", package="autolab-alfworld-ladder-r4-k0p",
         env="ALFWorld", model="Qwen3-4B", mode="normal, T=50", role="instrument",
         memory_arms=[], placebo="placebo",
         binding_note="instrument check of a prose placebo (placebo_v2); solve rates descriptive only"),
    dict(key="VfiveB", program="ALFWORLD-LADDER-R4-V5B", package="autolab-alfworld-ladder-r4-v5b",
         env="ALFWorld", model="Qwen3-4B", mode="normal, T=50", role="development",
         memory_arms=["retrieved_task", "mismatched_type"], placebo="placebo",
         binding_note="valid; sequential design stopped at look 2 (z = 2.7777)"),
    dict(key="VsixQ", program="ALFWORLD-LADDER-R4-V6", package="autolab-alfworld-ladder-r4-v6",
         env="ALFWorld", model="Qwen3-4B", mode="normal, T=50", role="replication",
         memory_arms=["retrieved_task", "retrieved_steps", "retrieved_plan"], placebo="placebo",
         binding_note="valid; retrieved_task registered as the replication of V5B on fresh games (milestone M2), "
                      "the steps/plan arms are development; ran to its final look (z = 2.4166); "
                      "retrieved_plan arm has a format measurement problem"),
    dict(key="WtwoQ", program="ALFWORLD-LADDER-R4-V6-W2", package="autolab-alfworld-ladder-r4-v6-w2",
         env="ALFWorld", model="Qwen3-4B", mode="normal, T=50", role="acceptance",
         memory_arms=["experience_memory"], placebo="placebo",
         binding_note="valid; acceptance test of the released package on 206 reserved games; equivalent at ±0.12"),
    dict(key="HardA", program="ALFWORLD-API-HAIKU-HARD-V1", package="autolab-alfworld-api-haiku-hard-v1",
         env="ALFWorld", model="Claude Haiku 5.5", mode="HARD, T*=20", role="extension",
         memory_arms=["retrieved_task", "mismatched_type", "experience_memory"], placebo="placebo",
         binding_note="valid; second model family on the V6 games under a different instrument (HARD mode, T*=20 "
                      "chosen after a ceiling pilot); lab verdict on retrieved - placebo: inconclusive at SESOI 0.12 "
                      "(z = 2.394, family of 3)"),
    dict(key="RepB", program="ALFWORLD-API-HAIKU-REP-T20-V1B", package="autolab-alfworld-api-haiku-rep-t20-v1b",
         env="ALFWorld", model="Claude Haiku 5.5", mode="HARD, T*=20", role="extension",
         memory_arms=["retrieved_task", "type_only", "entity_only"], placebo="placebo",
         binding_note="valid; 300 games, 180 of them from V5B; same-type walkthroughs without shared objects against "
                      "other-type walkthroughs with shared objects (z = 2.394, family of 3)"),
    dict(key="SelfC", program="ALFWORLD-API-HAIKU-SELFBANK-V1", package="autolab-alfworld-api-haiku-selfbank-v1",
         env="ALFWorld", model="Claude Haiku 5.5", mode="HARD, T*=20", role="extension",
         memory_arms=["retrieved_self", "retrieved_task"], placebo="placebo",
         binding_note="valid; bank of the agent's own successes (first registered arm) and the expert bank, same games "
                      "as A (z = 2.2414, family of 2)"),
    dict(key="RuleD", program="ALFWORLD-API-HAIKU-RULE-V2", package="autolab-alfworld-api-haiku-rule-v2",
         env="ALFWorld", model="Claude Haiku 5.5", mode="HARD, T*=20", role="extension",
         memory_arms=["retrieved_task", "retrieved_self", "type_rule", "type_rule_bare"], placebo="placebo",
         binding_note="valid; realises the design selected as RULE-V1; primary analysis = arm - arm contrasts "
                      "(retrieved_task - type_rule, conditioning retrieved_task - type_rule_bare; z = 2.394, family "
                      "of 3); the lab's arm - placebo verdicts are secondary; same 300 games as Haiku A"),
    dict(key="EMseven", program="TEXTCRAFT-M5-EM7", package="autolab-textcraft-m5-em7",
         env="TextCraft", model="Qwen3-4B", mode="normal", role="invalid",
         memory_arms=["experience_memory", "mismatched_target"], placebo="placebo",
         binding_note="registered binding verdict: measurement_problem (pooled format-failure criterion failed on "
                      "experience_memory − mismatched_target); the lab's automatic Wald analysis is secondary"),
    dict(key="TCB", program="TEXTCRAFT-API-HAIKU-COMPOUND-V1B", package="autolab-textcraft-api-haiku-compound-v1b",
         env="TextCraft (compound)", model="Claude Haiku 5.5", mode="compound, budget 1.25x expert", role="extension",
         memory_arms=["experience_memory", "mismatched_target"], placebo="placebo",
         binding_note="valid (lab audit); binding label from a target-cluster bootstrap, recomputed in "
                      "textcraft_cluster.py from the unit-to-target map in paper/preprint-1/data/"),
    dict(key="TCS", program="TEXTCRAFT-API-HAIKU-RT-SWAP-V1", package="autolab-textcraft-api-haiku-rt-swap-v1",
         env="TextCraft (compound)", model="Claude Haiku 5.5", mode="compound, budget 1.25x expert", role="extension",
         memory_arms=["retrieved_task", "mismatched_target"], placebo="placebo",
         binding_note="valid (lab audit); COMPOUND-V1B with the roles of bank and test swapped; binding label from a "
                      "target-cluster bootstrap, recomputed in textcraft_cluster.py; "
                      "pre-registered sub-plan leakage rule (B1): results also without units flagged target_in_shown_tree"),
]

# Exploratory runs outside the lab pipeline (published per-game tables only).
SIDE_RUNS = [
    dict(key="DShardOne", file="ds-hard-1.csv", model="DeepSeek V4.1 Flash", mode="HARD", games="V6 (195)"),
    dict(key="DShardTwo", file="ds-hard-2.csv", model="DeepSeek V4.1 Flash", mode="HARD", games="V6 (100)"),
    dict(key="NemoOne", file="nemo-1.csv", model="Mistral Nemo 12B", mode="normal", games="V6 (200)"),
    dict(key="NemoFloor", file="nemo-floor.csv", model="Mistral Nemo 12B", mode="HARD", games="V6 (100)"),
    dict(key="VsixSeedOne", file="v6-seed1.csv", model="Qwen3-4B", mode="normal", games="V6 (300), seed 1"),
    dict(key="VfiveSeedOne", file="v5b-seed1.csv", model="Qwen3-4B", mode="normal", games="V5B (201), seed 1"),
]

# Volunteer placebo-check cells (data/contrib), Qwen3-4B-Instruct-2507-FP8 on the V4 pool.
CELLS = [
    dict(key="BzeroThree", dir="placebo-v4-B03-r1-mt0-fr0", login="2018cx", status="validated (sensitivity class)"),
    dict(key="BzeroSeven", dir="placebo-v4-B07-r1-mt8-fr0", login="kangtegong", status="validated (reference class)"),
    dict(key="BzeroOne", dir="placebo-v4-B01-r1-mt0-fr0-x139ed663", login="Paramesh-Aennam",
         status="incomplete (46/60), not validated, not pooled"),
]

# Repeats of a laboratory program run outside the laboratory pipeline (data/contrib). They have episode records and a
# card, but no protocol or result object, so they are not PROGRAMS; they are not 20-game placebo-check cells either.
# The planned comparisons are the ones named in the package README; the build checks our numbers against that README.
CONTRIB_RUNS = [
    dict(key="RuleQ", dir="rulev2-qwen3-4b-krapcys1-maker-b1-15", repeats="ALFWORLD-API-HAIKU-RULE-V2",
         same_games_as=["RuleD", "VsixQ"], env="ALFWorld", model="Qwen3-4B", mode="normal (V6 prompt), T*=20",
         role="repeat, plan not registered publicly",
         planned=[("retrieved_task", "type_rule"), ("type_rule_bare", "none"), ("retrieved_self", "retrieved_task"),
                  ("retrieved_task", "placebo")],
         descriptive=[("retrieved_task", "type_rule_bare"), ("type_rule", "none"), ("retrieved_self", "placebo"),
                      ("placebo", "none")],
         records_before_pause=1680,  # blocks 1-14, complete before the interruption (package README)
         hard_file="hard_aborted_build_records.jsonl", hard_readme="won {won} of {n} "),
    dict(key="RuleNine", dir="rulev2-qwen35-9b-kangtegong-b1-15", repeats="ALFWORLD-API-HAIKU-RULE-V2",
         same_games_as=["RuleD", "VsixQ"], env="ALFWorld", model="Qwen3.5-9B", mode="normal (V6 prompt), T*=20",
         role="repeat by a co-author, plan public in issue #359",
         # issue #359 names the first three; the fourth is taken over from the Qwen3-4B repeat
         planned=[("retrieved_task", "type_rule"), ("type_rule_bare", "none"), ("retrieved_self", "retrieved_task"),
                  ("retrieved_task", "placebo")],
         descriptive=[("retrieved_task", "type_rule_bare"), ("type_rule", "none"), ("retrieved_self", "placebo"),
                      ("placebo", "none")],
         records_before_pause=None,  # no interruption (package README)
         hard_file="hard_block1_records.jsonl", hard_readme="{n} games; won {won}, "),
]

ALFWORLD_TYPES = [
    "pick_and_place_simple", "look_at_obj_in_light", "pick_clean_then_place_in_recep",
    "pick_heat_then_place_in_recep", "pick_cool_then_place_in_recep", "pick_two_obj_and_place",
]
TYPE_SHORT = {
    "pick_and_place_simple": "simple", "look_at_obj_in_light": "look", "pick_clean_then_place_in_recep": "clean",
    "pick_heat_then_place_in_recep": "heat", "pick_cool_then_place_in_recep": "cool", "pick_two_obj_and_place": "two",
}
