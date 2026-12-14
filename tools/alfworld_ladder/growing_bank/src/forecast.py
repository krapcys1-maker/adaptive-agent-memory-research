"""What the published RULE-V2 runs already say about a growing bank, and what eight chunks can detect. CPU only, no
model, standard library, about a minute. The numbers in ../PLAN.md come from this script.

    python forecast.py

1. Coverage. For the eight planned chunks: how often the two shown own runs have the task type of a held-out game, how
   often one of them found its object in a kind of place that also holds the held-out game's object (a "right place"),
   and how often the bank holds the same object and destination at all, after 50, 150 and 300 stream games.
2. Forecast. A linear fit on the published runs (solved ~ task type + games solved without help + own or expert runs
   + share of shown runs of the same type + right place) turns coverage into expected solve rates. The fit describes
   which games were won, and does not prove a cause, so the forecast is a guess to be tested. A second fit uses only
   the games played with own runs. Both look at the complete runs. The agent sees them trimmed, so a "right place" may
   be missing from what it is shown.
3. Power. Chance of each reading of the decision rule for a given true difference, with the chunk as the unit. The
   spread of the true difference between chunks is an assumption, so the same is shown for larger spreads.

Which stream games get won is drawn at random from the model's published win rate per task type (50 steps). A won run
is taken to have found its object in one of the kinds of place that hold it at the start.
"""
from __future__ import annotations

import collections
import json
import math
import os
import random
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import growing_agent as G  # noqa: E402
import stale_blocks as S  # noqa: E402

A, R = G.A, G.R
CONTRIB = os.path.join(R.LADDER, "..", "..", "data", "contrib")
MODELS = {"Qwen3.5-9B": "rulev2-qwen35-9b-kangtegong-b1-15", "Qwen3-4B": "rulev2-qwen3-4b-krapcys1-maker-b1-15"}
DRAWS = 5                # random draws of the wins per chunk
DISCORDANT = 92 / 300    # games that two kinds of shown runs decide differently (9B, own against expert runs)
BANK_SD = 0.025          # ASSUMED spread of the true difference between chunks. Part 2 gives 0.024, but it cannot
                         # know how much real runs of the same plan differ
OWN, EXPERT = "retrieved_self", "retrieved_task"


def jsonl(path: str) -> list:
    return [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]


def solve(X: list, y: list) -> list:
    """Least squares by the normal equations."""
    n = len(X[0])
    M = [[sum(r[i] * r[j] for r in X) for j in range(n)] + [sum(r[i] * v for r, v in zip(X, y))] for i in range(n)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(M[r][i]))
        M[i], M[p] = M[p], M[i]
        for r in range(n):
            if r != i:
                f = M[r][i] / M[i][i]
                M[r] = [a - f * b for a, b in zip(M[r], M[i])]
    return [M[i][n] / M[i][i] for i in range(n)]


def entry(task: str, goal: str, places: list) -> dict:
    return {"task": task, "goal": goal, "type": A.ttype_of(task), "places": places}


def features(game: dict, shown: list) -> tuple:
    """(share of shown runs with the game's task type, 1 if one of them found its object in a right place)."""
    same = sum(e["type"] == A.ttype_of(game["task"]) for e in shown) / A.CFG["k"]
    return same, float(any(p in game["holding"] for e in shown for p in e["places"]))


def pick(game: dict, bank: list, seed: int) -> list:
    """The two runs the V6 rule shows (same order and ties as A.choose_memory, without rendering)."""
    rng, gw = random.Random(A._h(game["task"], seed, "ret")), A.words(game["goal"])
    score = [(-len(gw & e["words"]) / max(1, len(gw | e["words"])), rng.random()) for e in bank]
    return [bank[i] for i in sorted(range(len(bank)), key=score.__getitem__)[:A.CFG["k"]]]


def fit(folder: str, heldout: dict, steps: int, arms: tuple = (OWN, EXPERT)) -> dict:
    recs, kinds = {}, sorted({A.ttype_of(t) for t in heldout})
    for r in jsonl(os.path.join(folder, "records.jsonl")):
        recs[(r["unit"].split("~", 1)[1], r["arm"])] = (G.won(r, steps), r["memory_sources"])
    banks = {OWN: jsonl(os.path.join(folder, "self_bank.jsonl")), EXPERT: jsonl(R.V6_BANK)}
    banks = {arm: {b["task"]: entry(b["task"], "", [S.rtype(p) for p, _ in S.places(b)]) for b in v}
             for arm, v in banks.items()}
    base = {t: (recs[(t, "none")][0] + recs[(t, "placebo")][0]) / 2 for t in heldout}
    X, y = [], []
    for t, game in heldout.items():
        for arm in arms:
            ok, shown = recs[(t, arm)]
            X.append([float(A.ttype_of(t) == k) for k in kinds] + [base[t]]
                     + [float(arm == EXPERT)] * (len(arms) - 1) + [*features(game, [banks[arm][s] for s in shown])])
            y.append(float(ok))
    b = solve(X, y)
    rate = {k: sum(v for t, v in base.items() if A.ttype_of(t) == k) / sum(A.ttype_of(t) == k for t in base) for k in kinds}
    return {"type": dict(zip(kinds, b)), "base": b[len(kinds)], "same_type": b[-2], "right_place": b[-1], "rate": rate,
            "games": base, **{arm: {t: recs[(t, arm)][0] for t in heldout} for arm in ("none", "placebo")}}


def chance(f: dict, game: dict, shown: list, base: float) -> float:
    same, place = features(game, shown)
    p = f["type"][A.ttype_of(game["task"])] + f["base"] * base + f["same_type"] * same + f["right_place"] * place
    return min(1.0, max(0.0, p))


