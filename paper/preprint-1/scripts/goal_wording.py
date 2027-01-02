"""The goal-wording run (#516, #533) on both Qwen models, for "Which content helps" in Section 5 and Appendix C
(standard library).

Called by build_evidence.py. Input: data/lab/alfworld-goal-wording-137/ (the two reports, README.md, check.py and
per_episode.csv). The package's own check.py recomputes the reports from per_episode.csv and stops on a difference; the
build runs it, then counts the shares of wins and the episodes with an unprepared object from the table once more with its
own few lines, and checks that the planned claims in the text equal the package's README. The checks are written to
derived/CHECKS-goal-wording.md, apart from those of the other runs; a failed one also goes to the build and fails it.
"""
import contextlib
import csv
import importlib.util
import io
import json
import re
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PKG = "data/lab/alfworld-goal-wording-137"
MODELS = {"Four": ("report-qwen3-4b.json", "Qwen3-4B"), "Nine": ("report-qwen35-9b.json", "Qwen3.5-9B")}
WORDINGS = {"named action": "named", "adjective": "adj"}
ARMS = {"none": "none", "placebo": "placebo", "type_rule": "card", "retrieved_task": "rt"}
# the order of the plan: claims 1 and 2 share a 5% error, 3 follows 2, and 4 follows 3 and needs both of its contrasts
CLAIMS = ["wording", "more-none", "rt-none", "rt-placebo", "more-placebo"]
DESCRIBED = {"named-rt-none": ("retrieved_task - none, named action", lambda m: m.gain("named", "retrieved_task", "none")),
             "named-rt-placebo": ("retrieved_task - placebo, named action", lambda m: m.gain("named", "retrieved_task", "placebo")),
             "card-wording": ("named - adjective, type_rule", lambda m: m.wording("type_rule"))}
KINDS = {"clean": "cleaning (", "cool": "cooling (", "heat": "heating ("}


def input_files():
    return [f"{PKG}/{f}" for f in ("report-qwen3-4b.json", "report-qwen35-9b.json", "README.md", "check.py", "per_episode.csv")]


def pct(x):
    return f"{100 * x:.1f}"


