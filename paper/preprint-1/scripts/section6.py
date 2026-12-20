"""Section 6: answer format, copied commands and failure tags in the Qwen runs, from two contributor packages (standard
library only). Called by build_evidence.py. All descriptive and chosen after the runs.

1. data/contrib/kangtegong-format-466-2026-12/ (#466, PR #483): answers without an action tag, cut answers and refused
   commands per condition; the share of the placebo's net loss that its extra wasted steps could explain; refused
   commands that copy a shown walkthrough, from the CPU replay of the 8,400 RULE-V2 episodes released there.
2. data/contrib/kangtegong-failure-tags-repeats-2026-12/ (PR #487): failure tags on the five RULE-V2 repeats that
   kangtegong-failure-tags-2026-12 did not tag, with that package's functions unchanged.

The package scripts are loaded unchanged and intervals use the build's cluster_se by floor plan. Checked against the
packages' output.txt: the counts per condition, the wasted-steps totals, the paired copy differences, the two chance
shares, the "use desklamp" count and every printed failure-tag contrast. The per-run waste shares, the repeats and the
counts per episode of all refused answers and of the "use desklamp" episodes are computed here from the same files and
have no printed counterpart.
"""
from __future__ import annotations

import collections
import importlib.util
import os
import re

FMT = "data/contrib/kangtegong-format-466-2026-12"
REP = "data/contrib/kangtegong-failure-tags-repeats-2026-12"
TAGS4B = "data/contrib/kangtegong-failure-tags-2026-12"
R4B, R9B = "data/contrib/rulev2-qwen3-4b-krapcys1-maker", "data/contrib/rulev2-qwen35-9b-kangtegong"
RUNS = {("four", 0): f"{R4B}-b1-15/records.jsonl", ("four", 1): f"{R4B}-seeds-1-2/records-s1.jsonl",
        ("four", 2): f"{R4B}-seeds-1-2/records-s2.jsonl", ("nine", 0): f"{R9B}-b1-15/records.jsonl",
        ("nine", 1): f"{R9B}-seeds-1-2/records-s1.jsonl", ("nine", 2): f"{R9B}-seeds-1-2/records-s2.jsonl"}
MODEL = {"four": "Qwen3-4B", "nine": "Qwen3.5-9B"}
KEY = {"none": "none", "placebo": "placebo", "retrieved_task": "rt", "type_rule": "card"}


def input_files() -> list:
    return [f"{FMT}/{f}" for f in ("counts.py", "wasted_steps.py", "copies.py", "replay_steps.jsonl.gz", "output.txt")] + [
        f"{REP}/failure_analysis.py", f"{REP}/output.txt", f"{TAGS4B}/failure_analysis.py", *RUNS.values()]


def _load(be, path, name):
    spec = importlib.util.spec_from_file_location(name, os.path.join(be.REPO, *path.split("/")))
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _ci(be, pairs, plan, digits=3):
    """Mean of [(unit, difference)] with a 95% interval clustered by floor plan, as strings."""
    m = sum(d for _, d in pairs) / len(pairs)
    se, _ = be.cluster_se(pairs, plan)
    lo, hi = m - be.Z95 * se, m + be.Z95 * se
    if digits == 3:
        return be.f3(m), be.ci3([lo, hi]), (m, lo, hi)
    return f"{m:+.2f}", f"[{lo:+.2f}, {hi:+.2f}]", (m, lo, hi)


def _plan(unit_seed):
    unit = unit_seed[0] if isinstance(unit_seed, tuple) else unit_seed
    return unit.split("~", 1)[-1].split("/")[-2].rsplit("-", 1)[1]


