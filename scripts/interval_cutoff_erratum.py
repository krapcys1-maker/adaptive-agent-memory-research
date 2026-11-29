#!/usr/bin/env python3
"""Erratum: the "95% interval" columns of the ALFWORLD-LADDER-R4-V5B and -V6 packages (issue #231).

The published results tables label their intervals "95% interval", but the bounds are mean +/- z * SE with the
sequential cutoff of the look the measurement stopped at (V5B z = 2.7777, V6 z = 2.4166), not z = 1.96. This script
recomputes every comparison of both packages from the published ``per_unit.csv`` and writes, per package, an erratum page
that states the cutoff used for each interval row, the interval at 1.96 next to it, and a sensitivity check with the
standard error grouped by ALFWorld floor plan. The verdicts are not recomputed or changed: the registered rule used the
sequential cutoffs, as intended.

Standard library only. It reads the frozen package files and never writes into the package folders (their bytes are
pinned by ``PUBLISHED_FILES.json``).

Statistics (the lab's own, as in ``scripts/verify_autolab_packages.py``):

* per game ``d = solved(arm) - solved(other)``; ``SE = sqrt(mean((d - mean d)^2) / n)`` (paired Wald, variance divided
  by n; ``SE = 1/n`` when the variance is 0); interval ``mean d +/- z * SE``;
* grouped by floor plan: ``SE_fp = sqrt(G / (G - 1) * sum_g (sum_{u in g} (d_u - mean d))^2) / n`` over G floor plans
  (cluster-robust with the small-sample factor, the formula of the audit's script);
* floor plan = the last ``-<n>`` token of the scene folder in the unit id
  (``<hash>~train/<task>-<object>-<movable receptacle>-<receptacle>-<n>/trial_...``, ALFRED's scene number,
  ``FloorPlan<n>``). The script refuses a unit id that does not have exactly this shape.

Usage::

    python scripts/interval_cutoff_erratum.py            # print both pages
    python scripts/interval_cutoff_erratum.py --write    # (re)write the erratum pages
    python scripts/interval_cutoff_erratum.py --check    # exit 1 if a page differs from what the data give
"""

from __future__ import annotations

import argparse
import csv
import json
import math
import re
import sys
from collections import defaultdict
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
ERRATA = ROOT / "docs" / "11-research-laboratory" / "errata"
DATE = "2026-11-30"
PACKAGES = {
    "ALFWORLD-LADDER-R4-V5B": "autolab-alfworld-ladder-r4-v5b",
    "ALFWORLD-LADDER-R4-V6": "autolab-alfworld-ladder-r4-v6",
}
Z95 = 1.96
UNIT = re.compile(r"^[0-9a-f]+~(?:train|valid_seen|valid_unseen)/"
                  r"[a-z_]+-[A-Za-z]+-[A-Za-z]+-[A-Za-z]+-(\d+)/trial_T\d{8}_\d{6}_\d{6}$")
MINUS = "−"
ISSUE = "https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231"
AUDIT = ISSUE + "#issuecomment-7260225054"
REPLY = ISSUE + "#issuecomment-7261541301"
# bootstrap of the lab's process balance (experiment.process_balance; scripts/verify_autolab_packages.py LAB_BOOT_*)
BOOT = "bootstrap percentile interval (2.5th and 97.5th of 2000 resamples of games, seed 20261116)"


def errata_name(program: str) -> str:
    return "%s-%s-interval-cutoff.md" % (DATE, program.lower())


def fmt(x: float) -> str:
    s = "%+.3f" % x
    return "+0.000" if s == "-0.000" else s


def show(ci) -> str:
    return "[%s, %s]" % (fmt(ci[0]), fmt(ci[1]))


def excludes0(ci) -> bool:
    return ci[0] > 0 or ci[1] < 0


def yes(flag: bool) -> str:
    return "yes" if flag else "no"


def floor_plan(unit: str) -> str:
    m = UNIT.match(unit)
    if not m:
        raise SystemExit("unit id without the ALFWorld scene shape: %r" % unit)
    return m.group(1)


