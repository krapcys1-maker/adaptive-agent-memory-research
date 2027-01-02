"""Numbers added after the draft was compared with the released data (registers/review_log.md, rows D*).

Called from build_evidence.main(); every value it returns becomes an \\ev{} macro. It reads only public files. Apart
from the TextCraft intervals clustered by target, which are the registered binding analysis (textcraft_cluster.py), all
results here are descriptive.
"""
from __future__ import annotations

import collections
import csv
import hashlib
import json
import math
import os
import random
import re

TRANSFORM = ("pick_clean_then_place_in_recep", "pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep")
HAIKU_SAME_GAMES = ("HardA", "SelfC", "RuleD")  # three Haiku programs on V6's 300 games
STOP = set("a an the some put in on to and of with it then your is".split())  # as in the agent's retrieval code


def _f3(x):
    return f"{x:+.3f}"


def _ci(ci, digits=3):
    return f"[{ci[0]:+.{digits}f}, {ci[1]:+.{digits}f}]"


def _words(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if w not in STOP}


def _jaccard(a, b):
    a, b = _words(a), _words(b)
    return len(a & b) / max(1, len(a | b))


def _task_type(task):
    return task.split("/")[1].split("-", 1)[0]


def _family(task):
    return task.split("/")[1]


def _goal(observation):
    marker = "Your task is to: "
    i = observation.find(marker)
    return observation[i + len(marker):].strip().rstrip(".") if i >= 0 else ""


def input_files():
    """Public inputs that are not hashed next to their program, for the hash list in evidence.json."""
    return [f"tools/alfworld_ladder/{v}/data/{f}" for v in ("v5b", "v6") for f in ("bank.jsonl", "unit_goals.json")] + \
        [f"data/lab/side-runs-2026-11/{f}" for f in ("d8-v6.csv", "d8-v5b-pilot.csv")] + \
        [f"data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/{f}"
         for f in ("card.json", "README.md", "hard_aborted_build_records.jsonl")] + \
        ["paper/preprint-1/data/textcraft_unit_targets.csv"]


def cluster_verdicts(cluster):
    """Hypotheses whose state changes when the interval is clustered by target."""
    p = cluster["programs"]["TCS"]
    lo, hi = p["sets"]["all"]["contrasts"]["mismatched_target-placebo"]["cluster95"]
    if -0.12 < lo and hi < 0.12:
        return {}
    return {(p["program"], "H4"): "inconclusive (interval clustered by target)"}


