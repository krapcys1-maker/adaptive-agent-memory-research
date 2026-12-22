"""Analysis of the confirmation on unused games, fixed before the run (../CONFIRM_PLAN.md). Standard library only.

    python confirm_analysis.py report --records records.jsonl --card card.json [--stopped "<why>"] [--json out.json]
    python confirm_analysis.py power

The unit is a game; its value is the share of wins over the repeats that count (`full_repeats`). `report` takes one
model, checks every record against the plan and the card, and needs the replay file next to the records.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import math
import os
import random
import re
import sys
from statistics import NormalDist

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("confirm_agent_for_analysis", os.path.join(HERE, "confirm_agent.py"))
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)
ARMS = ("none", "placebo", "random_same_type", "retrieved_task")
# (name, first arm, second arm, step limit): the four claims, tested together
CLAIMS = (("matching examples beat no memory, 20 steps", "retrieved_task", "none", 20),
          ("matching examples beat filler, 20 steps", "retrieved_task", "placebo", 20),
          ("matching examples beat random examples of the same task type, 20 steps", "retrieved_task",
           "random_same_type", 20),
          ("matching examples beat no memory, whole game of 50 steps", "retrieved_task", "none", 50))
ALPHA = 0.05 / len(CLAIMS)
MIN_GAMES = 150
FULL = 0.97                        # a repeat counts if this share of the games has all four arms in it
DESCRIBED = tuple((x, y, lim) for lim in (20, 50) for x, y in (
    ("placebo", "none"), ("random_same_type", "none"), ("random_same_type", "placebo"), ("retrieved_task", "placebo"),
    ("retrieved_task", "random_same_type")) if (x, y, lim) not in {c[1:] for c in CLAIMS})


def t_quantile(p: float, df: int) -> float:
    """Student t quantile by Cornish-Fisher expansion; exact to about 0.001 for df >= 10."""
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def split(unit: str) -> tuple:
    m = re.fullmatch(r"cf(\d)~(.+)", unit)
    if not m:
        raise ValueError(f"not a unit of this run: {unit}")
    return int(m[1]), m[2]


def task_type(task: str) -> str:
    return task.split("/")[1].split("-")[0]


def room(task: str) -> str:
    return task.split("/")[1].rsplit("-", 1)[1]


_RUNNERS: dict = {}


def runner_for(model: str):
    """The runner whose plan pins `model`: `confirm_agent.py` for its two Qwen models, otherwise the wrapper in this
    folder that adds the model (`confirm_<name>_agent.py`, such as `confirm_llama31_agent.py` of #463). A wrapper
    runs `confirm_agent.py` unchanged with its own weights and block table, so its copy of the runner checks the card."""
    if model in C.MODELS:
        return C
    for name in sorted(os.listdir(HERE)):
        if not re.fullmatch(r"confirm_\w+_agent\.py", name) or name == "confirm_agent.py":
            continue
        if name not in _RUNNERS:
            before = sys.modules.get("confirm_relevance_agent")          # the worker pool finds `episode` by this name
            spec = importlib.util.spec_from_file_location(f"confirm_analysis_{name[:-3]}", os.path.join(HERE, name))
            mod = importlib.util.module_from_spec(spec)
            spec.loader.exec_module(mod)
            if before is not None:
                sys.modules["confirm_relevance_agent"] = before
            _RUNNERS[name] = mod
        mod = _RUNNERS[name]
        if model in getattr(mod, "MODELS", {}):
            return mod.C
    raise ValueError(f"no runner of this plan pins the model {model}")


def check_records(recs: list, card: dict, replay: list) -> None:
    """One model, the settings of the plan, the runner of the card, the planned jobs, and a replay of these records."""
    model = card["settings"]["model"]
    try:
        K = runner_for(model)
    except ValueError:
        raise ValueError("the card is not of a run of this plan") from None
    plan = {(j["unit"], j["arm"]) for j in K.jobs_for(K.units(), list(ARMS))}
    want = {**K.FIXED, "model": model, "runner": card["runner"], "stage": K.PROGRAM}
    batch = hashlib.sha256(K.batch_text(K.jobs_for(K.units(), list(ARMS))).encode()).hexdigest()
    if model not in K.MODELS or card["batch_sha256"] != batch or card["games_sha256"] != K.GAMES_SHA256:
        raise ValueError("the card is not of a run of this plan")
    back = {}
    for x in replay:
        if (x["unit"], x["arm"]) in back:
            raise ValueError(f"two replays of {x['unit']} {x['arm']}")
        back[x["unit"], x["arm"]] = x
    seen = set()
    for r in recs:
        k, m = (r["unit"], r["arm"]), r["metrics"]
        if k in seen or k not in plan or r["seed"] != 0:
            raise ValueError(f"not a planned job, or twice: {k}")
        seen.add(k)
        got = {x: m.get(x) for x in want}
        if got != want:
            raise ValueError(f"{k} was played with {got}, the plan and the card say {want}")
        if k not in back or back[k]["record_sha256"] != K.record_digest(r):
            raise ValueError(f"the replay file does not belong to this record: {k}")
        if back[k]["ok"] is not True:
            raise ValueError(f"the episode did not replay to the same result: {k}")
    if set(back) != seen:
        raise ValueError("the replay file holds other episodes")


def shares(recs: list, limit: int) -> dict:
    """repeat -> game -> arm -> 0/1: won within `limit` steps. Complete games of a repeat only."""
    w = collections.defaultdict(lambda: collections.defaultdict(dict))
    for r in recs:
        rep, task = split(r["unit"])
        ws = r["metrics"]["won_step"]
        w[rep][task][r["arm"]] = int(ws is not None and ws <= limit)
    return {rep: {t: v for t, v in g.items() if len(v) == len(ARMS)} for rep, g in w.items()}


def full_repeats(recs: list, planned: int) -> int:
    """How many repeats count: the first ones, as long as each has at least 97% complete games; at least one."""
    w, n = shares(recs, 50), 0
    while n < C.REPEATS and len(w.get(n + 1, {})) >= FULL * planned:
        n += 1
    return max(n, 1)


def table(recs: list, limit: int, repeats: int) -> dict:
    """game -> arm -> share of wins, for games with all four arms in each of the repeats that count."""
    w = shares(recs, limit)
    games = set.intersection(*(set(w.get(r, {})) for r in range(1, repeats + 1)))
    return {t: {a: sum(w[r][t][a] for r in range(1, repeats + 1)) / repeats for a in ARMS} for t in sorted(games)}


def contrast(tab: dict, x: str, y: str, alpha: float, weights: dict | None = None) -> dict:
    """Mean paired difference. The interval is the wider of two: games independent, and games grouped by room (CR1,
    t with rooms - 1 degrees of freedom)."""
    d = {t: v[x] - v[y] for t, v in tab.items()}
    n = len(d)
    if n < 2:
        return {"n": n, "diff": None, "ci": None, "sign": 0}
    wt = {t: (weights[t] if weights else 1 / n) for t in d}
    mean = sum(wt[t] * d[t] for t in d)
    se1 = math.sqrt(n / (n - 1) * sum((wt[t] * (d[t] - mean)) ** 2 for t in d))
    g = collections.defaultdict(float)
    for t in d:
        g[room(t)] += wt[t] * (d[t] - mean)
    k = len(g)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) if k > 1 else float("inf")
    half = max(t_quantile(1 - alpha / 2, n - 1) * se1, t_quantile(1 - alpha / 2, max(k - 1, 1)) * se2)
    return {"n": n, "rooms": k, "diff": round(mean, 4), "ci": [round(mean - half, 4), round(mean + half, 4)],
            "sign": 1 if mean - half > 0 else -1 if mean + half < 0 else 0,        # from the unrounded limits
            "better": sum(v > 0 for v in d.values()), "worse": sum(v < 0 for v in d.values())}


def verdict(c: dict) -> str:
    if c["ci"] is None or c["n"] < MIN_GAMES:
        return "too few games, no verdict"
    return {1: "confirmed", -1: "contradicted", 0: "not confirmed, open"}[c["sign"]]


def type_weights(tab: dict) -> dict:
    """Every task type counts the same."""
    n = collections.Counter(task_type(t) for t in tab)
    return {t: 1 / (len(n) * n[task_type(t)]) for t in tab}


def by_type(tab: dict, repeats: int) -> dict:
    out = {}
    for ty in sorted({task_type(t) for t in tab}):
        rows = [v for t, v in tab.items() if task_type(t) == ty]
        out[ty] = {"games": len(rows), **{a: round(sum(v[a] for v in rows) * repeats) for a in ARMS}}
    return out


def analyse(recs: list) -> dict:
    meta = C.games()
    repeats = full_repeats(recs, len(meta))
    tabs = {lim: table(recs, lim, repeats) for lim in (20, 50)}
    two = {g["task"] for g in meta if g["two_places"]}
    out = {"games": len(tabs[20]), "planned_games": len(meta), "repeats_counted": repeats,
           "planned_repeats": C.REPEATS, "episodes": len(recs),
           "complete_games_by_repeat": {r: len(g) for r, g in sorted(shares(recs, 50).items())},
           "wins": {f"{lim} steps": {a: round(sum(v[a] for v in tab.values()) * repeats) for a in ARMS}
                    for lim, tab in tabs.items()}, "claims": [], "checks": [], "described": []}
    for name, x, y, lim in CLAIMS:
        c = contrast(tabs[lim], x, y, ALPHA)
        out["claims"].append({"claim": name, **c, "verdict": verdict(c)})
        out["checks"] += [
            {"check": name + "; every task type counts the same",
             **contrast(tabs[lim], x, y, 0.05, type_weights(tabs[lim]))},
            {"check": name + "; without games whose object starts in two places",
             **contrast({t: v for t, v in tabs[lim].items() if t not in two}, x, y, 0.05)}]
    for x, y, lim in DESCRIBED:
        out["described"].append({"first": x, "second": y, "steps": lim, **contrast(tabs[lim], x, y, 0.05)})
    out["wins_by_type"] = {f"{lim} steps": by_type(tab, repeats) for lim, tab in tabs.items()}
    out["length_against_matching_pair"] = {}
    for arm in ("placebo", "random_same_type"):
        d = [abs(r["metrics"]["block_length_diff"]) for r in recs if r["arm"] == arm
             and split(r["unit"])[0] <= repeats and split(r["unit"])[1] in tabs[20]]
        if d:
            out["length_against_matching_pair"][arm] = {"episodes_counted": len(d), "largest": max(d), "share_over_3_percent":
                                                        round(sum(x > 0.03 for x in d) / len(d), 4)}
    return out


def power(runs: int = 1000, seed: int = 1) -> list:
    """Share of simulated runs in which a claim is confirmed, with the real games and rooms and the rule above. On the
    logit scale: difficulty varies by game (sd 1.7) and room (sd 1), the gain varies by room (sd 0.5); the second arm
    wins 25%. The spread is an assumption."""
    rng, games, out = random.Random(seed), C.units(), []
    f = lambda x: 1 / (1 + math.exp(-x))
    wide = [rng.gauss(0, 2) for _ in range(4000)]

    def shift(target, extra=0.0):
        lo, hi, e = -8.0, 8.0, [rng.gauss(0, extra) for _ in wide]
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if sum(f(b + x + mid) for b, x in zip(wide, e)) / len(wide) < target else (lo, mid)
        return lo
    a = shift(0.25)
    for diff in (0.0, 0.05, 0.08, 0.10, 0.12, 0.15):
        b, hit = shift(0.25 + diff, 0.5), {1: 0, 3: 0}
        for _ in range(runs):
            hard, gain = collections.defaultdict(lambda: rng.gauss(0, 1)), collections.defaultdict(
                lambda: rng.gauss(0, 0.5))
            won = {}
            for t in games:
                h = hard[room(t)] + rng.gauss(0, 1.7)
                pa, pb = f(h + a), f(h + b + gain[room(t)])
                won[t] = [(rng.random() < pb, rng.random() < pa) for _ in range(3)]
            for rep in hit:
                tab = {t: {"x": sum(v[0] for v in w[:rep]) / rep, "y": sum(v[1] for v in w[:rep]) / rep}
                       for t, w in won.items()}
                hit[rep] += contrast(tab, "x", "y", ALPHA)["sign"] == 1
        out.append((diff, hit[1] / runs, hit[3] / runs))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("report")
    s.add_argument("--records", required=True, help="with the files of `run` and `replay` next to it")
    s.add_argument("--card", required=True)
    s.add_argument("--stopped", help="why the run ended before every job was played or given up")
    s.add_argument("--json")
    sub.add_parser("power")
    a = ap.parse_args(argv)
    if a.cmd == "power":
        for diff, one, three in power():
            print(f"{diff:+.2f}: 1 repeat {one:.2f}, 3 repeats {three:.2f}")
        return 0
    recs, card = C.V.read_jsonl(a.records), json.load(open(a.card, encoding="utf-8"))
    try:
        if open(a.records + ".card", encoding="utf-8").read().strip() != C.R.sha256(a.card):
            raise ValueError("the records belong to another card")
        check_records(recs, card, C.V.read_jsonl(a.records + ".replay.jsonl"))
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"no report: {e}")
    have, given_up = {C.V.key(r) for r in recs}, C.V.used_up(a.records)
    jobs = {C.V.key(j) for j in C.jobs_for(C.units(), list(ARMS))}
    left = {"given_up_after_3_errors": len(given_up - have), "never_finished": len(jobs - have - given_up),
            "starts_without_an_end": None}                       # None: the log of starts is not there
    starts = C.V.read_jsonl(a.records + ".started.jsonl")
    if starts:
        left["starts_without_an_end"] = len(starts) - len(recs) - len(C.V.read_jsonl(a.records + ".errors.jsonl"))
    if left["never_finished"] and not a.stopped:
        sys.exit(f"{left['never_finished']} jobs were neither played nor given up: finish the run or give --stopped")
    out = {"model": card["settings"]["model"], "gpu": card["gpu"], "stopped": a.stopped, "jobs": left, **analyse(recs)}
    text = json.dumps(out, indent=1)
    print(text)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
