"""Numbers added after the second audit of the draft (registers/review_log.md, rows Y). Standard library only.

Called by build_evidence.py. Three parts, all descriptive and chosen after the results were known:

1. failure tags on the episodes of RULE-V2 on Qwen3-4B and on the volunteer cells B03 and B07 (section 6);
2. REP-T20-V1B split by whether the shown block contains a word of the goal's objects or places (C20);
3. the compound TextCraft contrasts clustered by target, without twin recipes and without target sub-plans.
"""
from __future__ import annotations

import csv
import importlib.util
import json
import os
import re

import textcraft_cluster

QWEN = "rulev2-qwen3-4b-krapcys1-maker-b1-15"
CELLS = {"BzeroThree": "placebo-v4-B03-r1-mt0-fr0", "BzeroSeven": "placebo-v4-B07-r1-mt8-fr0"}
TAG_OUTPUT = "data/contrib/kangtegong-failure-tags-2026-12/output.txt"
TAGS = ("search_exhausted", "skipped_transform")
R, U, N = "retrieved_task", "type_rule", "none"


def input_files() -> list:
    return ["tools/alfworld_cpu/failure_tags.py", TAG_OUTPUT]


def _tagger(repo):
    spec = importlib.util.spec_from_file_location(
        "failure_tags", os.path.join(repo, "tools", "alfworld_cpu", "failure_tags.py"))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.tag_failure


def _episodes(be, folder, window):
    """{unit: {arm: None if won within the window, else the set of tags}}."""
    tag = _tagger(be.REPO)
    out: dict = {}
    with open(os.path.join(be.REPO, "data", "contrib", folder, "records.jsonl"), encoding="utf-8") as fh:
        for line in fh:
            r = json.loads(line)
            m = r["metrics"]
            won = bool(m["won"] and m["won_step"] <= window) if "won_step" in m else bool(r["solved"])
            goal = re.search(r"goal:\s*(.*?)\s*\|", r["evidence"]).group(1)
            arms = out.setdefault(r["unit"], {})
            if r["arm"] in arms:
                raise ValueError(f"duplicate record in {folder}: {r['unit']} {r['arm']}")
            arms[r["arm"]] = None if won else set(tag(goal, r["actions"][:window], None, step_limit=window))
    return out


def _clustered(be, pairs):
    m = sum(d for _, d in pairs) / len(pairs)
    se, _ = be.cluster_se(pairs, be.floor_plan)
    return m, [m - be.Z95 * se, m + be.Z95 * se]


def failures(be) -> dict:
    out = {}
    published = open(os.path.join(be.REPO, *TAG_OUTPUT.split("/")), encoding="utf-8").read()
    for window in (20, 50):
        ep = _episodes(be, QWEN, window)
        t = f"fail/{window}"
        sections = re.split(r"\n(?=== )", published)
        section = next(s for s in sections if f"within {window} steps" in s and "that failed with each tag" in s
                       and "cell" not in s)
        ok = True
        for a in sorted({a for x in ep.values() for a in x}):
            lost = [x[a] for x in ep.values() if x[a] is not None]
            counts = [len(lost)] + [sum(g in x for x in lost) for g in TAGS]
            out[f"{t}/{a}/lost"], out[f"{t}/{a}/search"], out[f"{t}/{a}/skipped"] = map(str, counts)
            row = re.search(rf"^{a} \| (\d+) \| (\d+) \| (\d+) \|", section, re.M)
            ok = ok and bool(row) and [int(v) for v in row.groups()] == counts
        be.check(f"failure tags within {window} steps: lost games, games without a take of the target and skipped "
                 "transforms equal the contributor's output in every arm", ok, f"{len(ep)} games, {TAG_OUTPUT}")
        lost_d = [(u, int(x[R] is not None) - int(x[U] is not None)) for u, x in ep.items()]
        find = {a: {u: int(x[a] is not None and TAGS[0] in x[a]) for u, x in ep.items()} for a in (R, U)}
        find_d = [(u, find[R][u] - find[U][u]) for u in ep]
        for name, d in (("lost", lost_d), ("search", find_d)):
            m, ci = _clustered(be, d)
            out[f"{t}/{name}/diff"], out[f"{t}/{name}/ci"] = be.f3(m), be.ci3(ci)
            out[f"{t}/{name}/absdiff"] = f"{abs(m):.3f}"
        # where the difference in games without a take comes from
        r_only = [u for u, x in ep.items() if x[R] is None and x[U] is not None]
        u_only = [u for u, x in ep.items() if x[R] is not None and x[U] is None]
        both = [u for u, x in ep.items() if x[R] is not None and x[U] is not None]
        a, b = sum(find[U][u] for u in r_only), sum(find[R][u] for u in u_only)
        c, d = sum(find[U][u] for u in both), sum(find[R][u] for u in both)
        total = sum(find[U].values()) - sum(find[R].values())
        be.check(f"failure tags within {window} steps: the difference in games without a take splits into discordant "
                 "and shared losses", (a - b) + (c - d) == total, f"({a}-{b})+({c}-{d}) = {total}")
        for k, v in (("won", len(r_only)), ("won/search", a), ("lostonly", len(u_only)), ("lostonly/search", b),
                     ("both", len(both)), ("both/search_card", c), ("both/search_walk", d), ("both/gap", c - d),
                     ("gap", total), ("net", len(r_only) - len(u_only))):
            out[f"{t}/split/{k}"] = str(v)
        if window == 20:
            two = [x for u, x in ep.items() if "pick_two_obj" in u]
            lost = [sum(x[a] is not None for x in two) for a in two[0]]
            out[f"{t}/two/n"], out[f"{t}/two/min"], out[f"{t}/two/max"] = str(len(two)), str(min(lost)), str(max(lost))
    for key, folder in CELLS.items():
        ep = _episodes(be, folder, 50)
        for a in (R, N):
            out[f"fail/{key}/{a}/lost"] = str(sum(x[a] is not None for x in ep.values()))
        out[f"fail/{key}/n"] = str(len(ep))
    return out


