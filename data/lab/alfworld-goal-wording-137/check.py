"""Recompute the tables of this folder from per_episode.csv and compare them with the two reports. Standard library only:

    python data/lab/alfworld-goal-wording-137/check.py

The rules are those of tools/alfworld_ladder/rule_v2/WORDING_PLAN.md: the unit is a game, its value the share of wins
over the three repeats; each model is judged alone; the claims have 97.5% intervals and only they get a verdict; the
interval is the wider of two, games independent and games grouped by room. Checks and described comparisons are 95%."""
import csv
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
EARLIER = HERE.parent / "alfworld-confirm-285-qwen35-9b" / "per_episode.csv"
REPORTS = {"Qwen3-4B": "report-qwen3-4b.json", "Qwen3.5-9B": "report-qwen35-9b.json"}
ARMS, WORDINGS = ("none", "placebo", "type_rule", "retrieved_task"), {"named": "named action", "adjective": "adjective"}
PAIRS = (("retrieved_task", "none"), ("retrieved_task", "placebo"), ("retrieved_task", "type_rule"),
         ("type_rule", "none"), ("type_rule", "placebo"), ("placebo", "none"))
STAGES = ("took_object", "action_tried", "action_done", "put_down_without_seen_action", "put_down_after_seen_action")


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def t_quantile(p, df):
    """Student t quantile, Cornish-Fisher expansion (as in the analysis of the study)."""
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def contrast(tab, f, level):
    d = {g: f(c) for g, c in tab.items()}
    n, mean, rooms = len(d), sum(d.values()) / len(d), defaultdict(float)
    for g, v in d.items():
        rooms[g.split("/")[1].rsplit("-", 1)[1]] += (v - mean) / n
    k, p = len(rooms), 1 - (1 - level) / 2
    out = {"n": n, "rooms": k, "diff": mean, "ci": None, "better": sum(v > 1e-9 for v in d.values()), "worse": sum(v < -1e-9 for v in d.values())}
    if k >= 11:
        se1 = math.sqrt(sum((v - mean) ** 2 for v in d.values()) / (n * (n - 1)))
        se2 = math.sqrt(k / (k - 1) * sum(v * v for v in rooms.values()))
        half = max(t_quantile(p, n - 1) * se1, t_quantile(p, k - 1) * se2)
        out["ci"] = [mean - half, mean + half]
    return out


def same(ours, theirs, what):
    if any(ours[x] != theirs[x] for x in ("n", "rooms", "better", "worse")) or abs(ours["diff"] - theirs["diff"]) > 6e-5 or \
            (ours["ci"] is None) != (theirs["ci"] is None) or (ours["ci"] and len(theirs["ci"]) != 2) or \
            (ours["ci"] and any(abs(a - b) > 6e-5 for a, b in zip(ours["ci"], theirs["ci"]))):
        fail(f"{what} differs from the report")


def show(name, c, tail=""):
    ci = "no interval (too few rooms)" if c["ci"] is None else "[{:+.1f}, {:+.1f}]".format(*(100 * x for x in c["ci"]))
    print(f"  {name}: {100 * c['diff']:+.1f} {ci}, games better/worse {c['better']}/{c['worse']} {tail}")


def table(rows, limit):
    t = defaultdict(lambda: defaultdict(int))
    for r in rows:
        t[r["task"]][r["wording"], r["arm"]] += int(r["won_step"] != "" and int(r["won_step"]) <= limit)
    return {g: {c: v[c] / 3 for c in ((w, a) for w in WORDINGS for a in ARMS)} for g, v in t.items()}


def gain(w, x, y):
    return lambda c: c[w, x] - c[w, y]


def extra(x, y):
    return lambda c: gain("adjective", x, y)(c) - gain("named", x, y)(c)


def wording(a):
    return lambda c: c["named", a] - c["adjective", a]


CLAIMS = (("1", "without memory: named - adjective", wording("none")),
          ("2", "(walkthroughs - no memory): adjective - named", extra("retrieved_task", "none")),
          ("3", "walkthroughs - no memory, adjective", gain("adjective", "retrieved_task", "none")),
          ("4", "walkthroughs - filler, adjective", gain("adjective", "retrieved_task", "placebo")),
          ("4", "(walkthroughs - filler): adjective - named", extra("retrieved_task", "placebo")))


