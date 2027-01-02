"""Rebuild data/textcraft_unit_targets.csv from the public unit files in tools/api_studies and compare.

Standard library only. Run from the repository root: python paper/preprint-1/scripts/check_target_map.py
"""
import csv
import hashlib
import json
import os
import sys

REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
BASE = os.path.join(REPO, "tools", "api_studies", "textcraft")
SOURCES = {  # program: (unit file, SHA-256 pinned before the measurement)
    "TEXTCRAFT-API-HAIKU-COMPOUND-V1B": ("data/compound/units_main_R2b1.25.json",
                                         "618050ac8f5321d1600b4d34b590473a9e616e5a7481f6e2246d51f95efbe585"),
    "TEXTCRAFT-API-HAIKU-RT-SWAP-V1": ("data_swap/compound/units_main_R2b1.25.json",
                                       "e9730a1aa274aca83f0ff8f12244efb0bc1241fb2c31e37a6a794b086e08f8fc"),
}


def main() -> int:
    targets = {}
    for program, (name, digest) in SOURCES.items():
        with open(os.path.join(BASE, name), "rb") as f:
            raw = f.read().replace(b"\r\n", b"\n")
        if hashlib.sha256(raw).hexdigest() != digest:
            print(f"{name}: not the pinned file")
            return 1
        data = json.loads(raw)
        for u in data if isinstance(data, list) else data["units"]:
            targets[program, u["unit"]] = u["targets"]
    ids = {n: f"t{i:03d}" for i, n in enumerate(sorted({t for v in targets.values() for t in v}), 1)}
    with open(os.path.join(REPO, "paper", "preprint-1", "data", "textcraft_unit_targets.csv"), encoding="utf-8") as f:
        rows = {(r["program"], r["unit"]): {r["target_1"], r["target_2"]} for r in csv.DictReader(f)}
    missing = [k for k in rows if k not in targets]
    wrong = [k for k, v in rows.items() if k in targets and {ids[t] for t in targets[k]} != v]
    print(f"units in the map {len(rows)}, units in the public files {len(targets)}, targets {len(ids)}, "
          f"not found {len(missing)}, different {len(wrong)}")
    return int(bool(missing or wrong or len(rows) != len(targets)))


if __name__ == "__main__":
    sys.exit(main())
