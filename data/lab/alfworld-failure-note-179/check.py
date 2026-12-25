"""Recompute the tables of this folder from per_episode.csv, compare them with the two reports and with the actions. Standard library only:

    python data/lab/alfworld-failure-note-179/check.py

The rules are those of tools/alfworld_ladder/rule_v2/FAILURE_NOTE_PLAN.md: the unit is a game, its value the share of wins over the three
repeats; each model is judged alone; the three claims share a 5% error (98.3% intervals) and only they get a verdict; the interval is the
wider of two, games independent and games grouped by room. Checks and described comparisons are 95%."""
import csv
import gzip
import importlib.util
import json
import re
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("failure_note_goal_wording_check", HERE.parent / "alfworld-goal-wording-137" / "check.py")
earlier = importlib.util.module_from_spec(spec)
spec.loader.exec_module(earlier)
fail, contrast, same, show = earlier.fail, earlier.contrast, earlier.same, earlier.show

REPORTS = {"Qwen3-4B": "report-qwen3-4b.json", "Qwen3.5-9B": "report-qwen35-9b.json"}
ARMS = ("placebo", "note_fact", "note_ban", "note_advice", "type_rule")
STAGES = ("took_object", "action_offered", "action_tried", "action_done", "put_down_without_seen_action", "put_down_after_seen_action")
LEVEL = 1 - 0.05 / 3
CLAIMS = (("1. the plain fact against filler", "note_fact", "placebo"), ("2. the plain fact against the advice", "note_fact", "note_advice"),
          ("3. the ban against the advice", "note_ban", "note_advice"))
VERDICTS = {1: "first wins more", -1: "first wins fewer"}
NOTES = {"clean-1": "clean-1 (fork)", "clean-2": "clean-2 (bowl)", "cool-1": "cool-1 (mug)", "cool-2": "cool-2 (pot)"}


def table(rows, limit):
    """Per game and condition the share of its plays won within the limit."""
    won = Counter()
    for r in rows:
        won[r["task"], r["arm"]] += int(r["won_step"] != "" and int(r["won_step"]) <= limit)
    repeats = len({r["repeat"] for r in rows})
    return {g: {a: won[g, a] / repeats for a in ARMS} for g in {r["task"] for r in rows}}


def minus(x, y):
    return lambda c: c[x] - c[y]


def share(tab, arm):
    return sum(c[arm] for c in tab.values()) / len(tab)


def verdict(c, number):
    if c["ci"][0] > 0 or c["ci"][1] < 0:
        return VERDICTS[1 if c["ci"][0] > 0 else -1]
    return "about the same" if number > 1 and max(abs(x) for x in c["ci"]) < 0.10 else "open"


def groups(rows):
    """The groups of games of the report, by the words that name them there."""
    of = {r["task"]: r for r in rows}
    out = {"cleaning": lambda g: "pick_clean" in g, "cooling": lambda g: "pick_cool" in g,
           "goal line unchanged": lambda g: of[g]["goal_line"] == "unchanged", "goal line rewritten to this form": lambda g: of[g]["goal_line"] == "rewritten",
           "without games whose object starts in two places": lambda g: of[g]["two_places"] == "0"}
    return out | {f"note {name}": lambda g, n=n: of[g]["note"] == n for n, name in NOTES.items()}


def check_rows(rows):
    """Every one of 179 games x 3 repeats x 5 conditions once, the same note in all of them, and steps that fit together."""
    games, have = {r["task"] for r in rows}, Counter((r["task"], r["repeat"], r["arm"]) for r in rows)
    if len(games) != 179 or set(have) != {(g, n, a) for g in games for n in "123" for a in ARMS} or max(have.values()) != 1:
        fail("every one of 179 games x 3 repeats x 5 conditions must appear exactly once")
    if len({(r["task"], r["note"], r["goal_line"], r["two_places"]) for r in rows}) != 179:
        fail("a game has two notes, goal lines or starts")
    for r in rows:
        steps, s, where = int(r["steps"]), int(r["won_step"] or 0), f"{r['task']} {r['repeat']} {r['arm']}"
        if (r["won"], r["solved"]) != (str(int(s > 0)), str(int(0 < s <= 20))) or steps != (s or 50) or not 1 <= steps <= 50:
            fail(f"won, solved and steps do not fit together: {where}")
        if r["note"].split("-")[0] != re.match(r"train/pick_(\w+?)_then", r["task"])[1]:
            fail(f"note about another kind of step: {where}")


def check_actions(rows, actions):
    """The steps on the way against the actions of the play. The action 'None' means that the parser found none."""
    key = lambda r: (r["model"], r["task"], str(r["repeat"]), r["arm"])
    of = {key(a): a["actions"] for a in actions}
    if len(actions) != len(rows) or set(of) != {key(r) for r in rows}:
        fail("actions and episodes differ")
    for r in rows:
        done, (kind, thing, _, goal, _) = of[key(r)], r["task"].split("/")[1].split("-")
        verb = "clean" if "clean" in kind else "cool"
        form = {"took_object": rf"take {thing} \d+ from .+", "action_tried": rf"{verb} {thing} \d+ with .+", "action_done": rf"{verb} {thing} \d+ with .+",
                "put_down_without_seen_action": rf"(move|put) {thing} \d+ .*{goal} \d+", "put_down_after_seen_action": rf"(move|put) {thing} \d+ .*{goal} \d+"}
        if len(done) != int(r["steps"]) or any(r[s] and not re.fullmatch(f, done[int(r[s]) - 1].lower(), re.I) for s, f in form.items()):
            fail(f"steps and actions do not fit together: {key(r)}")