def answer_format(be, out):
    """Untagged, cut and refused answers per episode and per step in RULE-V2's three seeds of each model."""
    C = _load(be, f"{FMT}/counts.py", "aamr_fmt_counts")
    printed = open(os.path.join(be.REPO, FMT, "output.txt"), encoding="utf-8").read()
    for model, name in (("four", "RULE-V2, Qwen3-4B, seeds 0-2"), ("nine", "RULE-V2, Qwen3.5-9B, seeds 0-2")):
        files = next(f for n, _lim, f in C.RUNS if n == name)
        t = collections.defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
        for f in files:
            for arm, steps, u, cut, ref in C.rows(f):
                c = t[arm]
                c[0] += 1
                c[1] += steps
                c[2] += u
                c[3] += cut
                c[4] += ref
        same = True
        for arm, (n, steps, u, cut, ref) in t.items():
            row = f"| {name} | 50 | {arm} | {n:,} | {steps / n:.1f} | {u / n:.2f} / {u / steps:.3f} | {cut / n:.2f} / {cut / steps:.3f} | {ref / n:.2f} / {ref / steps:.3f} |"
            same = same and row in printed
            if arm in KEY:
                k = f"Fmt/{model}/{KEY[arm]}"
                out[f"{k}/untagged/ep"], out[f"{k}/untagged/step"] = f"{u / n:.2f}", f"{u / steps:.3f}"
                out[f"{k}/cut/ep"], out[f"{k}/cut/step"] = f"{cut / n:.2f}", f"{cut / steps:.3f}"
                out[f"{k}/steps"] = f"{steps / n:.1f}"
        out[f"Fmt/{model}/untagged/max/ep"] = f"{max(c[2] / c[0] for c in t.values()):.2f}"
        if model == "four":
            be.check("#466 answer format, RULE-V2 on Qwen3-4B: untagged answers per episode are fewest without memory and "
                     "fewer with walkthroughs than with the placebo",
                     t["none"][2] / t["none"][0] < t["retrieved_task"][2] / t["retrieved_task"][0]
                     < t["placebo"][2] / t["placebo"][0])
        be.check(f"#466 answer format, RULE-V2 on {MODEL[model]}: counts per condition equal the package output", same,
                 f"{len(t)} conditions, {FMT}/output.txt")


def wasted(be, out):
    W = _load(be, f"{FMT}/wasted_steps.py", "aamr_fmt_wasted")
    tot = collections.Counter()
    shares, games = [], set()
    for _name, rows in W.runs():
        games |= {"/".join(r[0].split("|")[0].split("~", 1)[-1].split("/")[-2:]) for r in rows}
        g = collections.defaultdict(dict)
        for unit, arm, won, steps, waste in rows:
            g[unit][arm] = (won, steps, waste)
        run = collections.Counter()
        for v in (v for v in g.values() if len(v) == 2):
            w = max(0, v["placebo"][2] - v["none"][2])
            run.update(net=int(v["none"][0] and not v["placebo"][0]) - int(v["placebo"][0] and not v["none"][0]),
                       past=int(v["none"][0] and v["none"][1] + w > 50))
        if run["net"] > 0:
            shares.append(100 * run["past"] / run["net"])
        for v in (v for v in g.values() if len(v) == 2):
            w = max(0, v["placebo"][2] - v["none"][2])
            past = v["none"][0] and v["none"][1] + w > 50
            tot.update(n=1, lost=int(v["none"][0] and not v["placebo"][0]), gained=int(v["placebo"][0] and not v["none"][0]),
                       past=int(past), past_lost=int(past and not v["placebo"][0]))
    net = tot["lost"] - tot["gained"]
    for k in ("n", "lost", "gained", "past", "past_lost"):
        out[f"Waste/{k}"] = f"{tot[k]:,}".replace(",", "{,}")
    out["Waste/net"], out["Waste/share"] = str(net), f"{100 * tot['past'] / net:.0f}"
    out["Waste/share/min"], out["Waste/share/max"] = f"{min(shares):.0f}", f"{max(shares):.0f}"
    out["Waste/games"] = str(len(games))
    printed = open(os.path.join(be.REPO, FMT, "output.txt"), encoding="utf-8").read()
    row = (f"| all | {tot['n']} | {-net / tot['n']:+.3f} ({-net:+d} games) | {tot['lost']} / {tot['gained']} |")
    be.check("#466 wasted steps: games, net loss, lost and gained equal the package output", row in printed, row)
    be.check("#466 wasted steps: wins past the limit and those the placebo lost equal the package output",
             f"| {tot['past']} | {tot['past_lost']} | {100 * tot['past'] / net:.0f}% |" in printed,
             f"{tot['past']} of {net}")


