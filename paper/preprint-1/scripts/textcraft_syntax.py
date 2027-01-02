"""TEXTCRAFT-SYNTAX-V1 (#427) on Qwen3-4B (PR #469): the registered intervals and answer of the runner's `decide`, and
the tune run of Qwen3.5-9B that kept that model out (PR #459), for Section 5 (standard library).

Called by build_evidence.py after other_tasks.py, which gives the counts, the differences and intervals that group the
two plays of an item (`Syntax/*`). This script adds what the plan registered: the intervals in which items made of the
same raw materials count as dependent, and the answer of the decision table. The runner's own functions
(tools/textcraft_syntax/src/syntax_agent.py: read_records, interval, reading, differ_by_more, cut_offs and the constants
of PLAN.md) are called unchanged on the eight chunk folders, every number is checked against the output of the runner's
`decide` on them, and every difference and gained/lost count against other_tasks.py. Two parts of `decide` need the
Minecraft recipes, which the repository does not hold: the groups of items made of the same raw materials and the
replay of every game by `check` (0 problems in every chunk, #469). So two files made with the recipes stand in for them:

- paper/preprint-1/data/textcraft_syntax_groups.csv: each measured item with the number of its group, items with the
  same raw materials (`textcraft.World.materials`) having the same number, numbered in the order of the sorted items.
  The file says which items share raw materials, not what the materials are;
- paper/preprint-1/data/textcraft_syntax_decide_4b.json: the printed output of `syntax_agent.py decide` on the eight
  folders.

With the recipes, `python paper/preprint-1/scripts/textcraft_syntax.py --recipes <data/minecraft>` makes both again,
with `check` on every folder, and stops if either differs from the file.
"""
import argparse
import collections
import csv
import importlib.util
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SRC = "tools/textcraft_syntax/src"
CHUNKS = [f"data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c{i}" for i in range(1, 9)]
TUNE = "data/contrib/textcraft-syntax-qwen35-9b-kangtegong-tune"
GROUPS = "paper/preprint-1/data/textcraft_syntax_groups.csv"
DECIDE = "paper/preprint-1/data/textcraft_syntax_decide_4b.json"
EARLIER = "data/lab/textcraft-loop-v1/per_unit.csv"      # EM7's 300 tasks, played again in LOOP-V1
SHORT = {"none": "none", "placebo": "placebo", "syntax_hint": "hint", "experience_memory": "memory"}


def input_files():
    return [f"{d}/{f}" for d in CHUNKS for f in ("run.json", "records.jsonl")] + [
        f"{TUNE}/run.json", f"{TUNE}/records.jsonl", GROUPS, DECIDE, EARLIER, f"{SRC}/syntax_agent.py",
        f"{SRC}/textcraft.py"]


def runner():
    """The runner module, loaded unchanged. It puts its own folder and tools/experience_memory first on sys.path and
    imports `textcraft` and `experience_memory`; both are undone afterwards, so that no later script of the build
    picks up these modules by their plain names."""
    path, names = list(sys.path), set(sys.modules)
    try:
        spec = importlib.util.spec_from_file_location("aamr_syntax_agent", ROOT / SRC / "syntax_agent.py")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
    finally:
        sys.path[:] = path
        for name in set(sys.modules) - names:
            if name.split(".")[0] in ("textcraft", "experience_memory"):
                del sys.modules[name]
    return module


def group_rows(targets, materials) -> str:
    """The groups file: the sorted targets, each with the number of its group of raw materials, 1 for the first
    target's group, then in order of first appearance."""
    number: dict = {}
    return "target,group\n" + "".join(f"{t},{number.setdefault(materials(t), len(number) + 1)}\n"
                                       for t in sorted(targets))


def read_groups():
    with open(ROOT / GROUPS, encoding="utf-8", newline="") as f:
        return {r["target"]: r["group"] for r in csv.DictReader(f)}


