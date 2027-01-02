#!/usr/bin/env python3
"""Build every number, table and figure of the preprint from published repository data.

Run from the repository root:

    python paper/preprint-1/scripts/build_evidence.py

Inputs (read-only): data/lab/autolab-*/{per_unit.csv,knowledge.jsonl,registered_analysis.json},
data/lab/side-runs-2026-11/*.csv, data/contrib/placebo-v4-*/per_unit.csv,
data/contrib/rulev2-*/{records.jsonl,hard_*_records.jsonl,self_bank.jsonl,card.json,README.md},
tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv,
data/contrib/{stale357-kangtegong-2026-12,relevance-qwen35-9b-kangtegong}/ and data/lab/alfworld-relevance-v1/per_unit.csv
(place_tests.py, with tools/alfworld_ladder/rule_v2/src/relevance_analysis.py),
data/contrib/{rulev2-qwen35-9b-kangtegong-seeds-1-2,masked54-qwen35-9b-kangtegong,places404-qwen35-9b-kangtegong}/ and
data/lab/alfworld-short-v1/ (seed_places.py, with the packages' analysis.py and the laboratory's check.py),
data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c1/ to -c8/ with
paper/preprint-1/data/textcraft_syntax_{groups.csv,decide_4b.json} (textcraft_syntax.py, with
tools/textcraft_syntax/src/syntax_agent.py),
tools/alfworld_ladder/{v5b,v6}/data/{bank.jsonl,unit_goals.json},
paper/preprint-1/data/{textcraft_unit_targets,double_placement_games}.csv.
Outputs (overwritten): paper/preprint-1/derived/, tables/, figures/, manuscript/generated/.

Nothing is typed in by hand: a program whose package is absent is reported as PENDING.
The script also re-derives every interval the lab published and fails loudly
(exit code 1) if a published number cannot be reproduced.
"""
from __future__ import annotations

import csv
import collections
import hashlib
import json
import math
import os
import re
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from programs import PROGRAMS, SIDE_RUNS, CELLS, CONTRIB_RUNS, ALFWORLD_TYPES, TYPE_SHORT, ROOT_PACKAGES  # noqa: E402

PAPER = os.path.dirname(HERE)
REPO = os.path.abspath(os.path.join(PAPER, "..", ".."))
OUT_DERIVED = os.path.join(PAPER, "derived")
OUT_TABLES = os.path.join(PAPER, "manuscript", "generated")
OUT_FIGS = os.path.join(PAPER, "manuscript", "figures")
Z95 = 1.959964
BOOT_REPS = 10000
BOOT_SEED = 20261209
PENDING = "PENDING"
HORIZON = {"RepB": 30}  # last step of a recorded game in the Haiku ALFWorld programs; 50 in the others

CHECKS: list[dict] = []


def sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def rel(path: str) -> str:
    return os.path.relpath(path, REPO).replace("\\", "/")


# ----------------------------------------------------------------------------- statistics

def paired(units: dict, a: str, b: str):
    """Units present in both arms; returns list of (unit, d)."""
    out = []
    for u, arms in units.items():
        if a in arms and b in arms:
            out.append((u, arms[a] - arms[b]))
    return out


def wald(ds: list[float], z: float):
    n = len(ds)
    m = sum(ds) / n
    var_n = sum((d - m) ** 2 for d in ds) / n  # divide by n, as the lab and the audits do
    se = math.sqrt(var_n / n)
    return m, se, (m - z * se, m + z * se)


def floor_plan(unit: str) -> str | None:
    # '<hash>~train/pick_and_place_simple-Candle-None-Dresser-413/trial_...' -> '413'
    try:
        return unit.split("~", 1)[1].split("/")[1].rsplit("-", 1)[1]
    except IndexError:
        return None


def task_type(unit: str) -> str | None:
    try:
        return unit.split("~", 1)[1].split("/")[1].split("-", 1)[0]
    except IndexError:
        return None


def unit_key(unit: str) -> str:
    return unit.split("~", 1)[1] if "~" in unit else unit


def cluster_se(pairs, cluster_fn):
    """Cluster-robust SE of the mean paired difference (CR1-style factor sqrt(G/(G-1)))."""
    n = len(pairs)
    m = sum(d for _, d in pairs) / n
    g = collections.Counter()
    for u, d in pairs:
        g[cluster_fn(u)] += d - m
    G = len(g)
    if G < 2:
        return None, G
    return math.sqrt(G / (G - 1) * sum(v * v for v in g.values())) / n, G


def bootstrap(ds: list[float], reps=BOOT_REPS, seed=BOOT_SEED):
    import random
    rng = random.Random(seed)
    n = len(ds)
    means = []
    for _ in range(reps):
        s = 0
        for _ in range(n):
            s += ds[rng.randrange(n)]
        means.append(s / n)
    means.sort()
    return means[int(0.025 * reps)], means[int(0.975 * reps) - 1]


def wilson(k, n, z=Z95):
    if n == 0:
        return 0.0, 1.0
    p = k / n
    den = 1 + z * z / n
    centre = (p + z * z / (2 * n)) / den
    half = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / den
    return centre - half, centre + half


def newcombe_paired(units, a, b, z=Z95):
    """Newcombe (1998) method 10 score interval for a paired difference of proportions."""
    cells = collections.Counter()
    for x in units.values():
        if a in x and b in x:
            cells[(x[a], x[b])] += 1
    return newcombe10(cells[(1, 1)], cells[(1, 0)], cells[(0, 1)], cells[(0, 0)], z)


def newcombe10(A, B, C, D, z=Z95):
    """Method 10 from the paired 2x2 table: both solved, only a, only b, neither.

    Newcombe, Statistics in Medicine 17:2635-2650 (1998), p. 2639. Method 10 differs from method 8 only in phi: a
    positive AD - BC is reduced by n/2, but not below zero. The case (20, 12, 2, 16) of his Table III is checked in main().
    """
    n = A + B + C + D
    p1, p2 = (A + B) / n, (A + C) / n
    l1, u1 = wilson(A + B, n, z)
    l2, u2 = wilson(A + C, n, z)
    den = (A + B) * (C + D) * (A + C) * (B + D)
    num = A * D - B * C
    if num > 0:
        num = max(num - n / 2, 0.0)
    phi = num / math.sqrt(den) if den > 0 else 0.0
    d = p1 - p2
    lo = d - math.sqrt(max(0.0, (p1 - l1) ** 2 - 2 * phi * (p1 - l1) * (u2 - p2) + (u2 - p2) ** 2))
    hi = d + math.sqrt(max(0.0, (u1 - p1) ** 2 - 2 * phi * (u1 - p1) * (p2 - l2) + (p2 - l2) ** 2))
    return [lo, hi]


def mcnemar_exact(wins, losses):
    m = wins + losses
    if m == 0:
        return 1.0
    k = min(wins, losses)
    tail = sum(math.comb(m, i) for i in range(k + 1)) / 2 ** m
    return min(1.0, 2 * tail)


def contrast(units, a, b, z_lab=None, clusters=True, boot=False):
    pairs = paired(units, a, b)
    if not pairs:
        return None
    ds = [d for _, d in pairs]
    m, se, ci95 = wald(ds, Z95)
    res = dict(a=a, b=b, n=len(ds), diff=m, se=se, ci95=list(ci95),
               wins=sum(1 for d in ds if d > 0), losses=sum(1 for d in ds if d < 0))
    res["ci95_newcombe"] = newcombe_paired(units, a, b)
    res["p_mcnemar"] = mcnemar_exact(res["wins"], res["losses"])
    if z_lab:
        res["z_lab"] = z_lab
        res["ci_lab"] = [m - z_lab * se, m + z_lab * se]
    if clusters:
        cse, G = cluster_se(pairs, floor_plan)
        if cse is not None and all(floor_plan(u) for u, _ in pairs):
            res["ci95_floorplan"] = [m - Z95 * cse, m + Z95 * cse]
            res["floorplans"] = G
            res["se_ratio_floorplan"] = cse / se if se else None
    if boot:
        res["ci95_boot"] = list(bootstrap(ds))
    return res


# ----------------------------------------------------------------------------- loading

def load_units(path: str, seed: str | None = None, solved_col="solved"):
    units: dict[str, dict] = collections.defaultdict(dict)
    rows = list(csv.DictReader(open(path, encoding="utf-8")))
    for r in rows:
        if seed is not None and r.get("seed") != seed:
            continue
        v = r[solved_col]
        if r["arm"] in units[r["unit"]]:
            raise ValueError(f"duplicate (unit, arm) row in {path}: {r['unit']} {r['arm']}")
        units[r["unit"]][r["arm"]] = 1 if v in ("1", "True", "true") else 0
    return units, rows