def copies(be, out):
    """Paired by game and seed, retrieved_task minus none, per episode, from the CPU replay."""
    P = _load(be, f"{FMT}/copies.py", "aamr_fmt_copies")
    episodes = P.load(os.path.join(be.REPO, FMT, "replay_steps.jsonl.gz"))
    be.check("#466 replay: all 8,400 RULE-V2 episodes reproduce their record",
             len(episodes) == 8400 and all(e["reproduces"] for e in episodes), f"{len(episodes)} episodes")
    by = {(e["model"], e["arm"], e["key"]): e for e in episodes}
    printed = open(os.path.join(be.REPO, FMT, "output.txt"), encoding="utf-8").read()
    same = True
    for model in ("four", "nine"):
        name = MODEL[model]
        for part in ("all", "two"):
            keys = sorted(k for (m, a, k) in by if m == name and a == "retrieved_task" and (name, "none", k) in by
                          and (part == "all" or by[(m, a, k)]["two"]))
            w = {k: by[(name, "retrieved_task", k)] for k in keys}
            o = {k: by[(name, "none", k)] for k in keys}
            fields = {"refused": ("refused", "refused"), "named": ("named", "named"), "exact": ("own", "chance"),
                      "form": ("own_form", "chance_form"),
                      "nolamp/named": ("named_nolamp", "named_nolamp"), "nolamp/exact": ("own_nolamp", "chance_nolamp"),
                      "distinct": ("distinct", "distinct"), "distinct/exact": ("distinct_own", "distinct_chance")}
            cells = []
            for k, (fw, fo) in fields.items():
                diff, ci, _ = _ci(be, [(u, w[u][fw] - o[u][fo]) for u in keys], _plan, digits=2)
                if k != "refused":
                    cells.append(f"{diff} {ci}")
                pre = f"Copy/{model}" + ("" if part == "all" else "/two")
                out[f"{pre}/{k}/diff"], out[f"{pre}/{k}/ci"] = diff, ci
            label = name if part == "all" else f"{name}, two-object games"
            same = same and f"| {label} | {len(keys)} | none | " + " | ".join(cells) + " |" in printed
        rt = [e for e in episodes if e["model"] == name and e["arm"] == "retrieved_task"]
        none = [e for e in episodes if e["model"] == name and e["arm"] == "none"]
        out[f"Copy/{model}/share/rt"] = f"{100 * sum(e['own'] for e in rt) / sum(e['named'] for e in rt):.1f}"
        out[f"Copy/{model}/share/none"] = f"{100 * sum(e['chance'] for e in none) / sum(e['named'] for e in none):.1f}"
        same = same and f"{out[f'Copy/{model}/share/rt']}%)" in printed and f"{out[f'Copy/{model}/share/none']}%)" in printed
        if model == "four":
            lamp, of = sum(e['named'] - e['named_nolamp'] for e in rt), sum(e['named'] for e in rt)
            out["Copy/four/lamp"], out["Copy/four/lamp/of"] = f"{lamp:,}".replace(",", "{,}"), f"{of:,}".replace(",", "{,}")
            out["Copy/four/lamp/episodes"] = str(sum(e['named'] > e['named_nolamp'] for e in rt))
            out["Copy/four/episodes"] = str(len(rt))
            same = same and f"{lamp} of {of} named refused commands are" in printed
            repeats(be, out)
    be.check("#466 copies: the paired differences, the chance shares and the 'use desklamp' count equal the package output",
             same, f"{FMT}/output.txt")
    for k in ("exact", "form"):
        out[f"Copy/four/two/{k}/share"] = f"{100 * float(out[f'Copy/four/two/{k}/diff']) / float(out['Copy/four/two/named/diff']):.0f}"
    lamp_part = float(out["Copy/four/exact/diff"]) - float(out["Copy/four/nolamp/exact/diff"])
    be.check("#466 copies: the 'use desklamp' commands carry more than half of Qwen3-4B's extra exact copies (the text)",
             lamp_part > float(out["Copy/four/exact/diff"]) / 2, f"{lamp_part:.2f} of {out['Copy/four/exact/diff']}")
    two = {k: float(out[f"Copy/four/two/{k}/diff"]) for k in ("named", "exact", "form")}
    be.check("#466 copies, Qwen3-4B two-object games: exact copies and copies of the same form are less than half of the "
             "extra refused commands (the text: less than half)", two["exact"] < two["form"] < two["named"] / 2, str(two))