def load(SA):
    """(run.json of each chunk, all records) of the eight folders."""
    cfgs, records = [], []
    for d in CHUNKS:
        cfgs.append(json.loads((ROOT / d / "run.json").read_text(encoding="utf-8")))
        records.append(SA.read_records(ROOT / d))
    return cfgs, records


def answer(SA, cfgs, records, groups):
    """What `decide` returns, without the replay and the description, which need the recipes."""
    flat = [r for rs in records for r in rs.values()]
    won = {(r["chunk"], r["target"], r["cond"]): r["solved"] for r in flat}

    def diffs(x, y):
        return [(groups[t], won[c, t, x] - won[c, t, y]) for c, t, cond in sorted(won) if cond == x and (c, t, y) in won]
    found = {f"{x} - {y}": diffs(x, y) for x, y in SA.PAIRS}
    out = {"program": SA.PROGRAM, "model": cfgs[0]["model"], "chunks": sorted(c["chunk"] for c in cfgs),
           "differences": {name: SA.interval(d) for name, d in found.items() if len({g for g, _d in d}) > 1}}
    problems = []
    if sorted(c["chunk"] for c in cfgs) != list(range(1, SA.CHUNKS + 1)):
        problems.append("not the eight chunks once each")
    if len({json.dumps({k: v for k, v in c.items() if k not in SA.FREE}, sort_keys=True) for c in cfgs}) != 1:
        problems.append("the chunks were run with different settings")
    if any(c["model"] not in SA.MODELS for c in cfgs):
        problems.append("not a registered model")
    by = {c: [r for r in flat if r["cond"] == c] for c in SA.CONDS}
    if SA.differ_by_more(by[SA.PRIMARY[0]], by[SA.PRIMARY[1]], "untagged_not_cut_off", SA.FORMAT_GAP):
        problems.append("the two compared conditions differ in answer format")
    base = sum(r["solved"] for r in by["none"]) / len(by["none"])
    if not SA.BAND[0] <= base <= SA.BAND[1]:
        problems.append("without help outside the band")
    main, control, works = (out["differences"][" - ".join(p)] for p in (SA.PRIMARY, SA.CONTROL, SA.MEMORY_WORKS))
    if works["ci95"][0] <= 0:
        problems.append("memory is not shown to beat the filler")
    out["problems"] = problems
    out["cut_off_per_step"] = SA.cut_offs(flat)
    out["answer"], out["decision"], chosen = SA.reading(main["mean"], *main["ci95"])
    if chosen and out["differences"][f"{chosen} - none"]["ci95"][1] < 0:
        out["decision"] = f"{chosen} is not recommended"
    if SA.differ_by_more(by[SA.PRIMARY[0]], by[SA.PRIMARY[1]], "cut_off", SA.CUT_GAP):
        out["answer"] += SA.CUT_NOTE
    out["control"] = "the hint " + ("beats" if control["ci95"][0] > 0 else "is not shown to beat") + " the filler"
    out["solved"] = {c: f"{sum(r['solved'] for r in rs)}/{len(rs)}" for c, rs in by.items()}
    return out, flat, base


