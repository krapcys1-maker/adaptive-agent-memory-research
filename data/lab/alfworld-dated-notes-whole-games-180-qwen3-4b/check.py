"""Rebuild every first prompt, result and number of this folder from records.jsonl and the notes of the first-move study. Standard library only:

    python data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/check.py"""
import importlib.util
import json
import re
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRST_MOVE = HERE.parent / "alfworld-dated-notes-217-qwen3-4b"
VERSIONS = ("none", "undated_mixed", "dated_mixed", "current_only")
LIMIT = 20
PLANNED = (("1. dated - undated, both mixed", "dated_mixed", "undated_mixed"), ("2. only current - dated, mixed", "current_only", "dated_mixed"))


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


first_move = module(FIRST_MOVE / "check.py", "dated_notes_first_move_check")
need = first_move.need


def load():
    games, notes, plays = first_move.load()
    first_move.check_notes(games, notes)
    records = [json.loads(x) for x in (HERE / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    before = {(p["task"], p["version"]): p["first_prompt_sha256"] for p in plays if p["moves"] == ("0" if p["version"] == "none" else "4")}
    need(all(before[r["task"], r["version"]] == r["first_prompt_sha256"] for r in records), "a first prompt differs from the first-move study")
    return games, {t: n for (t, moves), n in notes.items() if moves == 4 and "look_at_obj" not in t}, records


def goal_reached(task, where, r):
    """Number of the first action after which the goal holds, or None. Follows every single object through the replies of the game."""
    kind, thing, _, goal, _ = task.split("/")[1].rsplit("-", 4)
    step = {"pick_clean_then_place_in_recep": "clean", "pick_heat_then_place_in_recep": "heat", "pick_cool_then_place_in_recep": "cool"}.get(kind)
    name = lambda x: x.rsplit(" ", 1)[0]
    at = {o: set(p) for o, p in where.items() if name(o) == thing.lower()}
    state, held = {o: set() for o in at}, None
    for i, (action, reply) in enumerate(zip(r["actions"], r["replies"]), 1):
        m = re.fullmatch(r"(take|move|heat|cool|clean) (.+? \d+) (?:from|to|with) (.+)", action or "")
        done = {"take": "You pick up the {} from the {}.", "move": "You move the {} to the {}."}
        said = re.match(r"You (pick up|move|heat|cool|clean) the ", reply)
        if said:
            need(m and reply == done.get(m[1], f"You {m[1]} the {{}} using the {{}}.").format(m[2], m[3]), f"reply to '{action}' in {task}")
            need(held is None if m[1] == "take" else held == m[2], f"object in hand at '{action}' in {task}")
            held = m[2] if m[1] == "take" else None if m[1] == "move" else held
        if said and m[2] in at:
            if m[1] == "take":
                at[m[2]].discard(m[3])
            elif m[1] == "move":
                at[m[2]].add(m[3])
            else:
                state[m[2]] -= {"heat", "cool"} if m[1] != "clean" else set()
                state[m[2]].add(m[1])
        there = [(p, o) for o, places in at.items() for p in places if name(p) == goal.lower() and (step is None or step in state[o])]
        if len({o for _, o in there}) > 0 and (kind != "pick_two_obj_and_place" or any(sum(q == p for q, _ in there) >= 2 for p, _ in there)):
            return i
    return None


def taken(r, thing):
    """Number of the first action that put an object of the wanted kind in the agent's hand and the place it was taken from, or (None, None)."""
    for i, (action, reply) in enumerate(zip(r["actions"], r["replies"]), 1):
        if (action or "").startswith(f"take {thing} ") and "You pick up" in reply:
            return i, action.split(" from ")[1]
    return None, None


def placed(r):
    """The object is put down by the last action. In 26 wins it is not: at the start the game lists that mug in the coffee machine too (see README)."""
    return r["won"] and r["replies"][-1].startswith("You move the ")


def first_place(r):
    return next((a[6:] for a, o in zip(r["actions"], r["replies"]) if (a or "").startswith("go to ") and "You arrive at" in o), None)


def check_records(games, notes, records, agent):
    seen = set()
    for r in records:
        task, version, where = r["task"], r["version"], f"{r['task']} {r['version']} {r['repeat']}"
        need((task, version, r["repeat"]) not in seen, f"twice: {where}")
        seen.add((task, version, r["repeat"]))
        g, n = games[task], notes[task]
        first = g["observation"].split("\n\n", 1)[-1]
        shown = "\n ".join(f"'{x}'" for x in g["admissible"] if x != "help")
        end = ("" if version == "none" else first_move.INTRO.format(notes="\n".join(n["notes"][version]))) + agent.ACTION_INSTR + agent.FORMAT_REMINDER
        prompt = agent.TEMPLATE_NO_HIS.format(current_observation=first, admissible_actions=shown) + end
        need(sha256(prompt.encode()).hexdigest() == r["first_prompt_sha256"], f"prompt of {where}")
        need(r["goal"] in first, f"goal of {where}")
        k = len(r["actions"])
        need(len(r["replies"]) == k <= LIMIT and (r["won"] or k == LIMIT), f"length of {where}")
        need(0 <= r["invalid_answers"] <= k and 0 <= r["truncated_answers"] <= k, f"answers of {where}")
        for action, reply in zip(r["actions"], r["replies"]):
            if "You arrive at" in reply:
                need(reply.startswith(f"You arrive at {(action or '')[6:]}."), f"reply in {where}")
        need(goal_reached(task, g["where"], r) == (k if r["won"] else None), f"win or loss of {where}")
    need(sorted(r.get("order", 0) for r in records) == list(range(1, len(records) + 1)), "order of the plays")
    need(seen == {(t, v, p) for t in notes for v in VERSIONS for p in (1, 2)}, "plays missing")


def group(goal):
    if re.match(r"put an? (hot|clean|cool) ", goal):
        return "step named as an adjective"
    return "step named as an action" if re.match(r"(heat|clean|cool) ", goal) else "no such step"


def numbers(notes, records):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    tasks, goal = sorted(notes), {r["task"]: r["goal"] for r in records}
    win = lambda r: r["won"]
    has = lambda r: taken(r, notes[r["task"]]["object"])[0] is not None

    def pair(x, y, f, level, chosen=tasks):
        diff = {t: sum(f(by[t, x, p]) - f(by[t, y, p]) for p in (1, 2)) / 2 for t in chosen}
        low, high = first_move.interval(diff, level)
        return tuple(100 * v for v in (sum(diff.values()) / len(diff), low, high))

    table = {}
    for v in VERSIONS:
        rows = [by[t, v, p] for t in tasks for p in (1, 2)]
        at = sorted(x for x in (taken(r, notes[r["task"]]["object"])[0] for r in rows) if x)
        places = [(first_place(r), notes[r["task"]]) for r in rows]
        table[v] = {"won": 100 * sum(map(win, rows)) / len(rows), "took": 100 * len(at) / len(rows), "median": at[len(at) // 2],
                    "won_after": 100 * sum(map(win, rows)) / len(at), "first_current": 100 * sum(p == n["current"] for p, n in places) / len(rows),
                    "first_old": 100 * sum(p in n["old"] for p, n in places) / len(rows)}
    planned = {name: pair(x, y, win, 0.975) for name, x, y in PLANNED}
    other = {f"won, {v} - none": pair(v, "none", win, 0.95) for v in VERSIONS[1:]}
    other |= {"took the object, dated - undated": pair("dated_mixed", "undated_mixed", has, 0.95),
              "took the object, only current - dated": pair("current_only", "dated_mixed", has, 0.95)}
    other |= {f"{name}, only wins that end with putting it down": pair(x, y, placed, 0.975) for name, x, y in PLANNED}
    parts = {}
    for kind, of in (("goal", lambda t: group(goal[t])), ("type", lambda t: t.split("/")[1].split("-")[0])):
        for name in sorted({of(t) for t in tasks}):
            chosen = [t for t in tasks if of(t) == name]
            won = {v: 100 * sum(by[t, v, p]["won"] for t in chosen for p in (1, 2)) / (2 * len(chosen)) for v in VERSIONS}
            parts[kind, name] = (len(chosen), won, {n: pair(x, y, win, 0.95, chosen) for n, x, y in PLANNED})
    return table, planned, other, parts


def verdict(low, high):
    return "difference" if low > 0 or high < 0 else "about the same" if low >= -10 and high <= 10 else "open"


def lines(notes, records):
    table, planned, other, parts = numbers(notes, records)
    show = lambda a: f"{a[0]:+5.1f} [{a[1]:+.1f}, {a[2]:+.1f}]"
    out = [f"{v:14s} won {a['won']:5.1f} | took an object of the kind {a['took']:5.1f}, median action {a['median']}, won of those {a['won_after']:5.1f} | first place: "
           f"current {a['first_current']:5.1f}, old {a['first_old']:5.1f}" for v, a in table.items()]
    out += ["planned, 97.5% intervals"] + [f"  {n:42s} {show(a)} {verdict(*a[1:])}" for n, a in planned.items()]
    out += ["descriptive, 95% intervals (97.5% in the two lines about putting it down)"] + [f"  {n:82s} {show(a)}" for n, a in other.items()]
    for (kind, name), (n, won, pairs) in parts.items():
        out.append(f"{kind}: {name}, {n} games, won: " + ", ".join(f"{v} {x:.1f}" for v, x in won.items()))
        out += [f"  {k:42s} {show(a)}" for k, a in pairs.items()]
    return out


def main():
    games, notes, records = load()
    need((len(notes), len(records)) == (180, 1440), "number of rows")
    check_records(games, notes, records, first_move.agent())
    out = lines(notes, records)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 1440 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