def main():
    every = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")))
    actions = [json.loads(x) for x in gzip.decompress((HERE / "actions.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    check_actions(every, actions)
    lists = []
    for model, file in REPORTS.items():
        rows, rep = [r for r in every if r["model"] == model], json.load(open(HERE / file, encoding="utf-8"))
        check_rows(rows)
        lists.append({(r["task"], r["note"]) for r in rows})
        tabs = {n: table(rows, n) for n in (20, 50)}
        print(f"\n=== {model}: share of games won, %")
        for n in (20, 50):
            got = {a: share(tabs[n], a) for a in ARMS}
            print(f"  {n} steps:", {a: round(100 * v, 1) for a, v in got.items()})
            if any(abs(v - rep["share_of_wins"][f"{n} steps"][a]) > 6e-5 for a, v in got.items()):
                fail("share of wins differs from the report")
        for name in ("cleaning", "cooling"):
            part = {g: v for g, v in tabs[50].items() if groups(rows)[name](g)}
            print(f"  50 steps, {name} ({len(part)} games):", {a: round(100 * share(part, a), 1) for a in ARMS})
        print(" The claims (98.3% each, 50 steps)")
        for i, ((name, x, y), theirs) in enumerate(zip(CLAIMS, rep["claims"], strict=True), 1):
            c = contrast(tabs[50], minus(x, y), LEVEL)
            same(c, theirs, name)
            if verdict(c, i) != theirs["verdict"] or theirs["claim"] != name:
                fail(f"verdict of claim {name}")
            show(name, c, "-> " + verdict(c, i))
        print(" The claims by groups of games (95%, 50 steps)")
        checks = {c["check"]: c for c in rep["checks"]}
        if set(checks) != {f"{name}; {g}" for name, _, _ in CLAIMS for g in groups(rows)}:
            fail("another set of checks in the report")
        for name, x, y in CLAIMS:
            for g, keep in groups(rows).items():
                c = contrast({t: v for t, v in tabs[50].items() if keep(t)}, minus(x, y), 0.95)
                if c["ci"] and not any(abs(minus(x, y)(tabs[50][t])) > 1e-9 for t in tabs[50] if keep(t)):
                    c["ci"] = None
                same(c, checks[f"{name}; {g}"], f"{name}; {g}")
                show(f"{name}; {g} (n={c['n']})", c)
        print(" Described comparisons (95%)")
        for d in rep["described"]:
            c = contrast(tabs[d["steps"]], minus(d["first"], d["second"]), 0.95)
            same(c, d, f"{d['first']} - {d['second']}")
            show(f"{d['steps']} steps, {d['first']} - {d['second']}", c)
        odd = {id(r) for r in rows if r["won"] == "1" and not r["put_down_after_seen_action"]}
        strict = table([{**r, "won_step": ""} if id(r) in odd else r for r in rows], 50)
        print(f" Not in the plan: the claims with {len(odd)} wins without the prepared object put down counted as losses (98.3%, no verdict)")
        for name, x, y in CLAIMS:
            show(name, contrast(strict, minus(x, y), LEVEL))
        for what, part in (("the first two repeats", table([r for r in rows if r["repeat"] != "3"], 50)),
                           ("no game whose object starts in two places", {g: v for g, v in tabs[50].items() if groups(rows)["without games whose object starts in two places"](g)})):
            print(f" Not in the plan: the claims with {what} (98.3%), and what the rule of the plan would say")
            for i, (name, x, y) in enumerate(CLAIMS, 1):
                c = contrast(part, minus(x, y), LEVEL)
                show(name, c, "-> " + verdict(c, i))
        print(" Share of episodes that reached a step, %")
        for s in STAGES:
            got = {a: sum(r[s] != "" for r in rows if r["arm"] == a) / 537 for a in ARMS}
            if any(abs(v - rep["share_of_all_episodes_that_reached"][s][a]) > 6e-5 for a, v in got.items()):
                fail(f"share of episodes that reached {s}")
            print(f"  {s}:", {a: round(100 * v, 1) for a, v in got.items()})
        for a in ARMS:
            early = [r for r in rows if r["arm"] == a and r["put_down_without_seen_action"]]
            cell, theirs = [r for r in rows if r["arm"] == a], rep["process"][f"adjective, {a}"]
            steps = sum(int(r["steps"]) for r in cell)
            if abs(steps / 537 - theirs["steps_per_episode"]) > .051 or abs(sum(int(r["tokens"]) for r in cell) / 537 - theirs["tokens_per_episode"]) > .51 \
                    or any(abs(sum(int(r[x]) for r in cell) / steps - theirs[f"{x}_per_step"]) > 6e-5 for x in ("invalid_actions", "truncated")):
                fail(f"steps, tokens or answers differ from the report: {a}")
            print(f"  {a}: {len(early)} episodes with the object put down unprepared, {sum(r['won'] == '1' for r in early)} of them won later")
    if lists[0] != lists[1]:
        fail("the two models got other games or notes")
    print("\nAll recomputed numbers agree with the reports.")


if __name__ == "__main__":
    main()
