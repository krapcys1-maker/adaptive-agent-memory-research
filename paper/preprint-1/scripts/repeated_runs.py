"""Contrasts averaged over repeated runs on the same tasks (standard library). Called by build_evidence.py.

POST HOC: the runs were pooled after their results had been seen. Pooling adds samples of the model, not new tasks.

Haiku, ALFWorld: SELFBANK-V1, RULE-V2 and Haiku A (HARD-V1) played the same 300 games. For every game an arm's outcome is
averaged over SELFBANK-V1 and RULE-V2, so that every difference is taken within the same runs; Haiku A has no own-episode
arm and is only checked to have the same games. The interval is clustered by floor plan, as elsewhere in the paper.

Qwen3-4B, TextCraft: TEXTCRAFT-M5-EM7 and TEXTCRAFT-LOOP-V1 played the same 300 tasks. The package of the second run has a
table per task, but no protocol or result object, so it is not in programs.py; the build compares our counts with its README.
"""
import os
import re

LOOP = "data/lab/textcraft-loop-v1"
Z_LOOP = 2.241403  # two planned comparisons (package README)
HAIKU = ("SelfC", "RuleD", "HardA")
# arm in the table -> its arm(s) in the programs; a program without such an arm is skipped
SAMPLES = {"own": ("retrieved_self",), "expert": ("retrieved_task", "experience_memory"), "none": ("none",),
           "placebo": ("placebo",)}
HAIKU_PAIRS = (("own", "expert"), ("own", "none"), ("own", "placebo"))
MEMORY, NOTE = "experience_memory", "placebo_loop_note"
QWEN_PAIRS = ((MEMORY, "placebo"), (MEMORY, "none"), ("placebo", "none"))


def input_files():
    return [f"{LOOP}/per_unit.csv", f"{LOOP}/README.md"]


def task(unit):
    """'<hash>~train/...' -> '~train/...': the hash belongs to the run; floor_plan() and task_type() split at the '~'."""
    return "~" + unit.split("~", 1)[1]


def by_task(units):
    out = {task(u): arms for u, arms in units.items()}
    if len(out) != len(units):
        raise ValueError("a task occurs twice in one run")
    return out


def samples(runs, arm):
    """The (run, arm) columns that hold a sample of this arm."""
    return [(r, a) for r in runs for a in SAMPLES[arm] if a in next(iter(r.values()))]


def mean_outcome(columns, game):
    return sum(r[game][a] for r, a in columns) / len(columns)


def put(be, out, key, diffs, z, clustered):
    """diffs: {task: difference}. Interval clustered by floor plan, or the paired Wald interval."""
    mean, _, ci = be.wald(list(diffs.values()), z)
    if clustered:
        se, _ = be.cluster_se(list(diffs.items()), be.floor_plan)
        ci = [mean - z * se, mean + z * se]
    out[f"{key}/diff"], out[f"{key}/ci"] = be.f3(mean), be.ci3(ci)


