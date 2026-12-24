"""Analysis of the failure-note test, fixed before the run (../FAILURE_NOTE_PLAN.md). Standard library only.

    python failure_note_analysis.py technical|report --records records.jsonl --card card.json [--stopped "<why>"]
                                    [--json out.json]                                       (--json: report only)
    python failure_note_analysis.py power

The unit is a game; its value in a condition is the share of wins over the repeats that count. One model at a time. The
checks of the records, the intervals and the command line are those of `wording_analysis.py` (unchanged).
"""
from __future__ import annotations

import argparse
import collections
import importlib.util
import json
import math
import os
import random
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


N = _load("failure_note_agent_for_analysis", "failure_note_agent.py")
S = _load("failure_note_wording_analysis", "wording_analysis.py")
W, F = N.W, S.F
CELLS = tuple(("a", x) for x in N.ARMS)
ALPHA = 0.05 / 3                                                  # three claims, tested together, each model alone
FULL_GAMES = 174                                                  # a repeat counts from 97% of the 179 games
MIN_GAMES = 164                                                   # three repeats with 5 games missing each leave 164
SAME = 0.10                                                       # "about the same": the whole interval within this
HIGH = 0.85                                                       # from here a tie says little: no room to differ
YES, NO, OPEN, NONE, CLOSE = "first wins more", "first wins fewer", "open", S.NONE, "about the same"
STOPPED = ("limit of money: ", "broken off: ")                    # the only reasons for a run with jobs left, see the plan
FACT, BAN, ADVICE, CARD, FILLER = "note_fact", "note_ban", "note_advice", "type_rule", "placebo"
NAMES = {FACT: "the plain fact", BAN: "the ban", ADVICE: "the advice", CARD: "the card of steps", FILLER: "filler"}


def minus(x, y):
    return lambda c: c["a", x] - c["a", y]


# (name, first, second); all at 50 steps, two-sided
CLAIMS = (("1. the plain fact against filler", FACT, FILLER), ("2. the plain fact against the advice", FACT, ADVICE),
          ("3. the ban against the advice", BAN, ADVICE))
DESCRIBED = tuple((x, y, lim) for lim in (20, 50) for x, y in (
    (FACT, FILLER), (BAN, FILLER), (ADVICE, FILLER), (CARD, FILLER), (FACT, ADVICE), (BAN, ADVICE), (BAN, FACT),
    (FACT, CARD), (BAN, CARD), (ADVICE, CARD)))
_1 = {YES: "Writing down the mistake as a plain fact wins more games than filler.",
      OPEN: "It is not shown that writing down the mistake as a plain fact wins more games than filler.",
      NO: "Writing down the mistake as a plain fact wins fewer games than filler."}
_2 = {YES: "The plain fact wins more games than the advice.",
      NO: "The plain fact wins fewer games than the advice.",
      CLOSE: "The plain fact and the advice win about the same number of games (less than 10 points apart).",
      OPEN: "Whether the plain fact or the advice wins more games stays open."}
_3 = {YES: "The ban wins more games than the advice.", NO: "The ban wins fewer games than the advice.",
      CLOSE: "The ban and the advice win about the same number of games (less than 10 points apart).",
      OPEN: "Whether the ban or the advice wins more games stays open."}


def compare(tab: dict, x: str, y: str) -> dict:
    """The difference x - y with its interval; `within`: the whole interval lies inside -10 to +10 points. Like `sign`,
    this comes from the limits before rounding: shifted by 10 points, the interval must exclude 0 on both sides."""
    f = minus(x, y)
    up, down = (S.contrast(tab, lambda c, s=s: float(f(c)) + s, ALPHA)["sign"] for s in (SAME, -SAME))
    return {**S.contrast(tab, f, ALPHA), "within": up > 0 > down}


def verdict(c: dict, two_sided: bool) -> str:
    """For claims 2 and 3 a difference that is not shown is split: the whole interval within 10 points, or open. A
    shown difference stays one, also if it is small."""
    if c["n"] < MIN_GAMES or c["ci"] is None:
        return NONE
    if c["sign"]:
        return YES if c["sign"] > 0 else NO
    return CLOSE if two_sided and c["within"] else OPEN


def reading(v: list) -> str:
    """The sentences of the plan for the three verdicts of one model."""
    return " ".join(t.get(x, f"No verdict on claim {i}.") for i, (t, x) in enumerate(zip((_1, _2, _3), v), 1))


