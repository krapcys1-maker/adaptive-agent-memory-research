"""Check the data of this folder and recompute every number of the README. Needs numpy, about 20 seconds:

    python -B data/lab/alfworld-lesson-when-300-qwen3-4b/check.py            # compare with numbers.txt
    python -B data/lab/alfworld-lesson-when-300-qwen3-4b/check.py --write    # write numbers.txt"""
import collections
import gzip
import json
import re
import sys
from pathlib import Path
from statistics import NormalDist

import numpy as np

HERE = Path(__file__).resolve().parent
RUN = "060cb9bf3d6e7736"
LEVEL = 1 - .05 / 3
DRAWS = 10000
PLAYS = {"cleaning": {("clean", "control"): 1, ("clean", "lesson"): 1, ("clean", "neutral"): 2, ("clean", "words"): 2, ("clean", "when"): 2},
         "heating": {(s, v): n for s in ("clean", "cool") for v, n in (("control", 1), ("neutral", 2), ("when", 2))}}
LESSON = {"clean": "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean.",
          "cool": "the object only counts as cool after you cool it in the fridge, even if it looks cool."}
OPENING = {"when": ("when the task asks for a {} object: ", "if you are asked for a {} object: ", "in tasks that ask for a {} object: "),
           "words": ("some tasks ask you for a {} object: ", "some tasks here ask for a {} object: ", "there are tasks asking for a {} object: "),
           "neutral": ("this is what was written down that day: ", "here is what was noted on that day: ", "the note from that day reads as follows: "),
           "lesson": ("", "", "")}
CONTROL = "the {} was not found in any of the places that were searched on that day."
both = lambda a, b: tuple(((s, a), (s, b)) for s in ("clean", "cool"))  # noqa: E731
clean = lambda a, b: ((("clean", a), ("clean", b)),)  # noqa: E731
cool = lambda a, b: ((("cool", a), ("cool", b)),)  # noqa: E731
PLANNED = {"1. fits: when - neutral": ("cleaning", clean("when", "neutral")), "2. does not fit: when - neutral": ("heating", both("when", "neutral")), "3. fits: when - words": ("cleaning", clean("when", "words"))}
DESCRIBED = {**{f"cleaning: {a} - {b}": ("cleaning", clean(a, b)) for a, b in (("when", "lesson"), ("words", "neutral"), ("neutral", "lesson"), ("when", "control"), ("neutral", "control"), ("lesson", "control"))},
             **{f"heating, lesson about {n}: {a} - {b}": ("heating", f(a, b)) for n, f in (("cleaning", clean), ("cooling", cool)) for a, b in (("when", "neutral"), ("when", "control"), ("neutral", "control"))}}
room = lambda t: t.split("/")[1].rsplit("-", 1)[1]  # noqa: E731


def need(condition, message):
    """An assert that python -O does not switch off."""
    if not condition:
        raise ValueError(message)


def lines(name):
    return [json.loads(x) for x in gzip.decompress((HERE / name).read_bytes()).decode("utf-8").splitlines()]


def load():
    return {"games": lines("games.jsonl.gz"), "plays": lines("plays.jsonl.gz")}


def goal_state(p, goal):
    """Follow the wanted object through the replies: was one put at the goal ready (cleaned or heated), ever and at the first put, and is the last reply a put?"""
    word, thing, place = re.fullmatch(r"put a (clean|hot) (\w+) in (\w+)", goal).groups()
    step, ready, puts = {"clean": "clean", "hot": "heat"}[word], set(), []
    for reply in p["replies"]:
        reply = reply.lower()
        if m := re.match(rf"you (clean|cool|heat) the ({thing} \d+) using the ", reply):
            ready = ready | {m[2]} if m[1] == step else ready - {m[2]} if {m[1], step} == {"cool", "heat"} else ready
        elif m := re.match(rf"you move the ({thing} \d+) to the {place} \d+", reply):
            puts.append(m[1] in ready)
    last = p["replies"][-1].lower()
    return {"step": bool(ready), "ready put": any(puts), "first": puts[0] if puts else None, "last is step": bool(re.match(rf"you {step} the {thing} \d+ ", last)), "last is put": bool(re.match(rf"you move the {thing} \d+ to the {place} ", last))}


