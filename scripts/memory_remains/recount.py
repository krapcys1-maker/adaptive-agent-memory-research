"""Arithmetic of the two published short-context comparisons. Standard Python 3.10+."""
import csv
from collections import Counter
import hashlib
from pathlib import Path
from statistics import median
import paired

D = Path(__file__).resolve().parent / "observations"
PINS = {
    "room-120": "8161f1de54e8919e798b326fb81dfcb5b5e9cd178e6b05c6df2b9e8568c0dc56",
    "day-target": "1c170933e4c5a0d2bd80b7cfa8ee3267ab0baab8b952c9076836807b12802502",
    "published-room-120": "61df67ad37eed5ce7759a6b2ce3da0bf7eb80e82118905109e9a96f6c1fba662",
    "published-day-target": "2f1b716e463d5fe5baa791852b7c3fc9a85299a70d420a5e3bad7a43a75f4476",
    "clarification-day-target": "3f53d6d502c87f3e534a855ad76c390d25c3f792cb19c50ef6257f6d546a0f03",
}


def pinned(key):
    p = D / (key + ".csv")
    if hashlib.sha256(p.read_bytes()).hexdigest() != PINS[key]:
        raise ValueError(f"{key} changed. Check the commit and preserve the original line endings.")
    return p


def read(key):
    with pinned(key).open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def show_old(label, ids, old):
    m = Counter((int(old[q]["H"]), int(old[q]["D"])) for q in ids)
    b, w, l, n = [m[z] for z in [(1, 1), (1, 0), (0, 1), (0, 0)]]
    assert b + w + l + n == len(ids)
    print("Archive", label, len(ids), "H", b+w, "hybrid", b+l, "both", b,
          "H only", w, "hybrid only", l, "neither", n, "net", w-l)


def frozen_scores(by, ids, legs):
    first = paired.pair(ids, by, "first", legs)
    joint = paired.pair(ids, by, "joint", legs)
    stress = paired.pair(ids, by, "stress", legs)
    return first, joint, stress


def net(row):
    return f"[{row['low']:+d},{row['high']:+d}]"


def line(group, by, ids, legs, other=None):
    f, j, s = frozen_scores(by, ids, legs)
    parts = [group, "/".join(legs), f["n"] - f["unknown"], f["both"],
             f["wins"], f["losses"], f["neither"], f["wins"] - f["losses"],
             net(j), j["worst_losses"], net(s)]
    if other is not None:
        parts.append(net(paired.pair(ids, other, "joint", legs)))
    print(*parts)
    return j


def clarified(data):
    changes = read("clarification-day-target")
    c = {(r["q"], r["slot"]): r["clarification"] for r in changes}
    assert len(c) == len(changes) == 285 and len({q for q, s in c}) == 16
    assert all(v in "+-" and len(v) == 1 for v in c.values())
    assert not ({"28", "71"} & {q for q, s in c})
    out = {}
    seen = set()
    for k, r in data.items():
        key = r["q"], r["slot"]
        if key in c:
            assert r["second"] == "?"
            seen.add(key)
            out[k] = dict(r, second=c[key])
        else:
            out[k] = r
    assert seen == set(c)
    return out


def checks(data, distinct, qcount):
    known = sum(r["first"] == r["second"] != "?" for r in data.values())
    slots = {(r["q"], r["slot"]): r["first"] + r["second"] for r in data.values()}
    assert len(slots) == distinct
    unique = sum(s in ("++", "--") for s in slots.values())
    lost = sum(int(r["lost"]) for r in data.values())
    n = Counter((r["reader"], r["arm"]) for r in data.values() if r["first"] == r["second"] != "?")
    minimum = min(n[p, a] for p, q, a in data)
    print("Agreed", known, "/", len(data), "unique", unique, "/", distinct,
          "missing cells", lost, "minimum by arm", minimum, "/", qcount)


