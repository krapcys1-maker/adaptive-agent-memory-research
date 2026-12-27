"""The place-or-procedure run (#504, #507, program place-or-procedure-v1): gpt-6-luna on the 134 valid_unseen games,
for the paragraph of Section 5, RQ3 (standard library).

Called by build_evidence.py. Input: data/lab/alfworld-place-or-procedure-134-luna/ (result.json, README.md, card.json,
check.py and the records it reads). The package's own check.py recomputes the wins and every primary contrast from the
episode records and stops on a difference; the build runs it, reads the numbers that the text uses from result.json,
recomputes the wins per arm and the point differences from the raw records itself, and checks them against the
package's README.
"""
import contextlib
import importlib.util
import io
import json
import types
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PKG = "data/lab/alfworld-place-or-procedure-134-luna"
ARMS = ("none", "placebo", "full", "masked", "stale", "places_only")
# macro name -> (section of result.json, key)
MAIN = {"gate": "gate_full_minus_none", "gateplacebo": "gate_full_minus_placebo", "place": "PLACE", "proc": "PROC",
        "dom": "DOM", "masked-placebo": "masked_minus_placebo", "places-placebo": "places_only_minus_placebo"}
SKEL = {"skel-none": "skeleton_minus_none", "skel-placebo": "skeleton_minus_placebo", "full-skel": "full_minus_skeleton"}


def input_files():
    return [f"{PKG}/{f}" for f in ("result.json", "README.md", "card.json", "check.py", "records.jsonl",
                                   "records.jsonl.replay.jsonl", "records.jsonl.errors.jsonl", "skeleton.records.jsonl",
                                   "skeleton.records.jsonl.replay.jsonl", "main.manifest.json", "skeleton.manifest.json")]


def pts(x):
    return f"{100 * x:+.1f}".replace("-", "\u2212")


def pts_plain(x):
    return f"{100 * x:.1f}".replace("-", "\u2212")


def raw_wins(limit):
    """Per arm and game: the plays won within `limit` steps, from the raw records (main run and skeleton)."""
    won = defaultdict(lambda: defaultdict(int))
    plays = defaultdict(int)
    seen = set()
    for name in ("records.jsonl", "skeleton.records.jsonl"):
        for line in (ROOT / PKG / name).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            repeat, game = r["unit"].split("~", 1)
            key = (game, r["arm"], repeat)
            if key in seen:
                raise ValueError(f"duplicate record {key}")
            seen.add(key)
            m = r["metrics"]
            plays[r["arm"]] += 1
            won[r["arm"]][game] += int(bool(m["won"]) and m["won_step"] is not None and m["won_step"] <= limit)
    return won, plays


def mean_diff(won, a, b):
    games = list(won["none"].keys() | won[a].keys() | won[b].keys())
    return sum(won[a].get(g, 0) - won[b].get(g, 0) for g in games) / (3 * len(games)), len(games)


