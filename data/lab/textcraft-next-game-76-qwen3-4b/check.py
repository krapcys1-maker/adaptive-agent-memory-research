"""Check the data of this folder and recompute every number of the README. Standard library only, about 20 seconds:

    python -B data/lab/textcraft-next-game-76-qwen3-4b/check.py            # compare with numbers.txt
    python -B data/lab/textcraft-next-game-76-qwen3-4b/check.py --write    # write numbers.txt"""
import collections
import csv
import gzip
import hashlib
import json
import math
import random
import re
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
PLAN = HERE.parents[2] / "tools/textcraft_syntax/NEXT_GAME_PLAN.md"
FROZEN = "bab377d9ee6880d4"
VERSIONS = {"brak": "none", "obojetna": "neutral", "regula": "rule", "prawdziwa": "true cause", "falszywa": "false cause"}
MAIN = ("prawdziwa", "obojetna", "won")
SECOND = (("prawdziwa", "regula", "won"), ("prawdziwa", "falszywa", "won"), ("prawdziwa", "regula", "wrong"), ("prawdziwa", "falszywa", "wrong"))
THIRD = (("regula", "obojetna", "won"), ("falszywa", "obojetna", "won"))
DESCRIBED = tuple((v, "brak", "won") for v in list(VERSIONS)[1:])
SHORT_TASKS = (6, 7, 13, 17, 39, 60, 64, 68)  # numbered in the plan before the first game
DRAWS = 20000


def need(condition, message):
    """An assert that python -O does not switch off."""
    if not condition:
        raise ValueError(message)


def lines(name):
    raw = (HERE / name).read_bytes()
    return [json.loads(x) for x in (gzip.decompress(raw) if name.endswith(".gz") else raw).decode("utf-8").splitlines()]


def load():
    with (HERE / "starts.csv").open(encoding="utf-8", newline="") as f:
        starts = list(csv.DictReader(f))
    return {"games": lines("games.jsonl.gz"), "tasks": lines("frozen/zadania.jsonl"), "starts": starts}


def frozen_files():
    """The 19 files are the ones whose SHA-256 stands in the public plan, and the plan names the whole frozen list."""
    plan = PLAN.read_text(encoding="utf-8")
    listed = re.findall(r"^([0-9a-f]{64})  (\S+)$", plan, re.M)
    sums = (HERE / "frozen/SHA256SUMS.txt").read_bytes()
    need(len(listed) == 19 and hashlib.sha256(sums).hexdigest() in plan and hashlib.sha256(sums).hexdigest().startswith(FROZEN), "the plan does not list the frozen files")
    for digest, name in listed:
        need(hashlib.sha256((HERE / "frozen" / name).read_bytes()).hexdigest() == digest, f"{name} is not the frozen file")
        need(f"{digest}  {name}\n" in sums.decode(), f"{name} is not in the frozen list")


def check(d):
    """Is every game there once, does its outcome follow from its last reply, and do the notes hold what the plan says?"""
    tasks = [t["u"] for t in d["tasks"]]
    have = [(g["task"], g["version"], g["game"]) for g in d["games"]]
    need(len(set(tasks)) == 76 and len(have) == len(set(have)) and set(have) == {(t, v, n) for t in tasks for v in VERSIONS for n in (1, 2, 3)}, "the run is not complete")
    for g in d["games"]:
        steps, target = g["steps"], g["task"].split("/", 1)[1]
        got = re.compile(rf"Crafted \d+ minecraft:{re.escape(target)}$")
        need(g["run"] == FROZEN and 1 <= len(steps) <= 50, "a game of another run, or too long")
        need(g["won"] == bool(steps[-1]["accepted"] and got.match(steps[-1]["reply"])) and (g["won"] or len(steps) == 50), "the outcome does not follow from the last reply")
        need(not any(s["accepted"] and got.match(s["reply"]) for s in steps[:-1]), "a game went on after it was won")
        need(not any(s["wrong_amount"] and (s["accepted"] or not s["item"]) for s in steps), "an accepted command is counted as a wrong amount")
    for t in d["tasks"]:
        notes = t["notatki"]
        need(set(notes) == set(VERSIONS) - {"brak"} and len({tuple(n.split("\n")[:3]) for n in notes.values()}) == 1, "the notes differ in more than the last sentence")
        need(t["zrodlo"]["zle"] in notes["regula"] and t["zrodlo"]["dobre"] in notes["regula"], "a note holds other commands")
    left = collections.Counter(x["version"] for x in d["starts"])
    left.subtract(g["version"] for g in d["games"])
    need(min(left.values()) >= 0, "a game without a start")
    return {v: left[v] for v in VERSIONS}


