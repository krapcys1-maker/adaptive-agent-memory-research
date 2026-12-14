"""Appendix B2 without the games whose target object starts in two places (standard library only).

    python paper/preprint-1/scripts/double_placement.py                  # the three contrasts, as JSON
    python paper/preprint-1/scripts/double_placement.py --find <folder>  # rebuild the list from ALFWorld's game files

The list is paper/preprint-1/data/double_placement_games.csv; the rule is described in data/README.md.
<folder> is the `json_2.1.1` folder that `alfworld-download` installs. Only the 600 train games of the four Haiku
runs in Appendix B2 are opened. Written after the results were seen. It does not change the main analysis.
"""
import argparse
import csv
import hashlib
import json
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "scripts"))
import audit_budget_controls as audit  # noqa: E402

LIST = "paper/preprint-1/data/double_placement_games.csv"
FIELDS = ["game", "object", "receptacles", "game_sha256"]
RUNS = (audit.A, audit.B, audit.C, audit.D)


def input_files():
    return [LIST]


def read_list():
    with (ROOT / LIST).open(encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def load_runs():
    return {run: audit.parse(run, audit.records(run), 300)[0] for run in RUNS}


def pool_without(runs, games):
    """The same pooling as in the main analysis, after dropping the listed games from every run."""
    return audit.pool({run: {g: arms for g, arms in panel.items() if g not in games} for run, panel in runs.items()})


def places(problem):
    """Objects of the goal's type that start in two or more receptacles, one of them of the goal's type."""
    init, goal = problem.split("(:goal")
    facts = {}
    for name in ("inReceptacle", "objectType", "receptacleType"):
        facts[name] = re.findall(rf"\({name} (\S+) (\S+?)\)", init)
    object_type, receptacle_type = dict(facts["objectType"]), dict(facts["receptacleType"])
    wanted = set(re.findall(r"\(objectType \?\S+ (\w+)\)", goal))
    target = set(re.findall(r"\(receptacleType \?\S+ (\w+)\)", goal))
    where = {}
    for obj, receptacle in facts["inReceptacle"]:
        where.setdefault(obj, set()).add(receptacle)
    out = {}
    for obj, receptacles in where.items():
        types = sorted(receptacle_type[r] for r in receptacles)
        if object_type.get(obj) in wanted and len(types) > 1 and target & set(types):
            out[obj] = [t.removesuffix("Type") for t in types]
    return out


def find(folder, games):
    rows = []
    for game in sorted(games):
        raw = (Path(folder) / game / "game.tw-pddl").read_bytes()
        data = json.loads(raw)
        for obj, types in places(data["pddl_problem"]).items():
            rows.append(dict(game=game, object=obj.split("_bar_")[0], receptacles="+".join(types),
                             game_sha256=hashlib.sha256(raw).hexdigest()))
            print(f"{game}: reference solution ends with '{data['walkthrough'][-1]}'", file=sys.stderr)
    return rows


def run(be, _programs):
    """Macro values and checks for build_evidence.py."""
    runs, listed = load_runs(), [r["game"] for r in read_list()]
    games = set(listed)
    panel = {g for r in runs.values() for g in r}
    full, kept = audit.pool(runs), pool_without(runs, games)
    only = {run: {g: arms for g, arms in r.items() if g in games} for run, r in runs.items()}
    dropped = audit.pool(only)
    be.check("Appendix B2, two places: every listed game is in the pool, once",
             len(listed) == len(games) and games <= panel, f"{len(games)} of {len(panel)} games")
    out = {"double/n": str(len(games)), "double/heat/n": str(sum(map(audit.heat, games)))}
    for name in ("placebo-none", "retrieved_task-placebo", "retrieved_task-none"):
        parts = [(full[f"{g}/{name}"], kept[f"{g}/{name}"], dropped[f"{g}/{name}"]) for g in ("heat", "other")]
        be.check(f"Appendix B2, two places: {name}, kept and dropped games add up to the main analysis",
                 all(f["n"] == k["n"] + d["n"]
                     and abs(f["n"] * f["diff"] - k["n"] * k["diff"] - d["n"] * d["diff"]) < 1e-9
                     for f, k, d in parts), "heating and remaining types")
        gap = kept[f"gap/{name}"]
        out[f"pooled/gap-without-double/{name}/diff"] = be.f3(gap["diff"])
        out[f"pooled/gap-without-double/{name}/ci"] = be.ci3([gap["low"], gap["high"]])
        out[f"pooled/gap-without-double/{name}/n"] = str(gap["n"])
        out[f"pooled/gap-without-double/{name}/floors"] = str(gap["floors"])
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--find", metavar="FOLDER", help="print the list, rebuilt from the game files, as CSV")
    args = parser.parse_args()
    panels = load_runs()
    if args.find:
        writer = csv.DictWriter(sys.stdout, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(find(args.find, {g for r in panels.values() for g in r}))
    else:
        result = pool_without(panels, {r["game"] for r in read_list()})
        print(json.dumps({k: v for k, v in result.items() if k.startswith("gap/")}, indent=2))