def run(be):
    out = {}
    spec = importlib.util.spec_from_file_location("aamr_goal_wording_check", ROOT / PKG / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            code = module.main()
        ran = not code
    except SystemExit as e:
        ran = not e.code
    be.check("goal-wording: the package's check.py recomputes both reports from per_episode.csv", ran, "check.py")

    raw = (ROOT / PKG / "README.md").read_text(encoding="utf-8")
    readme = " ".join(raw.split())
    with open(ROOT / PKG / "per_episode.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    for short, (file, name) in MODELS.items():
        rep = json.loads((ROOT / PKG / file).read_text(encoding="utf-8"))
        mine = [r for r in rows if r["model"] == name]
        out["Word/n"], out["Word/plays"] = str(rep["games"]), str(rep["games"] * 3)
        out[f"Word{short}/episodes"] = f"{rep['episodes']:,}".replace(",", "{,}")
        same, detail = True, []
        for w, ws in WORDINGS.items():
            for a, s in ARMS.items():
                cell = [r for r in mine if r["wording"] == w.split()[0] and r["arm"] == a]
                for steps, col in ((20, "solved"), (50, "won")):
                    share = rep["share_of_wins"][f"{steps} steps"][f"{w}, {a}"]
                    count = sum(int(r[col]) for r in cell) / len(cell)
                    same &= len(cell) == rep["games"] * 3 and abs(count - share) < 6e-5
                    out[f"Word{short}/won{steps}/{ws}/{s}"] = pct(count)
                    if steps == 50:
                        detail.append(f"{ws}/{s} {pct(count)}")
                skipped = sum(r["put_down_without_seen_action"] != "" for r in cell) / len(cell)
                same &= abs(skipped - rep["share_of_all_episodes_that_reached"]["put_down_without_seen_action"][f"{w}, {a}"]) < 6e-5
                out[f"Word{short}/skipped/{ws}/{s}"] = pct(skipped)
        be.check(f"goal-wording, {name}: shares of wins and of objects put down before the game had reported the action, counted from per_episode.csv equal the report", same, "; ".join(detail))

        # differences and intervals are taken at full precision from the package's own functions, so they are rounded once
        tab = module.table(mine, 50)
        exact = [module.contrast(tab, f, .975) for _, _, f in module.CLAIMS]
        be.check(f"goal-wording, {name}: the contrasts at full precision equal the report's four digits",
                 all(abs(x - y) <= 6e-5 for e, c in zip(exact, rep["claims"]) for x, y in zip([e["diff"], *e["ci"]], [c["diff"], *c["ci"]])), "")
        for w, ws in WORDINGS.items():
            none, rt = (sum(r["won"] == "1" for r in mine if r["wording"] == w.split()[0] and r["arm"] == a) for a in ("none", "retrieved_task"))
            out[f"Word{short}/saved/{ws}"] = pct((rt - none) / (rep["games"] * 3 - none))
        be.check(f"goal-wording, {name}: the net share of losses saved equals the sentence of the plan in the report",
                 all(out[f"Word{short}/saved/{ws}"] + "%" in rep["what_we_write"] for ws in WORDINGS.values()),
                 "; ".join(out[f"Word{short}/saved/{ws}"] for ws in WORDINGS.values()))
        said = []
        for key, c in zip(CLAIMS, exact):
            out[f"Word{short}/{key}/diff"], out[f"Word{short}/{key}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
            said.append([100 * c["diff"], 100 * c["ci"][0], 100 * c["ci"][1]])
        column = 1 if short == "Four" else 2
        table = [re.findall(r"-?\d+\.\d+", line.split("|")[1 + column].replace("\u2212", "-"))
                 for line in raw.splitlines() if re.match(r"\| (1|2|3|4a|4b)\. ", line)]
        be.check(f"goal-wording, {name}: the four planned claims (five contrasts, 97.5%) are confirmed and equal the README",
                 len(rep["claims"]) == 5 and all(c["verdict"] == "confirmed" for c in rep["claims"]) and all(e["ci"][0] > 0 for e in exact)
                 and len(table) == 5 and "Intervals are 97.5%" in readme
                 # the README rounds the full value, the report keeps four digits: 0.06 of a point covers the rounding
                 and all(len(t) == 3 and all(abs(float(a) - b) <= 0.06 for a, b in zip(t, s)) for t, s in zip(table, said)),
                 "; ".join(f"{a:+.1f} [{b:.1f}, {c:.1f}]" for a, b, c in said))
        for key, (what, f) in DESCRIBED.items():
            e, c = module.contrast(tab, f(module), .95), next(d for d in rep["described"] if d["steps"] == 50 and d["what"] == what)
            module.same(e, c, what)
            out[f"Word{short}/{key}/diff"], out[f"Word{short}/{key}/ci"] = be.f3(e["diff"]), be.ci3(e["ci"])
        # within 20 steps, for the sentence about the named action
        e = module.contrast(module.table(mine, 20), module.gain("named", "retrieved_task", "none"), .95)
        module.same(e, next(d for d in rep["described"] if d["steps"] == 20 and d["what"] == "retrieved_task - none, named action"), "20 steps")
        out[f"Word{short}/named-rt-none/20/diff"], out[f"Word{short}/named-rt-none/20/ci"] = be.f3(e["diff"]), be.ci3(e["ci"])
        shown = []
        for kind, mark in KINDS.items():
            c = next(x for x in rep["checks"] if x["check"].startswith("1. ") and mark in x["check"])
            out[f"Word/n/{kind}"] = str(c["n"])
            e = module.contrast({g: v for g, v in tab.items() if module.action(g) == kind}, module.wording("none"), .95)
            module.same(e, c, kind)
            out[f"Word{short}/{kind}/diff"], out[f"Word{short}/{kind}/ci"] = be.f3(e["diff"]), be.ci3(e["ci"])
            shown.append("shown" if e["ci"][0] > 0 or e["ci"][1] < 0 else "not shown")
        be.check(f"goal-wording, {name}: without memory the effect of the wording is shown for cleaning and cooling, not for heating",
                 shown == ["shown", "shown", "not shown"], "; ".join(f"{k} {s}" for k, s in zip(KINDS, shown)))
        u = {k: v["untagged_not_truncated_per_step"] for k, v in rep["process"].items()}
        gaps = {b: [round(u[f"{w}, retrieved_task"] - u[f"{w}, {b}"], 4) for w in WORDINGS] for b in ("none", "placebo")}
        if short == "Four":
            for w, ws in WORDINGS.items():
                out[f"WordFour/untagged/{ws}"] = be.f3(u[f"{w}, retrieved_task"] - u[f"{w}, none"])
        be.check(f"goal-wording, {name}: answers without a tag, walkthroughs against placebo within 0.03 per step in both wordings; "
                 "against no memory " + ("outside" if short == "Four" else "within"),
                 all(abs(g) <= 0.03 for g in gaps["placebo"]) and all((g > 0.03) == (short == "Four") for g in gaps["none"]), str(gaps))
    return out


def build(be):
    """run(), with its checks in a file of their own; a failed check is passed on, so that the build fails."""
    checks = []
    out = run(types.SimpleNamespace(f3=be.f3, ci3=be.ci3, check=lambda name, ok, detail="": checks.append((name, bool(ok), detail))))
    lines = ["# Checks of the goal-wording run (#516, #533)", "", "Written by `scripts/goal_wording.py`; not counted in `CHECKS.md`.", "",
             f"{sum(ok for _, ok, _ in checks)} of {len(checks)} checks passed.", "", "| Passed | Check | Detail |", "|---|---|---|"]
    lines += [f"| {'yes' if ok else '**NO**'} | {name} | {detail} |" for name, ok, detail in checks]
    (ROOT / "paper/preprint-1/derived/CHECKS-goal-wording.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for name, ok, detail in checks:
        if not ok:
            be.check(name, False, detail)
    return out
