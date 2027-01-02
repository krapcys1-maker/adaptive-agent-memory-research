"""Recount the conversion losses from released coordinates. No model or network."""
from collections import Counter, defaultdict
import hashlib
import json
import re


def audit(panel, items, turns, positions, total):
    """All source positions are zero-based per question. Ranks stay in supplied order."""
    keys = [t for t in items if t["panel"] == panel]
    expected = {str(i) for i in range(1, total+1)}
    assert len(keys) == total and {t["q"] for t in keys} == expected
    members = {}
    for t in positions:
        if t["panel"] != panel:
            continue
        key = (t["q"], t["view"])
        assert key not in members
        indices = [int(i) for i in t["positions"].split()]
        assert len(indices) == len(set(indices)) and all(i >= 0 for i in indices)
        wire = json.dumps(indices, separators=(",", ":")).encode()
        assert hashlib.sha256(wire).hexdigest() == t["position_sha256"]
        assert re.fullmatch(r"[a-f0-9]{64}", t["request_sha256"])
        members[key] = set(indices)
    assert set(members) == {(q, a) for q in expected for a in "DJQ"}
    by = defaultdict(set)
    flags = defaultdict(set)
    counts = Counter()
    for t in turns:
        if t["panel"] != panel:
            continue
        q, i = t["q"], int(t["turn"])
        assert q in expected and i >= 0 and i not in by[q]
        by[q].add(i)
        size, lo, hi = [int(t[k]) for k in ("size", "certain", "possible")]
        one, single, d, h = [int(t[k]) for k in ("intact", "unambiguous", "legacy_d", "legacy_h")]
        assert 0 <= lo <= hi <= size and 0 <= single <= one <= 1
        assert d in (0, 1) and h in (0, 1) and d <= one
        assert not single or lo == size
        state = "intact" if one else "split" if lo == size else "partial" if lo else "ambiguous" if hi else "empty"
        assert state == t["state"]
        shown = {a: i in members[q, a] for a in "DJQ"}
        assert not shown["D"] or d
        assert not shown["J"] or h
        assert not shown["Q"] or h
        def add(group):
            flags[group].add(q)
            counts[group] += 1
        if not d and lo:
            add("D-loss")
            add(state)
        if d and not shown["D"]:
            add("D-cap")
        if h and not shown["J"]:
            add("H-quote")
        if panel == "room":
            body, seen = int(t["content_size"]), int(t["content_seen"])
            c = t["content_state"]
            assert 0 <= seen <= body <= size
            assert c in ("whole", "sum", "part", "none")
            assert (c in ("whole", "sum")) == (seen == body)
            assert (c == "none") == (seen == 0)
            if c in ("sum", "part"):
                add("D-text")
        else:
            assert not (t["content_size"] or t["content_seen"] or t["content_state"])
    for t in keys:
        assert len(by[t["q"]]) == int(t["located"]) <= int(t["marked"])
    a, b = flags["D-loss"], flags["H-quote"]
    assert a == flags["partial"] | flags["split"]
    assert flags["D-text"] <= a
    print(panel, "total", total, "located marks", sum(map(len, by.values())),
          "unmapped marks", sum(int(t["marked"]) - int(t["located"]) for t in keys))
    for k in ("D-loss", "split", "partial", "D-cap", "D-text", "H-quote"):
        if k != "D-text" or panel == "room":
            print("  ", k, "questions", len(flags[k]), "turns", counts[k])
    print("   D-loss and H-quote", len(a & b), "either", len(a | b), "neither", total-len(a | b))
    return flags


def run(read):
    items, turns, positions = [read(k) for k in ("coverage-items", "coverage-turns", "legacy-positions")]
    for rows in items, turns, positions:
        assert {t["panel"] for t in rows} == {"room", "day"}
    print("CORRECTION. The original short conversion omitted retrieved material on both sides.")
    print("Keep its scores as records of that conversion. These flags do not regrade or exclude any answer.")
    out = {}
    for panel, n in (("room", 120), ("day", 280)):
        flags = audit(panel, items, turns, positions, n)
        out[panel] = flags
        source = read("room-120" if panel == "room" else "day-target")
        for reader in ("A", "O"):
            arms = ("J8", "D8") if panel == "room" else ("J", "D")
            for name in (["D-text", "D-loss", "H-quote"] if panel == "room" else ["D-loss", "H-quote"]):
                for positive in (True, False):
                    inc = [str(i) for i in range(1, n+1) if (str(i) in flags[name]) == positive]
                    rows = {(t["q"], t["arm"]): t["first"] for t in source if t["reader"] == reader}
                    table = Counter(tuple(rows[q, a] for a in arms) for q in inc)
                    b,w,l,z = [table[k] for k in (("+","+"), ("+","-"), ("-","+"), ("-","-"))]
                    sums = [sum(rows[q,a] == "+" for q in inc) for a in arms]
                    print(panel, reader, name, "flagged" if positive else "rest", len(inc), "recorded first positives J/D", *sums,
                          "paired J-only/D-only", w, l, "unresolved", len(inc)-b-w-l-z)
    return out