def check(d):
    """Is every play there once, are the notes what the README says, and does every win follow from the replies of the game?"""
    games = {g["task"]: g for g in d["games"]}
    need(len(games) == len(d["games"]) == 300 and [sum(g["kind"] == k for g in games.values()) for k in PLAYS] == [150, 150], "300 games expected")
    for g in games.values():
        need(g["task"].startswith("train/") and {tuple(v.split(":")) for v in g["notes"]} == set(PLAYS[g["kind"]]), "a game of another split or with other versions")
        rest = {tuple(x for x in n if "you played another game" not in x) for n in g["notes"].values()}
        need(len(rest) == 1 and {len(n) for n in g["notes"].values()} == {len(next(iter(rest))) + 1}, "the notes about places differ between the versions")
        for key, n in g["notes"].items():
            subject, version = key.split(":")
            thing, place = g["lost_game"][subject]
            said = CONTROL.format(thing) if version == "control" else OPENING[version][g["wording"] - 1].format(subject) + LESSON[subject]
            line = next(x for x in n if "you played another game" in x)
            need(re.fullmatch(r"- Day \d+: " + re.escape(f"you played another game and did not solve it. Task: put a {subject} {thing} in {place}. Note: {said}"), line), "the note is not the one of the README")
    have = [(p["task"], p["lesson"], p["version"], p["repeat"]) for p in d["plays"]]
    need(len(have) == len(set(have)) == 2700 and set(have) == {(t, *v, n) for t, g in games.items() for v, k in PLAYS[g["kind"]].items() for n in range(1, k + 1)}, "the run is not complete")
    ends = collections.Counter()
    for p in d["plays"]:
        g, n = games[p["task"]], len(p["actions"])
        need(p["run"] == RUN and len(p["replies"]) == n and 1 <= n <= 20 and (p["won"] or n == 20), "a play of another run or of a wrong length")
        s = goal_state(p, g["goal"])
        if p["won"]:
            need(s["step"] and (s["ready put"] and s["last is put"] or s["last is step"] and g["same_object_in_two_places"]), "a win does not follow from the replies")
            ends["put" if s["last is put"] else "step"] += 1
        else:
            need(not s["ready put"], "a loss although the goal was reached")
    return ends


def t_quantile(p, v):
    z = NormalDist().inv_cdf(p)
    return z + (z**3 + z) / (4 * v) + (5 * z**5 + 16 * z**3 + 3 * z) / (96 * v**2) + (3 * z**7 + 19 * z**5 + 17 * z**3 - 15 * z) / (384 * v**3)


def interval(d, rooms, level):
    """The wider of two bootstraps, over games and over rooms; the one over rooms is widened for their small number, as fixed in the plan."""
    d, (names, which) = np.asarray(d, float), np.unique(rooms, return_inverse=True)
    n, k, draw, q, mean = len(d), len(names), np.random.default_rng(2027), [(1 - level) / 2, (1 + level) / 2], d.mean()
    a = np.quantile(draw.multinomial(n, [1 / n] * n, DRAWS) @ d / n, q)
    w = draw.multinomial(k, [1 / k] * k, DRAWS)
    b = np.quantile((w @ np.bincount(which, d)) / (w @ np.bincount(which)), q)
    b = mean + (b - mean) * (k / (k - 1)) ** .5 * t_quantile(q[1], k - 1) / NormalDist().inv_cdf(q[1])
    low, high = a if a[1] - a[0] >= b[1] - b[0] else b
    return {"mean": 100 * mean, "low": 100 * low, "high": 100 * high, "games": n}


def verdict(x):
    return "more" if x["low"] > 1e-7 else "fewer" if x["high"] < -1e-7 else "open"


