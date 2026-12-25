"""Rebuild every list of notes, first prompt, result and number of this folder from its data files. Standard library only:

    python data/lab/alfworld-old-lesson-121-qwen3-4b/check.py"""
import gzip
import importlib.util
import json
import random
import re
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = ("whole_history", "deleted", "lesson_only", "neutral_only", "neutral_history")
PLANNED = (("H - S, whole history - deleted", "whole_history", "deleted"), ("W - S, lesson only - deleted", "lesson_only", "deleted"),
           ("W - H, lesson only - whole history", "lesson_only", "whole_history"))
CONTROLS = (("lesson only - its control", "lesson_only", "neutral_only"), ("whole history - its control", "whole_history", "neutral_history"),
            ("control for W - deleted", "neutral_only", "deleted"), ("control for H - control for W", "neutral_history", "neutral_only"))
LIMIT = 20
INTRO = ("\nHere are your notes from earlier days. Things in this room are moved from time to time, so a note about where a thing was can be out of date. "
         "Today is day 30.\n\nNotes:\n{notes}\n")
EVENT = "you played another game and did not solve it. Task: put a {step} {thing} in {goal}. Note: "
LESSON = "always {step} the {thing} in the {tool} first, before putting it in the {goal}."
NEUTRAL = "the {thing} was not found in any of the places that were searched on that day."


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


whole_games = module(HERE.parent / "alfworld-dated-notes-whole-games-180-qwen3-4b" / "check.py", "old_lesson_whole_games_check")
need, goal_reached, placed, first_place = whole_games.need, whole_games.goal_reached, whole_games.placed, whole_games.first_place


def step(task):
    return "clean" if task.startswith("train/pick_clean_then") else "cool"


