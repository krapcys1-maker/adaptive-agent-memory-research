"""Descriptive reanalysis of public ALFWorld and TextCraft records (stdlib only)."""
from __future__ import annotations

import csv
import json
import math
import statistics
from collections import defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
A, B, C, D = "hard-v1", "rep-t20-v1b", "selfbank-v1", "rule-v2"
Q, TC = "qwen", "rt-swap-v1"
R, P, N, S = "retrieved_task", "placebo", "none", "retrieved_self"
T, U = "type_rule", "type_rule_bare"
ARMS = {
    A: (R, P, N, "experience_memory", "mismatched_type"),
    B: (R, P, N, "type_only", "entity_only"),
    C: (R, P, N, S),
    D: (R, P, N, S, T, U),
    Q: (R, P, N, S, T, U),
    TC: (R, P, N, "mismatched_target"),
}


def records(run):
    if run == Q:
        path = ROOT / "data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl"
        with path.open(encoding="utf-8") as f:
            for line in f:
                rec = json.loads(line)
                yield dict(rec["metrics"], unit=rec["unit"], arm=rec["arm"], solved=rec["solved"])
    else:
        env = "textcraft" if run == TC else "alfworld"
        path = ROOT / f"data/lab/autolab-{env}-api-haiku-{run}/per_unit.csv"
        with path.open(encoding="utf-8", newline="") as f:
            yield from csv.DictReader(f)


def parse(run, rows, expected):
    games, experts, ids, tokens = {}, {}, {}, defaultdict(dict)
    for row in rows:
        unit = row["unit"]
        game, arm = unit.split("~")[-1], row["arm"]
        arms = games.setdefault(game, {})
        if ids.setdefault(game, unit) != unit or arm in arms:
            raise ValueError(f"{run}: duplicate game or arm {game} {arm}")
        if run == TC:
            e = int(row["expert_steps"])
            if e <= 0 or experts.setdefault(game, e) != e:
                raise ValueError("inconsistent expert path")
            limit, horizon = (5 * e + 3) // 4, 2 * e
            if (limit, horizon) != (int(row["budget"]), int(row["horizon"])):
                raise ValueError("unexpected TextCraft budget")
        else:
            limit, horizon = 20, 30 if run == B else 50
            if int(row["t_star"]) != limit:
                raise ValueError("unexpected ALFWorld budget")
        win = int(row["won_step"]) if row["won_step"] not in (None, "") else None
        if (win is not None and not 1 <= win <= horizon) or int(row["steps"]) != (win or horizon):
            raise ValueError(f"{run}: invalid win or censored before horizon")
        if int(row["solved"]) != int(win is not None and win <= limit) or int(row.get("error", 0)):
            raise ValueError(f"{run}: inconsistent solved flag or row error")
        arms[arm] = win
        if run != Q:
            tokens[game][arm] = int(row["api_step0_input_tokens"])
    if len(games) != expected or any(set(a) != set(ARMS[run]) for a in games.values()):
        raise ValueError(f"{run}: incomplete or unexpected panel")
    return games, experts, tokens


def solved(arms, arm, limit):
    return int(arms[arm] is not None and arms[arm] <= limit)


def cluster(ds):
    """Equal weight per unique game, intercept-only CR1 by floor plan."""
    m = statistics.mean(ds.values())
    sums = defaultdict(float)
    for game, d in ds.items():
        floor = int(game.split("/")[-2].rsplit("-", 1)[1])
        sums[floor] += d - m
    g = len(sums)
    if g < 2:
        raise ValueError("need at least two floors")
    se = math.sqrt(g / (g - 1) * sum(v * v for v in sums.values())) / len(ds)
    return dict(n=len(ds), floors=g, diff=m, low=m - 1.96 * se, high=m + 1.96 * se)


def cluster_gap(first, rest):
    """Mean of one group minus the mean of the rest, CR1 by floor plan; a plan may hold games of both groups."""
    sums = defaultdict(float)
    means = []
    for sign, ds in ((1, first), (-1, rest)):
        means.append(statistics.mean(ds.values()))
        for game, d in ds.items():
            sums[int(game.split("/")[-2].rsplit("-", 1)[1])] += sign * (d - means[-1]) / len(ds)
    g, m = len(sums), means[0] - means[1]
    se = math.sqrt(g / (g - 1) * sum(v * v for v in sums.values()))
    return dict(n=len(first) + len(rest), floors=g, diff=m, low=m - 1.96 * se, high=m + 1.96 * se)


def heat(game):
    return game.split("/")[-2].startswith("pick_heat_then_place_in_recep-")


def pool(runs):
    if not (runs[A].keys() == runs[C].keys() == runs[D].keys() and runs[A].keys().isdisjoint(runs[B])):
        raise ValueError("unexpected game overlap")
    pooled, means = {}, {}
    for group, flag in (("heat", True), ("other", False)):
        for left, right in ((P, N), (R, P), (R, N)):
            ds = defaultdict(list)
            for run in (A, C, D, B):
                for game, arms in runs[run].items():
                    if heat(game) == flag:
                        ds[game].append(solved(arms, left, 20) - solved(arms, right, 20))
            means[group, left, right] = {k: statistics.mean(v) for k, v in ds.items()}
            pooled[f"{group}/{left}-{right}"] = cluster(means[group, left, right])
    for left, right in ((P, N), (R, P), (R, N)):
        pooled[f"gap/{left}-{right}"] = cluster_gap(means["heat", left, right], means["other", left, right])
    return pooled