def t_critical(df, p=.975):
    """The quantile of the t distribution, by bisection over a Simpson sum."""
    def density(x):
        return math.exp(math.lgamma((df + 1) / 2) - math.lgamma(df / 2)) / math.sqrt(df * math.pi) * (1 + x * x / df) ** (-(df + 1) / 2)

    def below(x, n=2000):
        h = x / n
        return .5 + h / 3 * (density(0) + density(x) + sum((4 if i % 2 else 2) * density(i * h) for i in range(1, n)))

    low, high = 0, 20
    for _ in range(60):
        middle = (low + high) / 2
        low, high = (middle, high) if below(middle) < p else (low, middle)
    return low


def compare(rows, a, b, what, group=None, without=()):
    """Mean difference per game, 95% t interval over tasks, p from random sign changes; and the interval that draws whole groups of tasks with one source item."""
    total = collections.Counter()
    for r in rows:
        total[r["task"], r["version"]] += r[what]
    # One whole number for a task: three games of one version minus three games of the other.
    x = {t: total[t, a] - total[t, b] for t in sorted({r["task"] for r in rows}) if t not in without}
    values, r = list(x.values()), random.Random(76)
    n, mean = len(values), statistics.fmean(values)
    half = statistics.stdev(values) / math.sqrt(n) * t_critical(n - 1)
    extreme = sum(abs(sum(v if r.random() < .5 else -v for v in values)) >= abs(sum(values)) - 1e-9 for _ in range(DRAWS))
    out = {"mean": mean / 3, "low": (mean - half) / 3, "high": (mean + half) / 3, "p": (extreme + 1) / (DRAWS + 1), "more": sum(v > 0 for v in values), "fewer": sum(v < 0 for v in values)}
    if group:
        whole = collections.defaultdict(list)
        for t, v in x.items():
            whole[group[t]].append(v)
        whole, drawn = list(whole.values()), []
        for _ in range(4000):
            q = [v for g in (r.choice(whole) for _ in whole) for v in g]
            drawn.append(sum(q) / len(q) / 3)
        drawn.sort()
        out["source low"], out["source high"] = drawn[100], drawn[3899]
    return out


def holm(p):
    order, out, top = sorted(range(len(p)), key=p.__getitem__), [0.0] * len(p), 0.0
    for j, i in enumerate(order):
        top = max(top, min(1, (len(p) - j) * p[i]))
        out[i] = top
    return out


def shown(x):
    """The rule of the plan for the second and third group."""
    return x["holm"] < .05 and (x["source low"] > 0 if x["mean"] > 0 else x["source high"] < 0)