def remarks(tab: dict, verdicts: list) -> str:
    """The sentences that must follow a verdict on claim 2 or 3 so that it is not read as more than it is (see the plan)."""
    out, share = [], means(tab)
    for (_, x, y), v, c in zip(CLAIMS[1:], verdicts[1:], (compare(tab, x, y) for _, x, y in CLAIMS[1:])):
        both = f"{NAMES[x]} and {NAMES[y]}"
        if v == CLOSE and not any(compare(tab, a, FILLER)["sign"] > 0 for a in (x, y)):
            out.append(f"Neither {NAMES[x]} nor {NAMES[y]} is shown to win more games than filler.")
        if v == CLOSE and min(share[x], share[y]) >= HIGH:
            out.append(f"With {both} at least {HIGH:.0%} of the games are won, so there was little room for a difference.")
        if v in (YES, NO) and c["within"]:
            out.append(f"The difference between {both} is small (less than 10 points).")
    return " ".join(out)


def groups() -> dict:
    meta = W.games()

    def own(t):
        return W.parse_goal(meta[t]["goal"])
    return {"cleaning": lambda t: own(t)[1] == "clean", "cooling": lambda t: own(t)[1] == "cool",
            **{f"note {n['id']} ({n['object']})": lambda t, n=n: N.note_for(t)["id"] == n["id"] for n in N.notes()},
            "goal line unchanged": lambda t: own(t)[0] == "a",
            "goal line rewritten to this form": lambda t: own(t)[0] == "n",
            "without games whose object starts in two places": lambda t: not meta[t]["two_places"]}


def means(tab: dict) -> dict:
    return {x: round(float(sum(c["a", x] for c in tab.values()) / len(tab)), 4) if tab else None for x in N.ARMS}


def analyse(recs: list, replay: list) -> dict:
    planned, repeats = len(W.units()), S.full_repeats(recs)
    tabs = {lim: S.table(recs, S.won_within(lim), repeats) for lim in (20, 50)}
    n = len(tabs[50])
    out = {"games": n, "planned_games": planned, "repeats_counted": repeats, "episodes": len(recs),
           "complete_games_by_repeat": {r: len(g) for r, g in sorted(S.by_repeat(recs, lambda r: 0).items())},
           "share_of_wins": {f"{lim} steps": means(t) for lim, t in tabs.items()}, "claims": [], "checks": []}
    for i, (name, x, y) in enumerate(CLAIMS):
        c = compare(tabs[50], x, y)
        out["claims"].append({"claim": name, "first": x, "second": y, **c, "verdict": verdict(c, i > 0),
                              **S.details(tabs[50], minus(x, y), ALPHA, planned - n, 1)})
        out["checks"] += [{"check": f"{name}; {g}", **S.contrast({t: v for t, v in tabs[50].items() if ok(t)}, minus(x, y), 0.05)}
                          for g, ok in groups().items()]
    verdicts = [c["verdict"] for c in out["claims"]]
    out["what_we_write"] = " ".join(x for x in (reading(verdicts), remarks(tabs[50], verdicts) if n else "") if x)
    if not n:
        return out
    out["described"] = [{"first": x, "second": y, "steps": lim, **S.contrast(tabs[lim], minus(x, y), 0.05)}
                        for x, y, lim in DESCRIBED]
    step = {(x["unit"], x["arm"]): x["stages"] for x in replay}
    out["share_of_all_episodes_that_reached"] = {
        k: means(S.table(recs, lambda r, k=k: int(step[r["unit"], r["arm"]][k] is not None), repeats)) for k in W.STAGES}
    out["share_of_all_episodes_lost_after_a_skipped_transform"] = {
        f"{lim} steps": means(S.table(recs, S.skipped_transform(lim), repeats)) for lim in tabs}
    out["process"] = S.process(recs, set(tabs[50]), repeats)
    out["length_against_the_walkthroughs"] = {x: max(abs(r["metrics"]["block_length_diff"]) for r in recs if r["arm"] == x)
                                              for x in N.ARMS}
    return out


# --- chance to find a difference -----------------------------------------------------------------------------------------
# share of wins: filler, fact, ban, advice, card
SCENARIOS = (("no note helps", (.15, .15, .15, .15, .60)), ("all three help the same, low start", (.10, .45, .45, .45, .60)),
             ("all three help the same, high start", (.20, .60, .60, .60, .70)),
             ("fact 8 points behind", (.15, .42, .50, .50, .60)), ("fact 10 points behind", (.15, .40, .50, .50, .60)),
             ("fact 12 points behind", (.15, .38, .50, .50, .60)), ("fact 15 points behind", (.15, .35, .50, .50, .60)),
             ("the fact adds 8 to filler", (.15, .23, .50, .50, .60)), ("the fact adds 12 to filler", (.15, .27, .50, .50, .60)))
