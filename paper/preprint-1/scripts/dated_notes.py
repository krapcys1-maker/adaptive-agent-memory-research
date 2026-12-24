"""Two runs on notes that go out of date, with Qwen3-4B, for Appendix C: the first place visited and whole games (standard library).

Called by build_evidence.py. Input: data/lab/alfworld-dated-notes-217-qwen3-4b/ and data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/.
Each package's own check.py rebuilds its prompts, results and numbers.txt and stops on a difference; the build runs both, then
counts the shares used in the text once more with its own few lines and checks that they and the planned comparisons equal
the packages' READMEs. The checks are written to derived/CHECKS-dated-notes.md, apart from those of the other runs; a failed
one also goes to the build and fails it.
"""
import contextlib
import csv
import importlib.util
import io
import json
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FIRST, WHOLE = "data/lab/alfworld-dated-notes-217-qwen3-4b", "data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b"
VERSIONS = {"none": "none", "undated_mixed": "undated", "dated_mixed": "dated", "current_only": "current"}


def input_files():
    return [f"{FIRST}/{f}" for f in ("README.md", "check.py", "games.jsonl", "notes.jsonl", "numbers.txt", "per_play.csv")] + \
           [f"{WHOLE}/{f}" for f in ("README.md", "check.py", "numbers.txt", "records.jsonl")]


def module(package, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / package / "check.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def run(be):
    out = {}
    first, whole = module(FIRST, "aamr_dated_first_check"), module(WHOLE, "aamr_dated_whole_check")
    for m, package in ((first, FIRST), (whole, WHOLE)):
        try:
            with contextlib.redirect_stdout(io.StringIO()):
                m.main()
            ran = True
        except SystemExit:
            ran = False
        be.check(f"dated notes: check.py of {package.split('/')[-1]} rebuilds its results", ran, "check.py")
    text = {p: " ".join((ROOT / p / "README.md").read_text(encoding="utf-8").replace("\u2212", "-").split()) for p in (FIRST, WHOLE)}

    with open(ROOT / FIRST / "per_play.csv", encoding="utf-8", newline="") as f:
        plays = [r for r in csv.DictReader(f) if "look_at_obj" not in r["task"] and r["moves"] == "4"]
    rows = [json.loads(x) for x in (ROOT / WHOLE / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    out["Dated/n"], out["Dated/plays"] = str(len({r["task"] for r in rows})), f"{len(rows):,}".replace(",", "{,}")
    hit = {}
    for v in ("undated_mixed", "dated_mixed", "current_only"):
        cell = [r for r in plays if r["version"] == v]
        hit[v] = 100 * sum(r["result"] == "current" for r in cell) / len(cell)
        out[f"Dated/first/{VERSIONS[v]}"] = f"{hit[v]:.1f}"
    be.check("dated notes: shares of the first place visited, counted from per_play.csv, equal the README",
             len(plays) == 7 * 180 and f"in {hit['undated_mixed']:.1f}% of the games" in text[FIRST] and f"it did in {hit['dated_mixed']:.1f}%" in text[FIRST]
             and f"gave {hit['current_only']:.1f}%" in text[FIRST], "; ".join(f"{k} {v:.1f}" for k, v in hit.items()))
    won = {}
    for v, s in VERSIONS.items():
        cell = [r for r in rows if r["version"] == v]
        won[v] = 100 * sum(r["won"] for r in cell) / len(cell)
        out[f"Dated/won/{s}"] = f"{won[v]:.1f}"
    be.check("dated notes: shares of plays won, counted from records.jsonl, equal the README",
             all(f"| {won[v]:.1f}% |" in text[WHOLE] for v in VERSIONS) and len(rows) == 1440, "; ".join(f"{k} {v:.1f}" for k, v in won.items()))

    _, notes, all_plays = first.load()
    pairs = first.numbers(notes, all_plays, False)[2]
    _, notes, records = whole.load()
    planned = whole.numbers(notes, records)[1]
    said = []
    for key, d, package in (("first", pairs[4, first.PAIRS[0][0]], FIRST), ("won", planned[whole.PLANNED[0][0]], WHOLE), ("only", planned[whole.PLANNED[1][0]], WHOLE)):
        out[f"Dated/{key}/diff"], out[f"Dated/{key}/ci"] = be.f3(d[0] / 100), be.ci3([d[1] / 100, d[2] / 100])
        said.append(f"{d[0]:+.1f}{'**' if key != 'only' else ''} [{d[1]:.1f}, {d[2]:.1f}]" in text[package])
    be.check("dated notes: the planned comparisons used in the text equal the READMEs", all(said), str(said))
    a, b = planned[whole.PLANNED[0][0]], planned[whole.PLANNED[1][0]]
    be.check("dated notes: readings of the plan (a difference; about the same)", a[1] > 0 and -10 <= b[1] < 0 < b[2] <= 10, "")
    return out


def build(be):
    """run(), with its checks in a file of their own; a failed check is passed on, so that the build fails."""
    checks = []
    out = run(types.SimpleNamespace(f3=be.f3, ci3=be.ci3, check=lambda name, ok, detail="": checks.append((name, bool(ok), detail))))
    lines = ["# Checks of the two runs on dated notes", "", "Written by `scripts/dated_notes.py`; not counted in `CHECKS.md`.", "",
             f"{sum(ok for _, ok, _ in checks)} of {len(checks)} checks passed.", "", "| Passed | Check | Detail |", "|---|---|---|"]
    lines += [f"| {'yes' if ok else '**NO**'} | {name} | {detail} |" for name, ok, detail in checks]
    (ROOT / "paper/preprint-1/derived/CHECKS-dated-notes.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for name, ok, detail in checks:
        if not ok:
            be.check(name, False, detail)
    return out
