"""The first-steps run of RULE-V2 on Qwen3-4B (#502, program first-steps-v1), for the time-budget paragraph of Section 5
(standard library).

Called by build_evidence.py. Input: data/lab/alfworld-first-steps-300-qwen3-4b/ (result.json, README.md, check.py and the
records it reads). The package's own check.py recomputes result.json from the episode records and stops on a difference;
the build runs it, then reads the two planned tests, the known effect that the run had to show and the wins of round 1
from result.json, and checks the numbers that the text uses against the package's README. Round 2 is incomplete and,
as the plan says, has no verdict: only its size is used here.
"""
import collections
import contextlib
import importlib.util
import io
import json
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PKG = "data/lab/alfworld-first-steps-300-qwen3-4b"
T1 = "test 1: first five steps - every step, 50 steps"
T2 = "test 2: first five steps - no memory, 50 steps"
SHORT = {"none": "none", "retrieved_first5": "first5", "retrieved_task": "rt"}


def input_files():
    return [f"{PKG}/{f}" for f in ("result.json", "README.md", "card.json", "check.py", "records.jsonl",
                                   "records.jsonl.replay.jsonl", "records.jsonl.errors.jsonl")]


def pts(x):
    return f"{100 * x:+.1f}".replace("-", "\u2212")


def answer_format(be, out, readme):
    """Round 1: untagged answers per step over the whole game, and answers without a readable action by part of the game."""
    one = {}
    with (ROOT / PKG / "records.jsonl").open(encoding="utf-8") as f:
        for r in map(json.loads, f):
            rnd, game = r["unit"].split("~", 1)
            if rnd == "first1":
                one[game, r["arm"]] = r
    plans = collections.defaultdict(list)
    for game in sorted({g for g, _ in one}):
        plans[game.split("/")[1].rsplit("-", 1)[1]].append(game)
    names, rng = sorted(plans), random.Random(518)
    draws = [collections.Counter(rng.choices(names, k=len(names))) for _ in range(10000)]

    def untagged(r):
        return r["metrics"]["untagged_not_truncated"], r["metrics"]["steps"]

    def unread(lo, hi):
        return lambda r: (r["actions"][lo:hi].count("None"), len(r["actions"][lo:hi]))

    def rates(count, arm):
        """Rate over all games and over each draw of floor plans."""
        per = {p: tuple(map(sum, zip(*(count(one[g, arm]) for g in games)))) for p, games in plans.items()}
        def rate(weights):
            return sum(w * per[p][0] for p, w in weights.items()) / sum(w * per[p][1] for p, w in weights.items())
        return rate(dict.fromkeys(names, 1)), [rate(d) for d in draws]

    def minus(a, b):
        v = sorted(x - y for x, y in zip(a[1], b[1]))
        return a[0] - b[0], (v[249], v[9749])

    tag = {short: rates(untagged, arm) for arm, short in SHORT.items()}
    for short, r in tag.items():
        out[f"First/untagged/{short}"] = f"{r[0]:.3f}"
    diff = {s: minus(tag[s], tag["none"]) for s in ("first5", "rt")}
    for s, (d, ci) in diff.items():
        out[f"First/untagged/{s}-none/diff"], out[f"First/untagged/{s}-none/ci"] = be.f3(d), be.ci3(ci)
    for key, lo, hi in (("none15", 0, 5), ("none650", 5, 50)):
        part = {s: rates(unread(lo, hi), arm) for arm, s in SHORT.items()}
        for s, r in part.items():
            out[f"First/{key}/{s}"] = f"{100 * r[0]:.1f}\\%"
        d, ci = minus(part["first5"], part["none"])
        out[f"First/{key}/diff"], out[f"First/{key}/ci"] = be.f3(d), be.ci3(ci)
        diff[key] = d, ci
    said = f"{tag['rt'][0]:.3f} (first five {tag['first5'][0]:.3f}, no memory {tag['none'][0]:.3f})"
    if not (said in readme and diff["rt"][0] > 0.03 and diff["rt"][1][0] > 0 and diff["first5"][1][1] < 0.03):
        raise SystemExit(f"first-steps-v1: format over the whole game differs from the README or from the text: {said}")
    if not (diff["none15"][1][0] > 0 and diff["none650"][1][0] < 0 < diff["none650"][1][1]):
        raise SystemExit("first-steps-v1: answers without a readable action by part of the game do not fit the text")


def run(be):
    out = {}
    spec = importlib.util.spec_from_file_location("aamr_first_steps_check", ROOT / PKG / "check.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            code = module.main()
        ran = not code
    except SystemExit as e:
        ran = not e.code
    be.check("first-steps-v1: the package's check.py recomputes result.json from the episode records", ran, "check.py")

    res = json.loads((ROOT / PKG / "result.json").read_text(encoding="utf-8"))
    readme = " ".join((ROOT / PKG / "README.md").read_text(encoding="utf-8").split())
    won = res["won"]
    out["First/n"] = str(won["first1~none"]["games"])
    for arm, short in SHORT.items():
        for lim in (20, 50):
            out[f"First/won{lim}/{short}"] = str(won[f"first1~{arm}"][str(lim)])
    for key, name in (("t1", T1), ("t2", T2)):
        t = res[name]
        out[f"First/{key}/diff"], out[f"First/{key}/ci"] = be.f3(t["diff"]), be.ci3(t["ci"])
    k = res["known_effect"]
    out["First/known/diff"], out["First/known/ci"] = be.f3(k["diff"]), be.ci3(k["ci"])
    out["First/replay"] = f"{res['replay']['episodes']:,}".replace(",", "{,}")
    out["First/round2/games"] = str(won["first2~retrieved_first5"]["games"])
    out["First/limit"] = "$-0.08$"
    t1, t2 = res[T1], res[T2]
    said1 = f"**{pts(t1['diff'])} points [{pts(t1['ci'][0])}, {pts(t1['ci'][1])}]** against showing them in every step"
    said2 = f"**{pts(t2['diff'])} points [{pts(t2['ci'][0])}, {pts(t2['ci'][1])}]** (test 2)"
    be.check("first-steps-v1: the two planned tests (97.5%) equal the README",
             said1 in readme and said2 in readme and "both intervals are 97.5%" in readme, f"{said1}; {said2}")
    be.check("first-steps-v1: test 1 is open by the plan's rule (interval reaches below -8 points and above 0), test 2 is above 0",
             t1["ci"][0] < -0.08 and t1["ci"][1] > 0 and t2["ci"][0] > 0
             and res["answer"] == "five steps with the examples help; whether that is enough is open"
             and "the plan's limit of \u22128 points" in readme,
             res["answer"])
    be.check("first-steps-v1: round 1 is complete (300 games in each of three conditions), every episode replayed, round 2 incomplete",
             all(won[f"first1~{a}"]["games"] == 300 for a in SHORT) and res["replay"]["not_reproduced"] == 0
             and won["first2~retrieved_first5"]["games"] < 300 and "Round 1 is complete" in readme
             and "adds one more estimate and no verdict" in readme,
             f"replay {res['replay']['episodes']}, round 2 {won['first2~retrieved_first5']['games']} games")
    answer_format(be, out, readme)
    return out