def run(be, progs):
    by = {p["key"]: p for p in progs}
    out = {}

    # Haiku: own episodes against the expert's, no memory and filler
    runs = {k: by_task(by[k]["_units"]) for k in HAIKU}
    games = sorted(runs["SelfC"])
    be.check("repeated runs: SELFBANK-V1, RULE-V2 and Haiku A have the same games",
             all(sorted(r) == games for r in runs.values()), f"{len(games)} games")
    out["repeat/haiku/n"] = str(len(games))
    for a in SAMPLES:
        out[f"repeat/haiku/samples/{a}"] = str(len(samples([runs["SelfC"], runs["RuleD"]], a)))
    for a, b in HAIKU_PAIRS:
        for tag, rs in (("pooled", [runs["SelfC"], runs["RuleD"]]), ("SelfC", [runs["SelfC"]]), ("RuleD", [runs["RuleD"]])):
            ca, cb = samples(rs, a), samples(rs, b)
            put(be, out, f"repeat/haiku/{tag}/{a}-{b}",
                {g: mean_outcome(ca, g) - mean_outcome(cb, g) for g in games}, be.Z95, True)

    # SELFBANK-V1: how much of the lead over the filler comes from heating; how many own episodes were shortened
    own = runs["SelfC"]
    heat = [g for g in games if be.task_type(g) == "pick_heat_then_place_in_recep"]
    for tag, members in (("all", games), ("heat", heat)):
        out[f"repeat/selfbank/{tag}/n"] = str(len(members))
        out[f"repeat/selfbank/{tag}/net"] = str(sum(own[g]["retrieved_self"] - own[g]["placebo"] for g in members))
    for a in ("none", "placebo"):
        out[f"repeat/selfbank/heat/{a}"] = str(sum(own[g][a] for g in heat))
    _, rows = be.load_units(os.path.join(be.REPO, "data/lab", by["SelfC"]["package"], "per_unit.csv"))
    shown = [r for r in rows if r["arm"] == "retrieved_self"]
    out["repeat/selfbank/shown"] = str(sum(int(r["n_memory_sources"]) for r in shown))
    out["repeat/selfbank/cut"] = str(sum(int(r["self_items_cut"]) for r in shown))

    # Qwen3-4B, TextCraft: the second run, and both runs
    units, rows = be.load_units(os.path.join(be.REPO, LOOP, "per_unit.csv"))
    loop, first = by_task(units), by_task(by["EMseven"]["_units"])
    tasks = sorted(loop)
    with open(os.path.join(be.REPO, LOOP, "README.md"), encoding="utf-8") as f:
        readme = f.read()
    solved = {a: sum(x[a] for x in loop.values()) for a in (MEMORY, NOTE, "placebo", "none")}
    published = {a: int(m.group(1)) for a in solved
                 if (m := re.search(rf"^\| `{a}` \|.*\| (\d+) \|$", readme, re.M))}
    be.check("LOOP-V1: solved tasks per arm match the package README", solved == published, str(solved))
    be.check("repeated runs: LOOP-V1 and EM7 have the same tasks", tasks == sorted(first), f"{len(tasks)} tasks")
    out["LoopV/n"] = str(len(tasks))
    for a, v in solved.items():
        out[f"LoopV/solved/{a}"] = str(v)
    for a, b in QWEN_PAIRS + ((NOTE, "placebo"),):
        d = {t: loop[t][a] - loop[t][b] for t in tasks}
        put(be, out, f"LoopV/{a}-{b}", d, be.Z95, False)
        if b == "placebo":
            put(be, out, f"LoopV/planned/{a}-{b}", d, Z_LOOP, False)
        out[f"LoopV/{a}-{b}/wl"] = f"{sum(x > 0 for x in d.values())}/{sum(x < 0 for x in d.values())}"
        if a != NOTE:
            put(be, out, f"repeat/qwen/{a}-{b}", {t: (d[t] + first[t][a] - first[t][b]) / 2 for t in tasks}, be.Z95, False)

    # The line: games won only with it, and how many of these never showed it
    notes = {task(r["unit"]): int(r["loop_notes"]) for r in rows if r["arm"] == NOTE}
    gained = [t for t in tasks if loop[t][NOTE] > loop[t]["placebo"]]
    out["LoopV/note/only"], out["LoopV/note/unseen"] = str(len(gained)), str(sum(not notes[t] for t in gained))
    # Format failures per step as EM7 counts them: cut-off plus untagged answers (there are no empty retries)
    rate = {a: sum(int(r[k]) for r in rows if r["arm"] == a for k in ("truncated", "untagged_not_truncated", "empty_retries"))
            / sum(int(r["steps"]) for r in rows if r["arm"] == a) for a in solved}
    for a in (MEMORY, NOTE):
        out[f"LoopV/format/{a}-placebo"] = be.f3(rate[a] - rate["placebo"])
    return out


def table(values):
    """Single runs and their mean per task as a LaTeX table."""
    name = {"own": "own episodes", "expert": "expert", "none": "none", "placebo": "placebo", MEMORY: "package"}

    def cell(key):
        return f"{values[key + '/diff']} {values[key + '/ci']}"
    lines = ["% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.", "",
             r"\begin{tabular}{@{}llll@{}}", r"\toprule",
             r"Claude Haiku 5.5, ALFWorld & SELFBANK-V1 & RULE-V2 & both \\", r"\midrule"]
    for a, b in HAIKU_PAIRS:
        cells = [cell(f"repeat/haiku/{k}/{a}-{b}") for k in ("SelfC", "RuleD", "pooled")]
        lines.append(" & ".join([f"{name[a]} $-$ {name[b]}", *cells]) + r" \\")
    lines += [r"\midrule", r"Qwen3-4B, TextCraft & EM7 (flagged) & LOOP-V1 & both \\", r"\midrule"]
    for a, b in QWEN_PAIRS:
        cells = [cell(f"{k}/{a}-{b}") for k in ("EMseven", "LoopV", "repeat/qwen")]
        lines.append(" & ".join([f"{name[a]} $-$ {name[b]}", *cells]) + r" \\")
    return "\n".join([*lines, r"\bottomrule", r"\end{tabular}", ""])