def where_part(be, out, check, skel, planned):
    """Where the gain is, 95% intervals with the method of the package. The plan announced the kitchen against the other
    rooms for `place` and `proc` (no verdict). Outside the plan, raised in the recount of #584: the same split against the
    empty layout, tasks with an extra step against the others, and groups of games that share a walkthrough."""
    recs = [json.loads(x) for name in ("records.jsonl", "skeleton.records.jsonl")
            for x in (ROOT / PKG / name).read_text(encoding="utf-8").splitlines() if x.strip()]
    pg = check.per_game(recs)
    room = {g: check.family(g).rsplit("-", 1)[1] for g in pg}
    extra = {g: any(w in check.family(g).split("-", 1)[0] for w in ("clean", "cool", "heat")) for g in pg}
    parts = {"kitchen": [g for g in pg if room[g] == "10"], "others": [g for g in pg if room[g] != "10"],
             "extra": [g for g in pg if extra[g]], "noextra": [g for g in pg if not extra[g]]}
    pairs = {"proc": ("full", "places_only", 0.95), "place": ("full", "masked", 0.95), "full-skel": ("full", "skeleton", 0.95)}
    got = {}
    for part, games in parts.items():
        out[f"PP/{part}/n"] = str(len(games))
        for name, (a, b, level) in pairs.items():
            c = got[part, name] = check.contrast({g: pg[g] for g in games}, a, b, level)
            out[f"PP/{part}/{name}/diff"], out[f"PP/{part}/{name}/ci"] = be.f3(round(c["mean"], 9) + 0.0), be.ci3([c["low"], c["high"]])      # + 0.0: no "-0.000"
    # result.json keeps four decimals; rounding its +0.3245 again would give +0.325 for +0.32449
    whole = check.contrast(pg, *pairs["full-skel"])
    saved = skel["primary"]["contrasts"][SKEL["full-skel"]]
    out["PP/full-skel/ci"] = be.ci3([whole["low"], whole["high"]])
    be.check("place-or-procedure-v1: walkthroughs - empty layout, interval from the records equals result.json",
             all(abs(whole[k] - saved[k]) < 6e-5 for k in ("mean", "low", "high")), f"{whole['low']:+.5f} {whole['high']:+.5f}")
    be.check("place-or-procedure-v1: the planned split by room, from the records, equals result.json",
             all(abs(got[p, k][end] - planned[q][k.upper()][end]) < 6e-5 and len(parts[p]) == planned[q]["n"]
                 for p, q in (("kitchen", "kitchen"), ("others", "other rooms")) for k in ("proc", "place") for end in ("mean", "low", "high")),
             "PROC and PLACE, two parts")
    be.check("place-or-procedure-v1: all heating and cooling games are in the kitchen",
             all(room[g] == "10" for g in pg if "heat" in check.family(g) or "cool" in check.family(g)), "room 10")
    be.check("place-or-procedure-v1: walkthroughs - places alone, and - empty layout, are above 0 in the kitchen and in tasks "
             "with an extra step, and not shown elsewhere",
             all((got[p, k]["low"] > 0) == (p in ("kitchen", "extra")) and got[p, k]["high"] > 0 for p in parts for k in ("proc", "full-skel")),
             "; ".join(f"{p} {k} {v['low']:+.3f}" for (p, k), v in got.items()))
    group = {g: g for g in pg}

    def top(g):
        while group[g] != g:
            g = group[g]
        return g

    first = {}
    sources = defaultdict(set)
    for r in recs:
        if r["arm"] == "full":
            g = r["unit"].split("~", 1)[1]
            for s in r["memory_sources"]:
                sources[s].add(check.family(g))
            for key in [("family", check.family(g))] + [("source", s) for s in r["memory_sources"]]:
                group[top(g)] = top(first.setdefault(key, g))
    plain = check.family
    try:
        check.family = top                       # the package's interval, with these groups in place of the families
        c = check.contrast(pg, "full", "places_only", 0.975)
    finally:
        check.family = plain
    out["PP/sources"] = str(len(sources))
    out["PP/sources/shared"] = str(sum(len(f) > 1 for f in sources.values()))
    out["PP/linked/n"] = str(len({top(g) for g in pg}))
    out["PP/linked/proc/ci"] = be.ci3([c["low"], c["high"]])
    be.check("place-or-procedure-v1: walkthroughs - places alone stays above 0 when games that share a walkthrough are one group",
             c["low"] > 0, f"{c['low']:+.4f} {c['high']:+.4f}")


