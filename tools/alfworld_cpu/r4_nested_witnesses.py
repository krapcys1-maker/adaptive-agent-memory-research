"""Verify constructive joint and nested-stage witnesses, not historical order."""
import csv
import hashlib
import io
import json
import subprocess
from collections import Counter, defaultdict
from pathlib import Path

from tools.alfworld_cpu.r4_interim_identifiability import SOURCES, label

ROOT = Path(__file__).resolve().parents[2]
FIXTURE = ROOT / "data/contrib/r4-interim-identifiability/nested-witnesses.json"
PIN = "98a48d21d9c80d985f66ad0453809f12375c0e74"


def require(condition, message):
    if not condition:
        raise ValueError(message)


def verify(c):
    vectors = [tuple(x) for x in c["vectors"]]
    totals = c["totals"]
    require(len(vectors) == len(totals) == len(set(vectors)), "Bad vector dimensions")
    require(all(len(v) == len(c["arms"]) and all(x in (-1, 0, 1) for x in v) for v in vectors), "Bad vector")
    require(all(type(x) is int and x >= 0 for x in totals) and sum(totals) == c["n"], "Bad final counts")
    out = {}
    for name in ("A", "B"):
        prev = [0] * len(totals)
        stages = []
        require(len(c[name]) == len(c["looks"]), "Wrong number of stages")
        for counts, (n, z, states) in zip(c[name], c["looks"]):
            require(len(counts) == len(prev) and sum(counts) == n, "Wrong stage size")
            require(all(type(x) is int and p <= x <= cap for p, x, cap in zip(prev, counts, totals)), "Non-nested or infeasible stage")
            require(len(states) == len(c["arms"]), "Wrong number of labels")
            metrics = []
            for i, arm in enumerate(c["arms"]):
                g = sum(k for k, v in zip(counts, vectors) if v[i] == 1)
                l = sum(k for k, v in zip(counts, vectors) if v[i] == -1)
                require(label(g, l, n, z - .00005) == states[i] == label(g, l, n, z + .00005), "Inconsistent stage label")
                metrics.append(dict(arm=arm, gain=g, loss=l, ties=n-g-l, difference_count=g-l, label=states[i]))
            stages.append(dict(n=n, metrics=metrics))
            prev = counts
        out[name] = stages
    require(out["A"][0]["metrics"][0]["difference_count"] != out["B"][0]["metrics"][0]["difference_count"], "Witnesses do not differ")
    return out


def verify_sources(version, c):
    prefix = f"data/lab/autolab-alfworld-ladder-r4-{version}"
    raw = {}
    for name, digest in SOURCES[version].items():
        raw[name] = subprocess.check_output(["git", "show", f"{PIN}:{prefix}/{name}"], cwd=ROOT)
        require(hashlib.sha256(raw[name]).hexdigest() == digest, f"Source hash differs: {version}/{name}")
    groups = defaultdict(dict)
    arms = {"placebo", *c["arms"]}
    for r in csv.DictReader(io.StringIO(raw["per_unit.csv"].decode("utf-8"), newline="")):
        if r["cycle"] != "1" or r["arm"] not in arms:
            continue
        require(r["seed"] == "0" and r["error"] == "0" and r["solved"] in ("0", "1") and r["arm"] not in groups[r["unit"]], "Invalid paired record")
        groups[r["unit"]][r["arm"]] = int(r["solved"])
    require(len(groups) == c["n"] and all(set(x) == arms for x in groups.values()), "Incomplete paired units")
    tally = Counter(tuple(r[a] - r["placebo"] for a in c["arms"]) for r in groups.values())
    require(tally == Counter(dict(zip(map(tuple, c["vectors"]), c["totals"]))), "Final joint counts differ")
    records = [json.loads(line) for line in raw["knowledge.jsonl"].decode("utf-8").splitlines() if line.strip()]
    by_id = {r["id"]: r for r in records}
    looks = [r["payload"] for r in records if r["kind"] == "decision" and r["payload"].get("action") == "interim_look"]
    require(len(looks) == len(c["looks"]), "Wrong number of recorded looks")
    for look, (n, z, states) in zip(looks, c["looks"]):
        require((look["n"], look["z"], [look["states"][a] for a in c["arms"]]) == (n, z, states), "Recorded look differs")
        protocol = by_id[look["basis"][0]]["payload"]
        require(protocol["sesoi"] == .12 and set(protocol["treatments"]) == set(c["arms"]), "Protocol differs")


def audit():
    fixture = json.loads(FIXTURE.read_text(encoding="utf-8"))
    out = {}
    for version, c in fixture.items():
        verify_sources(version, c)
        out[version] = verify(c)
    return out


if __name__ == "__main__":
    print(json.dumps(audit(), indent=2))