def goal_words(be, progs) -> dict:
    """C20: type_only episodes by whether the whole shown block contains a goal word. A split after the results."""
    out = {}
    p = next(p for p in progs if p["key"] == "RepB")
    with open(os.path.join(be.REPO, p["source"]["per_unit"]), encoding="utf-8", newline="") as fh:
        shown = {r["unit"]: r for r in csv.DictReader(fh) if r["arm"] == "type_only"}
    be.check("REP-T20-V1B: no type_only source shares an object or place with the goal",
             all(int(r["goal_entity_overlap"]) == 0 for r in shown.values()), f"{len(shown)} games")
    words = {u: int(r["entity_words_in_block"]) > 0 for u, r in shown.items()}
    for name, flag in (("without", False), ("with", True)):
        pairs = [(u, x["type_only"] - x["placebo"]) for u, x in p["_units"].items() if words[u] is flag]
        m, ci = _clustered(be, pairs)
        out[f"RepB/goalwords/{name}/n"] = str(len(pairs))
        out[f"RepB/goalwords/{name}/diff"], out[f"RepB/goalwords/{name}/ci"] = be.f3(m), be.ci3(ci)
        out[f"RepB/goalwords/{name}/wl"] = f"{sum(d > 0 for _, d in pairs)}/{sum(d < 0 for _, d in pairs)}"
    return out


def strict_leakage(be) -> dict:
    """Compound TextCraft without units whose shown block has a twin recipe or a target's full solution."""
    out = {}
    targets = textcraft_cluster.load_targets()
    for key, p in textcraft_cluster.PROGRAMS.items():
        solved, leaked = textcraft_cluster.load_outcomes(p["package"], p["memory"])
        with open(os.path.join(be.REPO, "data", "lab", p["package"], "per_unit.csv"), encoding="utf-8",
                  newline="") as fh:
            twin = {r["unit"].split("~", 1)[1] for r in csv.DictReader(fh)
                    if r["arm"] == p["memory"] and int(r["twin_recipe"] or 0) > 0}
        keep = sorted(set(solved) - leaked - twin)
        out[f"{key}/strict/n"] = str(len(keep))
        for b in ("placebo", "mismatched_target"):
            diffs = {u: solved[u][p["memory"]] - solved[u][b] for u in keep}
            ci = textcraft_cluster.cluster_interval(diffs, targets[p["program"]])
            out[f"{key}/strict/{b}/diff"] = be.f3(sum(diffs.values()) / len(diffs))
            out[f"{key}/strict/{b}/ci"] = be.ci3(ci)
    return out


def run(be, progs) -> dict:
    return {**failures(be), **goal_words(be, progs), **strict_leakage(be)}