def transitions(games, left, right, early, late):
    """Follow both directions of discordance at the early endpoint."""
    out = {}
    for a, b in ((left, right), (right, left)):
        wins = [x for g, x in games.items() if solved(x, a, early[g]) and not solved(x, b, early[g])]
        caught = sum(solved(x, b, late[g]) for g, x in games.items()
                     if solved(x, a, early[g]) and not solved(x, b, early[g]))
        out[a] = dict(only=len(wins), caught=caught, still_missing=len(wins) - caught)
    return out


def rule(games):
    curve = {a: [sum(solved(x, a, k) for x in games.values()) for k in range(1, 51)] for a in ARMS[D]}
    common = [x for x in games.values() if all(solved(x, a, 20) for a in (R, S, N, P))]
    steps, changes = {}, {}
    for a in (R, S, N, P):
        wins = [x[a] for x in games.values() if solved(x, a, 20)]
        steps[a] = dict(n=len(wins), mean=statistics.mean(wins),
                        common_n=len(common), common_mean=statistics.mean(x[a] for x in common))
    for a in (P, N, T, U):
        changes[a] = cluster({g: solved(x, R, 20) - solved(x, a, 20)
                               - solved(x, R, 50) + solved(x, a, 50) for g, x in games.items()})
    return dict(curve=curve, steps=steps, change=changes, none_at_limit=len(games) - curve[N][-1],
                transitions=transitions(games, R, N, dict.fromkeys(games, 20), dict.fromkeys(games, 50)))


def textcraft(games, experts):
    limits = {q: {g: (q * e + 3) // 4 for g, e in experts.items()} for q in range(4, 9)}
    curve = {a: [sum(solved(x, a, k[g]) for g, x in games.items()) for k in limits.values()]
             for a in ARMS[TC]}
    return dict(curve=curve, transitions=transitions(games, R, P, limits[5], limits[8]))


def report():
    panels = {k: parse(k, records(k), 240 if k == TC else 300) for k in ARMS}
    runs = {k: p[0] for k, p in panels.items()}
    if runs[D].keys() != runs[Q].keys():
        raise ValueError("different RULE-V2 games")
    tokens, counts = {}, {}
    for run, (_, _, t) in panels.items():
        if t:
            tokens[run] = {a: statistics.mean(x[a] - x[N] for x in t.values()) for a in (P, R)}
        if run in (A, B, C, D):
            xs = [x for g, x in runs[run].items() if heat(g)]
            counts[run] = dict(n=len(xs), **{a: sum(solved(x, a, 20) for x in xs) for a in (P, N, R)})
    return dict(heat_by_run=counts, pooled=pool(runs), haiku=rule(runs[D]), qwen=rule(runs[Q]),
                textcraft=textcraft(runs[TC], panels[TC][1]), added_input_tokens=tokens)


def plot(result):
    """Two panels with identical axes. The curves are empirical cumulative fractions."""
    colors = ("#006451", "#9d3e12", "#293f87", "#a52a62", "#685c3e", "#475569")
    styles = ("", "6 3", "", "2 3", "7 3 2 3", "10 4")
    svg = ['<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 920 420" role="img">',
           '<title>RULE-V2 cumulative success over 50 steps on 300 games per panel</title>',
           '<rect width="920" height="420" fill="white"/>',
           '<g font-family="sans-serif" font-size="13" fill="#192842">']
    for i, a in enumerate(ARMS[D]):
        x, y = 110 + 260 * (i % 3), 365 + i // 3 * 28
        svg.append(f'<path d="M{x} {y}h38" stroke="{colors[i]}" stroke-width="3" '
                   f'stroke-dasharray="{styles[i] or "none"}"/><text x="{x+46}" y="{y+5}">{a}</text>')
    for x, name, model in [(60, "haiku", "Claude Haiku 5.5"), (520, "qwen", "Qwen3-4B")]:
        svg.append(f'<text x="{x}" y="24" font-size="17" font-weight="bold">{model}</text>')
        for pct in range(0, 101, 25):
            y = 285 - 2.4 * pct
            svg.append(f'<path d="M{x} {y}h380" stroke="#dee3ea"/>'
                       f'<text x="{x-9}" y="{y+4}" text-anchor="end">{pct}%</text>')
        for k in range(0, 51, 10):
            svg.append(f'<text x="{x+7.6*k}" y="307" text-anchor="middle">{k}</text>')
        svg.append(f'<text x="{x+190}" y="331" text-anchor="middle">Step</text>'
                   f'<path d="M{x+152} 45v240" stroke="#787e8c" stroke-dasharray="4 3"/>')
        for i, a in enumerate(ARMS[D]):
            points = "".join(f"H{x+7.6*k:.1f}V{285-0.8*v:.1f}"
                             for k, v in enumerate(result[name]["curve"][a], 1))
            svg.append(f'<path d="M{x} 285{points}" stroke="{colors[i]}" stroke-width="2" '
                       f'stroke-dasharray="{styles[i] or "none"}" fill="none"/>')
    return "\n".join(svg + ["</g></svg>"])


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--svg", action="store_true", help="print the RULE-V2 plot instead of JSON")
    args = parser.parse_args()
    result = report()
    print(plot(result) if args.svg else json.dumps(result, indent=2, sort_keys=True))