def build(be):
    """run(), with the checks of where_part() in a file of their own; a failed check is passed on, so that the build fails."""
    checks = []
    out = run(be, types.SimpleNamespace(f3=be.f3, ci3=be.ci3, check=lambda name, ok, detail="": checks.append((name, bool(ok), detail))))
    lines = ["# Checks of the split of the place-or-procedure run (#584)", "", "Written by `scripts/place_procedure.py`; not counted in `CHECKS.md`.", "",
             f"{sum(ok for _, ok, _ in checks)} of {len(checks)} checks passed.", "", "| Passed | Check | Detail |", "|---|---|---|"]
    lines += [f"| {'yes' if ok else '**NO**'} | {name} | {detail} |" for name, ok, detail in checks]
    (ROOT / "paper/preprint-1/derived/CHECKS-place-split.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for name, ok, detail in checks:
        if not ok:
            be.check(name, False, detail)
    return out


def run(be, split=None):
    out = {}
    spec = importlib.util.spec_from_file_location("aamr_place_procedure_check", ROOT / PKG / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            code = module.main()
        ran = not code
    except SystemExit as e:
        ran = not e.code
    be.check("place-or-procedure-v1: the package's check.py recomputes the wins and primary contrasts from the records",
             ran, "check.py")

    res = json.loads((ROOT / PKG / "result.json").read_text(encoding="utf-8"))
    card = json.loads((ROOT / PKG / "card.json").read_text(encoding="utf-8"))
    readme = " ".join((ROOT / PKG / "README.md").read_text(encoding="utf-8").split())
    main, skel = res["main"], res["skeleton"]
    sec = main["secondary"]

    won20, plays = raw_wins(20)
    won50, _ = raw_wins(50)
    n = len(won20["none"])
    out["PP/n"] = str(n)
    out["PP/plays"] = str(plays["none"])
    out["PP/families"] = str(main["PROC"]["n_families"])
    for arm in ARMS + ("skeleton",):
        out[f"PP/won20/{arm.replace('_', '')}"] = str(sum(won20[arm].values()))
        out[f"PP/won50/{arm.replace('_', '')}"] = str(sum(won50[arm].values()))
    for name, key in MAIN.items():
        c = main[key]
        out[f"PP/{name}/diff"], out[f"PP/{name}/ci"] = be.f3(c["mean"]), be.ci3([c["low"], c["high"]])
    for name, key in SKEL.items():
        c = skel["primary"]["contrasts"][key]
        out[f"PP/{name}/diff"], out[f"PP/{name}/ci"] = be.f3(c["mean"]), be.ci3([c["low"], c["high"]])
    where_part(split or be, out, module, skel, sec)
    stale = sec["stale_minus_masked"]
    out["PP/stale-masked/diff"], out["PP/stale-masked/ci"] = be.f3(stale["mean"]), be.ci3([stale["low"], stale["high"]])
    w50 = sec["within_50"]
    out["PP/none50/share"] = f"{100 * sum(won50['none'].values()) / plays['none']:.0f}"
    out["PP/reading"] = main["reading"]
    dom = main["DOM"]
    reach = 1.4 * max(dom["half_width_games"], dom["half_width_families"])  # the README's "x1.4" rule of thumb for power
    out["PP/dom/reach"] = f"{reach:.2f}"
    be.check("place-or-procedure-v1: the smallest DOM difference within reach equals the README (half-width x 1.4, about 14 points)",
             f"half-width of the DOM interval is {100 * max(dom['half_width_games'], dom['half_width_families']):.1f} points" in readme
             and "a difference below about 14 points was out of reach" in readme and round(100 * reach) == 14,
             f"{reach:.3f}")

    # recomputed from the raw records, against result.json
    agree = True
    detail = []
    pairs = {"gate": ("full", "none"), "gateplacebo": ("full", "placebo"), "place": ("full", "masked"),
             "proc": ("full", "places_only"), "dom": ("masked", "places_only"),
             "masked-placebo": ("masked", "placebo"), "places-placebo": ("places_only", "placebo")}
    for name, (a, b) in pairs.items():
        d, _ = mean_diff(won20, a, b)
        agree &= abs(d - main[MAIN[name]]["mean"]) < 5e-4
        detail.append(f"{name} {d:+.4f}")
    for name, (a, b) in {"skel-none": ("skeleton", "none"), "skel-placebo": ("skeleton", "placebo"),
                         "full-skel": ("full", "skeleton")}.items():
        d, _ = mean_diff(won20, a, b)
        agree &= abs(d - skel["primary"]["contrasts"][SKEL[name]]["mean"]) < 5e-4
        detail.append(f"{name} {d:+.4f}")
    d, _ = mean_diff(won20, "stale", "masked")
    agree &= abs(d - stale["mean"]) < 5e-4
    be.check("place-or-procedure-v1: every contrast the text uses, recomputed by this build from the raw records, equals result.json",
             agree and n == 134 and all(plays[a] == 402 for a in ARMS + ("skeleton",)), "; ".join(detail))

    said = [f"`full − none` **{pts(main['gate_full_minus_none']['mean'])} points",
            f"PROC = `full − places_only` | does the rest of the walkthrough add to the places alone? | **{pts(main['PROC']['mean'])}**",
            f"PLACE = `full − masked` | does the place add to the walkthrough with places hidden? | {pts(main['PLACE']['mean'])}",
            f"DOM = `masked − places_only` | which half weighs more? | {pts(main['DOM']['mean'])}",
            f"**`full − skeleton` {pts(skel['primary']['contrasts']['full_minus_skeleton']['mean'])}",
            f"`stale − masked` {pts(stale['mean'])}"]
    missing = [s for s in said if s not in readme]
    be.check("place-or-procedure-v1: the contrasts in the text equal the README", not missing, "; ".join(missing) or "all found")
    be.check("place-or-procedure-v1: reading 'open' (PROC above 0, PLACE and DOM not shown), gate above 0, skeleton not above none or placebo",
             main["reading"] == "open" and main["PROC"]["low"] > 0 and main["PLACE"]["low"] < 0 < main["PLACE"]["high"]
             and main["DOM"]["low"] < 0 < main["DOM"]["high"] and main["gate_full_minus_none"]["low"] > 0
             and skel["primary"]["contrasts"]["skeleton_minus_none"]["low"] < 0
             and skel["primary"]["contrasts"]["skeleton_minus_placebo"]["low"] < 0
             and skel["primary"]["contrasts"]["full_minus_skeleton"]["low"] > 0 and skel["status"] == "final",
             f"reading {main['reading']}")
    be.check("place-or-procedure-v1: the player is gpt-6-luna with reasoning effort low, 20 primary steps, three complete repeats",
             main["player"]["model"] == "gpt-6-luna" and main["player"]["reasoning_effort"] == "low"
             and main["primary_steps"] == 20 and main["complete_repeats"] == [1, 2, 3] and not main["incomplete_repeats"]
             and "gpt-6-luna" in json.dumps(card), json.dumps(main["player"]))
    be.check("place-or-procedure-v1: within 50 steps no memory wins most plays, as the README says",
             f"Within 50 steps `none` already wins {out['PP/none50/share']}%" in readme and isinstance(w50, dict),
             f"none within 50: {out['PP/none50/share']}%")
    return out