def load_knowledge(path: str):
    objs = collections.defaultdict(list)
    for line in open(path, encoding="utf-8"):
        x = json.loads(line)
        objs[x["kind"]].append(x)
    return objs


def check(name, ok, detail=""):
    CHECKS.append(dict(check=name, ok=bool(ok), detail=detail))


def analyse_program(p: dict) -> dict:
    pkg = os.path.join(REPO, ROOT_PACKAGES, p["package"])
    out = dict(p)
    if not os.path.isdir(pkg):
        out["status"] = PENDING
        return out
    per_unit = os.path.join(pkg, "per_unit.csv")
    know = load_knowledge(os.path.join(pkg, "knowledge.jsonl"))
    units, rows = load_units(per_unit)
    out["status"] = "published"
    out["source"] = {}
    for name, fname in (("per_unit", "per_unit.csv"), ("knowledge", "knowledge.jsonl"), ("readme", "README.md"),
                        ("registered_analysis", "registered_analysis.json")):
        path = os.path.join(pkg, fname)
        if os.path.exists(path):
            out["source"][name] = rel(path)
            out["source"][f"{name}_sha256"] = sha256(path)
    arms = sorted({a for x in units.values() for a in x})
    out["arms"] = arms
    out["n_units"] = len(units)
    out["errors"] = sum(int(r.get("error") or 0) for r in rows)
    out["solve"] = {a: dict(k=sum(x[a] for x in units.values() if a in x),
                            n=sum(1 for x in units.values() if a in x)) for a in arms}
    for a in arms:
        out["solve"][a]["rate"] = out["solve"][a]["k"] / out["solve"][a]["n"]

    result = know["result"][-1]["payload"] if know.get("result") else {}
    protocol = know["protocol"][-1] if know.get("protocol") else None
    run = know["run"][-1] if know.get("run") else None
    z_lab = result.get("z")
    out["z_lab"] = z_lab
    out["family_size"] = result.get("family_size")
    out["protocol_created_at"] = protocol["created_at"] if protocol else None
    out["run_finished_at"] = (run["payload"].get("measurement", {}) or {}).get("finished_at") if run else None
    if out["protocol_created_at"] and out["run_finished_at"]:
        check(f"{p['program']}: protocol object precedes end of measurement",
              out["protocol_created_at"] < out["run_finished_at"],
              f"{out['protocol_created_at']} < {out['run_finished_at']}")

    is_alf = p["env"].startswith("ALFWorld")
    boot = not is_alf  # TextCraft: unit bootstrap (no floor plans)
    cons = {}
    pairs_wanted = []
    plc = p["placebo"]
    for a in arms:
        if a in ("none", plc):
            continue
        pairs_wanted += [(a, plc), (a, "none")]
    if plc in arms and "none" in arms:
        pairs_wanted.append((plc, "none"))
    # content contrasts
    for a, b in [("retrieved_task", "mismatched_type"), ("experience_memory", "mismatched_target"),
                 ("type_only", "entity_only"), ("retrieved_self", "retrieved_task"),
                 ("experience_memory", "retrieved_task"), ("retrieved_task", "type_rule"), ("retrieved_task", "mismatched_target"),
                 ("placebo_v2", "placebo")]:
        if a in arms and b in arms:
            pairs_wanted.append((a, b))
    for a, b in pairs_wanted:
        c = contrast(units, a, b, z_lab=z_lab, clusters=is_alf, boot=boot)
        if c:
            cons[f"{a}-{b}"] = c
    out["contrasts"] = cons

    # cross-check against the lab's published result object
    for section in ("primary", "secondary"):
        for name, v in (result.get(section) or {}).items():
            key = name if "-" in name else f"{name}-{plc}"
            if key not in cons:
                check(f"{p['program']}: published contrast {key} recomputable", False, "contrast not found")
                continue
            c = cons[key]
            ok = abs(c["diff"] - v["diff"]) < 1e-5 and all(abs(x - y) < 1e-5 for x, y in zip(c["ci_lab"], v["ci"]))
            check(f"{p['program']}: {key} diff and lab interval reproduced", ok,
                  f"ours {c['diff']:+.6f} [{c['ci_lab'][0]:+.6f}, {c['ci_lab'][1]:+.6f}] vs "
                  f"published {v['diff']:+.6f} [{v['ci'][0]:+.6f}, {v['ci'][1]:+.6f}] (z={z_lab})")
            c["lab_state"] = v.get("state")

    # registered (binding) analysis, if the package carries one
    ra_path = os.path.join(pkg, "registered_analysis.json")
    if os.path.exists(ra_path):
        ra = json.load(open(ra_path, encoding="utf-8"))
        out["registered"] = {"verdict": ra.get("verdict"), "binding": ra.get("binding"),
                             "source": rel(ra_path)}
        r = ra.get("result", {})
        out["registered"]["contrasts"] = {
            k: {"contrast": v["contrast"], "diff": v["diff"], "ci": v["ci"]}
            for k, v in r.items() if isinstance(v, dict) and "contrast" in v and "ci" in v}

    # per task type (ALFWorld)
    if is_alf:
        bytype = {}
        for t in ALFWORLD_TYPES:
            sub = {u: x for u, x in units.items() if task_type(u) == t}
            if not sub:
                continue
            row = {"n": len(sub), "solve": {a: sum(x.get(a, 0) for x in sub.values()) / len(sub) for a in arms}}
            for a, b in pairs_wanted:
                c = contrast(sub, a, b, clusters=False)
                if c:
                    row[f"{a}-{b}"] = {"diff": c["diff"], "ci95": c["ci95"], "n": c["n"],
                                       "ci95_newcombe": c["ci95_newcombe"], "p_mcnemar": c["p_mcnemar"],
                                       "wins": c["wins"], "losses": c["losses"]}
            bytype[t] = row
        out["by_type"] = bytype
        out["floorplans"] = len({floor_plan(u) for u in units})
        out["types_present"] = len(bytype)

    # Haiku: T* = 20 primary endpoint; solved by the end of the recorded game from won_step (descriptive). The game ended
    # at 50 steps in three programs and at 30 in REP-T20-V1B, so the T50/ keys of RepB mean 30 steps (`horizon`).
    if rows and "won_step" in rows[0] and "t_star" in rows[0]:
        u50: dict[str, dict] = collections.defaultdict(dict)
        for r in rows:
            u50[r["unit"]][r["arm"]] = 1 if r["won_step"] not in ("", None) else 0
        out["solve50"] = {a: sum(x[a] for x in u50.values() if a in x) / sum(1 for x in u50.values() if a in x)
                          for a in arms}
        c50 = {}
        for a, b in pairs_wanted:
            c = contrast(u50, a, b, clusters=True)
            if c:
                c50[f"{a}-{b}"] = {"diff": c["diff"], "ci95": c["ci95"], "n": c["n"]}
        out["contrasts50"] = c50
        out["horizon"] = max(int(float(r["steps"])) for r in rows)
        declared = {int(x) for x in re.findall(r'"max_steps":\s*(\d+)', open(
            os.path.join(pkg, "knowledge.jsonl"), encoding="utf-8").read())}
        check(f"{p['program']}: the longest recorded game is the step limit of the program",
              declared <= {out["horizon"]} and out["horizon"] == HORIZON.get(p["key"], 50),
              f"{out['horizon']} steps; max_steps in the package: {sorted(declared) or 'not stated'}")

    # TextCraft leakage strata (descriptive)
    if rows and "twin_recipe" in rows[0]:
        # Flags are counts of shown items; strata follow the package README: 'neither' = both zero,
        # 'twin_recipe' = at least one twin recipe shown, 'target_in_shown_tree' = target in a shown tree.
        # The last two strata can overlap.
        flags = {}
        main = p["memory_arms"][0]  # experience_memory (COMPOUND-V1B) or retrieved_task (RT-SWAP)
        for r in rows:
            if r["arm"] == main:
                flags[r["unit"]] = (int(r.get("twin_recipe") or 0) > 0, int(r.get("target_in_shown_tree") or 0) > 0)
        sel = {"neither": lambda f: not f[0] and not f[1], "twin_recipe": lambda f: f[0],
               "target_in_shown_tree": lambda f: f[1]}
        strata = {}
        for s, fn in sel.items():
            sub = {u: x for u, x in units.items() if u in flags and fn(flags[u])}
            if not sub:
                continue
            row = {"n": len(sub)}
            for a, b in [(main, plc), (main, "mismatched_target")]:
                c = contrast(sub, a, b, clusters=False)
                if c:
                    row[f"{a}-{b}"] = {"diff": c["diff"], "ci95": c["ci95"], "wins": c["wins"], "losses": c["losses"]}
            strata[s] = row
        out["leakage_strata"] = strata

    # registered hypotheses and the lab's verdicts (finding objects), incl. refuted ones
    hyp = {h["id"]: h["payload"] for h in know.get("hypothesis", [])}

    def parent_hyp(f):
        for par in f.get("parents", []):
            if par in hyp:
                return hyp[par]
        return {}

    def expected(f):
        h = parent_hyp(f)
        return h.get("expected_state") or h.get("predicted") or f["payload"].get("predicted")
    out["findings"] = [dict(arm=f["payload"].get("arm"),
                            hypothesis=parent_hyp(f).get("id") or f["payload"].get("hypothesis"),
                            level=f["payload"].get("level"),
                            predicted=expected(f), state=f["payload"].get("state"),
                            verdict=f["payload"].get("verdict"), diff=f["payload"].get("diff"),
                            ci=f["payload"].get("ci"), measurement_problem=bool(f["payload"].get("measurement_problem")))
                       for f in know.get("finding", [])]
    if rows and "api_usd" in rows[0]:
        out["api_usd"] = sum(float(r["api_usd"] or 0) for r in rows)
    out["_units"] = units  # stripped before writing
    return out


