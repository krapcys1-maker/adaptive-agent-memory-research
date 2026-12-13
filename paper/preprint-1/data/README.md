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

The source files themselves are not public, so a reader can check the pins but not the step from the source files to
this map.

Recompute the registered analysis with the standard library only:

```bash
python paper/preprint-1/scripts/textcraft_cluster.py
```

It writes `derived/textcraft_cluster.json`. `scripts/build_evidence.py` runs the same code.
