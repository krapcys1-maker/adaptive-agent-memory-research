"""Analysis of the short-memory test, fixed before the run (../SHORT_PLAN.md). Standard library only.

    python short_analysis.py report --card card.json --records records.jsonl \
        --replay records.jsonl.replay.jsonl [--json out.json]
    python short_analysis.py power

`report` refuses an incomplete run unless `--incomplete "<reason>"` is given, so nobody reads wins by accident.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import os
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str):
    spec = importlib.util.spec_from_file_location("short_" + name, os.path.join(HERE, name + ".py"))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


X, P = _load("relevance_analysis"), _load("place_lists")
NONE, RULE, SHORT, LONG = ARMS = ("none", "type_rule_bare", "rule_places_bare", "retrieved_task")
X.ARMS = ARMS                                        # for the count of plays without a result
EARLY, FULL = 20, 50
MARGIN = 0.08                                        # a memory that loses less than this counts as enough
Z2 = NormalDist().inv_cdf(1 - 0.05 / 2 / 2)          # two planned tests share a 5% error: 97.5% intervals
Z95 = X.Z95
ROWS = {(True, "enough"): "the place sentence helps, and the short memory can replace the two examples",
        (True, "worse"): "the place sentence helps, but the examples give more",
        (True, "open"): "the place sentence helps; whether the short memory can replace the examples is open",
        (False, "enough"): "no early gain from the place sentence was shown, but the short memory can replace the two examples",
        (False, "worse"): "keep the examples",
        (False, "open"): "this run cannot tell"}
PREFIX, STAGE = "short1~", "short-v1"
SETTINGS = {"prompt": "v6", "max_steps": FULL, "t_star": EARLY, "model": "Qwen/Qwen3-4B-Instruct-2507-FP8", "temperature": 0.7,
            "max_tokens": 2048, "min_tokens": 8}


def states() -> dict:
    with open(os.path.join(X.DATA, "stale_initial_states.json"), encoding="utf-8") as f:
        return json.load(f)


def list_right() -> set:
    """Games whose object starts in one of the listed kinds of place."""
    doc = P.load()
    return {t for t, s in states().items() if set(P.places(doc, s["target"])) & set(s["holding"])}


def exact(x: dict, y: dict, z: float) -> tuple:
    """The interval of relevance_analysis.contrast without rounding: decisions are taken on this one."""
    d = {t: x[t] - y[t] for t in x.keys() & y.keys()}
    n, gains, losses = len(d), sum(v == 1 for v in d.values()), sum(v == -1 for v in d.values())
    both = sum(x[t] and y[t] for t in d)
    nc, se, m = X.newcombe(both, gains, losses, n - both - gains - losses, z), X.clustered_se(d), (gains - losses) / n
    return (min(nc[0], m - z * se), max(nc[1], m + z * se)) if se == se else nc


def record_sha(record: dict) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def check_records(recs: list, replay: list, card: dict, card_sha: str) -> None:
    """Only episodes of the run described by the card, with the planned model and settings, and for each of them one replay
    of exactly this record."""
    if card.get("program") != STAGE or card.get("settings") != SETTINGS or not card.get("runner"):
        raise ValueError(f"the card does not describe the planned run of {STAGE}")
    want = {**SETTINGS, "stage": STAGE, "runner": card["runner"], "card_sha256": card_sha}
    if any(not r["unit"].startswith(PREFIX) or int(r["seed"]) != 0 or {k: r["metrics"].get(k) for k in want} != want for r in recs):
        raise ValueError(f"records are not from the run of the card ({want})")
    a = sorted((r["unit"], r["arm"], record_sha(r)) for r in recs)
    if a != sorted((x["unit"], x["arm"], x.get("record_sha256", "")) for x in replay) or len({x[:2] for x in a}) != len(a):
        raise ValueError("the replay needs exactly one line for every episode, made from these records")


def enough(ci) -> str:
    return "enough" if ci[0] > -MARGIN else "worse" if ci[1] < 0 else "open"


def analyse(recs: list, replay: list, card: dict, card_sha: str) -> dict:
    check_records(recs, replay, card, card_sha)
    at = {T: X.wins(recs, T) for T in (EARLY, FULL)}
    if set(at[FULL]) != set(ARMS):
        raise ValueError(f"records need exactly the arms {ARMS}")
    by = {(r["arm"], X.task_of(r["unit"])): r for r in recs}
    out: dict = {"solved": {str(T): {a: [sum(w[a].values()), len(w[a])] for a in ARMS} for T, w in at.items()}}
    bad = [x for x in replay if not x["ok"]]
    out["replay"] = {"episodes": len(replay), "not_reproduced": len(bad)}
    out["known_effect"] = X.contrast(at[EARLY][LONG], at[EARLY][NONE], Z95)
    t1 = X.contrast(at[EARLY][SHORT], at[EARLY][RULE], Z2)
    t2 = X.contrast(at[FULL][SHORT], at[FULL][LONG], Z2)
    out["test 1: places, 20 steps"], out["test 2: short memory - examples, whole game"] = t1, t2
    early, full = at[EARLY], at[FULL]
    c1, c2 = exact(early[SHORT], early[RULE], Z2), exact(full[SHORT], full[LONG], Z2)
    valid = exact(early[LONG], early[NONE], Z95)[0] > 0 and not bad
    out["answer"] = ROWS[(c1[0] > 0, enough(c2))] if valid else "not read: the known effect or the replay failed"
    if valid and c1[1] < 0:
        out["answer"] += "; the place sentence hurts at step 20"
    if valid and c1[0] <= 0 and enough(c2) == "enough":            # which of the two short memories to use
        later, plain = exact(full[SHORT], full[RULE], Z95), exact(full[RULE], full[LONG], Z2)
        out["answer"] += ("; use the plain rule" if later[0] <= 0 and enough(plain) == "enough" else
                          "; keep the sentence, it wins games over the whole game" if later[0] > 0 else
                          "; keep the sentence, the plain rule alone was not shown to be enough")
    out["descriptive_95"] = {f"{a} - {b}, {T} steps": X.contrast(at[T][a], at[T][b], Z95)
                             for T in (EARLY, FULL) for a, b in ((SHORT, RULE), (SHORT, LONG), (SHORT, NONE), (RULE, NONE),
                                                                 (RULE, LONG), (LONG, NONE))}
    right = list_right()
    out["by_list"] = {name: {str(T): {a: [sum(v for t, v in at[T][a].items() if keep(t)), sum(map(keep, at[T][a]))]
                                      for a in ARMS} for T in at}
                      for name, keep in (("list right", lambda t: t in right), ("list wrong or none", lambda t: t not in right))}
    out["by_type"] = {}
    for k in sorted({X.task_type(t) for t in at[FULL][RULE]}):
        out["by_type"][k] = {str(T): {a: sum(v for t, v in at[T][a].items() if X.task_type(t) == k) for a in ARMS} for T in at}
    got = {(x["arm"], X.task_of(x["unit"])): x["target_pickup_step"] for x in replay}
    out["picked_up"] = {str(T): {a: sum(v is not None and v <= T for (b, _), v in got.items() if b == a) for a in ARMS}
                        for T in (EARLY, FULL)}
    steps = {a: sum(r["metrics"]["steps"] for (b, _), r in by.items() if b == a) for a in ARMS}
    out["cost_per_game"] = {a: {k: round(sum(r["metrics"][k] for (b, _), r in by.items() if b == a) / len(at[FULL][a]), 1)
                                for k in ("tokens", "steps")} for a in ARMS}
    for a in ARMS:                                  # the memory is sent again in every step
        mine = [r["metrics"] for (b, _), r in by.items() if b == a]
        out["cost_per_game"][a]["memory_tokens_sent"] = round(sum(m["memory_tokens"] * m["steps"] for m in mine) / len(mine), 1)
        out["cost_per_game"][a]["memory_tokens_per_step"] = round(sum(m["memory_tokens"] * m["steps"] for m in mine) / steps[a], 1)
    out["format_per_step"] = {a: {k: round(sum(r["metrics"][k] for (b, _), r in by.items() if b == a) / steps[a], 4)
                                  for k in ("untagged_not_truncated", "truncated", "invalid_actions")} for a in ARMS}
    out["repeat"] = {}
    old = X.rows(X.OLD_4B)
    for T in at:
        before = X.wins(old, T)
        out["repeat"][str(T)] = {a: X.contrast(at[T][a], before[a], Z95) for a in (NONE, RULE, LONG)}
    return out


def power() -> list:
    """Normal approximation with the standard errors of the same pairs of arms in the earlier run (RULE-V2, Qwen3-4B)."""
    old, n = X.rows(X.OLD_4B), NormalDist()
    early, full = X.wins(old, EARLY), X.wins(old, FULL)
    se = lambda a, b: X.clustered_se({t: a[t] - b[t] for t in a})
    s1, s2 = se(early[RULE], early[LONG]), se(full[RULE], full[LONG])
    lines = [f"standard errors {s1:.3f} (test 1) and {s2:.3f} (test 2)",
             f"with a standard error of 0.040: {n.cdf(.12 / .04 - Z2):.2f} for a gain of 0.12, "
             f"{n.cdf(MARGIN / .04 - Z2):.2f} for 'enough' at a true difference of 0"]
    plain = exact(full[RULE], full[LONG], Z2)
    lines.append(f"earlier run, plain rule - examples, whole game: 97.5% interval {plain[0]:+.4f} to {plain[1]:+.4f}")
    lines += [f"test 1, true gain {d:+.2f}: shown with probability {n.cdf(d / s1 - Z2):.2f}" for d in (0.04, 0.06, 0.08, 0.12)]
    lines += [f"test 2, true difference {d:+.2f}: 'enough' with probability {n.cdf((d + MARGIN) / s2 - Z2):.2f}"
              for d in (-0.08, -0.04, 0.0, 0.03, 0.06)]
    return lines


def cmd_report(a) -> int:
    recs = X.rows(a.records)
    want = {(arm, t) for arm in ARMS for t in json.load(open(os.path.join(X.DATA, "units.json"), encoding="utf-8"))}
    have = [(r["arm"], X.task_of(r["unit"])) for r in recs]
    if len(have) != len(set(have)) or set(have) - want:
        sys.exit("duplicate or foreign episodes")
    if len(have) != len(want) and not a.incomplete:
        sys.exit(f"{len(have)} of {len(want)} episodes are recorded. Results are read only when the run is complete.")
    replay = X.rows(a.replay)
    with open(a.card, "rb") as f:
        raw = f.read()
    o = analyse(recs, replay, json.loads(raw), hashlib.sha256(raw).hexdigest())
    o["plays_without_a_result"] = X.tries_by_arm(a.records)
    if a.incomplete:
        o["incomplete"], o["answer"] = a.incomplete, "none: the run is incomplete"
    text = json.dumps(o, indent=1)
    print(text)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="rule, rule with usual places, and two examples")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("report")
    s.add_argument("--card", required=True, help="card.json of the run")
    s.add_argument("--records", required=True)
    s.add_argument("--replay", required=True)
    s.add_argument("--incomplete", metavar="REASON")
    s.add_argument("--json")
    s.set_defaults(f=cmd_report)
    s = sub.add_parser("power")
    s.set_defaults(f=lambda a: print("\n".join(power())) or 0)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