def run(be, progs, sides, cluster) -> dict:
    out = {}
    P = {p["key"]: p for p in progs}
    rows = {}
    for key, p in P.items():
        with open(os.path.join(be.REPO, p["source"]["per_unit"]), encoding="utf-8", newline="") as fh:
            rows[key] = [r for r in csv.DictReader(fh) if r.get("seed", "0") in ("0", "", None)]

    def put(key, c):
        out[f"{key}/diff"] = _f3(c["diff"])
        out[f"{key}/ci"] = _ci(c["ci95"])
        out[f"{key}/n"] = str(c["n"])

    # ---------------------------------------------------------------- 1. TextCraft: registered clustered intervals
    for key, p in cluster["programs"].items():
        with open(os.path.join(be.REPO, be.ROOT_PACKAGES, p["package"], "knowledge.jsonl"), encoding="utf-8") as fh:
            pinned = p["source_sha256"] in fh.read()
        be.check(f"{p['program']}: the SHA-256 of the target map's source file is pinned in the package", pinned,
                 p["source_sha256"])
        for name, s in p["sets"].items():
            tag = "cl" if name == "all" else "clnoleak"
            out[f"{key}/{tag}/label"] = s["label"]
            for c_key, c in s["contrasts"].items():
                out[f"{key}/{tag}/{c_key}/ci"] = _ci(c["cluster95"])
                a, b = c_key.split("-")
                if name == "all":
                    ours = P[key]["contrasts"][c_key]
                    be.check(f"{p['program']}: {a} - {b} point estimate of the clustered analysis equals the "
                             "unit-level one", abs(ours["diff"] - c["diff"]) < 1e-12, f"{c['diff']:+.6f}")
        out[f"{key}/cl/targets"] = str(p["n_targets"])
        out[f"{key}/cl/sha"] = p["source_sha256"]
        s = p["seed_sensitivity"]
        out[f"{key}/cl/seeds/n"] = str(s["seeds"])
        out[f"{key}/cl/seeds/ok"] = str(s["at_least_sesoi"])
        out[f"{key}/cl/seeds/min"] = _f3(s["lower_min"])
        out[f"{key}/cl/seeds/max"] = _f3(s["lower_max"])
    out["textcraft/targets/sum"] = str(sum(p["n_targets"] for p in cluster["programs"].values()))

    # ---------------------------------------------------------------- 2. what the goal-similarity rule retrieved (Qwen)
    # The choice of walkthroughs is replayed from the public bank and goals with the agent's rule
    # (tools/alfworld_ladder/v6/src/agent.py, choose_memory) and checked against the similarities in per_unit.csv.
    for key, version in (("VfiveB", "v5b"), ("VsixQ", "v6")):
        base = os.path.join(be.REPO, "tools", "alfworld_ladder", version, "data")
        with open(os.path.join(base, "bank.jsonl"), encoding="utf-8") as fh:
            bank = [json.loads(line) for line in fh]
        with open(os.path.join(base, "unit_goals.json"), encoding="utf-8") as fh:
            goals = json.load(fh)
        for b in bank:
            b["goal"] = _goal(b["initial_observation"])
        units = P[key]["_units"]
        arm_rows = {a: {r["unit"]: r for r in rows[key] if r["arm"] == a} for a in ("retrieved_task", "mismatched_type")}
        same_type, literal_first, wrong = {}, {}, 0
        for u in units:
            task = be.unit_key(u)
            seed = int(hashlib.sha256(f"{task}|0|ret".encode()).hexdigest()[:12], 16)
            rng = random.Random(seed)
            sims = {id(b): _jaccard(goals[task], b["goal"]) for b in bank}
            picks = sorted(bank, key=lambda b: (-sims[id(b)], rng.random()))[:2]
            r = arm_rows["retrieved_task"][u]
            mean_sim = sum(sims[id(b)] for b in picks) / 2
            wrong += (abs(round(mean_sim, 4) - float(r["memory_similarity"])) > 1e-6
                      or abs(round(sims[id(picks[0])], 4) - float(r["top1_similarity"])) > 1e-6)
            same_type[u] = sum(_task_type(b["task"]) == _task_type(task) for b in picks)
            literal_first[u] = picks[0]["goal"] == goals[task]
        be.check(f"{P[key]['program']}: replayed retrieval gives the published similarities", wrong == 0,
                 f"{len(units) - wrong} of {len(units)} games")
        for k, name in ((2, "two"), (1, "one"), (0, "zero")):
            out[f"{key}/sametype/{name}"] = str(sum(v == k for v in same_type.values()))
        for name, sel in (("both", lambda u: same_type[u] == 2), ("fewer", lambda u: same_type[u] < 2)):
            put(f"{key}/sametype/{name}/gain", be.contrast({u: x for u, x in units.items() if sel(u)},
                                                           "retrieved_task", "placebo", clusters=False))
        for a, rr in arm_rows.items():
            if rr:
                out[f"{key}/similarity/{a}"] = f"{sum(float(r['memory_similarity']) for r in rr.values()) / len(rr):.2f}"
        # the same literal goal text at the first place, against the rest
        for name, flag in (("same", True), ("rest", False)):
            put(f"{key}/literal/{name}", be.contrast({u: x for u, x in units.items() if literal_first[u] is flag},
                                                     "retrieved_task", "placebo", clusters=False))
        # families and floor plans shared by test games and bank
        test = [be.unit_key(u) for u in units]
        shared = {_family(t) for t in test} & {_family(b["task"]) for b in bank}
        be.check(f"{P[key]['program']}: no test game shares its family key with a bank game", not shared,
                 f"{len(shared)} shared")
        plan = {t: _family(t).rsplit("-", 1)[1] for t in test}
        bank_plans = {_family(b["task"]).rsplit("-", 1)[1] for b in bank}
        out[f"{key}/floorplans/shared"] = str(len(set(plan.values()) & bank_plans))
        out[f"{key}/floorplans/sharedgames"] = str(sum(v in bank_plans for v in plan.values()))

    # ---------------------------------------------------------------- 3. headroom by type in V6
    by_type = collections.defaultdict(lambda: [0, 0])
    for u, x in P["VsixQ"]["_units"].items():
        t = by_type[be.TYPE_SHORT[be.task_type(u)]]
        t[0] += x["placebo"]
        t[1] += 1
    for t, (k, n) in by_type.items():
        out[f"VsixQ/type/{t}/placebosolved"] = f"{k} of {n}"

    # ---------------------------------------------------------------- 4. placebo length
    for key in ("VfiveB", "VsixQ"):
        tok = collections.defaultdict(dict)
        for r in rows[key]:
            tok[r["unit"]][r["arm"]] = float(r["memory_tokens"] or 0)
        worst = max(abs(x["placebo"] / x["retrieved_task"] - 1) for x in tok.values())
        out[f"{key}/placebolength/maxpct"] = f"{100 * worst:.1f}"
    ratios = {}
    for key, mem in (("HardA", "retrieved_task"), ("RepB", "retrieved_task"), ("SelfC", "retrieved_task"),
                     ("RuleD", "retrieved_task"), ("TCB", "experience_memory"), ("TCS", "retrieved_task")):
        tok = collections.defaultdict(list)
        for r in rows[key]:
            tok[r["arm"]].append(float(r["api_step0_input_tokens"]))
        mean = {a: sum(v) / len(v) for a, v in tok.items()}
        ratios[key] = 100 * ((mean["placebo"] - mean["none"]) / (mean[mem] - mean["none"]) - 1)
        out[f"{key}/placebolength/pct"] = f"{ratios[key]:.0f}"
    be.check("Haiku's placebo block is longer by the same rounded percentage in its four ALFWorld programs",
             len({out[f"{k}/placebolength/pct"] for k in ("HardA", "RepB", "SelfC", "RuleD")}) == 1,
             ", ".join(f"{k} {v:+.1f}%" for k, v in ratios.items()))
    # other blocks in Haiku's own tokens, game by game: the two cards of RULE-V2 and the content controls
    for key, mem, others in (("RuleD", "retrieved_task", ("type_rule", "type_rule_bare")),
                             ("HardA", "retrieved_task", ("mismatched_type",)),
                             ("TCB", "experience_memory", ("mismatched_target",)),
                             ("TCS", "retrieved_task", ("mismatched_target",))):
        tok = collections.defaultdict(dict)
        for r in rows[key]:
            tok[r["unit"]][r["arm"]] = float(r["api_step0_input_tokens"])
        block = {a: sum(x[a] - x["none"] for x in tok.values()) / len(tok) for a in (mem, *others)}
        out[f"{key}/haikublock/{mem}"] = f"{block[mem]:.0f}"
        for a in others:
            out[f"{key}/haikublock/{a}"] = f"{block[a]:.0f}"
            rel = 100 * (block[a] / block[mem] - 1)
            be.check(f"{key}: the length of the {a} block in Haiku's tokens is as the text says",
                     {"type_rule": rel > 5, "type_rule_bare": rel < -50}.get(a, abs(rel) < 2), f"{rel:+.1f}%")
            if a == "type_rule":
                out[f"{key}/haikublock/{a}/pctlonger"] = f"{rel:.0f}"
                out[f"{key}/haikublock/{a}/gameslonger"] = str(sum(x[a] > x[mem] for x in tok.values()))

    # ---------------------------------------------------------------- 5. untagged answers per step, ratio to none
    for key in ("VfiveB", "VsixQ", "WtwoQ"):
        tot = collections.defaultdict(lambda: [0, 0])
        for r in rows[key]:
            tot[r["arm"]][0] += int(float(r["untagged_not_truncated"] or 0))
            tot[r["arm"]][1] += int(float(r["steps"] or 0))
        base = tot["none"][0] / tot["none"][1]
        for a, (k, n) in tot.items():
            if a != "none":
                out[f"{key}/untaggedratio/{a}"] = f"{k / n / base:.1f}"

    # ---------------------------------------------------------------- 6. Haiku placebo - none between runs, same games
    runs = {k: P[k]["_units"] for k in HAIKU_SAME_GAMES}
    runs = {k: {be.unit_key(u): x for u, x in v.items()} for k, v in runs.items()}
    games = sorted(runs["HardA"])
    be.check("Haiku A, SELFBANK-V1, RULE-V2 and V6 use the same games",
             all(set(v) == set(games) for v in runs.values())
             and {be.unit_key(u) for u in P["VsixQ"]["_units"]} == set(games), f"{len(games)} games")
    d = {k: [v[g]["placebo"] - v[g]["none"] for g in games] for k, v in runs.items()}
    for a, b, digits in (("RuleD", "HardA", 4), ("RuleD", "SelfC", 3), ("SelfC", "HardA", 3)):
        m, _, ci = be.wald([x - y for x, y in zip(d[a], d[b])], be.Z95)
        out[f"between/{a}-{b}/placebo-none/diff"] = _f3(m)
        out[f"between/{a}-{b}/placebo-none/ci"] = _ci(ci, digits)
    m, _, ci = be.wald([sum(x) / 3 for x in zip(*d.values())], be.Z95)
    out["between/mean/placebo-none/diff"] = _f3(m)
    out["between/mean/placebo-none/ci"] = _ci(ci)

    # ---------------------------------------------------------------- 7. shared games, finding objects, DS-HARD-1
    keys = {k: {be.unit_key(u) for u in p["_units"]} for k, p in P.items()}
    out["RepB/shared/VfiveB"] = str(len(keys["RepB"] & keys["VfiveB"]))
    be.check("REP-T20-V1B shares no game with Haiku A", not keys["RepB"] & keys["HardA"])
    with_findings = [p for p in progs if p.get("findings")]
    out["findings/n"] = str(sum(len(p["findings"]) for p in with_findings))
    out["findings/programs"] = str(len(with_findings))
    side = next(s for s in sides if s["key"] == "DShardOne")
    with open(os.path.join(be.REPO, side["source"]), encoding="utf-8", newline="") as fh:
        ds = {r["unit"].split("~", 1)[-1] for r in csv.DictReader(fh)}
    be.check("every recorded DS-HARD-1 game is a V6 game", ds <= keys["VsixQ"], f"{len(ds)} games")
    out["DShardOne/games"] = str(len(ds))
    return out
