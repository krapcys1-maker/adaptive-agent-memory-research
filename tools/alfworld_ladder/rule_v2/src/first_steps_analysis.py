"""Analysis of the first-steps test, fixed before the run (../FIRST_STEPS_PLAN.md). Standard library only.

    python first_steps_analysis.py report --card card.json --records records.jsonl \\
        --replay records.jsonl.replay.jsonl [--json out.json]
    python first_steps_analysis.py power

`report` refuses a run whose first round is incomplete, unless `--incomplete "<reason>"` is given: then there is no answer.
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("first_steps_relevance_analysis", os.path.join(HERE, "relevance_analysis.py"))
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)

NONE, NEW, FULL = ARMS = ("none", "retrieved_first5", "retrieved_task")
X.ARMS = ARMS                                        # for the count of plays without a result
ROUNDS = {"first1~": ARMS, "first2~": (NEW, FULL)}
SHOWN, EARLY, LATE = 5, 20, 50
MARGIN = 0.08                                        # losing less than this counts as enough
Z2 = NormalDist().inv_cdf(1 - 0.05 / 2 / 2)          # two planned tests share a 5% error: 97.5% intervals
Z95 = X.Z95
STAGE = "first-steps-v1"
SETTINGS = {"prompt": "v6", "max_steps": LATE, "t_star": EARLY, "model": "Qwen/Qwen3-4B-Instruct-2507-FP8",
            "temperature": 0.7, "max_tokens": 2048, "min_tokens": 8}
ROWS = {("enough", True): "five steps with the examples are enough, and the examples help",
        ("enough", False): "five steps with the examples lose little, but a gain over no memory was not shown",
        ("worse", True): "five steps with the examples help, but less than in every step",
        ("worse", False): "five steps with the examples are worse than every step; no gain over no memory was shown",
        ("open", True): "five steps with the examples help; whether that is enough is open",
        ("open", False): "this run cannot tell"}


def units() -> set:
    with open(os.path.join(X.DATA, "units.json"), encoding="utf-8") as f:
        return set(json.load(f))


def prefix_of(unit: str) -> str:
    return unit.split("~", 1)[0] + "~"


def record_sha(record: dict) -> str:
    return hashlib.sha256(json.dumps(record, sort_keys=True).encode()).hexdigest()


def check_records(recs: list, replay: list, card: dict, card_sha: str) -> None:
    """Only episodes of the run described by the card, with the planned settings and the planned number of steps with the
    examples, and for each of them one replay of exactly this record."""
    if card.get("program") != STAGE or card.get("settings") != SETTINGS or not card.get("runner") or card.get("shown_steps") != SHOWN:
        raise ValueError(f"the card does not describe the planned run of {STAGE}")
    want, games = {**SETTINGS, "stage": STAGE, "runner": card["runner"], "card_sha256": card_sha}, units()
    for r in recs:
        m = r["metrics"]
        if r["arm"] not in ROUNDS.get(prefix_of(r["unit"]), ()) or X.task_of(r["unit"]) not in games or int(r["seed"]) != 0 \
                or {k: m.get(k) for k in want} != want:
            raise ValueError(f"a record is not from the run of the card: {r['unit']} {r['arm']}")
        if m["memory_steps"] != {NONE: 0, NEW: min(m["steps"], SHOWN), FULL: m["steps"]}[r["arm"]]:
            raise ValueError(f"wrong number of steps with the examples: {r['unit']} {r['arm']}")
    a = sorted((r["unit"], r["arm"], record_sha(r)) for r in recs)
    if a != sorted((x["unit"], x["arm"], x.get("record_sha256", "")) for x in replay) or len({x[:2] for x in a}) != len(a):
        raise ValueError("the replay needs exactly one line for every episode, made from these records")


def plays(recs: list, limit: int) -> dict:
    """(round, arm) -> game -> 1 if won within `limit` steps."""
    out: dict = {(p, a): {} for p, arms in ROUNDS.items() for a in arms}
    for r in recs:
        ws = r["metrics"]["won_step"]
        out[prefix_of(r["unit"]), r["arm"]][X.task_of(r["unit"])] = int(ws is not None and ws <= limit)
    return out


def pairs(w: dict, a: str, b: str, prefix: str = "first1~") -> dict:
    """game -> a - b in one round, for the games that have both."""
    x, y = w[prefix, a], w[prefix, b]
    return {t: x[t] - y[t] for t in x if t in y}


def interval(d: dict, z: float) -> tuple:
    """(mean, low, high): the wider of the interval with independent games and the one clustered by floor plan."""
    n, m = len(d), sum(d.values()) / len(d)
    se = max(math.sqrt(sum((v - m) ** 2 for v in d.values()) / (n - 1) / n), X.clustered_se(d))
    return m, m - z * se, m + z * se


def shown(d: dict, z: float) -> dict:
    m, lo, hi = interval(d, z)
    return {"games": len(d), "diff": round(m, 4), "ci": [round(lo, 4), round(hi, 4)]}


def enough(ci: tuple) -> str:
    return "enough" if ci[0] > -MARGIN else "worse" if ci[1] < 0 else "open"


def analyse(recs: list, replay: list, card: dict, card_sha: str) -> dict:
    """The answer and every table come from round 1, where each game counts once in each arm. Round 2 only adds an estimate:
    how far it gets depends on how long the games of round 1 took, and won games are shorter."""
    check_records(recs, replay, card, card_sha)
    at = {T: plays(recs, T) for T in (EARLY, LATE)}
    late = at[LATE]
    games = set(late["first1~", NONE])
    if any(set(late["first1~", a]) != games for a in ARMS) or len(games) < 2:
        raise ValueError("round 1 needs all three arms of every game that is read, and at least two games")
    bad = [x for x in replay if not x["ok"]]
    out: dict = {"won": {p + a: {"games": len(late[p, a]), **{str(T): sum(at[T][p, a].values()) for T in at}} for p, a in late},
                 "replay": {"episodes": len(replay), "not_reproduced": len(bad)}}
    known = interval(pairs(at[EARLY], FULL, NONE), Z95)
    one, two = interval(pairs(late, NEW, FULL), Z2), interval(pairs(late, NEW, NONE), Z2)
    out["known_effect"] = shown(pairs(at[EARLY], FULL, NONE), Z95)
    out["test 1: first five steps - every step, 50 steps"] = shown(pairs(late, NEW, FULL), Z2)
    out["test 2: first five steps - no memory, 50 steps"] = shown(pairs(late, NEW, NONE), Z2)
    valid = known[1] > 0 and not bad
    out["answer"] = ROWS[enough(one[1:]), two[1] > 0] if valid else "not read: the known effect or the replay failed"
    out["descriptive_95"] = {f"{a} - {b}, {T} steps": shown(pairs(at[T], a, b), Z95)
                             for T in at for a, b in ((NEW, FULL), (NEW, NONE), (FULL, NONE))}
    again = pairs(late, NEW, FULL, "first2~")
    if len(again) > 1:
        first = pairs(late, NEW, FULL)
        both = {t: (first[t] + again[t]) / 2 if t in again else first[t] for t in first}
        out["round_2_no_verdict"] = {"round 2 alone, first five - every step, 50 steps": shown(again, Z95),
                                     "both rounds, mean per game": shown(both, Z95)}

    def rate(w: dict, arm: str, keep) -> list:
        v = [x for t, x in w["first1~", arm].items() if keep(t)]
        return [sum(v), len(v)]
    out["won_and_played_by_type"] = {k: {str(T): {a: rate(at[T], a, lambda t: X.task_type(t) == k) for a in ARMS} for T in at}
                                     for k in sorted(set(map(X.task_type, games)))}
    got = {(x["unit"], x["arm"]): x["target_pickup_step"] for x in replay}
    out["won_and_played_by_object_picked_up_by_step_5"] = {     # picked up once; it may have been put down again
        name: {a: rate(late, a, lambda t, a=a: ((got["first1~" + t, a] or 99) <= SHOWN) is want) for a in ARMS}
        for name, want in (("yes", True), ("no", False))}
    cost = {}
    for a in ARMS:
        m = [r["metrics"] for r in recs if r["arm"] == a and prefix_of(r["unit"]) == "first1~"]
        won, steps = sum(x["won_step"] is not None for x in m), sum(x["steps"] for x in m)
        cost[a] = {"tokens_per_game": round(sum(x["tokens"] for x in m) / len(m)),
                   "tokens_per_win": round(sum(x["tokens"] for x in m) / won) if won else None,
                   "steps_per_game": round(steps / len(m), 1),
                   **{k + "_per_step": round(sum(x[k] for x in m) / steps, 4)
                      for k in ("untagged_not_truncated", "truncated", "invalid_actions")}}
    out["cost_and_format"] = cost
    return out


def power() -> list:
    """Normal approximation, each test on its own. The standard error is assumed: it is that of `retrieved_task` - `none`
    at 50 steps in the earlier runs of Qwen3-4B on these games (0.030 to 0.038 in four runs)."""
    n, s = NormalDist(), .033
    lines = [f"assumed standard error {s}"]
    for d in (-.12, -.08, -.04, 0., .03):
        lines.append(f"first five - every step {d:+.2f}: enough {n.cdf((d + MARGIN) / s - Z2):.2f}, worse {n.cdf(-d / s - Z2):.2f}")
    return lines + [f"first five - no memory {d:+.2f}: shown {n.cdf(d / s - Z2):.2f}" for d in (.04, .08, .12)]


def cmd_report(a) -> int:
    recs = X.rows(a.records)
    have = [(r["unit"], r["arm"]) for r in recs]
    first = {("first1~" + t, arm) for t in units() for arm in ARMS}
    known = set(have)
    if len(have) != len(known):
        sys.exit("duplicate episodes")
    missing = len(first - known)
    if missing and not a.incomplete:
        sys.exit(f"{missing} of {len(first)} episodes of round 1 are missing. Results are read only when round 1 is complete.")
    if missing:                                     # described on the games that have all three arms
        whole = {t for t in units() if all(("first1~" + t, arm) in known for arm in ARMS)}
        if len(whole) < 2:
            sys.exit(f"{len(have)} episodes, {len(whole)} games with all three arms: nothing to describe")
        recs = [r for r in recs if X.task_of(r["unit"]) in whole]
    names = {(r["unit"], r["arm"]) for r in recs}
    with open(a.card, "rb") as f:
        raw = f.read()
    o = analyse(recs, [x for x in X.rows(a.replay) if not missing or (x["unit"], x["arm"]) in names], json.loads(raw),
                hashlib.sha256(raw).hexdigest())
    o["plays_without_a_result"] = X.tries_by_arm(a.records)
    if missing:
        o["incomplete"], o["answer"] = a.incomplete, "none: round 1 is incomplete"
    text = json.dumps(o, indent=1)
    print(text)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="two examples in the first five steps, in every step, or never")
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