def repeats(be, out):
    """Qwen3-4B with walkthroughs: named refused commands that repeat one refused earlier in the same episode, and how
    many of them are exact copies of a shown walkthrough."""
    import gzip
    import json
    P = _load(be, f"{FMT}/copies.py", "aamr_fmt_copies_rep")
    expert = {}
    for line in open(os.path.join(be.REPO, *P.BANK.split("/")), encoding="utf-8"):
        e = json.loads(line)
        expert[e["task"]] = {st["action"] for st in e["steps"]}
    recs = {}
    for pkg in (k for k, v in P.MODEL.items() if v == "Qwen3-4B"):
        d = os.path.join(be.REPO, "data", "contrib", pkg)
        for f in sorted(os.listdir(d)):
            if f.startswith("records") and f.endswith(".jsonl"):
                for i, line in enumerate(open(os.path.join(d, f), encoding="utf-8")):
                    recs[(pkg, f, i)] = json.loads(line)
    rep = rep_copy = 0
    with gzip.open(os.path.join(be.REPO, FMT, "replay_steps.jsonl.gz"), "rt", encoding="utf-8") as fh:
        for line in fh:
            x = json.loads(line)
            r = recs.get((x["package"], x["file"], x["line"]))
            if r is None or r["arm"] != "retrieved_task":
                continue
            shown = set().union(*(expert[s] for s in r["memory_sources"]))
            seen = set()
            for a in (a for a, ok in x["steps"] if not ok and a != "None"):
                if a in seen:
                    rep += 1
                    rep_copy += a in shown
                seen.add(a)
    out["Copy/four/repeats"] = f"{rep:,}".replace(",", "{,}")
    out["Copy/four/repeats/exact"] = f"{rep_copy:,}".replace(",", "{,}")


