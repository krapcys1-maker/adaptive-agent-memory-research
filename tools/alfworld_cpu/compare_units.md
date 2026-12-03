# Paired per-unit comparisons (issue #169, part 1)

CPU-only, standard library. Run from the repository root (PowerShell example).
The expected cohort is the public **executed** V6 run record, independent of the two outcome tables:

```powershell
$review = New-Item -ItemType Directory -Path (Join-Path ([IO.Path]::GetTempPath()) ([guid]::NewGuid()))
python -c 'import json,pathlib,sys; p=pathlib.Path("data/lab/autolab-alfworld-ladder-r4-v6/knowledge.jsonl"); run=next(x for x in map(json.loads,p.read_text(encoding="utf-8").splitlines()) if x["id"]=="run:ce59d37333f8a5f6"); pathlib.Path(sys.argv[1]).write_text(json.dumps(run["payload"]["units"]),encoding="utf-8")' "$review/units.json"
python tools/alfworld_cpu/compare_units.py data/lab/autolab-alfworld-ladder-r4-v6/per_unit.csv --baseline placebo --candidate retrieved_task --seed 0 --cycle 1 --repeat-csv data/lab/side-runs-2026-11/v6-seed1.csv --repeat-seed 1 --manifest "$review/units.json" --output "$review/paired.csv"
node tools/alfworld_cpu/verify_units.mjs --reference | Out-File -Encoding utf8 "$review/independent.json"
python -m pytest -q tests/test_alfworld_compare_units.py tests/test_alfworld_compare_integrity.py
```

Choose different arms and a single cycle and seed. Tables require unit, arm, seed and solved columns.
The selected outcome must be binary, and a selected error field, if present, must equal zero.
Matching uses full IDs. Pass `--manifest` to check each arm against a separate JSON array of unique IDs.
Without it, the tool checks equal nonempty coverage across arms, which cannot detect a unit omitted everywhere.
The summary records when cohort, cycle or configuration verification was unavailable.

The Python CLI uses `read_run` and `compare_runs`. This API enforces distinct seeds, matching ordered arms,
equal known cycles and equal supplied settings. Supply JSON objects through `--config` and
`--repeat-config` to compare declared settings, excluding selectors and the seed. Equality of supplied
objects is not evidence that the instrument actually ran. The lower-level `read_arms`/`compare` APIs accept
outcome maps and have no cross-run metadata to validate.
Both CLIs reject duplicate JSON object keys, including nested and escaped spellings. The Node verifier
is an independent check of the pinned reference and tested fixtures, not a fully interchangeable API;
JSON numeric representation and ordering of arbitrary identifiers can differ between runtimes.

SHA-256 and CSV parsing consume the same in-memory bytes. File descriptor metadata before and after the
read detects ordinary concurrent changes, not all adversarial rewrites. The tool stages and syncs a temporary
file in the destination directory, then publishes with an exclusive hard link. Unlike POSIX rename, this
does not overwrite a racing destination. Unlike opening the final path with exclusive creation, this does not
expose a partial CSV. NTFS and POSIX filesystems with hard-link support can use this path. Other volumes
fail without falling back to an unsafe write. A process killed during staging can leave an orphan temporary file.
The operation does not guarantee directory-entry durability after sudden power loss.

## Reference check

Public V6 per_unit.csv (Git blob 44d08d069f9d0fe687fedaaa032793700b805bd4; 1500 rows) and V6 seed-1 CSV (1054a782c9048234ee9fe463fe293e9e37ddc84e; 600 rows): 300 exactly paired units, seed 0 gains 72, losses 33, both solved 110, both unsolved 85, net +0.130. These counts match the V6 package README. Same-arm seed disagreement: placebo 62, retrieved_task 76, either 122. Of the gains/losses, 36/24 have disagreement; 36 gains and 9 losses retain their direction in both seeds.

These reference numbers were independently recalculated in a separate JavaScript routine on the complete public tables via the GitHub connector, after seeing the published results. The independent verifier now checks the public CSV blobs and compares all 300 result rows with Python in a differential test, including all repeat flags. The run record is pinned by Git blob and all five seed-0 arms and both seed-1 arms match its exact 300 IDs. All are in the separately pinned eligible pool of 360. The community replication sample documented in SETUP_SAME.md is a different cohort. The run record establishes the published executed population, not private job scheduling or the original selection sequence. No new agent episodes or model calls. The flags describe observed seed variability, not per-game significance, a calibrated rung-0 noise threshold or causal attribution. Same IDs alone do not prove comparable instruments. Do not equate no observed repeat disagreement with reliability.

The public seed-1 addendum reports the same instrument, model, bank, arms and key decoder settings. The seed-1 CSV has no cycle, error, instrument revision or retrieval-source fields. Its cycle and configuration therefore remain unverified from the table. The rerun was later and not interleaved, and changed both sampling and retrieval tie-breaks. These outcomes do not isolate a causal seed effect. See the [seed-1 addendum](../../docs/11-research-laboratory/errata/2026-11-23-alfworld-ladder-r4-v6-seed1-and-d8-addendum.md) and [instrument pins](../alfworld_ladder/v6/SETUP_SAME.md).

Scope: Refs #169, first part as split in comment 7318362471; no viewer or private trajectories, no changes to frozen evidence, thresholds or production code. Disclosure: OpenAI GPT-6.2 assisted implementation and analysis with prior exposure. Not a blind or independent human review.
