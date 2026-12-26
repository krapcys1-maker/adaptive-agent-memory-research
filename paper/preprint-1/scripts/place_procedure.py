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


def run(be):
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