def load(folder: Path):
    result, protocols = None, []
    with (folder / "knowledge.jsonl").open(encoding="utf-8") as src:
        for line in src:
            rec = json.loads(line)
            if rec.get("kind") == "result":
                if result is not None:
                    raise SystemExit("%s: more than one result record" % folder.name)
                result = rec
            elif rec.get("kind") == "protocol":
                protocols.append(rec["payload"])
    if result is None or not protocols:
        raise SystemExit("%s: no result or protocol record" % folder.name)
    seed = int(result["payload"]["seed"])
    games: dict = defaultdict(dict)
    with (folder / "per_unit.csv").open(encoding="utf-8-sig", newline="") as src:
        for row in csv.DictReader(src):
            if int(row["seed"]) != seed:
                continue
            if row["arm"] in games[row["unit"]]:
                raise SystemExit("%s: duplicate record %s %s" % (folder.name, row["unit"], row["arm"]))
            games[row["unit"]][row["arm"]] = int(row["solved"])
    return result, protocols, dict(games)


def readme_tables(folder: Path):
    """The results-table rows {comparison: interval text} and the process-criteria rows of the package README."""
    results, process, findings = {}, [], []
    section = None
    for line in (folder / "README.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("| comparison | difference | 95% interval |"):
            section = "results"
            continue
        if line.startswith("| arm | counter | kind | tolerance | difference | 95% interval |"):
            section = "process"
            continue
        if line.startswith("| arm | hypothesis | cycle | state | verdict |"):
            section = "findings"
            continue
        if not line.startswith("|"):
            section = None
            continue
        cells = [c.strip() for c in line.strip().strip("|").split("|")]
        if set(cells[0]) <= {"-"}:
            continue
        if section == "results":
            results[cells[0]] = {"diff": cells[1], "ci": cells[2], "state": cells[4]}
        elif section == "process":
            process.append({"arm": cells[0], "counter": cells[1], "kind": cells[2], "diff": cells[4], "ci": cells[5],
                            "state": cells[6]})
        elif section == "findings":
            findings.append({"arm": cells[0], "hypothesis": cells[1], "state": cells[3], "verdict": cells[4],
                             "diff": cells[6], "ci": cells[7]})
    return results, process, findings


def caveat_intervals(folder: Path):
    """(bullet text, [interval texts]) for each bullet of the README Caveats section that quotes an interval."""
    out, inside = [], False
    for line in (folder / "README.md").read_text(encoding="utf-8").splitlines():
        if line.startswith("## "):
            inside = line.strip() == "## Caveats"
            continue
        if inside and line.startswith("- "):
            cis = re.findall(r"\[[+-]\d\.\d{3}, [+-]\d\.\d{3}\]", line)
            if cis:
                out.append((line, cis))
    return out


def contrast(games: dict, a: str, b: str, z: float) -> dict:
    units = sorted(games)
    d = {u: games[u][a] - games[u][b] for u in units}
    n = len(d)
    gains = sum(v == 1 for v in d.values())
    losses = sum(v == -1 for v in d.values())
    m = (gains - losses) / n
    var = max(((gains + losses) / n - m * m) / n, 0.0)
    se = math.sqrt(var) if var > 0 else 1.0 / n
    groups: dict = defaultdict(float)
    for u, v in d.items():
        groups[floor_plan(u)] += v - m
    g = len(groups)
    se_fp = math.sqrt(g / (g - 1) * sum(x * x for x in groups.values())) / n
    return {"n": n, "gains": gains, "losses": losses, "diff": m, "se": se, "se_fp": se_fp, "G": g,
            "ci_z": (m - z * se, m + z * se), "ci_95": (m - Z95 * se, m + Z95 * se),
            "ci_fp_z": (m - z * se_fp, m + z * se_fp), "ci_fp_95": (m - Z95 * se_fp, m + Z95 * se_fp)}


def analyse(program: str) -> dict:
    folder = ROOT / "data" / "lab" / PACKAGES[program]
    result, protocols, games = load(folder)
    p = result["payload"]
    z = float(p["z"])
    zs = [list((pr.get("sequential") or {}).get("z") or []) for pr in protocols]
    sesoi = {float(pr["sesoi"]) for pr in protocols}
    if len(sesoi) != 1 or any(s != zs[0] for s in zs):
        raise SystemExit("%s: protocol records disagree on sesoi or sequential z" % program)
    if not p.get("z_sequential") or z not in zs[0]:
        raise SystemExit("%s: result z %s is not one of the sequential cutoffs %s" % (program, z, zs[0]))
    look = zs[0].index(z) + 1
    if z <= Z95:
        raise SystemExit("%s: z %s is not above 1.96; the page's wording assumes it is" % (program, z))
    if len(games) != int(p["n_units"]):
        raise SystemExit("%s: %d games in per_unit.csv, result says %s" % (program, len(games), p["n_units"]))
    placebo = "placebo"
    readme, process, findings = readme_tables(folder)
    rows = []
    for kind, block in (("primary", p["primary"]), ("secondary", p["secondary"])):
        for key in sorted(block):
            a, b = (key, placebo) if kind == "primary" else key.split("-", 1)
            c = contrast(games, a, b, z)
            pub = block[key]
            if (c["n"], c["gains"], c["losses"]) != (pub["n"], pub["gains"], pub["losses"]):
                raise SystemExit("%s %s: counts differ from the result record" % (program, key))
            if any(abs(x - y) > 5e-6 for x, y in zip(c["ci_z"], pub["ci"])):
                raise SystemExit("%s %s: interval at z %s %s does not reproduce the result record %s"
                                 % (program, key, z, c["ci_z"], pub["ci"]))
            label = "%s %s %s (primary)" % (a, MINUS, b) if kind == "primary" else key
            if label not in readme or readme[label]["ci"] != show(c["ci_z"]) or readme[label]["state"] != pub["state"]:
                raise SystemExit("%s %s: README row %s does not match the recomputation %s"
                                 % (program, key, readme.get(label), show(c["ci_z"])))
            rows.append(dict(c, kind=kind, name="`%s` %s `%s`" % (a, MINUS, b), arm=a, state=pub["state"]))
    if len(rows) != len(readme):
        raise SystemExit("%s: README results table has %d rows, recomputed %d" % (program, len(readme), len(rows)))
    for f in findings:
        prim = [r for r in rows if r["kind"] == "primary" and r["arm"] == f["arm"]]
        if len(prim) != 1 or f["ci"] != show(prim[0]["ci_z"]):
            raise SystemExit("%s: findings row %s does not repeat a primary interval" % (program, f))
    for bullet in caveat_intervals(folder):
        text, cis = bullet
        if re.search(r"first chunk|early check", text, flags=re.I):
            continue
        known = {pr["ci"] for pr in process}
        if any(ci not in known for ci in cis):
            raise SystemExit("%s: caveat interval %s is neither an early-check figure nor a process-criteria row"
                             % (program, cis))
    fps = {floor_plan(u) for u in games}
    return {"program": program, "folder": PACKAGES[program], "z": z, "look": look, "looks": len(zs[0]), "zs": zs[0],
            "sesoi": sesoi.pop(), "rows": rows, "process": process, "findings": findings, "n": len(games),
            "floor_plans": len(fps), "result_id": result["id"], "seed": int(p["seed"]),
            "coverage": 2 * NormalDist().cdf(z) - 1}


def page(a: dict) -> str:
    z = "%.4f" % a["z"]
    pct = "%.2f%%" % (100 * a["coverage"])
    folder = "data/lab/%s" % a["folder"]
    changed_fp = [r for r in a["rows"] if excludes0(r["ci_z"]) != excludes0(r["ci_fp_z"])]
    changed_95 = [r for r in a["rows"] if excludes0(r["ci_z"]) != excludes0(r["ci_95"])]
    ratios = [r["se_fp"] / r["se"] for r in a["rows"]]
    out = [
        "# Erratum: the \"95%% interval\" column of %s uses the sequential cutoff z = %s" % (a["program"], z),
        "",
        "Added %s. Package: `%s/` (published bytes unchanged; they are pinned by `PUBLISHED_FILES.json` and recomputed by "
        "`scripts/verify_autolab_packages.py`). This corrects a label, not a number or a verdict. Reported in the "
        "[external audit on issue #231](%s); our [reply](%s) committed to this erratum and to the floor-plan check below."
        % (DATE, folder, AUDIT, REPLY),
        "",
        "Every number on this page is computed by `scripts/interval_cutoff_erratum.py` from the package's `per_unit.csv` "
        "(seed %s, %d games) and checked there against the result record `%s` in `knowledge.jsonl` and against the "
        "package README; `tests/test_interval_cutoff_erratum.py` regenerates this page and fails if it differs. "
        "The computation was written by a Claude model, the same family as the auditor: an internal recomputation, "
        "not an independent review." % (a["seed"], a["n"], a["result_id"]),
        "",
        "## What is wrong",
        "",
        "The results table of the package README (and the findings table, and the rows copied into the repository "
        "README) heads its intervals \"95%% interval\". They are `difference ± z · SE` (paired Wald, the lab's "
        "`paired_ci`) with **z = %s**, the cutoff of look %d of %d of the pre-registered sequential rule "
        "(cutoffs %s), at which the measurement stopped. Taken one at a time, under the normal approximation and "
        "ignoring the interim looks, z = %s corresponds to %s two-sided coverage, so the label understates their width."
        % (z, a["look"], a["looks"], ", ".join("%.4f" % x for x in a["zs"]), z, pct),
        "",
        "The registered decisions were meant to use the sequential cutoff, and they did: no state, verdict or direction "
        "status changes. The 1.96 intervals below are given only so that the numbers can be read in the usual way; "
        "they are not a re-analysis and do not carry a state.",
        "",
        "## Every interval row of the package README",
        "",
        "Results table (each row recomputed; the published interval reproduces exactly at the stated cutoff):",
        "",
        "| comparison | n | gains / losses | difference | published interval | cutoff used | interval at z = 1.96 "
        "| published state | excludes 0 at z = %s | excludes 0 at 1.96 |" % z,
        "|---|---:|---:|---:|---|---|---|---|---|---|",
    ]
    for r in a["rows"]:
        out.append("| %s%s | %d | %d / %d | %s | %s | z = %s (sequential, look %d) | %s | %s | %s | %s |" % (
            r["name"], " (primary)" if r["kind"] == "primary" else "", r["n"], r["gains"], r["losses"], fmt(r["diff"]),
            show(r["ci_z"]), z, a["look"], show(r["ci_95"]), r["state"], yes(excludes0(r["ci_z"])),
            yes(excludes0(r["ci_95"]))))
    out += [""]
    if changed_95:
        out.append("At z = 1.96 the interval would exclude 0, while the published one includes it, for: %s. This does "
                   "not change their published state." % ", ".join(r["name"] for r in changed_95))
    else:
        out.append("No comparison changes whether its interval includes 0 between z = %s and 1.96." % z)
    near = [r for r in a["rows"] if excludes0(r["ci_z"]) and min(abs(r["ci_z"][0]), abs(r["ci_z"][1])) < 0.0005]
    for r in near:
        out.append("")
        out.append("%s: the published bound prints as %s but is %+.6f, so the interval excludes 0 by less than the "
                   "printed precision." % (r["name"], fmt(r["ci_z"][0] if r["ci_z"][0] > 0 else r["ci_z"][1]),
                                           r["ci_z"][0] if r["ci_z"][0] > 0 else r["ci_z"][1]))
    out += [
        "",
        "Findings table: every row repeats the interval of a primary comparison above, at the same cutoff z = %s:" % z,
        "",
        "| arm | hypothesis | interval | cutoff used | same as |",
        "|---|---|---|---|---|",
    ]
    for f in a["findings"]:
        out.append("| %s | %s | %s | z = %s (sequential, look %d) | `%s` %s `placebo` |"
                   % (f["arm"], f["hypothesis"], f["ci"], z, a["look"], f["arm"], MINUS))
    out += [
        "",
        "Process criteria table (arm %s placebo, per step): these intervals are not z-based. They are the lab's %s, so "
        "they are 95%% intervals and their label is correct. `scripts/verify_autolab_packages.py` recomputes them; this "
        "page does not repeat that." % (MINUS, BOOT),
        "",
        "| arm | counter | difference | published interval | method |",
        "|---|---|---:|---|---|",
    ]
    for pr in a["process"]:
        out.append("| %s | %s | %s | %s | bootstrap 95%% (percentile) |" % (pr["arm"], pr["counter"], pr["diff"], pr["ci"]))
    out += [
        "",
        "Intervals quoted in the Caveats section are of the same bootstrap kind: the \"Early check after the first chunk\" "
        "figure comes from the same process-balance procedure applied to the first chunk of records (per_unit.csv does "
        "not record the chunks, so it is not recomputed here), and a \"Measurement problem: process\" figure, where "
        "present, repeats a row of the process criteria table.",
        "",
        "## Sensitivity: standard error grouped by floor plan",
        "",
        "Games that share an ALFWorld floor plan (the same room) may not be independent. As a sensitivity check chosen "
        "after the results were seen, the standard error is recomputed with the games grouped by floor plan "
        "(cluster-robust, factor G/(G%s1)); the difference is unchanged. Floor plan = the last `-<n>` token of the scene "
        "folder in the unit id, e.g. `...~train/look_at_obj_in_light-CD-None-DeskLamp-305/trial_...` is floor plan 305 "
        "(ALFRED's scene number, `FloorPlan305`). Checked against the unit ids: all %d ids have the five-field scene "
        "shape `<task>-<object>-<movable receptacle>-<receptacle>-<n>`, so the token is unambiguous; there are %d floor "
        "plans." % (MINUS, a["n"], a["floor_plans"]),
        "",
        "| comparison | SE | SE by floor plan | ratio | interval at z = %s, by floor plan | excludes 0 (published) "
        "| excludes 0 (by floor plan) | interval at 1.96, by floor plan |" % z,
        "|---|---:|---:|---:|---|---|---|---|",
    ]
    for r in a["rows"]:
        out.append("| %s | %.4f | %.4f | %.2f | %s | %s | %s | %s |" % (
            r["name"], r["se"], r["se_fp"], r["se_fp"] / r["se"], show(r["ci_fp_z"]), yes(excludes0(r["ci_z"])),
            yes(excludes0(r["ci_fp_z"])), show(r["ci_fp_95"])))
    out += ["", "Grouping multiplies the standard error by %.2f to %.2f." % (min(ratios), max(ratios)), ""]
    if changed_fp:
        out.append("At the published cutoff, grouping by floor plan changes whether the interval includes 0 for: %s. "
                   "Their published state stays as registered (the registered analysis treats games as independent); "
                   "we read them as sensitive to this grouping, not as wrong. None of them is a primary comparison."
                   % ", ".join("%s (%s %s %s)" % (r["name"], show(r["ci_z"]), "→", show(r["ci_fp_z"]))
                               for r in changed_fp)
                   if all(r["kind"] != "primary" for r in changed_fp) else
                   "At the published cutoff, grouping by floor plan changes whether the interval includes 0 for: %s."
                   % ", ".join(r["name"] for r in changed_fp))
    else:
        out.append("At the published cutoff, no comparison changes whether its interval includes 0 when the standard "
                   "error is grouped by floor plan.")
    out.append("")
    prim_fp = [r for r in a["rows"] if r["kind"] == "primary"]
    out.append("The primary comparisons: %s." % "; ".join(
        "%s %s by floor plan (%s 0)" % (r["name"], show(r["ci_fp_z"]), "excludes" if excludes0(r["ci_fp_z"]) else "includes")
        for r in prim_fp))
    out += [
        "",
        "## What does not change",
        "",
        "The package files, its results, findings and their verdicts, the code audit verdict and the direction status. "
        "New packages should name the cutoff in the column header instead of \"95% interval\"; the README generator "
        "lives in the lab's private coordinator code, not in this repository, so that change is made there.",
        "",
        "Reproduce: `python scripts/interval_cutoff_erratum.py` (standard library only).",
        "",
    ]
    return "\n".join(out)


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--write", action="store_true", help="write the erratum pages")
    g.add_argument("--check", action="store_true", help="exit 1 if a page differs from the recomputation")
    args = ap.parse_args(argv)
    bad = 0
    for program in PACKAGES:
        text = page(analyse(program))
        path = ERRATA / errata_name(program)
        if args.write:
            path.write_text(text, encoding="utf-8", newline="\n")
            print("wrote", path.relative_to(ROOT).as_posix())
        elif args.check:
            same = path.exists() and path.read_text(encoding="utf-8") == text
            print("%s %s" % ("ok  " if same else "DIFF", path.relative_to(ROOT).as_posix()))
            bad += not same
        else:
            sys.stdout.buffer.write(text.encode("utf-8") + b"\n")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
