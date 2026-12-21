"""The first-steps run of RULE-V2 on Qwen3-4B (#502, program first-steps-v1), for the time-budget paragraph of Section 5
(standard library).

Called by build_evidence.py. Input: data/lab/alfworld-first-steps-300-qwen3-4b/ (result.json, README.md, check.py and the
records it reads). The package's own check.py recomputes result.json from the episode records and stops on a difference;
the build runs it, then reads the two planned tests, the known effect that the run had to show and the wins of round 1
from result.json, and checks the numbers that the text uses against the package's README. Round 2 is incomplete and,
as the plan says, has no verdict: only its size is used here.
"""
import contextlib
import importlib.util
import io
import json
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
    return out