def run(label, panel):
    _, qs, data, choices, groups = paired.load(pinned(label), panel)
    pub = read("published-" + label)
    old = {r["q"]: r for r in pub}
    assert len({r["question_id"] for r in pub}) == len(pub) == len(qs)
    assert set(old) == set(qs)
    room = panel == "room"
    special = groups["category-2" if room else "multiday"]
    assert len(special) == (25 if room else 34)
    print("\n", label)
    show_old("all", qs, old)
    show_old("temporal" if room else "multiday", special, old)
    for k in ("H_o200k", "D_o200k", "H_stored", "D_stored"):
        print(k, "median", median(int(r[k]) for r in pub))
    print("Initial", end=" ")
    checks(data, len(choices), len(qs))
    extra = None
    if not room:
        extra = clarified(data)
        print("Clarified", end=" ")
        checks(extra, len(choices), len(qs))
    for p in "AO":
        by = {(q, a): t for (r, q, a), t in data.items() if r == p}
        alt = None if room else {(q, a): t for (r, q, a), t in extra.items() if r == p}
        print("\nReader", p, "arm  first-pass/scored  second-pass/scored  median memory")
        for a in paired.ARMS[panel]:
            vals = [by[q, a] for q in qs]
            scores = [Counter(t[k] for t in vals) for k in ("first", "second")]
            print(a, *(f"{v['+']}/{v['+']+v['-']}" for v in scores), median(int(t["memory"]) for t in vals))
        print("subset pair scored both left-only right-only neither net strict worst-loss stress"
              + ("" if room else " clarified"))
        if room:
            for cap in "28":
                for left in "DBKQFP":
                    line("all", by, qs, [left + cap, "J" + cap])
                line("temporal", by, special, ["D"+cap, "J"+cap])
            for group in ("all", "untouched"):
                diff = paired.pair(groups[group], by, "joint", ("Q8", "D8", "Q2", "D2"))
                print(group, "(Q8-D8)-(Q2-D2)", net(diff))
        else:
            for a in ("JD", "JU", "JB", "JK", "JP", "DB", "QD", "QB", "FD", "FB",
                      "JQ", "JF", "DU", "QV", "KD", "KP", "PB"):
                line("all", by, qs, a, alt)
            for group in ("clear", "multiday", "singleday", "multi-session"):
                for a in ("JD", "JB", "JK", "DU", "QV"):
                    line(group, by, groups[group], a, alt)
            assistant = groups["single-session-assistant"]
            assert len(assistant) == 34
            lack = {q for q in assistant if by[q, "D"]["complete"] == "0"}
            assert len(lack) == 11 and all(by[q, "Q"]["complete"] == "1" for q in assistant)
            for tag, members in (("assistant", assistant), ("other", set(qs)-assistant),
                                 ("assistant-lack", lack), ("assistant-covered", assistant-lack)):
                for a in ("JD", "JB"):
                    line(tag, by, members, a, alt)
            def same(q):
                u, v = [int(by[q, a]["memory"]) for a in "JD"]
                return 20 * min(u, v) >= 19 * max(u, v)
            matched = {q for q in qs if same(q)}
            print("Similar fill", len(matched), "including later", len(matched & groups["late"]))
            line("similar", by, matched, "JD", alt)
            for mode in ("first", "joint", "stress"):
                contrast = paired.pair(special, by, mode, "DUQV")
                print("multiday", mode, "(D-U)-(Q-V)", net(contrast))
            for group in ("all", "clear"):
                sub = groups[group]
                for m, comp in (("J", "BD"), ("Q", "BD"), ("F", "BD"),
                                ("B", "J"), ("D", "J"), ("B", "QFJ"), ("D", "QFJ")):
                    s = [paired.pair(sub, by, "joint", (m, rival)) for rival in comp]
                    win = all(20 * v["low"] > len(sub) and 10 * v["worst_losses"] <= len(sub) for v in s)
                    exclude = any(20 * v["high"] <= len(sub) for v in s)
                    print(group, m, "against", comp, "criterion", int(win), "size excluded", int(exclude))


if __name__ == "__main__":
    if not __debug__:
        raise SystemExit("Run without -O so validation is active.")
    paired.tests()
    run("room-120", "room")
    run("day-target", "day")