def failure_tags(be, out):
    """retrieved_task − type_rule and type_rule − none in the six RULE-V2 runs, within 20 and 50 steps."""
    FA = _load(be, f"{TAGS4B}/failure_analysis.py", "aamr_fail_384")
    printed = open(os.path.join(be.REPO, REP, "output.txt"), encoding="utf-8").read()
    vals = collections.defaultdict(list)
    zero = collections.Counter()
    same = True
    for (model, seed), path in RUNS.items():
        recs = FA.rows(os.path.join(be.REPO, *path.split("/")))
        for w in (20, 50):
            ind, _arms = FA.indicators(recs, w)
            for tag, short in (("fail", "fail"), ("search_exhausted", "search"), ("skipped_transform", "skipped")):
                for x, y, pair in (("retrieved_task", "type_rule", "rt-card"), ("type_rule", "none", "card-none")):
                    d, ci, (m, _lo, _hi) = _ci(be, [(u, ind[tag][x][u] - ind[tag][y][u]) for u in ind[tag][x]], _plan)
                    out[f"FailRep/{model}/{seed}/{w}/{pair}/{short}/diff"] = d
                    out[f"FailRep/{model}/{seed}/{w}/{pair}/{short}/ci"] = ci
                    vals[(model, w, pair, short)].append(m)
                    zero[(model, w, pair, short)] += _lo <= 0 <= _hi
            if seed or model == "nine":
                for tag in ("fail", "search_exhausted", "skipped_transform"):
                    for x, y in (("retrieved_task", "type_rule"), ("type_rule", "none")):
                        same = same and tag_line(FA, ind, x, y, tag) in printed
            won = [u for u in ind["fail"]["retrieved_task"]
                   if not ind["fail"]["retrieved_task"][u] and ind["fail"]["type_rule"][u]]
            out[f"FailRep/{model}/{seed}/{w}/won"] = str(len(won))
            out[f"FailRep/{model}/{seed}/{w}/won/nopickup"] = str(sum(ind["search_exhausted"]["type_rule"][u] for u in won))
    be.check("failure tags of the five RULE-V2 repeats: every contrast used here equals the package output", same,
             f"{REP}/output.txt")
    for (model, w, pair, short), ms in vals.items():
        out[f"FailRep/{model}/{w}/{pair}/{short}/min"] = be.f3(min(ms))
        out[f"FailRep/{model}/{w}/{pair}/{short}/max"] = be.f3(max(ms))
    for model in ("four", "nine"):
        out[f"FailRep/{model}/50/rt-card/fail/zero"] = str(zero[(model, 50, "rt-card", "fail")])
    be.check("failure tags, six RULE-V2 runs: within 20 steps every interval of retrieved_task - type_rule in failed searches "
             "lies below zero (the text: the lead lies in failed searches in all six runs)",
             zero[("four", 20, "rt-card", "search")] == zero[("nine", 20, "rt-card", "search")] == 0
             and max(vals[("four", 20, "rt-card", "search")] + vals[("nine", 20, "rt-card", "search")]) < 0)
    four = vals[("four", 20, "rt-card", "skipped")] + vals[("four", 50, "rt-card", "skipped")]
    nine = vals[("nine", 20, "rt-card", "skipped")] + vals[("nine", 50, "rt-card", "skipped")]
    be.check("failure tags: for Qwen3-4B the walkthroughs leave more skipped transforms than the card in every seed and "
             "window, for Qwen3.5-9B as few or fewer", min(four) > 0 and max(nine) <= 0,
             f"{min(four):+.3f} to {max(four):+.3f}; {min(nine):+.3f} to {max(nine):+.3f}")
    be.check("failure tags: for Qwen3.5-9B no 50-step interval of retrieved_task - type_rule in failures contains zero",
             zero[("nine", 50, "rt-card", "fail")] == 0)
    for pair, short in (("rt-card", "search"), ("rt-card", "fail")):
        both = vals[("four", 20, pair, short)] + vals[("nine", 20, pair, short)]
        out[f"FailRep/20/{pair}/{short}/min"], out[f"FailRep/20/{pair}/{short}/max"] = be.f3(min(both)), be.f3(max(both))
    sk = vals[("four", 20, "rt-card", "skipped")] + vals[("four", 50, "rt-card", "skipped")]
    out["FailRep/four/rt-card/skipped/min"], out["FailRep/four/rt-card/skipped/max"] = be.f3(min(sk)), be.f3(max(sk))
    sk = vals[("nine", 20, "rt-card", "skipped")] + vals[("nine", 50, "rt-card", "skipped")]
    out["FailRep/nine/rt-card/skipped/min"], out["FailRep/nine/rt-card/skipped/max"] = be.f3(min(sk)), be.f3(max(sk))


def tag_line(FA, ind, x, y, tag):
    return f"{tag} | {x} - {y} | {FA.contrast(ind[tag][x], ind[tag][y])}"


def run(be) -> dict:
    out: dict = {}
    answer_format(be, out)
    wasted(be, out)
    copies(be, out)
    failure_tags(be, out)
    return out