# spread on the logit scale (by game, by room): how hard a game is, how much any note helps there, and the part of one form
SPREAD = {"hard": (1.4, 1.0), "note": (2.0, 0.8), "form": (1.0, 0.4)}


def power(runs: int = 1000, seed: int = 1, scenarios=SCENARIOS, repeats=(3, 2, 1), games: int | None = None) -> list:
    """Share of simulated runs with each verdict, with the real games and rooms and the rules above. The spread is an
    assumption; `sd` is the standard deviation of the difference fact - advice per game that it leads to."""
    rng, out = random.Random(seed), []
    z = [rng.gauss(0, 1) for _ in range(4000)]

    def logistic(x):
        return 1 / (1 + math.exp(-x))

    def shift(target, sd):
        lo, hi = -12.0, 12.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if sum(logistic(sd * d + mid) for d in z) / len(z) < target else (lo, mid)
        return lo

    def wide(*parts):
        return math.sqrt(sum(s * s for k in parts for s in SPREAD[k]))
    arms = (FILLER, FACT, BAN, ADVICE, CARD)
    for name, p in scenarios:
        base = [shift(q, wide("hard") if i == 0 else wide("hard", "note", "form")) for i, q in enumerate(p)]
        hit, sd = {r: collections.Counter() for r in repeats}, {r: 0.0 for r in repeats}
        for _ in range(runs):
            room = collections.defaultdict(lambda: [rng.gauss(0, SPREAD["hard"][1]), rng.gauss(0, SPREAD["note"][1]),
                                                    *(rng.gauss(0, SPREAD["form"][1]) for _ in range(4))])
            won = {}
            for t in W.units() if games is None else rng.sample(W.units(), games):
                h = room[F.room(t)]
                hard, note = h[0] + rng.gauss(0, SPREAD["hard"][0]), h[1] + rng.gauss(0, SPREAD["note"][0])
                q = [logistic(b + hard + (note + h[i + 1] + rng.gauss(0, SPREAD["form"][0]) if i else 0))
                     for i, b in enumerate(base)]
                won[t] = [[rng.random() < x for x in q] for _ in range(max(repeats))]
            for rep in repeats:
                tab = {t: {("a", k): sum(v[i] for v in w[:rep]) / rep for i, k in enumerate(arms)} for t, w in won.items()}
                for i, (_, x, y) in enumerate(CLAIMS):
                    hit[rep][f"claim {i + 1}: {verdict(compare(tab, x, y), i > 0)}"] += 1
                d = [minus(FACT, ADVICE)(c) for c in tab.values()]
                m = sum(d) / len(d)
                sd[rep] += math.sqrt(sum((v - m) ** 2 for v in d) / (len(d) - 1)) / runs
        out += [{"scenario": name, "repeats": rep, "games": games or len(W.units()), "sd": round(sd[rep], 2),
                 **{k: round(v / runs, 3) for k, v in sorted(hit[rep].items())}} for rep in repeats]
    return out


# `wording_analysis.py` looks these up when it runs, in this private copy only
S.W, S.CELLS, S.FULL_GAMES, S.MIN_GAMES, S.analyse = W, CELLS, FULL_GAMES, MIN_GAMES, analyse


def jobs_left(records: str) -> int:
    """How many planned episodes were neither played nor given up after three errors."""
    have = {W.V.key(r) for r in W.V.read_jsonl(records)}
    return len({W.V.key(j) for j in W.jobs_for(W.units())} - have - W.V.used_up(records))


def closed(records: str, stopped: str | None) -> bool:
    return not jobs_left(records) or (stopped or "").startswith(STOPPED)


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv[:1] in (["technical"], ["report"]):
        ap = argparse.ArgumentParser()
        ap.add_argument("cmd")
        ap.add_argument("--records", required=True)
        ap.add_argument("--stopped", help=f"why jobs are left; starts with one of {STOPPED}")
        a, rest = ap.parse_known_args(argv)
        done = closed(a.records, a.stopped)
        if a.cmd == "report" and not done:
            sys.exit(f"no report: {jobs_left(a.records)} jobs are left; --stopped must start with one of {STOPPED}")
        if a.cmd == "report":
            return S.main(argv)
        bad = S.main(["technical", "--records", a.records, *rest])
        return bad or (0 if done else 3)                              # 3: correct so far, but not closed
    if argv[:1] != ["power"]:
        sys.exit(__doc__)
    ap = argparse.ArgumentParser()
    ap.add_argument("cmd")
    ap.add_argument("--runs", type=int, default=1000)
    a = ap.parse_args(argv)
    for x in power(a.runs):
        print(json.dumps(x))
    return 0


if __name__ == "__main__":
    sys.exit(main())