def simulate(model: str, pool: dict, arms: tuple = (OWN, EXPERT)) -> list:
    folder = os.path.join(CONTRIB, MODELS[model])
    held = {g["task"]: g for g in pool["heldout"]}
    stream = {g["task"]: g for g in pool["stream"]}
    f20, f50 = fit(folder, held, 20, arms), fit(folder, held, 50, arms)
    print(f"\n{model}, fitted on {' and '.join(arms)}: share solved within 20 steps: "
          f"{f20['same_type']:+.2f} if both shown runs have the task "
          f"type, {f20['right_place']:+.2f} if one points to a right place")
    stage1, out = collections.defaultdict(list), []
    for r in jsonl(os.path.join(folder, "build_records.jsonl")):
        stage1[A.ttype_of(r["unit"].split("~", 1)[1])].append(r["metrics"]["won"])
    alone = {k: sum(v) / len(v) for k, v in stage1.items()}                # 50 steps, no memory, the 350 bank games

    def run_of(game, rng):
        e = entry(game["task"], game["goal"], [rng.choice(game["holding"])] if game["holding"] else [])
        return {**e, "words": A.words(game["goal"])}

    for chunk in range(1, G.CHUNKS + 1):
        p = G.plan(chunk, pool)
        for draw in range(DRAWS):
            rng = random.Random(G._key("forecast", model, chunk, draw))
            # nomem: the wins of an agent without memory on the same stream (not a condition of the study)
            grow, nomem, snap, start = [], [], {}, 0
            for end in G.ENDS:
                new = []
                for t in p["stream"][start:end]:
                    game, k = stream[t], A.ttype_of(t)
                    if rng.random() < alone[k]:
                        nomem.append(run_of(game, rng))
                    chance_now = chance(f50, game, pick(game, grow, chunk), alone[k]) if grow else alone[k]
                    if rng.random() < chance_now:
                        new.append(run_of(game, rng))
                grow, start = grow + new, end
                snap[f"grow@{end}"] = grow
            snap["nomem@300"] = nomem
            res = {c: (sum(f20[c][t] for t in p["heldout"]) / G.N_HELDOUT, 0, 0, 0, 0) for c in ("none", "placebo")}
            for cond in ("grow@50", "grow@150", "grow@300", "nomem@300"):
                bank, rows = snap[cond], []
                pairs = {S.target_and_dest(e["task"]) for e in bank}
                for t in p["heldout"]:
                    shown, k = pick(held[t], bank, chunk), A.ttype_of(t)
                    same, place = features(held[t], shown)
                    # half the game's own result without help, half its type's rate: one game is a noisy measure
                    b = (f20["games"][t] + f20["rate"][k]) / 2
                    rows.append((chance(f20, held[t], shown, b), same, place, S.target_and_dest(t) in pairs))
                res[cond] = (*(sum(c) / len(rows) for c in zip(*rows)), len(bank))
            out.append(res)
    return out


def mean_sd(v: list) -> tuple:
    m = sum(v) / len(v)
    return m, math.sqrt(sum((x - m) ** 2 for x in v) / (len(v) - 1))


def power(effect: float, bank_sd: float = BANK_SD, scale: float = 1.0, n_sim: int = 20000) -> dict:
    """Chance of each reading with CHUNKS chunks. One chunk's difference = the true one + the luck of its bank + the
    noise of N_HELDOUT paired games. `scale` multiplies the whole spread."""
    rng = random.Random(f"power|{effect}")
    sd = scale * math.sqrt(bank_sd ** 2 + (DISCORDANT - effect ** 2) / G.N_HELDOUT)
    n = collections.Counter()
    for _ in range(n_sim):
        iv = G.interval([rng.gauss(effect, sd) for _ in range(G.CHUNKS)])
        r = G.reading(iv["mean"], *iv["ci95"])
        n[r["difference"].replace("the bank after 300 games ", "").replace(" either way", "")] += 1
        n["worth it"] += r["collecting_from_50_to_300"] == "worth it"
    return {k: round(n[k] / n_sim, 3) for k in ("helps more", "less than 8 points", "helps less", "open", "worth it")}


def main() -> int:
    pool = G.games()
    for model, arms in (("Qwen3.5-9B", (OWN, EXPERT)), ("Qwen3.5-9B", (OWN,)), ("Qwen3-4B", (OWN, EXPERT))):
        out = simulate(model, pool, arms)
        print("bank        forecast  shown: same type  right place  same object+destination in bank  runs in bank")
        for c in ("none", "placebo", "grow@50", "grow@150", "grow@300", "nomem@300"):
            v = [sum(r[c][i] for r in out) / len(out) for i in range(5)]
            print(f"{c:<11} {v[0]:7.3f}" + (f"{v[1]:15.2f}{v[2]:14.2f}{v[3]:21.2f}{v[4]:24.0f}" if "@" in c else ""))
        for x, y in (("grow@300", "grow@50"), ("grow@300", "grow@150"), ("grow@300", "nomem@300")):
            m, sd = mean_sd([r[x][0] - r[y][0] for r in out])
            print(f"  {x} - {y}: {m:+.3f} (spread of the true difference between chunks {sd:.3f})")
    print(f"\nReadings with {G.CHUNKS} chunks of {G.N_HELDOUT} held-out games, by true difference grow@300 - grow@50")
    for name, kw in (("assumed spread between chunks 0.025", {}), ("spread between chunks 0.05", {"bank_sd": 0.05}),
                     ("whole spread doubled", {"scale": 2.0})):
        print(name)
        for e in (-0.08, 0.0, 0.035, 0.05, 0.065, 0.08, 0.092):
            print(f"  {e:+.3f}: {power(e, **kw)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