def run(be, have):
    """The keys of the registered analysis; `have` holds the keys of the build so far, among them other_tasks.py's."""
    SA = runner()
    out = {}
    cfgs, records = load(SA)
    groups = read_groups()
    printed = json.loads((ROOT / DECIDE).read_text(encoding="utf-8"))
    flat = [r for rs in records for r in rs.values()]
    targets = sorted({r["target"] for r in flat})
    be.check("#427 Qwen3-4B: eight chunks of 508 episodes, each item once per condition in its chunk, of one program",
             [len(rs) for rs in records] == [508] * 8
             and all(set(rs) == {(c, t, 0) for t in {r["target"] for r in rs.values()} for c in SA.CONDS}
                     for rs in records)
             and {r["program"] for r in flat} == {SA.PROGRAM} and len(targets) == 508,
             f"{len(flat)} episodes, {len(targets)} items")
    be.check("#427 Qwen3-4B: every measured item has a group of raw materials",
             set(targets) <= set(groups), f"{len({groups[t] for t in targets})} groups")
    got, flat, base = answer(SA, cfgs, records, groups)
    for k in ("program", "model", "chunks", "problems", "answer", "decision", "control"):
        be.check(f"#427 Qwen3-4B: {k} as printed by decide", got[k] == printed[k], str(got[k]))
    be.check("#427 Qwen3-4B: the six differences and their intervals as printed by decide",
             SA.rounded(got["differences"]) == printed["differences"])
    be.check("#427 Qwen3-4B: cut-off answers per step as printed by decide",
             SA.rounded(got["cut_off_per_step"]) == printed["cut_off_per_step"])
    be.check("#427 Qwen3-4B: games solved per condition as printed by decide",
             all(got["solved"][c] == printed["description"][c]["solved"] for c in SA.CONDS), str(got["solved"]))

    n = len(flat) // len(SA.CONDS)
    out["Syntax/chunks"] = str(len(records))
    out["Syntax/groups"] = str(len({groups[t] for t in targets}))
    out["Syntax/solve/none"] = f"{base:.3f}"
    same = []
    for name, d in got["differences"].items():
        x, y = name.split(" - ")
        k = f"Syntax/{SHORT[x]}-{SHORT[y]}"
        out[f"{k}/ci"] = be.ci3(d["ci95"])
        same.append(have.get(f"{k}/diff") == be.f3(d["mean"])
                    and have.get(f"{k}/wl") == f"{d['won_only_by_first']}/{d['won_only_by_second']}")
    be.check("#427 Qwen3-4B: decide's six differences and games gained/lost equal those of other_tasks.py",
             len(same) == 6 and all(same), f"{sum(same)} of {len(same)}")
    be.check("#427 Qwen3-4B: games and solved counts equal those of other_tasks.py",
             have.get("Syntax/games") == f"{n:,}".replace(",", "{,}")
             and all(have.get(f"Syntax/won/{SHORT[c]}") == got["solved"][c].split("/")[0] for c in SA.CONDS))
    # Descriptive, named in PLAN.md before the run: the games in which a shown game crafts an intermediate item that the
    # game needs (`shows_needed_step`). The split needs the recipes, so it is read from decide's printed output; the build
    # checks that both parts add up to the games and the solved counts above.
    desc = printed["description"]
    split = {c: [tuple(map(int, desc[c][f"solved_if_memory_shows_{k}"].split("/"))) for k in ("a_needed_step", "none")]
             for c in SA.CONDS}
    sizes = {tuple(n for _w, n in parts) for parts in split.values()}
    be.check("#427 Qwen3-4B: the games with and without a shown needed step add up to all games and solved counts",
             len(sizes) == 1 and sum(next(iter(sizes))) == n
             and all(sum(w for w, _n in split[c]) == int(got["solved"][c].split("/")[0]) for c in SA.CONDS),
             f"{next(iter(sizes))} games")
    for part, name in ((0, "step"), (1, "nostep")):
        size = split["none"][part][1]
        out[f"Syntax/{name}/n"] = str(size)
        for c in SA.CONDS:
            out[f"Syntax/{name}/won/{SHORT[c]}"] = str(split[c][part][0])
        out[f"Syntax/{name}/memory-hint/diff"] = be.f3((split["experience_memory"][part][0] - split["syntax_hint"][part][0])
                                                       / size)
    # The other two splits named in PLAN.md (descriptive): by crafting stages and by whether the target comes in batches.
    def parts(c, keys):
        return [tuple(map(int, desc[c][k].split("/"))) for k in keys]
    stages = sorted(desc["none"]["solved_by_crafting_stages"], key=int)
    for name, keys in (("stage", None), ("batch", ["solved_if_target_comes_in_batches", "solved_if_target_comes_single"])):
        got_parts = {c: ([tuple(map(int, desc[c]["solved_by_crafting_stages"][d].split("/"))) for d in stages]
                         if keys is None else parts(c, keys)) for c in SA.CONDS}
        sizes = {tuple(m for _w, m in v) for v in got_parts.values()}
        be.check(f"#427 Qwen3-4B: the games split by {'crafting stages' if keys is None else 'batch recipes'} add up to"
                 " all games and solved counts",
                 len(sizes) == 1 and sum(next(iter(sizes))) == n
                 and all(sum(w for w, _m in got_parts[c]) == int(got["solved"][c].split("/")[0]) for c in SA.CONDS),
                 f"{next(iter(sizes))} games")
        labels = stages if keys is None else ["batch", "single"]
        for i, lab in enumerate(labels):
            k = f"Syntax/stage/{lab}" if keys is None else f"Syntax/{lab}"
            out[f"{k}/n"] = str(got_parts["none"][i][1])
            for c in SA.CONDS:
                out[f"{k}/won/{SHORT[c]}"] = str(got_parts[c][i][0])
    out["Syntax/margin"] = f"{SA.MARGIN:.2f}"
    out["Syntax/answer"] = got["answer"].split(":")[0]
    be.check("#427 Qwen3-4B: the registered answer is that the hint is enough",
             out["Syntax/answer"] == "the hint is enough", got["answer"])
    with open(ROOT / EARLIER, encoding="utf-8", newline="") as f:
        earlier = {r["unit"].split("/")[-1].replace("_", " ") for r in csv.DictReader(f)}
    out["Syntax/earlier"] = str(len(set(targets) & earlier))
    be.check("#427: 300 of the 508 items are EM7's tasks (PLAN.md)", out["Syntax/earlier"] == "300",
             out["Syntax/earlier"])

    tune_cfg = json.loads((ROOT / TUNE / "run.json").read_text(encoding="utf-8"))
    tune = SA.read_records(ROOT / TUNE)
    won = sum(r["solved"] for r in tune.values())
    buf = io.StringIO()
    stdout, sys.stdout = sys.stdout, buf
    try:
        code = SA.print_tuning(tune)
    finally:
        sys.stdout = stdout
    out["Syntax/tune/share"] = f"{won / len(tune):.2f}"
    out["Syntax/band"] = f"{SA.BAND[0]:.2f}--{SA.BAND[1]:.2f}"
    be.check("#459: the Qwen3.5-9B tune run is chunk 0 of the registered model, 80 games without help",
             tune_cfg["chunk"] == 0 and tune_cfg["model"] == "Qwen/Qwen3.5-9B" and len(tune) == 80
             and {r["cond"] for r in tune.values()} == {"none"}, f"{len(tune)} games")
    be.check("#459: by the runner's tune rule the share is outside the band, so no chunk was started on Qwen3.5-9B",
             code == 4 and "too easy" in buf.getvalue() and str(won) == have.get("Syntax/tune/won"),
             buf.getvalue().strip())
    clash = sorted(set(out) & set(have))
    be.check("#427: the keys of this script are new to the build", not clash, ", ".join(clash) or f"{len(out)} keys")
    return out


def rebuild(recipes: str) -> int:
    """With the recipes: make both stand-in files again, with `check` on every folder, and compare."""
    SA = runner()
    study = SA.Study(SA.T.load_world(recipes))
    chunks = [SA.check(study, ROOT / d) for d in CHUNKS]
    bad = [f"{d}: {len(b)} problems" for d, (_c, _r, b) in zip(CHUNKS, chunks) if b]
    targets = sorted({r["target"] for _c, rs, _b in chunks for r in rs.values()})
    rows = group_rows(targets, study.world.materials)
    if rows != (ROOT / GROUPS).read_text(encoding="utf-8"):
        bad.append(f"{GROUPS} differs")
    text = json.dumps(SA.rounded(SA.decide(study, chunks)), indent=1) + "\n"
    if text != (ROOT / DECIDE).read_text(encoding="utf-8"):
        bad.append(f"{DECIDE} differs")
    print("\n".join(bad) or "both files agree with the recipes, and check finds 0 problems in every chunk")
    return 1 if bad else 0


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    p.add_argument("--recipes", required=True, help="the data/minecraft folder that holds recipes/ and tags/")
    sys.exit(rebuild(p.parse_args().recipes))