def numbers(d, interrupted):
    rows = []
    for g in d["games"]:
        first, refused, again = {}, set(), 0
        for s in g["steps"]:
            if s["item"]:
                first.setdefault(s["item"], s["wrong_amount"])
            if s["wrong_amount"]:
                again += s["command"] in refused
                refused.add(s["command"])
        rows.append({"task": g["task"], "version": g["version"], "won": int(g["won"]), "wrong": sum(s["wrong_amount"] for s in g["steps"]), "exact names": sum(s["wrong_amount_exact_names"] for s in g["steps"]), "again": again, "tries": sum(bool(s["item"]) for s in g["steps"]),
                     "first": len(first), "first right": sum(not v for v in first.values()), "cut": sum(s["cut"] for s in g["steps"]), "steps": len(g["steps"]), "chinese": int(g["first_answer_has_chinese"])})
    out = {"level": {}, "interrupted": interrupted}
    for v in VERSIONS:
        x = [r for r in rows if r["version"] == v]
        out["level"][v] = {k: sum(r[k] for r in x) for k in ("won", "wrong", "exact names", "again", "tries", "first", "first right", "cut", "steps", "chinese")} | {"games": len(x), "no try": sum(not r["tries"] for r in x)}
    source = {t["u"]: t["zrodlo"]["rzecz"] for t in d["tasks"]}
    out["main"] = compare(rows, *MAIN, source)
    for name, group in (("second", SECOND), ("third", THIRD)):
        found = [compare(rows, *c, source) for c in group]
        for x, p in zip(found, holm([x["p"] for x in found])):
            x["holm"] = p
        out[name] = dict(zip(group, found))
    out["all seven"] = dict(zip((MAIN, *SECOND, *THIRD), holm([out["main"]["p"]] + [x["p"] for n in ("second", "third") for x in out[n].values()])))
    out["described"] = {c: compare(rows, *c) for c in DESCRIBED}
    out["without 8"] = compare(rows, *MAIN, without={d["tasks"][i - 1]["u"] for i in SHORT_TASKS})
    same = {t["u"] for t in d["tasks"] if t["zrodlo"]["zle"].split(" using ")[1] == t["zrodlo"]["dobre"].split(" using ")[1]}
    out["parts"] = {name: {v: (sum(r["won"] for r in rows if r["version"] == v and (r["task"] in same) == inside), sum(r["version"] == v and (r["task"] in same) == inside for r in rows)) for v in VERSIONS}
                    for name, inside in (("both commands use the same ingredients and amounts", True), ("other tasks", False))}
    return out


def text(n):
    def f(x, m):
        return (f"{x['mean'] * m:+.1f} [{x['low'] * m:.1f}, {x['high'] * m:.1f}], p {x['p']:.4f}" + (f", corrected {x['holm']:.4f}" if "holm" in x else "") + f"; {x['more']} tasks up, {x['fewer']} down"
                + (f"; drawing whole sources [{x['source low'] * m:.1f}, {x['source high'] * m:.1f}]" if "source low" in x else ""))

    def name(c):
        return f"{VERSIONS[c[0]]} - {VERSIONS[c[1]]}, " + ("games won, points" if c[2] == "won" else "wrong amounts per game")

    t = []
    for v, x in n["level"].items():
        t += [f"{VERSIONS[v]}: won {x['won']} of {x['games']} ({100 * x['won'] / x['games']:.1f}%); wrong amounts {x['wrong'] / x['games']:.1f} a game ({x['wrong']} of {x['tries']} commands with the right ingredients), {x['exact names'] / x['games']:.1f} counting exact names only",
              f"  exact repeats of a command already refused for its amounts: {x['again']} of {x['wrong']} ({100 * x['again'] / x['wrong']:.0f}%); right at the first try {x['first right']} of {x['first']}; games without a try {x['no try']}",
              f"  steps {x['steps'] / x['games']:.1f} a game; answers cut off {x['cut']} of {x['steps']} ({100 * x['cut'] / x['steps']:.1f}%); first answers with Chinese characters {x['chinese']}; games interrupted and played again {n['interrupted'][v]}"]
    t += ["", "main comparison", f"  {name(MAIN)}: {f(n['main'], 100)}"]
    for group, title in (("second", "second group"), ("third", "third group")):
        t += ["", title] + [f"  {name(c)}: {f(x, 100 if c[2] == 'won' else 1)} -> {'shown' if shown(x) else 'not shown'}" for c, x in n[group].items()]
    t += ["", "p values corrected over all seven comparisons (not in the plan)"] + [f"  {name(c)}: {p:.4f}" for c, p in n["all seven"].items()]
    t += ["", "described only"] + [f"  {name(c)}: {f(x, 100)}" for c, x in n["described"].items()] + [f"  {name(MAIN)}, without 8 tasks: {f(n['without 8'], 100)}"]
    t += [f"  {part}: " + ", ".join(f"{VERSIONS[v]} {a} of {b}" for v, (a, b) in x.items()) for part, x in n["parts"].items()]
    return "\n".join(t) + "\n"


def main():
    frozen_files()
    d = load()
    made, target = text(numbers(d, check(d))), HERE / "numbers.txt"
    if "--write" in sys.argv:
        target.write_bytes(made.encode("utf-8"))
    need(made == target.read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("OK: 1,140 games, 19 frozen files, all numbers")


if __name__ == "__main__":
    main()