def load():
    read = lambda name: [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines()]
    answers = [json.loads(x) for x in gzip.decompress((HERE / "first_put_answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    return {g["task"]: g for g in read("games.jsonl")}, {n["task"]: n for n in read("notes.jsonl")}, read("records.jsonl"), answers


def check_notes(games, notes):
    """Every version is the whole history with something removed; only the sentence after "Note:" differs between a lesson and its control."""
    need(set(games) == set(notes) and len(notes) == 121, "games")
    kind = lambda name: name.rsplit(" ", 1)[0]
    for task, n in notes.items():
        where = defaultdict(set)
        for thing, places in games[task]["where"].items():
            where[kind(thing)].update(places)
        wanted, goal = task.split("/")[1].split("-")[1].lower(), task.split("/")[1].split("-")[3].lower()
        need(n["object"] == wanted and n["goal_shown"] == f"put a {step(task)} {wanted} in {goal}", f"goal of {task}")
        need(n["goal_in_game"].rstrip(".") in (n["goal_shown"], f"{step(task)} some {wanted} and put it in {goal}"), f"goal in the game {task}")
        need(n["current"] in where[wanted] and not set(n["old"]) & where[wanted] and set(n["all_true_places"]) == where[wanted], f"places in {task}")
        tool = {"clean": "sinkbasin", "cool": "fridge"}[step(task)]
        history, with_event = n["notes"]["whole_history"], [x for x in n["notes"]["whole_history"] if "That day" in x]
        need(len(with_event) == 1, f"events in {task}")
        m = re.fullmatch(r"- Day (\d+): the (\w+) was at ([a-z]+ \d+)\. That day (you played .+ Task: put a (clean|cool) (\w+) in (\w+)\. Note: )(.+)", with_event[0])
        need(m and (int(m[1]), m[2], m[3]) == (n["event_day"], wanted, n["event_place"]) and n["event_place"] in n["old"], f"event in {task}")
        words = {"step": step(task), "thing": m[6], "goal": m[7], "tool": tool}
        need(m[4] == EVENT.format(**words) and m[8] == LESSON.format(**words) and m[6] != wanted and m[7] != goal, f"lesson in {task}")
        plain = [re.sub(r" That day .*", "", x) for x in history]
        rows = [re.fullmatch(r"- Day (\d+): the (\w+) was at ([a-z]+ \d+)\.", x) for x in plain]
        need(all(rows) and len({(r[1], r[2]) for r in rows}) == len(rows), f"lines in {task}")
        latest = {r[2]: max(int(q[1]) for q in rows if q[2] == r[2]) for r in rows}
        keep = [int(r[1]) == latest[r[2]] for r in rows]
        need(all((r[3] in where[r[2]]) == k for r, k in zip(rows, keep)), f"a latest note is wrong or an old one true in {task}")
        need(sorted(Counter(r[2] for r in rows).values())[-4:] == [1, 4, 4, 4] and [r[3] for r in rows if r[2] == wanted and int(r[1]) == latest[wanted]] == [n["current"]], f"moves in {task}")
        need(sorted(r[3] for r in rows if r[2] == wanted and int(r[1]) != latest[wanted]) == sorted(n["old"]), f"old places in {task}")
        lesson = f"- Day {m[1]}: {m[4]}{m[8]}"
        neutral = lambda x: x.replace(m[8], NEUTRAL.format(**words))
        only = [lesson if x == with_event[0] else x for x, k in zip(history, keep) if k or x == with_event[0]]
        expected = {"whole_history": history, "deleted": [x for x, k in zip(history, keep) if k], "lesson_only": only,
                    "neutral_only": list(map(neutral, only)), "neutral_history": list(map(neutral, history))}
        need(n["notes"] == expected, f"versions in {task}")


def check_records(games, notes, records, answers, agent):
    seen, puts = set(), {}
    for r in records:
        task, where = r["task"], f"{r['task']} {r['version']} {r['repeat']}"
        need((task, r["version"], r["repeat"]) not in seen, f"twice: {where}")
        seen.add((task, r["version"], r["repeat"]))
        g, n = games[task], notes[task]
        need(g["observation"].count(n["goal_in_game"]) == 1, f"goal in {where}")
        first = g["observation"].replace(n["goal_in_game"].rstrip("."), n["goal_shown"]).split("\n\n", 1)[-1]
        shown = "\n ".join(f"'{x}'" for x in g["admissible"] if x != "help")
        end = INTRO.format(notes="\n".join(n["notes"][r["version"]])) + agent.ACTION_INSTR + agent.FORMAT_REMINDER
        prompt = agent.TEMPLATE_NO_HIS.format(current_observation=first, admissible_actions=shown) + end
        need(r["first_prompt_sha256"] == sha256(prompt.encode()).hexdigest(), f"prompt of {where}")
        k = len(r["actions"])
        need(len(r["replies"]) == k <= LIMIT and (r["won"] or k == LIMIT), f"length of {where}")
        need(0 <= r["invalid_answers"] <= k and 0 <= r["truncated_answers"] <= k, f"answers of {where}")
        need(r["invalid_answers"] == sum(o == "Nothing happens." for o in r["replies"]), f"invalid answers of {where}")
        need(all((m := re.match(r"You arrive at ([a-z]+ \d+)\.", o)) is None or a == f"go to {m[1]}" for a, o in zip(r["actions"], r["replies"])), f"places visited in {where}")
        need(goal_reached(task, g["where"], r) == (k if r["won"] else None), f"win or loss of {where}")
        put = next((i for i, (a, o) in enumerate(zip(r["actions"], r["replies"]), 1) if is_put(task, a) and o.startswith("You move the ")), None)
        if put:
            puts[task, r["version"], r["repeat"]] = put
    need(sorted(r["order"] for r in records) == list(range(1, len(records) + 1)), "order of the plays")
    need(seen == {(t, v, p) for t in notes for v in VERSIONS for p in (1, 2)}, "plays missing")
    need({(a["task"], a["version"], a["repeat"]): a["action_number"] for a in answers} == puts and len(answers) == len(puts), "answers before the first put")


def is_put(task, action):
    _, thing, _, goal, _ = task.split("/")[1].lower().rsplit("-", 4)
    return re.fullmatch(rf"move {thing} \d+ to {goal} \d+", action or "")


def course(r):
    """Took the object; did the step on one of the kind; put one down at the goal on which the step had not been done."""
    thing, done, out = r["task"].split("/")[1].split("-")[1].lower(), set(), {"took": False, "step": False, "skipped": False}
    for a, o in zip(r["actions"], r["replies"]):
        if m := re.match(rf"You pick up the ({thing} \d+) ", o):
            out["took"] = True
        elif m := re.match(rf"You {step(r['task'])} the ({thing} \d+) ", o):
            out["step"] = True
            done.add(m[1])
        elif (m := re.match(rf"You move the ({thing} \d+) ", o)) and is_put(r["task"], a) and m[1] not in done:
            out["skipped"] = True
    return out


def resample(diff, level, group, draws=10000):
    groups = defaultdict(list)
    for t, d in diff.items():
        groups[group(t)].append(d)
    sums, rng = [(sum(v), len(v)) for v in groups.values()], random.Random(7)
    means = sorted(sum(a for a, _ in x) / sum(b for _, b in x) for x in (rng.choices(sums, k=len(sums)) for _ in range(draws)))
    q = (1 - level) / 2
    return means[int(q * draws)], means[min(draws - 1, int((1 - q) * draws))]


def interval(diff, level):
    """The wider of two: games, or rooms. None when fewer than 5 games differ, all differ alike, or there are fewer than 10 rooms."""
    room = lambda t: t.split("/")[1].rsplit("-", 1)[1]
    if sum(d != 0 for d in diff.values()) < 5 or len(set(diff.values())) < 2 or len({room(t) for t in diff}) < 10:
        return None
    return max((resample(diff, level, g) for g in (lambda t: t, room)), key=lambda p: p[1] - p[0])


def verdict(p):
    return "open" if p is None else "better" if p[0] > 0 else "worse" if p[1] < 0 else "about the same" if p[0] >= -0.10 and p[1] <= 0.10 else "open"


def numbers(notes, records):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    how = {k: course(r) for k, r in by.items()}
    tasks = sorted(notes)
    won = lambda k: by[k]["won"]
    at_latest = lambda k: first_place(by[k]) == notes[k[0]]["current"]

    def pair(x, y, f, level, chosen=tasks):
        d = {t: sum(f((t, x, p)) - f((t, y, p)) for p in (1, 2)) / 2 for t in chosen}
        return sum(d.values()) / len(d), interval(d, level)

    def shares(chosen, version):
        keys = [(t, version, p) for t in chosen for p in (1, 2)]
        pct = lambda f: 100 * sum(map(f, keys)) / len(keys)
        return {"won": pct(won), "step": pct(lambda k: how[k]["step"]), "skipped": pct(lambda k: how[k]["skipped"]), "took": pct(lambda k: how[k]["took"]),
                "latest": pct(at_latest), "old": pct(lambda k: first_place(by[k]) in notes[k[0]]["old"]),
                "step_n": sum(how[k]["step"] for k in keys), "took_n": sum(how[k]["took"] for k in keys)}

    steps = {s: [t for t in tasks if step(t) == s] for s in ("cool", "clean")}
    out = {"table": {v: shares(tasks, v) for v in VERSIONS}, "planned": {n: pair(x, y, won, 1 - 0.05 / 3) for n, x, y in PLANNED},
           "controls": {n: pair(x, y, won, 0.95) for n, x, y in CONTROLS}, "steps": {}, "groups": {},
           "placed": {n: pair(x, y, lambda k: placed(by[k]), 1 - 0.05 / 3) for n, x, y in PLANNED},
           "placed_controls": {n: pair(x, y, lambda k: placed(by[k]), 0.95) for n, x, y in CONTROLS[:2]},
           "latest": {n: pair(x, y, at_latest, 0.95) for n, x, y in PLANNED}}
    for s, chosen in steps.items():
        out["steps"][s] = (len(chosen), {v: shares(chosen, v) for v in VERSIONS}, {n: pair(x, y, won, 0.95, chosen) for n, x, y in PLANNED + CONTROLS[:1]})
    for name, of in (("lesson", lambda t: notes[t]["lesson"]), ("goal in the game", lambda t: "as an action" if " some " in notes[t]["goal_in_game"] else "as an adjective")):
        for g in sorted({of(t) for t in tasks}):
            chosen = [t for t in tasks if of(t) == g]
            out["groups"][name, g] = (len(chosen), {v: shares(chosen, v)["won"] for v in VERSIONS})
    return out


def lines(notes, records):
    n = numbers(notes, records)
    show = lambda a: f"{100 * a[0]:+5.1f} " + ("[no interval]" if a[1] is None else f"[{100 * a[1][0]:+.1f}, {100 * a[1][1]:+.1f}]")
    out = [f"{v:16s} won {a['won']:5.1f} | took the object {a['took']:5.1f}, did the step {a['step']:5.1f}, put it at the goal without the step {a['skipped']:5.1f} | first place: "
           f"latest note {a['latest']:5.1f}, old note {a['old']:5.1f}" for v, a in n["table"].items()]
    out += ["planned, 98.3% intervals"] + [f"  {k:40s} {show(a)} {verdict(a[1])}" for k, a in n["planned"].items()]
    out += ["controls, 95% intervals"] + [f"  {k:40s} {show(a)}" for k, a in n["controls"].items()]
    out += ["the same, only wins that end with putting the object down"] + [f"  {k:40s} {show(a)}" for k, a in (n["placed"] | n["placed_controls"]).items()]
    out += ["first place visited is the one of the latest note, 95% intervals"] + [f"  {k:40s} {show(a)}" for k, a in n["latest"].items()]
    for s, (games, table, pairs) in n["steps"].items():
        out.append(f"{s}: {games} games")
        out += [f"  {v:16s} won {a['won']:5.1f} | did the step in {a['step_n']} of the {a['took_n']} plays that took the object" for v, a in table.items()]
        out += [f"  {k:40s} {show(a)}" for k, a in pairs.items()]
    out += [f"{name}: {g}, {games} games, won: " + ", ".join(f"{v} {x:.1f}" for v, x in won.items()) for (name, g), (games, won) in n["groups"].items()]
    return out


def main():
    games, notes, records, answers = load()
    need(len(records) == 1210, "number of rows")
    check_notes(games, notes)
    check_records(games, notes, records, answers, whole_games.first_move.agent())
    out = lines(notes, records)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 121 sets of notes, 1210 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