def analyse_side_run(s: dict) -> dict:
    path = os.path.join(REPO, ROOT_PACKAGES, "side-runs-2026-11", s["file"])
    units, rows = load_units(path)
    excl = {(r["unit"], r["arm"]) for r in rows if r.get("excluded_by_length_rule") == "1"}
    for u, a in excl:
        units[u].pop(a, None)
    arms = sorted({a for x in units.values() for a in x})
    out = dict(s, source=rel(path), sha256=sha256(path), arms=arms,
               solve={a: sum(x[a] for x in units.values() if a in x) / max(1, sum(1 for x in units.values() if a in x))
                      for a in arms}, contrasts={})
    for a, b in [("retrieved_task", "placebo"), ("retrieved_task", "none"), ("placebo", "none"),
                 ("mismatched_type", "placebo"), ("retrieved_steps", "placebo"), ("retrieved_plan", "placebo")]:
        c = contrast(units, a, b, clusters=True)
        if c:
            out["contrasts"][f"{a}-{b}"] = c
    return out


def analyse_cell(c: dict) -> dict:
    path = os.path.join(REPO, "data", "contrib", c["dir"], "per_unit.csv")
    out = dict(c, source=rel(path))
    if not os.path.exists(path):
        out["status_data"] = "no per_unit.csv"
        return out
    out["sha256"] = sha256(path)
    units, _ = load_units(path)
    arms = sorted({a for x in units.values() for a in x})
    out["solve"] = {a: f"{sum(x[a] for x in units.values() if a in x)}/{sum(1 for x in units.values() if a in x)}"
                    for a in arms}
    out["contrasts"] = {}
    for a, b in [("retrieved_task", "placebo"), ("placebo", "none"), ("retrieved_task", "none")]:
        cc = contrast(units, a, b, clusters=False)
        if cc:
            out["contrasts"][f"{a}-{b}"] = cc
    out["_units"] = units
    # empty-response retries per step, by arm (measurement context promised for the B03 appendix in #274)
    retries = collections.defaultdict(lambda: [0, 0])
    with open(path, newline="", encoding="utf-8") as fh:
        for row in csv.DictReader(fh):
            if row.get("empty_retries", "") != "" and row.get("steps", "") != "":
                retries[row["arm"]][0] += int(float(row["empty_retries"]))
                retries[row["arm"]][1] += int(float(row["steps"]))
    out["retry_per_step"] = {a: (r / s if s else None) for a, (r, s) in retries.items()}
    return out


def reading(ci, margin=0.12):
    """Reading of an interval against zero and the equivalence margin."""
    lo, hi = ci
    if lo > 0 or hi < 0:
        return "positive" if lo > 0 else "negative"
    return "equivalent" if lo > -margin and hi < margin else "inconclusive"


def analyse_contrib_run(c: dict, progs: list[dict]) -> dict:
    """Repeat of a lab program with episode records in data/contrib.

    Interval method of the package's recheck.py: paired difference, CR1 standard error clustered by floor plan; the
    planned comparisons use the Bonferroni z for their number, the descriptive ones z = 1.96. Every number the package
    README prints for these comparisons is parsed from the README and compared with ours.
    """
    pkg = os.path.join(REPO, "data", "contrib", c["dir"])
    name = c["dir"]

    def jsonl(f):
        return [json.loads(x) for x in open(os.path.join(pkg, f), encoding="utf-8")]
    path = os.path.join(pkg, "records.jsonl")
    recs = jsonl("records.jsonl")
    card = json.load(open(os.path.join(pkg, "card.json"), encoding="utf-8"))
    readme = open(os.path.join(pkg, "README.md"), encoding="utf-8").read()
    out = dict(c, source=rel(path), sha256=sha256(path), card_sha256=sha256(os.path.join(pkg, "card.json")),
               readme_sha256=sha256(os.path.join(pkg, "README.md")))
    check(f"{name}: records.jsonl has the SHA-256 on its card", out["sha256"] == card["records_sha256"]["records.jsonl"])

    def outcomes(rs, limit):
        units: dict[str, dict] = collections.defaultdict(dict)
        for r in rs:
            if r["arm"] in units[r["unit"]]:
                raise ValueError(f"duplicate (unit, arm) record in {path}: {r['unit']} {r['arm']}")
            m = r["metrics"]
            units[r["unit"]][r["arm"]] = int(m["won"] and m["won_step"] <= limit)
        return units
    u20, u50 = outcomes(recs, card["t_star"]), outcomes(recs, 50)
    arms = sorted({a for x in u20.values() for a in x})
    out.update(arms=arms, n_units=len(u20), n_records=len(recs), n_planned=len(c["planned"]))
    check(f"{name}: every game was played in every arm", all(len(x) == len(arms) for x in u20.values()),
          f"{len(recs)} records = {len(u20)} games x {len(arms)} arms")
    out["floorplans"] = len({floor_plan(u) for u in u20})
    games = {unit_key(u) for u in u20}
    for p in progs:
        if p["key"] in c["same_games_as"] and p["status"] != PENDING:
            check(f"{name}: same games as {p['program']}", games == {unit_key(u) for u in p["_units"]},
                  f"{len(games)} games")

    z = NormalDist().inv_cdf(1 - 0.05 / 2 / len(c["planned"]))
    out["z_planned"] = z

    def clustered(units, a, b, zz):
        pairs = paired(units, a, b)
        m = sum(d for _, d in pairs) / len(pairs)
        se, G = cluster_se(pairs, floor_plan)
        ci = [m - zz * se, m + zz * se]
        return dict(a=a, b=b, n=len(pairs), diff=m, se_floorplan=se, floorplans=G, z=zz, ci=ci, reading=reading(ci),
                    wins=sum(d > 0 for _, d in pairs), losses=sum(d < 0 for _, d in pairs))
    out["contrasts"] = {f"{a}-{b}": clustered(u20, a, b, z) for a, b in c["planned"]}
    out["contrasts"].update({f"{a}-{b}": clustered(u20, a, b, Z95) for a, b in c["descriptive"]})
    # 50-step outcome: descriptive, not adjusted
    out["contrasts50"] = {f"{a}-{b}": clustered(u50, a, b, Z95) for a, b in c["planned"] + c["descriptive"]}
    out["solve"] = {a: dict(k=sum(x[a] for x in u20.values()), n=len(u20), k50=sum(x[a] for x in u50.values()))
                    for a in arms}

    if c["records_before_pause"]:
        before = outcomes(recs[:c["records_before_pause"]], card["t_star"])
        out["n_before_pause"] = len(before)
        early = {f"{a}-{b}": clustered(before, a, b, z) for a, b in c["planned"]}
        out["contrasts_before_pause"] = early
        check(f"{name}: planned readings unchanged on the games finished before the interruption",
              all(len(x) == len(arms) for x in before.values())
              and all(v["reading"] == out["contrasts"][k]["reading"] for k, v in early.items()),
              f"{len(before)} games; " + "; ".join(f"{k} {ci3(v['ci'])} {v['reading']}" for k, v in early.items()))

    # untagged, non-truncated answers per step (pooled over steps), as for the Qwen programs in review_analyses.py
    steps, untagged = collections.Counter(), collections.Counter()
    for r in recs:
        steps[r["arm"]] += r["metrics"]["steps"]
        untagged[r["arm"]] += r["metrics"]["untagged_not_truncated"]
    out["untagged_per_step"] = {a: untagged[a] / steps[a] for a in arms}

    hard = jsonl(c["hard_file"])
    out["hard_attempt"] = dict(n=len(hard), won=sum(bool(r["metrics"]["won"]) for r in hard),
                               won20=sum(bool(r["metrics"]["won"] and r["metrics"]["won_step"] <= card["t_star"]) for r in hard))

    # the package README against our numbers
    text = readme.replace("\u2212", "-")
    table = {f"{a}-{b}": (d, ci, f"{int(w)}/{int(l)}") for a, b, d, ci, w, l in re.findall(
        r"^\| `(\w+)` - `(\w+)` \| ([+-][\d.]+) \| (\[[^\]]+\]) \| (\d+) / (\d+) \|", text, re.M)}
    check(f"{name}: the README lists exactly the planned comparisons",
          set(table) == {f"{a}-{b}" for a, b in c["planned"]}, ", ".join(table))
    for a, b in c["planned"]:
        k = f"{a}-{b}"
        v = out["contrasts"][k]
        ours = (f3(v["diff"]), ci3(v["ci"]), f"{v['wins']}/{v['losses']}")
        check(f"{name}: {k} difference, adjusted clustered interval and gains/losses match the README",
              table.get(k) == ours, f"ours {' '.join(ours)} vs README {' '.join(table.get(k, ('missing',)))}")
    solved = {a: (int(k), int(n), t50) for a, k, n, t50 in re.findall(
        r"^\| `(\w+)` \|[^|]*\| (\d+)/(\d+) = [\d.]+ \| ([\d.]+) \|", text, re.M)}
    check(f"{name}: solve counts within 20 steps and rates within 50 steps match the README",
          solved == {a: (s["k"], s["n"], f"{s['k50'] / s['n']:.3f}") for a, s in out["solve"].items()},
          "; ".join(f"{a} {s['k']}/{s['n']}, {s['k50'] / s['n']:.3f}" for a, s in out["solve"].items()))
    h = out["hard_attempt"]
    check(f"{name}: number of floor plans and the stopped first attempt match the README",
          f"({out['floorplans']} plans)" in text and c["hard_readme"].format(**h) in text,
          f"{out['floorplans']} floor plans; first attempt won {h['won']} of {h['n']}")
    return out


