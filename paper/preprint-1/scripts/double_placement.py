"""Appendix B2 without the games whose target object starts in two places (standard library only).

    python paper/preprint-1/scripts/double_placement.py                  # the three contrasts, as JSON
    python paper/preprint-1/scripts/double_placement.py --find <folder>  # rebuild the list from ALFWorld's game files
    python paper/preprint-1/scripts/double_placement.py --find-all <folder>  # the same for every ALFWorld program

The list is paper/preprint-1/data/double_placement_games.csv; the rule is described in data/README.md.
<folder> is the `json_2.1.1` folder that `alfworld-download` installs. --find opens only the 600 train games of the
four Haiku runs in Appendix B2. --find-all opens the train games of every ALFWorld program of the paper and writes
paper/preprint-1/data/double_placement_all_programs.csv; V3's `valid_seen` games are not opened. Written after the results were seen. It does not change the main analysis.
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
sys.path.insert(0, str(Path(__file__).resolve().parent))
import audit_budget_controls as audit  # noqa: E402
from programs import PROGRAMS  # noqa: E402

LIST = "paper/preprint-1/data/double_placement_games.csv"
LIST_ALL = "paper/preprint-1/data/double_placement_all_programs.csv"
FIELDS = ["game", "object", "receptacles", "game_sha256"]
RUNS = (audit.A, audit.B, audit.C, audit.D)


def input_files():
    return [LIST, LIST_ALL]


def train_games():
    """Every train game of the paper's ALFWorld programs, with the programs that use it."""
    out = {}
    for p in PROGRAMS:
        if p["env"] != "ALFWorld":
            continue
        with (ROOT / "data/lab" / p["package"] / "per_unit.csv").open(encoding="utf-8", newline="") as f:
            for game in {r["unit"].split("~", 1)[1] for r in csv.DictReader(f)}:
                if game.startswith("train/"):
                    out.setdefault(game, set()).add(p["program"])
    return out


def read_list(path=LIST):
    with (ROOT / path).open(encoding="utf-8", newline="") as f:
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


def all_programs(be, progs):
    """Every memory-minus-placebo difference of the ALFWorld programs, with and without the games of LIST_ALL."""
    pool, rows = train_games(), read_list(LIST_ALL)
    games = {r["game"] for r in rows}
    be.check("Two places, all programs: the list names each game once, with the programs that use it",
             len(rows) == len(games) and all(set(r["programs"].split("+")) == pool.get(r["game"]) for r in rows),
             f"{len(games)} of {len(pool)} train games")
    be.check("Two places, all programs: the list contains the games of Appendix B2",
             {r["game"] for r in read_list()} == games & {g for r in load_runs().values() for g in r}, "")
    out = {"double/all/n": str(len(games)), "double/all/train": str(len(pool))}
    changed, compared = [], 0
    for p in progs:
        if p["env"] != "ALFWorld" or p.get("status") == be.PENDING:
            continue
        units, _ = be.load_units(str(ROOT / "data/lab" / p["package"] / "per_unit.csv"), seed="0")
        kept = {u: arms for u, arms in units.items() if u.split("~", 1)[1] not in games}
        if len(kept) == len(units):
            continue
        for arm in p["memory_arms"]:
            full, part = be.contrast(units, arm, p["placebo"]), be.contrast(kept, arm, p["placebo"])
            compared += 1
            side = [(c["diff"] > 0, c["ci95"][0] > 0, c["ci95"][1] < 0) for c in (full, part)]
            if side[0] != side[1]:
                changed.append(f"{p['key']} {arm}")
        if p["key"] == "VsixQ":
            part = be.contrast(kept, "retrieved_task", "none")
            out["double/all/VsixQ/retrieved_task-none/diff"] = be.f3(part["diff"])
            out["double/all/VsixQ/retrieved_task-none/ci"] = be.ci3(part["ci95"])
    be.check("Two places, all programs: no memory-minus-placebo difference changes its sign or whether its 95% interval "
             "contains zero", not changed, f"{compared} differences" + "".join(f"; {c}" for c in changed))
    out["double/all/compared"] = str(compared)
    return out


def run(be, progs):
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
    out.update(all_programs(be, progs))
    return out


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--find", metavar="FOLDER", help="print the list, rebuilt from the game files, as CSV")
    parser.add_argument("--find-all", metavar="FOLDER", help="the same for every ALFWorld program of the paper")
    args = parser.parse_args()
    panels = load_runs()
    if args.find_all:
        pool = train_games()
        writer = csv.DictWriter(sys.stdout, FIELDS + ["programs"], lineterminator="\n")
        writer.writeheader()
        writer.writerows(dict(r, programs="+".join(sorted(pool[r["game"]]))) for r in find(args.find_all, pool))
        sys.exit()
    if args.find:
        writer = csv.DictWriter(sys.stdout, FIELDS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(find(args.find, {g for r in panels.values() for g in r}))
    else:
        result = pool_without(panels, {r["game"] for r in read_list()})
        print(json.dumps({k: v for k, v in result.items() if k.startswith("gap/")}, indent=2))