def numbers(d, ends):
    games, won, rows = {g["task"]: g for g in d["games"]}, collections.defaultdict(list), collections.defaultdict(list)
    for p in d["plays"]:
        won[p["task"], (p["lesson"], p["version"])].append(p["won"])
        rows[games[p["task"]]["kind"], p["lesson"], p["version"]].append(p)
    share = {k: sum(v) / len(v) for k, v in won.items()}

    def compare(x, level, chosen=lambda g: True):
        kind, pairs = x
        tasks = sorted(t for t, g in games.items() if g["kind"] == kind and chosen(g))
        return interval([float(np.mean([share[t, a] - share[t, b] for a, b in pairs])) for t in tasks], [room(t) for t in tasks], level)

    table = {}
    for k, r in rows.items():
        s = [goal_state(p, games[p["task"]]["goal"]) for p in r]
        table[k] = {"plays": len(r), "won": sum(p["won"] for p in r), "answers": sum(len(p["actions"]) for p in r), "cut": sum(p["cut_answers"] for p in r), "refused": sum(p["refused_actions"] for p in r),
                    "step": sum(x["step"] for x in s), "ready": sum(x["first"] is True for x in s), "not ready": sum(x["first"] is False for x in s), "never": sum(x["first"] is None for x in s),
                    "sink": sum(any(a.startswith("You arrive at sinkbasin") for a in p["replies"]) for p in r), "fridge": sum(any(a.startswith("You arrive at fridge") for a in p["replies"]) for p in r)}
    planned = {k: compare(x, LEVEL) for k, x in PLANNED.items()}
    worst, gain = max(0., -planned["2. does not fit: when - neutral"]["low"]), planned["1. fits: when - neutral"]["mean"]
    checks = {"without the games of RULE-V2": lambda g: not g["in_rule_v2"], "without games with a second such object at the goal": lambda g: not g["second_object_at_goal"], "without games that list the object in two places": lambda g: not g["same_object_in_two_places"],
              "only games this model never played": lambda g: not g["played_before"], **{f"wording {i}": lambda g, i=i: g["wording"] == i for i in (1, 2, 3)}}
    parts = {(k, name): compare(x, .95, f) for k, x in PLANNED.items() for name, f in checks.items()}
    left = {}
    for k, x in PLANNED.items():
        all_rooms = sorted({room(t) for t, g in games.items() if g["kind"] == x[0]})
        r = [compare(x, LEVEL, lambda g, one=one: room(g["task"]) != one) for one in all_rooms]
        left[k] = {"rooms": len(all_rooms), "low": min(y["mean"] for y in r), "high": max(y["mean"] for y in r), "verdicts": sorted({verdict(y) for y in r})}
    return {"table": table, "planned": planned, "described": {k: compare(x, .95) for k, x in DESCRIBED.items()}, "share needed": 100 * worst / (worst + gain), "parts": parts, "left": left, "ends": dict(ends)}


def text(n):
    f = lambda x: f"{x['mean']:+.1f} [{x['low']:.1f}, {x['high']:.1f}]"  # noqa: E731
    out = ["Plays won and what happened in them"]
    for k, x in sorted(n["table"].items()):
        out.append(f"  {k[0]}, lesson about {k[1]}, {k[2]}: " + ", ".join(f"{a} {b}" for a, b in x.items()) + f"; won {100 * x['won'] / x['plays']:.1f}%, cut {100 * x['cut'] / x['answers']:.1f}% of the answers")
    out += ["", "Wins by their last action: " + ", ".join(f"{k} {v}" for k, v in sorted(n["ends"].items())), "", f"Planned, points, {100 * LEVEL:.2f}% intervals"]
    out += [f"  {k}: {f(x)} {verdict(x)}, {x['games']} games" for k, x in n["planned"].items()]
    out += [f"  by the rule of the plan the condition pays when the lesson fits in more than {n['share needed']:.1f}% of the cases", "", "Described only, 95% intervals"]
    out += [f"  {k}: {f(x)}" for k, x in n["described"].items()] + ["", "Parts of the games, 95% intervals"]
    out += [f"  {k}, {name}: {f(x)}, {x['games']} games" for (k, name), x in n["parts"].items()] + ["", "Each room left out in turn"]
    out += [f"  {k}: {x['low']:+.1f} to {x['high']:+.1f} over {x['rooms']} rooms, verdicts {', '.join(x['verdicts'])}" for k, x in n["left"].items()]
    return "\n".join(out) + "\n"


def main():
    d = load()
    made = text(numbers(d, check(d)))
    if sys.argv[1:] == ["--write"]:
        (HERE / "numbers.txt").write_bytes(made.encode("utf-8"))
    need(made == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print(made + "\nAll checks passed.")


if __name__ == "__main__":
    main()
