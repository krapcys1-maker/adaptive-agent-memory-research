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
CLAIMS = ["wording", "more-none", "rt-none", "rt-placebo", "more-placebo"]  # the order of the plan
DESCRIBED = {"named-rt-none": "retrieved_task - none, named action",
             "named-rt-placebo": "retrieved_task - placebo, named action",
             "card-wording": "named - adjective, type_rule",
             "named-rt-card": "retrieved_task - type_rule, named action",
             "adj-rt-card": "retrieved_task - type_rule, adjective",
             "named-placebo-none": "placebo - none, named action",
             "adj-placebo-none": "placebo - none, adjective"}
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
        be.check(f"goal-wording, {name}: shares of wins and of unprepared objects counted from per_episode.csv equal the report", same, "; ".join(detail))

        said = []
        for key, c in zip(CLAIMS, rep["claims"]):
            out[f"Word{short}/{key}/diff"], out[f"Word{short}/{key}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
            said.append([100 * c["diff"], 100 * c["ci"][0], 100 * c["ci"][1]])
        column = 1 if short == "Four" else 2
        table = [re.findall(r"-?\d+\.\d+", line.split("|")[1 + column].replace("\u2212", "-"))
                 for line in raw.splitlines() if re.match(r"\| (1|2|3|4a|4b)\. ", line)]
        be.check(f"goal-wording, {name}: all five planned claims (97.5%) are confirmed and equal the README",
                 len(rep["claims"]) == 5 and all(c["verdict"] == "confirmed" and c["ci"][0] > 0 for c in rep["claims"])
                 and len(table) == 5 and "Intervals are 97.5%" in readme
                 # the README rounds the full value, the report keeps four digits: 0.06 of a point covers both roundings
                 and all(len(t) == 3 and all(abs(float(a) - b) <= 0.06 for a, b in zip(t, s)) for t, s in zip(table, said)),
                 "; ".join(f"{a:+.1f} [{b:.1f}, {c:.1f}]" for a, b, c in said))
        by_what = {d["what"]: d for d in rep["described"] if d["steps"] == 50}
        for key, what in DESCRIBED.items():
            out[f"Word{short}/{key}/diff"], out[f"Word{short}/{key}/ci"] = be.f3(by_what[what]["diff"]), be.ci3(by_what[what]["ci"])
        for kind, mark in KINDS.items():
            c = next(x for x in rep["checks"] if x["check"].startswith("1. ") and mark in x["check"])
            out[f"Word/n/{kind}"] = str(c["n"])
            out[f"Word{short}/{kind}/diff"], out[f"Word{short}/{kind}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        u = {k: v["untagged_not_truncated_per_step"] for k, v in rep["process"].items()}
        gaps = {b: max(abs(u[f"{w}, retrieved_task"] - u[f"{w}, {b}"]) for w in WORDINGS) for b in ("none", "placebo")}
        be.check(f"goal-wording, {name}: answers without a tag, walkthroughs against placebo within 0.03 per step; "
                 "against no memory " + ("outside" if short == "Four" else "within"),
                 gaps["placebo"] <= 0.03 and (gaps["none"] > 0.03) == (short == "Four"), str(gaps))
    heat = [json.loads((ROOT / PKG / f).read_text(encoding="utf-8")) for f, _ in MODELS.values()]
    be.check("goal-wording: for heating alone the effect of the wording is not shown on either model",
             all(next(x for x in r["checks"] if x["check"].startswith("1. ") and "heating (" in x["check"])["ci"][0] < 0 for r in heat), "")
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