def action(g):
    return g.split("pick_")[1].split("_")[0]


def check_rows(rows, rep, pairs):
    """Steps in range, the examples of the earlier run, and tokens and answers as in the report."""
    for r in rows:
        steps, done, tried = int(r["steps"]), r["action_done"], r["action_tried"]
        if not 1 <= steps <= 50 or any(r[s] and not 1 <= int(r[s]) <= steps for s in STAGES) \
                or r["won"] == "1" and int(r["won_step"]) != steps or r["won"] == "0" and steps != 50 \
                or done and not (tried and int(tried) <= int(done)):
            fail(f"steps do not fit together: {r['task']} {r['repeat']} {r['wording']} {r['arm']}")
        if (r["source_1"], r["source_2"]) != (pairs[r["task"]] if r["arm"] == "retrieved_task" else ("", "")):
            fail(f"other examples than in the earlier run: {r['task']}")
    for w, name in WORDINGS.items():
        for a in ARMS:
            cell, theirs = [r for r in rows if (r["wording"], r["arm"]) == (w, a)], rep["process"][f"{name}, {a}"]
            steps = sum(int(r["steps"]) for r in cell)
            if abs(steps / 411 - theirs["steps_per_episode"]) > .051 or abs(sum(int(r["tokens"]) for r in cell) / 411 - theirs["tokens_per_episode"]) > .51 \
                    or any(abs(sum(int(r[x]) for r in cell) / steps - theirs[f"{y}_per_step"]) > 6e-5 for x, y in (("invalid_actions", "invalid_actions"), ("truncated", "truncated"))):
                fail(f"steps, tokens or answers differ from the report: {name}, {a}")


def groups(rows):
    own = {r["task"]: r["wording"] for r in rows if r["written_as"] == "own"}
    two = {r["task"] for r in rows if r["two_places"] == "1"}
    stated, kind = {r["task"]: r["goal_in_examples"] for r in rows}, {g: action(g) for g in own}
    return {"games written with the named action": lambda g: own[g] == "named",
            "games written with the adjective": lambda g: own[g] == "adjective",
            "no shown walkthrough states the goal of either wording": lambda g: stated[g] == "neither",
            "a shown walkthrough states the named goal only": lambda g: stated[g] == "named",
            "a shown walkthrough states the adjective goal only": lambda g: stated[g] == "adjective",
            "heating": lambda g: kind[g] == "heat", "cleaning": lambda g: kind[g] == "clean",
            "cooling": lambda g: kind[g] == "cool", "without games whose object": lambda g: g not in two}