# ----------------------------------------------------------------------------- formatting

def f3(x):
    return PENDING if x is None else f"{x:+.3f}"


def ci3(ci):
    return PENDING if not ci else f"[{ci[0]:+.3f}, {ci[1]:+.3f}]"


def tex_escape(s: str) -> str:
    return s.replace("_", r"\_").replace("&", r"\&").replace("%", r"\%")


ARM_TEX = {
    "retrieved_task": "retrieved", "experience_memory": "package", "mismatched_type": "wrong type",
    "mismatched_target": "wrong target", "retrieved_steps": "actions only", "retrieved_plan": "plan",
    "type_only": "type only", "entity_only": "entity only", "retrieved_self": "own bank",
    "type_rule": "type rule", "placebo": "placebo", "none": "none", "placebo_v2": "placebo v2",
}


def arm(a):
    return ARM_TEX.get(a, tex_escape(a))


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)


HEADER = "% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.\n"


def table_programs(progs):
    lines = [HEADER, r"\begin{tabular}{@{}llllrrl@{}}", r"\toprule",
             r"Program & Env. & Model & Mode & $n$ & Types & Class \\", r"\midrule"]
    for p in progs:
        n = p.get("n_units", PENDING) if p["status"] != PENDING else PENDING
        ty = p.get("types_present", "--") if p["env"].startswith("ALFWorld") else "--"
        if p["status"] == PENDING:
            ty = PENDING
        lines.append(f"{tex_escape(p['program'])} & {p['env']} & {p['model']} & {p['mode']} & {n} & {ty} & {p['role']} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_contrasts(progs):
    lines = [HEADER, r"\begin{tabular}{@{}llrrrrll@{}}", r"\toprule",
             r"Program & Contrast & $n$ & Diff. & 95\% Wald & W/L & Lab interval ($z$) & Lab state \\", r"\midrule"]
    for p in progs:
        if p["role"] == "instrument":
            continue
        if p["status"] == PENDING:
            lines.append(f"{tex_escape(p['program'])} & \\multicolumn{{7}}{{l}}{{PENDING -- package not yet published}} \\\\")
            continue
        first = True
        for key, c in p["contrasts"].items():
            a, b = c["a"], c["b"]
            name = tex_escape(p["program"]) if first else ""
            first = False
            lab = f"{ci3(c.get('ci_lab'))} ({c['z_lab']:.3f})" if c.get("ci_lab") else "--"
            st = tex_escape(c.get("lab_state") or "--")
            lines.append(f"{name} & {arm(a)} $-$ {arm(b)} & {c['n']} & {f3(c['diff'])} & {ci3(c['ci95'])} & "
                         f"{c['wins']}/{c['losses']} & {lab} & {st} \\\\")
        lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def short_name(program):
    """The program name as in Figure 1, for tables with many columns."""
    return program.replace("ALFWORLD-", "").replace("TEXTCRAFT-", "TC-").replace("LADDER-R4-", "")


def table_headline(progs):
    """One row per program: solve rates and the three key contrasts at 95% (Wald) with floor-plan clustering."""
    lines = [HEADER, r"\begin{tabular}{@{}lllrrrlll@{}}", r"\toprule",
             r"Program & Model & Memory arm & none & placebo & memory & memory $-$ placebo & memory $-$ none & placebo $-$ none \\",
             r"\midrule"]
    for p in progs:
        if p["role"] == "instrument":
            continue
        if p["status"] == PENDING:
            lines.append(f"{tex_escape(short_name(p['program']))} & {p['model']} & \\multicolumn{{7}}{{l}}{{PENDING}} \\\\")
            continue
        main = p["memory_arms"][0]
        s = p["solve"]
        c = p["contrasts"]
        mp = c.get(f"{main}-placebo")
        mn = c.get(f"{main}-none")
        pn = c.get("placebo-none")

        def cell(x):
            if not x:
                return "--"
            return f"{f3(x['diff'])} {ci3(x['ci95'])}"
        lines.append(f"{tex_escape(short_name(p['program']))} & {p['model']} & {arm(main)} & {s['none']['rate']:.3f} & "
                     f"{s['placebo']['rate']:.3f} & {s[main]['rate']:.3f} & {cell(mp)} & {cell(mn)} & {cell(pn)} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_types(progs):
    alf = [p for p in progs if p["env"] == "ALFWorld" and p["status"] != PENDING and p["role"] in
           ("development", "replication", "acceptance", "extension", "invalid") and p.get("by_type")
           and p["key"] not in ("VthreeQ",)]
    cols = [TYPE_SHORT[t] for t in ALFWORLD_TYPES]
    lines = [HEADER, r"\begin{tabular}{@{}ll" + "r" * len(cols) + r"@{}}", r"\toprule",
             "Program & Contrast & " + " & ".join(cols) + r" \\", r"\midrule"]
    for p in alf:
        main = p["memory_arms"][0]
        for key, lab in [(f"{main}-placebo", f"{arm(main)} $-$ placebo"), ("placebo-none", "placebo $-$ none")]:
            vals = []
            for t in ALFWORLD_TYPES:
                r = p["by_type"].get(t, {})
                vals.append(f"{r[key]['diff']:+.2f}" if key in r else "--")
            lines.append(f"{tex_escape(p['program'])} & {lab} & " + " & ".join(vals) + r" \\")
        ns = [str(p["by_type"].get(t, {}).get("n", "--")) for t in ALFWORLD_TYPES]
        lines.append(r" & \textit{games per type} & " + " & ".join(ns) + r" \\")
        lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_dependency(progs):
    pub = [p for p in progs if p["status"] != PENDING and p.get("_units")]
    keys = {p["key"]: {unit_key(u) for u in p["_units"]} for p in pub}
    short = {p["key"]: p["program"].replace("ALFWORLD-", "").replace("TEXTCRAFT-", "TC-").replace("LADDER-R4-", "")
             .replace("API-HAIKU-", "H-") for p in pub}
    lines = [HEADER, r"\begin{tabular}{@{}l" + "r" * len(pub) + r"@{}}", r"\toprule",
             " & " + " & ".join(r"\rotatebox{70}{" + tex_escape(short[p["key"]]) + "}" for p in pub) + r" \\", r"\midrule"]
    matrix = {}
    for p in pub:
        row = []
        for q in pub:
            ov = len(keys[p["key"]] & keys[q["key"]])
            matrix[f"{p['key']}|{q['key']}"] = ov
            row.append(str(ov) if ov else "\\textperiodcentered")
        lines.append(tex_escape(short[p["key"]]) + " & " + " & ".join(row) + r" \\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines), matrix


def table_side(sides):
    lines = [HEADER, r"\begin{tabular}{@{}lllllll@{}}", r"\toprule",
             r"Run & Model & Mode & Games & retrieved $-$ placebo & retrieved $-$ none & placebo $-$ none \\", r"\midrule"]
    for s in sides:
        c = s["contrasts"]

        def cell(k):
            x = c.get(k)
            if not x:
                return "--"
            n = "" if f"({x['n']})" in str(s["games"]) else f" ($n$={x['n']})"    # shown only when some games are missing
            return f"{f3(x['diff'])} {ci3(x['ci95'])}{n}"
        lines.append(f"{tex_escape(s['file'])} & {s['model']} & {s['mode']} & {s['games']} & "
                     f"{cell('retrieved_task-placebo')} & {cell('retrieved_task-none')} & {cell('placebo-none')} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_cells(cells):
    lines = [HEADER, r"\begin{tabular}{@{}llllll@{}}", r"\toprule",
             r"Cell & Contributor & Status & Solved (none / placebo / retrieved) & retrieved $-$ placebo & placebo $-$ none \\",
             r"\midrule"]
    pooled = collections.defaultdict(dict)
    for c in cells:
        s = c.get("solve", {})
        cc = c.get("contrasts", {})
        rp = cc.get("retrieved_task-placebo")
        pn = cc.get("placebo-none")
        lines.append(f"{tex_escape(c['dir'].split('-r1')[0].replace('placebo-v4-', ''))} & @{tex_escape(c['login'])} & "
                     f"{c['status']} & {s.get('none','--')} / {s.get('placebo','--')} / {s.get('retrieved_task','--')} & "
                     f"{(f3(rp['diff']) + ' (' + str(rp['wins']) + '/' + str(rp['losses']) + ')') if rp else '--'} & "
                     f"{(f3(pn['diff']) + ' (' + str(pn['wins']) + '/' + str(pn['losses']) + ')') if pn else '--'} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_leakage(progs):
    lines = [HEADER, r"\begin{tabular}{@{}lllll@{}}", r"\toprule",
             r"Program & Stratum & $n$ & package $-$ placebo & package $-$ wrong target \\", r"\midrule"]
    for p in progs:
        if p.get("leakage_strata"):
            for s, r in p["leakage_strata"].items():
                a = r.get(f"{p['memory_arms'][0]}-placebo")
                b = r.get(f"{p['memory_arms'][0]}-mismatched_target")
                lines.append(f"{tex_escape(p['program'])} & {tex_escape(s)} & {r['n']} & "
                             f"{f3(a['diff']) + ' ' + ci3(a['ci95']) if a else '--'} & "
                             f"{f3(b['diff']) + ' ' + ci3(b['ci95']) if b else '--'} \\\\")
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_t50(progs):
    lines = [HEADER, r"\begin{tabular}{@{}lllrll@{}}", r"\toprule",
             r"Program & Contrast & $T^\ast=20$ (primary) & Last step & By the last step (descriptive) & Ratio \\", r"\midrule"]
    for p in progs:
        if p.get("contrasts50"):
            for k in [f"{p['memory_arms'][0]}-placebo", f"{p['memory_arms'][0]}-none", "placebo-none"]:
                a, b = p["contrasts"].get(k), p["contrasts50"].get(k)
                if a and b:
                    ratio = f"{b['diff']/a['diff']:.2f}" if abs(a["diff"]) > 0.02 else "--"
                    x, y = k.split("-", 1)
                    lines.append(f"{tex_escape(p['program'])} & {arm(x)} $-$ {arm(y)} & {f3(a['diff'])} {ci3(a['ci95'])} & "
                                 f"{p['horizon']} & {f3(b['diff'])} {ci3(b['ci95'])} & {ratio} \\\\")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


# Verdicts that replace the laboratory's automatic one. Sources: docs/11-research-laboratory/errata/
# 2026-11-19-alfworld-ladder-r4-v4-h3-verdict.md (V4) and the registered analysis section of
# data/lab/autolab-textcraft-m5-em7/README.md (EM7). RT-SWAP-V1 H4 is computed from the target-clustered interval.
CORRECTED = {
    ("ALFWORLD-LADDER-R4-V4", "H3"): "refuted (erratum; measurement problem)",
    ("TEXTCRAFT-M5-EM7", "H1-sufit-przepisow"): "refuted (conditional; program invalid)",
    ("TEXTCRAFT-M5-EM7", "H2-procedura-rozkladu-drzewa"): "refuted (conditional; program invalid)",
    ("TEXTCRAFT-M5-EM7", "H3-szkoda-placebo-zamiast-tresci"): "supported (conditional; program invalid)",
    ("TEXTCRAFT-M5-EM7", "H4-dowolne-przejscie-niesie-procedure"): "supported (conditional; program invalid)",
}


def table_findings(progs, corrected):
    lines = [HEADER, r"\begin{tabular}{@{}lllllrll@{}}", r"\toprule",
             r"Program & Hyp. & Arm & Expected state & Lab state & Diff. & Lab verdict & Corrected or binding verdict \\",
             r"\midrule"]
    used = set()
    for p in progs:
        if p["status"] == PENDING or not p.get("findings"):
            continue
        seen = set()
        for f in p["findings"]:
            v = (f["verdict"] or "--") + (" (measurement problem)" if f["measurement_problem"] else "")
            key = (p["program"], f["hypothesis"])
            used.add(key)
            code = str(f["hypothesis"] or "--").split("-")[0] or "--"     # H1-long-label -> H1
            row = (f"{tex_escape(short_name(p['program']))} & {tex_escape(code)} & {arm(f['arm'] or '--')} & "
                   f"{tex_escape(str(f['predicted'] or 'not stated'))} & {tex_escape(str(f['state']))} & "
                   f"{f3(f['diff']) if f['diff'] is not None else '--'} & {tex_escape(v)} & "
                   f"{tex_escape(corrected.get(key, '--'))} \\\\")
            if (f["hypothesis"], row) in seen:
                continue
            seen.add((f["hypothesis"], row))
            lines.append(row)
        lines.append(r"\addlinespace")
    check("every corrected or binding verdict matches a published hypothesis", set(corrected) <= used,
          f"{len(corrected)} verdicts")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def table_cluster(cluster):
    """Registered target-clustered intervals of the compound TextCraft programs next to the unit-level ones."""
    lines = [HEADER, r"\begin{tabular}{@{}llrrll@{}}", r"\toprule",
             r"Program and units & Contrast & $n$ & Diff. & Registered, clustered by target & 95\% Wald, unit level \\",
             r"\midrule"]
    for p in cluster["programs"].values():
        for name, s in p["sets"].items():
            lab = tex_escape(p["program"]) + ("" if name == "all" else ", without leakage units")
            for key, c in s["contrasts"].items():
                a, b = key.split("-")
                lines.append(f"{lab} & {arm(a)} $-$ {arm(b)} & {c['n']} & {f3(c['diff'])} & {ci3(c['cluster95'])} & "
                             f"{ci3(c['wald95'])} \\\\")
                lab = ""
            lines.append(r"\addlinespace")
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    return "\n".join(lines)


def macros(progs, sides, cells, runs, extra):
    out = [HEADER, r"% Usage: \ev{<key>} ; an undefined key prints a red MISSING marker.",
           r"\makeatletter",
           r"\newcommand{\ev}[1]{\ifcsname ev@#1\endcsname\csname ev@#1\endcsname\else\textcolor{red}{\textbf{MISSING:#1}}\fi}"]

    def put(k, v):
        out.append(r"\expandafter\def\csname ev@" + k + r"\endcsname{" + v + "}")

    for p in progs:
        k = p["key"]
        if p["status"] == PENDING:
            for suffix in ("n", "status"):
                put(f"{k}/{suffix}", PENDING)
            for a in ["none", "placebo"] + p["memory_arms"]:
                put(f"{k}/solve/{a}", PENDING)
            for a in p["memory_arms"]:
                for b in ("placebo", "none"):
                    put(f"{k}/{a}-{b}/diff", PENDING)
                    put(f"{k}/{a}-{b}/ci", PENDING)
            put(f"{k}/placebo-none/diff", PENDING)
            put(f"{k}/placebo-none/ci", PENDING)
            continue
        put(f"{k}/n", str(p["n_units"]))
        put(f"{k}/status", "published")
        for a, s in p["solve"].items():
            put(f"{k}/solve/{a}", f"{s['rate']:.3f}")
            put(f"{k}/solved/{a}", f"{s['k']}/{s['n']}")
        for key, c in p["contrasts"].items():
            put(f"{k}/{key}/diff", f3(c["diff"]))
            put(f"{k}/{key}/ci", ci3(c["ci95"]))
            put(f"{k}/{key}/wl", f"{c['wins']}/{c['losses']}")
            if c.get("ci_lab"):
                put(f"{k}/{key}/cilab", ci3(c["ci_lab"]))
            if c.get("ci95_floorplan"):
                put(f"{k}/{key}/cifp", ci3(c["ci95_floorplan"]))
            if c.get("ci95_boot"):
                put(f"{k}/{key}/ciboot", ci3(c["ci95_boot"]))
            put(f"{k}/{key}/cinc", ci3(c["ci95_newcombe"]))
            put(f"{k}/{key}/p", f"{c['p_mcnemar']:.3g}")
        if p.get("z_lab"):
            put(f"{k}/zlab", f"{p['z_lab']:.4f}")
        if p.get("floorplans"):
            put(f"{k}/floorplans", str(p["floorplans"]))
        if p.get("api_usd") is not None:
            put(f"{k}/usd", f"{p['api_usd']:.2f}")
        for t, r in (p.get("by_type") or {}).items():
            for key, v in r.items():
                if isinstance(v, dict) and "diff" in v:
                    put(f"{k}/type/{TYPE_SHORT[t]}/{key}/diff", f3(v["diff"]))
                    put(f"{k}/type/{TYPE_SHORT[t]}/{key}/ci", ci3(v["ci95"]))
                    put(f"{k}/type/{TYPE_SHORT[t]}/{key}/cinc", ci3(v["ci95_newcombe"]))
                    put(f"{k}/type/{TYPE_SHORT[t]}/{key}/wl", f"{v['wins']}/{v['losses']}")
            put(f"{k}/type/{TYPE_SHORT[t]}/n", str(r["n"]))
        if p.get("registered"):
            put(f"{k}/registered/verdict", tex_escape(p["registered"]["verdict"]))
            for kk, v in p["registered"]["contrasts"].items():
                put(f"{k}/registered/{kk}/diff", f3(v["diff"]))
                put(f"{k}/registered/{kk}/ci", ci3(v["ci"]))
        for key, v in (p.get("contrasts50") or {}).items():
            put(f"{k}/T50/{key}/diff", f3(v["diff"]))
            put(f"{k}/T50/{key}/ci", ci3(v["ci95"]))
        for s, r in (p.get("leakage_strata") or {}).items():
            put(f"{k}/leak/{s}/n", str(r["n"]))
    for s in sides:
        for key, c in s["contrasts"].items():
            put(f"{s['key']}/{key}/diff", f3(c["diff"]))
            put(f"{s['key']}/{key}/ci", ci3(c["ci95"]))
            put(f"{s['key']}/{key}/n", str(c["n"]))
    for c in cells:
        for key, cc in (c.get("contrasts") or {}).items():
            put(f"{c['key']}/{key}/diff", f3(cc["diff"]))
            put(f"{c['key']}/{key}/wl", f"{cc['wins']}/{cc['losses']}")
        for arm, v in (c.get("retry_per_step") or {}).items():
            put(f"{c['key']}/retry/{arm}", "--" if v is None else f"{v:.3f}")
    for r in runs:
        k = r["key"]
        put(f"{k}/n", str(r["n_units"]))
        put(f"{k}/floorplans", str(r["floorplans"]))
        if "n_before_pause" in r:
            put(f"{k}/nbeforepause", str(r["n_before_pause"]))
        put(f"{k}/hard/won", str(r["hard_attempt"]["won"]))
        put(f"{k}/hard/wontwenty", str(r["hard_attempt"]["won20"]))
        put(f"{k}/hard/n", str(r["hard_attempt"]["n"]))
        for a, s in r["solve"].items():
            put(f"{k}/solve/{a}", f"{s['k'] / s['n']:.3f}")
            put(f"{k}/T50/solve/{a}", f"{s['k50'] / s['n']:.3f}")
            put(f"{k}/untagged/{a}", f"{r['untagged_per_step'][a]:.3f}")
        # /ci is clustered by floor plan: adjusted for the planned comparisons, 95% for the descriptive ones and T50
        for tag, cons in (("", r["contrasts"]), ("T50/", r["contrasts50"])):
            for key, v in cons.items():
                put(f"{k}/{tag}{key}/diff", f3(v["diff"]))
                put(f"{k}/{tag}{key}/ci", ci3(v["ci"]))
                put(f"{k}/{tag}{key}/wl", f"{v['wins']}/{v['losses']}")
    for k, v in extra.items():
        put(k, v)
    out += [r"\makeatother", ""]
    return "\n".join(out)


# ----------------------------------------------------------------------------- figures

def figures(progs):
    try:
        import matplotlib
        matplotlib.use("Agg")
        import matplotlib.pyplot as plt
    except ImportError:
        check("matplotlib available for figures", False)
        return
    os.makedirs(OUT_FIGS, exist_ok=True)
    import readable
    ink, muted, grid = readable.INK, readable.MUTED, readable.GRID
    plt.rcParams.update({"font.size": 8, "font.family": "serif"})
    plt.rcParams.update(readable.STYLE)
    # Forest plot: memory - placebo and memory - none for every non-instrument program
    rows = []
    for p in progs:
        if p["role"] == "instrument":
            continue
        label = p["program"].replace("ALFWORLD-", "").replace("TEXTCRAFT-", "TC-").replace("LADDER-R4-", "")
        if p["status"] == PENDING:
            rows.append((label + " (PENDING)", None, None, p["role"]))
            continue
        main = p["memory_arms"][0]
        rows.append((f"{label} [{p['model'].replace('Claude ', '')}]", p["contrasts"].get(f"{main}-placebo"),
                     p["contrasts"].get(f"{main}-none"), p["role"]))
    # the colours of the other figures name models; here ink and grey name the two comparisons
    fig, ax = plt.subplots(figsize=(6.5, 0.36 * len(rows) + 0.7))
    for i, (lab, cp, cn, role) in enumerate(rows):
        y = len(rows) - 1 - i
        if i % 2:
            ax.axhspan(y - 0.5, y + 0.5, color="#f7f7f7", lw=0)
        # light wide band behind each marker: the laboratory interval at the program's own critical value
        for c, dy, col, mark in ((cp, 0.17, ink, "o"), (cn, -0.17, "#8f949c", "s")):
            if not c:
                continue
            if c.get("ci_lab"):
                ax.plot(c["ci_lab"], [y + dy, y + dy], color=col, lw=5, alpha=0.22, solid_capstyle="butt")
            ax.plot(c["ci95"], [y + dy, y + dy], color=col, lw=1.4, solid_capstyle="round")
            ax.plot(c["diff"], y + dy, mark, color=col, mfc="white" if role == "invalid" else col, ms=4.8, mew=1.1)
        if cp is None and cn is None:
            ax.text(0.0, y, "PENDING", ha="center", va="center", fontsize=7, color="grey")
    ax.axvline(0, color=ink, lw=0.8)
    ax.axvline(0.12, color=muted, lw=0.8, ls=(0, (1, 2)))
    ax.set_yticks(range(len(rows)))
    ax.set_yticklabels([r[0] for r in rows][::-1], fontsize=8.5)
    ax.set_ylim(-0.5, len(rows) - 0.5)
    ax.set_xticks([-0.1, 0, 0.1, 0.2, 0.3])
    ax.set_xticklabels(["−0.1", "0", "+0.1", "+0.2", "+0.3"], fontsize=8.5)
    ax.grid(axis="x", color=grid, lw=0.6)
    readable._bare(ax, "top", "right", "left", "bottom")
    ax.set_xlabel("difference in the share of games won", fontsize=9)
    ax.plot([], [], "o-", color=ink, ms=4.8, lw=1.4, label="walkthroughs − placebo, 95% interval")
    ax.plot([], [], "s-", color="#8f949c", ms=4.8, lw=1.4, label="walkthroughs − no memory, 95% interval")
    ax.plot([], [], color="grey", lw=5, alpha=0.35, label="band: the laboratory's own interval")
    ax.plot([], [], "o", color=ink, mfc="white", ms=4.8, mew=1.1, label="hollow: failed the laboratory's checks")
    # legend below the axes, so it covers no interval
    ax.legend(loc="upper center", bbox_to_anchor=(0.32, -0.11), ncol=2, fontsize=8.5, frameon=False, columnspacing=2)
    fig.savefig(os.path.join(OUT_FIGS, "fig_forest.pdf"), metadata={"CreationDate": None}, bbox_inches="tight")
    fig.savefig(os.path.join(OUT_FIGS, "fig_forest.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)

    # Per-type plot for the valid ALFWorld programs
    alf = [p for p in progs if p["env"] == "ALFWorld" and p["status"] != PENDING and p["role"] in
           ("development", "replication", "acceptance", "extension")]
    looks = {"Qwen3-4B": ("#257de0", iter("os^D")), "Claude Haiku 5.5": ("#6a4ce2", iter("os^D"))}  # colour: model, marker: program
    fig, axes = plt.subplots(2, 1, figsize=(6.5, 4.3), sharex=True, gridspec_kw={"hspace": 0.28})
    marks = {p["program"]: (looks[p["model"]][0], next(looks[p["model"]][1])) for p in alf}
    for ax, key_fn, title in [(axes[0], lambda p: f"{p['memory_arms'][0]}-placebo", "walkthroughs − placebo"),
                              (axes[1], lambda p: "placebo-none", "placebo − no memory")]:
        for i in range(1, len(ALFWORLD_TYPES), 2):
            ax.axvspan(i - 0.5, i + 0.5, color="#f7f7f7", lw=0)
        for j, p in enumerate(alf):
            color, mark = marks[p["program"]]
            for i, t in enumerate(ALFWORLD_TYPES):
                r = p["by_type"].get(t, {}).get(key_fn(p))
                if r:
                    x = i + (j - (len(alf) - 1) / 2) * 0.115
                    ax.plot([x, x], r["ci95_newcombe"], color=color, lw=1.3, solid_capstyle="round")
                    ax.plot(x, r["diff"], mark, color=color, ms=4.6, mec="white", mew=0.6)
        ax.axhline(0, color=ink, lw=0.8)
        ax.set_xticks(range(len(ALFWORLD_TYPES)))
        ax.set_xticklabels([TYPE_SHORT[t] for t in ALFWORLD_TYPES], fontsize=9)
        ax.set_xlim(-0.5, len(ALFWORLD_TYPES) - 0.5)
        ax.set_yticks([-0.25, 0, 0.25, 0.5])
        ax.set_yticklabels(["−0.25", "0", "+0.25", "+0.50"], fontsize=8.5)
        ax.grid(axis="y", color=grid, lw=0.6)
        readable._bare(ax, "top", "right", "left", "bottom")
        ax.set_title(title, fontsize=9.5, color=ink, loc="left", pad=5)
    axes[0].set_ylabel("Paired difference")
    axes[1].set_ylabel("Paired difference")
    handles = [plt.Line2D([], [], color=marks[p["program"]][0], marker=marks[p["program"]][1], ms=4.6, lw=1.3, mec="white", mew=0.6,
                          label=p["program"].replace("ALFWORLD-", "").replace("LADDER-R4-", "")) for p in alf]
    fig.legend(handles=handles, fontsize=8.5, frameon=False, loc="lower center", ncol=4, bbox_to_anchor=(0.52, -0.06))
    fig.savefig(os.path.join(OUT_FIGS, "fig_types.pdf"), metadata={"CreationDate": None}, bbox_inches="tight")
    fig.savefig(os.path.join(OUT_FIGS, "fig_types.png"), dpi=200, bbox_inches="tight")
    plt.close(fig)
    plt.rcdefaults()


# ----------------------------------------------------------------------------- main

def main():
    table3 = newcombe10(20, 12, 2, 16)
    check("Newcombe method 10 reproduces the published case (20, 12, 2, 16) of his Table III",
          abs(table3[0] - 0.0562) < 5e-5 and abs(table3[1] - 0.3292) < 5e-5,
          f"[{table3[0]:.4f}, {table3[1]:.4f}] against [0.0562, 0.3292]")
    progs = [analyse_program(p) for p in PROGRAMS]
    sides = [analyse_side_run(s) for s in SIDE_RUNS]
    cells = [analyse_cell(c) for c in CELLS]
    runs = [analyse_contrib_run(c, progs) for c in CONTRIB_RUNS]

    extra = {}
    # Pooled placebo - none across the two Qwen development programs (as in the #231 audit), descriptive
    pooled = []
    for p in progs:
        if p["key"] in ("VfiveB", "VsixQ") and p["status"] != PENDING:
            pooled += [d for _, d in paired(p["_units"], "placebo", "none")]
    if pooled:
        m, se, ci = wald(pooled, Z95)
        extra["pooledQwen/placebo-none/diff"] = f3(m)
        extra["pooledQwen/placebo-none/ci"] = ci3(ci)
        extra["pooledQwen/placebo-none/n"] = str(len(pooled))
    # Volunteer cells are NOT pooled: VOLUNTEER_COMPUTE.md keeps reference cells (B07) and sensitivity cells (B03)
    # apart, and the maintainer promised in #274 to keep B03's sensitivity designation (review A1, S9).
    # V5B net gains (wins - losses) of retrieved_task over placebo in clean/cool/look vs all types (2018cx, PR #239)
    v5 = next(p for p in progs if p["key"] == "VfiveB")
    if v5["status"] != PENDING and v5.get("by_type"):
        net = {t: r["retrieved_task-placebo"]["wins"] - r["retrieved_task-placebo"]["losses"]
               for t, r in v5["by_type"].items() if "retrieved_task-placebo" in r}
        conv = sum(v for t, v in net.items() if t.startswith(("pick_clean", "pick_cool", "look_at")))
        extra["VfiveB/netgain/convention"] = str(conv)
        extra["VfiveB/netgain/all"] = str(sum(net.values()))
    # W2 standardised by V6 per-type effects on W2's type mix (the composition explanation)
    v6 = next(p for p in progs if p["key"] == "VsixQ")
    w2 = next(p for p in progs if p["key"] == "WtwoQ")
    if v6["status"] != PENDING and w2["status"] != PENDING:
        mix = {t: r["n"] for t, r in w2["by_type"].items()}
        tot = sum(mix.values())
        eff = {t: v6["by_type"][t]["retrieved_task-placebo"]["diff"] for t in mix if t in v6["by_type"]}
        extra["Wtwo/v6weighted/diff"] = f3(sum(mix[t] / tot * eff[t] for t in eff))
        extra["Wtwo/v6unweighted/diff"] = f3(sum(eff.values()) / len(eff))
        extra["Wtwo/types"] = ", ".join(TYPE_SHORT[t] for t in mix)
        extra["Wtwo/mix"] = ", ".join(f"{TYPE_SHORT[t]} {mix[t]}" for t in mix)

    import textcraft_cluster  # registered target-clustered analysis of the compound TextCraft programs
    cluster = textcraft_cluster.run()
    # analyses added after the comparison of the draft with the released data
    import consistency_analyses
    extra.update(consistency_analyses.run(sys.modules[__name__], progs, sides, cluster))
    corrected = dict(CORRECTED)
    corrected.update(consistency_analyses.cluster_verdicts(cluster))
    findings_tex = table_findings(progs, corrected)

    import budget_supplement
    extra.update(budget_supplement.run(sys.modules[__name__], progs))

    import double_placement  # Appendix B2 without the games whose target object starts in two places
    extra.update(double_placement.run(sys.modules[__name__], progs))

    import hint_split  # exploratory split of the two Qwen repeats of RULE-V2
    split = hint_split.run(sys.modules[__name__], runs)
    extra.update(split)

    import place_tests  # Section 5: the place test of #357 and the relevance test of #409 on both Qwen models
    extra.update(place_tests.run(sys.modules[__name__], split))

    import seed_places  # Section 5: two more seeds of #403, the 54 games of #448 and #404 on both Qwen models
    extra.update(seed_places.run(sys.modules[__name__]))
    import confirm_games  # Section 5: the 285-game confirmation of #456 on both Qwen models
    extra.update(confirm_games.run(sys.modules[__name__]))
    import unseen_games  # Section 5: the 134 valid_unseen games of #477 and #499 on both Qwen models
    extra.update(unseen_games.run(sys.modules[__name__]))
    import confirm_format  # Section 5 and limitations: answers without an action tag in that confirmation
    extra.update(confirm_format.run(sys.modules[__name__]))
    import other_tasks  # Section 5: TextCraft with a clearer message, #427 and ScienceWorld
    extra.update(other_tasks.run(sys.modules[__name__]))
    import pilots  # Section 5 and 6: the ScienceWorld pilot on Qwen3-4B (#486) and the format-repair pilot (#496)
    extra.update(pilots.run(sys.modules[__name__]))
    import first_steps  # Section 5, time budget: examples in the first five steps only (#502)
    extra.update(first_steps.run(sys.modules[__name__]))
    import place_procedure  # Section 5, RQ3: place or procedure, gpt-6-luna on the valid_unseen games (#504, #507)
    extra.update(place_procedure.build(sys.modules[__name__]))
    import goal_wording  # Section 5, which content: the two wordings of the goal on both Qwen models (#516, #533)
    extra.update(goal_wording.build(sys.modules[__name__]))
    import dated_notes  # Appendix C: notes that go out of date, Qwen3-4B (#536, #545, #547, #549)
    extra.update(dated_notes.build(sys.modules[__name__]))
    import short_notes  # Section 5 and Appendix M: the wording of a short note (#531, #550, #555, #556, #557, #560, #561, #564, #570); Appendix H: K1
    extra.update(short_notes.build(sys.modules[__name__]))
    import repeat_intervals  # published intervals computed again: process criterion, EM7, K1
    extra.update(repeat_intervals.build(sys.modules[__name__]))
    import confirm_llama  # Section 5: the 285 games with Llama-3.1-8B-Instruct, by @Hoyant-Su (#463, #494, #506)
    extra.update(confirm_llama.run(sys.modules[__name__]))
    import textcraft_syntax  # Section 5: the registered intervals and answer of #427, checked against other_tasks.py
    extra.update(textcraft_syntax.run(sys.modules[__name__], extra))
    import section6  # Section 6: answer format, copied commands and failure tags in the Qwen runs (#466, #483, #487)
    extra.update(section6.run(sys.modules[__name__]))

    import repeated_runs  # post hoc: contrasts averaged over repeated runs on the same tasks
    repeats = repeated_runs.run(sys.modules[__name__], progs)
    extra.update(repeats)

    import audit_supplement  # analyses added after the second audit of the draft
    extra.update(audit_supplement.run(sys.modules[__name__], progs))

    import review_analyses  # analyses added in response to the reviewer roles
    extra.update(review_analyses.run(sys.modules[__name__], progs, cells))

    import readable  # Sections 4 and 5: the design schematic, one example, the shares won and the plot of both confirmations
    readable.run(sys.modules[__name__], extra)

    import stopped_programs  # registered programs that stopped before any game had an outcome
    extra.update(stopped_programs.run(sys.modules[__name__], progs))
    n_int = int(extra["checks/intervals"])  # counted after the last check, so that the appendix and CHECKS.md agree
    extra["checks/all"], extra["checks/other"] = str(len(CHECKS)), str(len(CHECKS) - n_int)

    dep_tex, dep_matrix = table_dependency(progs)
    os.makedirs(OUT_TABLES, exist_ok=True)
    write(os.path.join(OUT_TABLES, "tab_programs.tex"), table_programs(progs))
    write(os.path.join(OUT_TABLES, "tab_headline.tex"), table_headline(progs))
    write(os.path.join(OUT_TABLES, "tab_contrasts.tex"), table_contrasts(progs))
    write(os.path.join(OUT_TABLES, "tab_types.tex"), table_types(progs))
    write(os.path.join(OUT_TABLES, "tab_dependency.tex"), dep_tex)
    write(os.path.join(OUT_TABLES, "tab_side.tex"), table_side(sides))
    write(os.path.join(OUT_TABLES, "tab_cells.tex"), table_cells(cells))
    write(os.path.join(OUT_TABLES, "tab_leakage.tex"), table_leakage(progs))
    write(os.path.join(OUT_TABLES, "tab_t50.tex"), table_t50(progs))
    write(os.path.join(OUT_TABLES, "tab_findings.tex"), findings_tex)
    write(os.path.join(OUT_TABLES, "tab_cluster.tex"), table_cluster(cluster))
    write(os.path.join(OUT_TABLES, "tab_qwen_rule.tex"), hint_split.table_models(sys.modules[__name__], runs))
    write(os.path.join(OUT_TABLES, "tab_hint_split.tex"), hint_split.table_split(split))
    write(os.path.join(OUT_TABLES, "tab_stale.tex"), place_tests.table_stale(extra))
    write(os.path.join(OUT_TABLES, "tab_stopped.tex"), stopped_programs.table(sys.modules[__name__]))
    write(os.path.join(OUT_TABLES, "tab_relevance.tex"), place_tests.table_relevance(extra))
    write(os.path.join(OUT_TABLES, "tab_confirm.tex"), confirm_games.table_claims(extra))
    write(os.path.join(OUT_TABLES, "tab_confirm_wins.tex"), confirm_games.table_wins(extra))
    write(os.path.join(OUT_TABLES, "tab_confirm_pairs.tex"), confirm_games.table_pairs(extra))
    write(os.path.join(OUT_TABLES, "tab_confirm_format.tex"), confirm_format.table(extra))
    write(os.path.join(OUT_TABLES, "tab_unseen.tex"), unseen_games.table_claims(extra))
    write(os.path.join(OUT_TABLES, "tab_unseen_wins.tex"), unseen_games.table_wins(extra))
    em = next(p for p in progs if p["key"] == "EMseven")["contrasts"]
    em = {f"EMseven/{k}/{x}": v for k, c in em.items() for x, v in (("diff", f3(c["diff"])), ("ci", ci3(c["ci95"])))}
    write(os.path.join(OUT_TABLES, "tab_repeats.tex"), repeated_runs.table({**repeats, **em}))
    write(os.path.join(OUT_TABLES, "macros.tex"), macros(progs, sides, cells, runs, extra))
    figures(progs)

    def strip(x):
        return {k: v for k, v in x.items() if not k.startswith("_")}
    os.makedirs(OUT_DERIVED, exist_ok=True)
    evidence = {"generated_by": "paper/preprint-1/scripts/build_evidence.py", "z95": Z95,
                "bootstrap": {"reps": BOOT_REPS, "seed": BOOT_SEED},
                "programs": [strip(p) for p in progs], "side_runs": sides, "cells": [strip(c) for c in cells],
                "contrib_runs": runs, "textcraft_cluster": cluster,
                "other_inputs": {f: sha256(os.path.join(REPO, f)) for f in
                                 consistency_analyses.input_files() + audit_supplement.input_files()
                                 + double_placement.input_files() + hint_split.input_files()
                                 + repeated_runs.input_files() + place_tests.input_files() + seed_places.input_files()
                                 + confirm_games.input_files() + unseen_games.input_files() + pilots.input_files() + first_steps.input_files() + place_procedure.input_files() + goal_wording.input_files() + dated_notes.input_files() + short_notes.input_files() + repeat_intervals.input_files() + confirm_llama.input_files() + confirm_format.input_files() + other_tasks.input_files()
                                 + textcraft_syntax.input_files() + section6.input_files()
                                 + stopped_programs.input_files() + readable.input_files() + ["tools/api_studies/MANIFEST.json"]},
                "extra": extra, "unit_overlap": dep_matrix, "checks": CHECKS}
    write(os.path.join(OUT_DERIVED, "evidence.json"), json.dumps(evidence, indent=1, ensure_ascii=False, sort_keys=False))
    failed = [c for c in CHECKS if not c["ok"]]
    lines = ["# Reproduction checks (generated)", "",
             f"{len(CHECKS) - len(failed)} of {len(CHECKS)} checks passed.", "", "| ok | check | detail |", "|---|---|---|"]
    lines += [f"| {'yes' if c['ok'] else '**NO**'} | {c['check']} | {c['detail']} |" for c in CHECKS]
    write(os.path.join(OUT_DERIVED, "CHECKS.md"), "\n".join(lines) + "\n")
    print(f"{len(CHECKS) - len(failed)}/{len(CHECKS)} checks passed; outputs in {rel(PAPER)}")
    for c in failed:
        print("FAILED:", c["check"], c["detail"])
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
