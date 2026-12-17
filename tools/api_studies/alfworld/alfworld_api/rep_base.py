"""Pinned base-rate evidence of F2-1 (replaces the pilot rule of study A; plan F2-1 'Trudność' and 3.4 item 3).

Source: the raw records of ALFWORLD-API-HAIKU-SELFBANK-BUILD/c1 (Claude Haiku 5.5, arm ``none``, HARD + action-only,
50 steps, seed 0, this instrument's code) on the 350 SELFBANK-BUILD games, read only, pinned by sha256
(:data:`RAW_SHA256`). From them: the share of games won within T* = 20 steps (``metrics.won`` and
``metrics.won_step`` <= 20), Wilson 95% interval, per type, and on the 300 F2-1 units (50 per type).

Rule (frozen here, before any F2-1 episode): GO for T* = 20 when the records are the pinned file, every one is arm
``none`` of the build experiment, and the base rate at T* = 20 on all 350 games lies in the B122 band [0.30, 0.65]
(owner band); otherwise NO-GO. The result file ``base/base_t20.json`` is what the runner (``--base-evidence``) and
the envelope pin.

    python -X utf8 -m alfworld_api.rep_base --raw <ALFWORLD-API-HAIKU-SELFBANK-BUILD/c1/raw.jsonl> [--write]
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import sys
from collections import Counter
from pathlib import Path

from . import rep_units, units

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "base" / "base_t20.json"
RAW_DEFAULT = "<lab>/runs/ALFWORLD-API-HAIKU-SELFBANK-BUILD/c1/raw.jsonl"
RAW_SHA256 = "47fc9b14ec39bc5a124910666e91164dc905a381004e97f24b16bfc131663a7b"
BUILD_EXPERIMENT = "alfworld-api-haiku-selfbank-build"
T_STAR = 20
MAX_STEPS = 30
BAND = (0.30, 0.65)
MODEL = "claude-haiku-5-5"


def wilson(k: int, n: int, z: float = 1.959964) -> list[float]:
    if n == 0:
        return [0.0, 1.0]
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return [round(c - h, 4), round(c + h, 4)]


def evaluate(raw: str | Path) -> dict:
    data = Path(raw).read_bytes()
    sha = hashlib.sha256(data).hexdigest()
    recs = [json.loads(x) for x in data.decode("utf-8").splitlines() if x.strip()]
    reasons = []
    if sha != RAW_SHA256:
        reasons.append(f"records sha256 {sha[:12]} is not the pinned {RAW_SHA256[:12]}")
    build = set(rep_units.build_tasks())
    tasks = [units.task_of(r["unit"]) for r in recs]
    if sorted(tasks) != sorted(build) or any(r.get("arm") != "none" for r in recs):
        reasons.append("records are not one none episode per SELFBANK-BUILD game")
    if any(r["unit"] != units.lab_unit_id(BUILD_EXPERIMENT, units.task_of(r["unit"])) for r in recs):
        reasons.append("unit ids are not those of the build experiment")
    win = {units.task_of(r["unit"]): bool(r["metrics"].get("won") and (r["metrics"].get("won_step") or 99) <= T_STAR)
           for r in recs}
    win30 = {units.task_of(r["unit"]): bool(r["metrics"].get("won") and (r["metrics"].get("won_step") or 99) <= 30)
             for r in recs}
    k, n = sum(win.values()), len(win)
    per_type = {}
    for ty in units.TYPES:
        ts = [t for t in win if units.type_of(t) == ty]
        per_type[ty] = {"n": len(ts), "won_t20": sum(win[t] for t in ts),
                        "rate": round(sum(win[t] for t in ts) / max(1, len(ts)), 4)}
    rep = rep_units.load()
    kr = sum(win.get(t, False) for t in rep)
    rate = k / n if n else 0.0
    if not BAND[0] <= rate <= BAND[1]:
        reasons.append(f"base rate {rate:.3f} outside the band {BAND}")
    refusals = sum(int(r["metrics"].get("api_refusals") or 0) for r in recs)
    return {"decision": "GO" if not reasons else "NO-GO", "reasons": reasons, "model": MODEL, "t_star": T_STAR,
            "max_steps": MAX_STEPS, "arm": "none", "source_experiment": BUILD_EXPERIMENT,
            "records_file": Path(raw).resolve().as_posix(), "records_sha256": sha, "records": n,
            "won_t20": k, "rate": round(rate, 4), "wilson95": wilson(k, n),
            "won_t30": sum(win30.values()), "rate_t30": round(sum(win30.values()) / max(1, n), 4),
            "per_type": per_type, "f2_1_units": {"n": len(rep), "won_t20": kr, "rate": round(kr / max(1, len(rep)), 4),
                                                 "units_sha256": units.sha256(rep_units.UNITS_FILE)},
            "api_refusals": refusals, "band": list(BAND),
            "rule": "GO when the records are the pinned SELFBANK-BUILD c1 raw.jsonl (one none episode per build game) "
                    "and the share won within 20 steps lies in [0.30, 0.65]"}


def load_result(path: str | Path) -> dict:
    """The runner's check of ``--base-evidence``: GO for this model, T* = 20, the pinned records and these units."""
    res = json.loads(Path(path).read_text(encoding="utf-8"))
    if res.get("decision") != "GO" or res.get("model") != MODEL or res.get("t_star") != T_STAR \
            or res.get("records_sha256") != RAW_SHA256 or res.get("max_steps") != MAX_STEPS:
        raise ValueError(f"base evidence {path} is not a GO for {MODEL} with T* = {T_STAR} on the pinned records")
    if res.get("f2_1_units", {}).get("units_sha256") != units.sha256(rep_units.UNITS_FILE):
        raise ValueError("base evidence was computed for another F2-1 unit list")
    return res


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="base-rate evidence of F2-1 (T* = 20)")
    ap.add_argument("--raw", default=RAW_DEFAULT)
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args(argv)
    res = evaluate(a.raw)
    if a.write:
        OUT.parent.mkdir(parents=True, exist_ok=True)
        OUT.write_text(json.dumps(res, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({k: res[k] for k in ("decision", "rate", "wilson95", "won_t20", "records", "reasons")}))
    return 0 if res["decision"] == "GO" else 1


if __name__ == "__main__":
    sys.exit(main())