def main():
    every = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")))
    pairs = {r["task"]: (r["source_1"], r["source_2"]) for r in csv.DictReader(open(EARLIER, encoding="utf-8", newline=""))
             if r["arm"] == "retrieved_task"}
    for model, file in REPORTS.items():
        rows, rep = [r for r in every if r["model"] == model], json.load(open(HERE / file, encoding="utf-8"))
        games = {r["task"] for r in rows}
        have = Counter((r["task"], r["repeat"], r["wording"], r["arm"]) for r in rows)
        if len(games) != 137 or set(have) != {(g, n, w, a) for g in games for n in "123" for w in WORDINGS for a in ARMS} \
                or max(have.values()) != 1:
            fail("every one of 137 games x 3 repeats x 2 wordings x 4 conditions must appear exactly once")
        for r in rows:
            s = int(r["won_step"] or 0)
            if (r["won"], r["solved"]) != (str(int(s > 0)), str(int(0 < s <= 20))) or s > 50:
                fail(f"won / solved do not follow won_step: {r['task']}")
        check_rows(rows, rep, pairs)
        tabs = {n: table(rows, n) for n in (20, 50)}
        print(f"\n=== {model}: share of games won, %")
        for n in (20, 50):
            for w, name in WORDINGS.items():
                got = {a: sum(c[w, a] for c in tabs[n].values()) / 137 for a in ARMS}
                print(f"  {n} steps, {name}:", {a: round(100 * v, 1) for a, v in got.items()})
                if any(abs(v - rep["share_of_wins"][f"{n} steps"][f"{name}, {a}"]) > 6e-5 for a, v in got.items()):
                    fail("share of wins differs from the report")
        print(" The claims (97.5% each, 50 steps)")
        for (no, name, f), theirs in zip(CLAIMS, rep["claims"], strict=True):
            c = contrast(tabs[50], f, 0.975)
            same(c, theirs, "claim " + name)
            verdict = "confirmed" if c["ci"][0] > 0 else "contradicted" if c["ci"][1] < 0 else "open"
            if verdict != theirs["verdict"]:
                fail("verdict of claim " + name)
            show(f"{no}. {name}", c, "-> " + verdict)
        print(" Claims 1 and 2 by groups of games (95%, 50 steps)")
        for no, _, f in CLAIMS[:2]:
            for name, keep in groups(rows).items():
                c = contrast({g: v for g, v in tabs[50].items() if keep(g)}, f, 0.95)
                same(c, next(x for x in rep["checks"] if x["check"].startswith(no) and name in x["check"]), name)
                show(f"{no}; {name} (n={c['n']})", c)
        fake = [r for r in rows if r["won"] == "1" and not r["put_down_after_seen_action"]]
        print(f" Not in the plan: the claims with {len(fake)} wins without the prepared object put down, in"
              f" {len({r['task'] for r in fake})} games, counted as losses (97.5%, no verdict)")
        ids = {id(r) for r in fake}
        strict = table([{**r, "won_step": ""} if id(r) in ids else r for r in rows], 50)
        for no, name, f in CLAIMS:
            show(f"{no}. {name}", contrast(strict, f, 0.975))
        print(" Not in the plan: without memory and with the examples, by action (share of episodes, %; no intervals)")
        for w in WORDINGS:
            for k in ("clean", "heat", "cool"):
                for a in ("none", "retrieved_task"):
                    cell = [r for r in rows if (r["wording"], r["arm"], action(r["task"])) == (w, a, k)]
                    got = {"won": "won", "prepared": "action_done", "put down first": "put_down_without_seen_action"}
                    print(f"  {w}, {k}, {a}:", {n: round(100 * sum(r[f] not in ("", "0") for r in cell) / len(cell), 1) for n, f in got.items()})
        for w in WORDINGS:
            early = [r for r in rows if (r["wording"], r["arm"]) == (w, "none") and r["put_down_without_seen_action"]]
            print(f"  {w}, no memory: {len(early)} episodes with the object put down unprepared; {sum(r['won'] == '1' for r in early)} of them won later")
        heatless = {g: v for g, v in tabs[50].items() if action(g) != "heat"}
        for no, name, f in CLAIMS:
            show(f"without heating (n=111), {no}. {name}", contrast(heatless, f, 0.975))
        print(" Described comparisons (95%)")
        named = [(f"named - adjective, {a}", wording(a)) for a in ARMS] \
            + [(f"{x} - {y}, {WORDINGS[w]}", gain(w, x, y)) for x, y in PAIRS for w in WORDINGS] \
            + [(f"({x} - {y}), adjective minus named", extra(x, y)) for x, y in PAIRS]
        theirs = {(d["what"], d["steps"]): d for d in rep["described"]}
        if set(theirs) != {(name, n) for name, _ in named for n in (20, 50)}:
            fail("another set of described comparisons in the report")
        for n in (20, 50):
            for name, f in named:
                c = contrast(tabs[n], f, 0.95)
                same(c, theirs[name, n], name)
                show(f"{n} steps, {name}", c)
        print(" Share of episodes that reached a step, %")
        for s in STAGES:
            got = {(w, a): sum(r[s] != "" for r in rows if (r["wording"], r["arm"]) == (w, a)) / 411 for w in WORDINGS for a in ARMS}
            if any(abs(v - rep["share_of_all_episodes_that_reached"][s][f"{WORDINGS[w]}, {a}"]) > 6e-5 for (w, a), v in got.items()):
                fail(f"share of episodes that reached {s}")
            print(f"  {s}:", {f"{w}, {a}": round(100 * v, 1) for (w, a), v in got.items()})
    print("\nAll recomputed numbers agree with the reports.")


if __name__ == "__main__":
    main()
