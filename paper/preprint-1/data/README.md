# TextCraft addendum: which units share a target

`textcraft_unit_targets.csv` adds one thing that the frozen packages do not contain: which two crafting targets each
unit of the two compound TextCraft programs asks for. Without it the registered analysis of these programs cannot be
recomputed. The frozen packages in `data/lab/` are unchanged.

| Column | Meaning |
|---|---|
| `program` | laboratory program id |
| `unit` | unit id, equal to the `unit` column of the package's `per_unit.csv` without its `<hash>~` prefix |
| `target_1`, `target_2` | anonymous ids of the unit's two targets |

The ids `t001` to `t111` replace the item names. They are numbered once over both programs, in the alphabetical order of
the names. The order matters: the registered bootstrap sorts the targets before it draws, so another numbering would
give slightly different intervals. The programs share no target (60 in COMPOUND-V1B, 51 in RT-SWAP-V1).

The map was made from the unit files that the laboratory pinned before the measurement. Their SHA-256 values are in the
`program` and `run` objects of each package's `knowledge.jsonl`:

| Program | Package | SHA-256 of the source unit file |
|---|---|---|
| TEXTCRAFT-API-HAIKU-COMPOUND-V1B | `data/lab/autolab-textcraft-api-haiku-compound-v1b/` | `618050ac8f5321d1600b4d34b590473a9e616e5a7481f6e2246d51f95efbe585` |
| TEXTCRAFT-API-HAIKU-RT-SWAP-V1 | `data/lab/autolab-textcraft-api-haiku-rt-swap-v1/` | `e9730a1aa274aca83f0ff8f12244efb0bc1241fb2c31e37a6a794b086e08f8fc` |

The source files are public in `tools/api_studies/textcraft`. `python paper/preprint-1/scripts/check_target_map.py` checks
their digests and rebuilds this map from them.

Recompute the registered analysis with the standard library only:

```bash
python paper/preprint-1/scripts/textcraft_cluster.py
```

It writes `derived/textcraft_cluster.json`. `scripts/build_evidence.py` runs the same code.

# ALFWorld games whose target object starts in two places

`double_placement_games.csv` lists 17 of the 600 games of Appendix B2. They are left out in one sensitivity check.

| Column | Meaning |
|---|---|
| `game` | game id, equal to the `unit` column of the packages' `per_unit.csv` without its `<hash>~` prefix |
| `object` | type of the object that starts in two or more places |
| `receptacles` | types of these places |
| `game_sha256` | SHA-256 of the game's `game.tw-pddl` |

Rule: in the initial state of the game file, an object of the goal's type has an `inReceptacle` fact for two or more
receptacles, and at least one of them is of the goal's receptacle type. Picking the object up removes only one of these
facts. The agent can then clean, heat or cool the object in its hand, and the goal is already satisfied. By the rules
of the game this is a correct win. In all 17 games the reference solution in the game file ends with the clean, heat
or cool command and never puts the object down. The list says nothing about how often the evaluated models won this way.

Source: the `train` game files that `alfworld-download` installs in the folder `json_2.1.1` (archive
`json_2.1.2_tw-pddl.zip`). To rebuild the list (standard library only):

```bash
python paper/preprint-1/scripts/double_placement.py --find "$ALFWORLD_DATA/json_2.1.1"
```

Without `--find` the script prints the three contrasts of Appendix B2 without these games.

`double_placement_all_programs.csv` applies the same rule to all 1,163 `train` games of the paper's ALFWorld programs.
It lists 32 games: the 17 above, 12 from V4, 2 from W2 and 1 from K0P. The extra column `programs` names the programs
that use each game. `--find-all` rebuilds it. The 100 `valid_seen` games of V3 were not checked.

# Programs that stopped before measuring

`stopped_programs.csv` lists the programs of this line that the laboratory registered and stopped before any game had a
recorded outcome. It is copied from the laboratory's private program record. The reasons are summaries in English.

| Column | Meaning |
|---|---|
| `program` | laboratory program id |
| `registered_utc`, `stopped_utc` | time of the registration and of the last stop decision |
| `stage` | `instrument review`, `plan review` (reviewer and auditor roles) or `coordinator` (the coordinator agent) |
| `reason` | why it stopped |
| `followed_by` | the next program of the same series |
| `program_record`, `stop_record` | identifiers of the two objects in the laboratory's record |

# TextCraft SYNTAX-V1: two files made with the Minecraft recipes

The runner of #427 (`tools/textcraft_syntax/src/syntax_agent.py`) needs the Minecraft 1.16.5 recipes for three parts of
`decide`: the groups of items made of the same raw materials, which its registered interval counts as dependent, the
replay of every game by `check`, and the descriptive splits. The repository does not hold the recipes, so two files made
with them stand in for these parts. The episode records in `data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c1/` to
`-c8/` are unchanged.

| File | Content |
|---|---|
| `textcraft_syntax_groups.csv` | `target`: each of the 508 measured items, sorted; `group`: a number from 1 to 255. Items with the same number are made of the same raw materials (`textcraft.World.materials`); the numbers follow the order of the items. The file does not say what the materials are. |
| `textcraft_syntax_decide_4b.json` | the printed output of `syntax_agent.py decide` on the eight folders, with the recipes |

`scripts/textcraft_syntax.py`, called by `build_evidence.py` after `scripts/other_tasks.py`, computes the registered
intervals and answer from the records and the groups with the runner's own functions, and checks them against the second
file and the differences against `other_tasks.py`. The descriptive split by a shown needed step is read from the second
file; the build checks that its two parts add up. With the recipes (fetched as the README of `tools/textcraft_syntax`
says), this command runs `check` on every folder and makes both files again:

```bash
python paper/preprint-1/scripts/textcraft_syntax.py --recipes <data/minecraft>
```

# The confirmation on 285 games: answers without an action tag

`confirm_answer_format.csv` adds three counters to the packages `data/lab/alfworld-confirm-285-qwen3-4b/` and
`data/lab/alfworld-confirm-285-qwen35-9b/`, which publish invalid and cut-off answers but not these. The packages are unchanged.

| Column | Meaning |
|---|---|
| `model` | `qwen3-4b` or `qwen35-9b` |
| `task`, `repeat`, `arm` | the episode, as in the package's `per_episode.csv` |
| `untagged_not_truncated` | answers without a complete `<action>...</action>` pair that were not cut off at the token limit |
| `invalid_no_action_tag` | answers without an `<action>` tag that gave no allowed action, cut off or not (the counter of V4's rule) |
| `empty_retries` | requests repeated after an empty answer (zero in every episode) |

The runner counted them during the run (`classify_answer` in `tools/alfworld_ladder/agent.py`, summed in `rule_v2/src/rule_agent.py`). They were taken from the full records, which are not public because they hold the
model's actions and parts of its answers. Every record agrees with the published row of its episode in steps, tokens, invalid and cut-off answers:

```bash
python paper/preprint-1/scripts/confirm_format.py --records <Qwen3-4B records.jsonl> <Qwen3.5-9B records.jsonl>
```
