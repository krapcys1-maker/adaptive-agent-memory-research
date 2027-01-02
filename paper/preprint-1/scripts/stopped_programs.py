"""Programs of this line that the laboratory registered and stopped before any game had a recorded outcome.

Input: data/stopped_programs.csv, copied by hand from the laboratory's private program record (see data/README.md).
"""
import csv
import os

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = "paper/preprint-1/data/stopped_programs.csv"
STAGES = ("instrument review", "plan review", "coordinator")


def input_files():
    return [FILE]


def load():
    with open(os.path.join(HERE, "..", "data", "stopped_programs.csv"), encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def run(be, progs):
    rows = load()
    names = [r["program"] for r in rows]
    published = {p["program"] for p in progs}
    followed = {r["program"]: r["followed_by"] for r in rows}

    def end(name):
        seen = set()
        while name in followed and name not in seen:
            seen.add(name)
            name = followed[name]
        return name
    be.check("stopped programs: listed once each, with a known stage", len(set(names)) == len(names)
             and all(r["stage"] in STAGES for r in rows), f"{len(rows)} programs")
    be.check("stopped programs: none of them has a public package",
             not [n for n in names if n in published
                  or os.path.exists(os.path.join(be.REPO, "data", "lab", "autolab-" + n.lower()))], f"{len(rows)} programs")
    be.check("stopped programs: every chain of follow-ups ends in a program of this report",
             all(end(n) in published for n in names), ", ".join(sorted({end(n) for n in names})))
    out = {"stopped/n": str(len(rows))}
    for s in STAGES:
        out["stopped/" + s.split()[0]] = str(sum(r["stage"] == s for r in rows))
    return out


def table(be):
    lines = [be.HEADER, r"\begin{tabular}{@{}lll>{\raggedright\arraybackslash}p{0.47\textwidth}l@{}}", r"\toprule",
             r"Program & Stopped & Stopped at & Reason & Followed by \\", r"\midrule"]
    for r in load():
        lines.append(" & ".join(be.tex_escape(x) for x in (be.short_name(r["program"]), r["stopped_utc"][:10], r["stage"],
                                                           r["reason"], be.short_name(r["followed_by"]))) + r" \\")
    return "\n".join(lines + [r"\bottomrule", r"\end{tabular}", ""])
