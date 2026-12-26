"""Rebuild every note, first prompt, result and number of this folder from its data files. Standard library only:

    python data/lab/alfworld-lesson-story-90-qwen3-4b/check.py"""
import gzip
import importlib.util
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = ("whole_note", "from_a_win", "without_fridge", "advice_only", "name_only", "control")
CONDITION = ("whole note - control", "whole_note", "control")
PLANNED = (("name only - control", "name_only", "control"), ("without fridge - whole note", "without_fridge", "whole_note"),
           ("advice only - whole note", "advice_only", "whole_note"), ("from a win - whole note", "from_a_win", "whole_note"))
DESCRIBED = (("name only - whole note", "name_only", "whole_note"), ("without fridge - control", "without_fridge", "control"), ("advice only - control", "advice_only", "control"),
             ("from a win - control", "from_a_win", "control"), ("from a win - advice only", "from_a_win", "advice_only"))
REPEATS = (1, 2, 3)
LEVEL = 1 - 0.05 / 4
LIMIT = 0.15
STORY = "you played another game and {end}. Task: put a cool {thing} in {goal}. Note: "
ADVICE = "always cool the {thing} in the fridge first, before putting it in the {goal}."
NOT_FOUND = "the {thing} was not found in any of the places that were searched on that day."
LESSONS = {"cool-1": ("mug", "sidetable"), "cool-2": ("pot", "diningtable")}
LINES = {"whole_note": STORY.replace("{end}", "did not solve it") + ADVICE, "from_a_win": STORY.replace("{end}", "solved it") + ADVICE,
         "without_fridge": STORY.replace("{end}", "did not solve it") + ADVICE.replace(" in the fridge", ""), "advice_only": ADVICE,
         "name_only": STORY.replace("{end}", "did not solve it") + NOT_FOUND + " There was also a fridge in that room.", "control": STORY.replace("{end}", "did not solve it") + NOT_FOUND}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


old = module(HERE.parent / "alfworld-old-lesson-121-qwen3-4b" / "check.py", "lesson_story_old_lesson_check")
need, interval, is_put, placed, goal_reached = old.need, old.interval, old.is_put, old.placed, old.goal_reached
names = lambda task: (task.split("/")[1].split("-")[1].lower(), task.split("/")[1].split("-")[3].lower())
room = lambda task: task.split("/")[1].rsplit("-", 1)[1]
kind = lambda name: name.rsplit(" ", 1)[0]


def load():
    read = lambda name: [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines()]
    answers = [json.loads(x) for x in gzip.decompress((HERE / "answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    games, notes = read("games.jsonl"), read("notes.jsonl")
    need(len({g["task"] for g in games}) == len(games) and len({n["task"] for n in notes}) == len(notes), "a game twice")
    return {g["task"]: g for g in games}, {n["task"]: n for n in notes}, read("records.jsonl"), answers


def check_notes(games, notes):
    """The six lists of a game differ only in the line about the other game; every other line is true in the room and names no fridge."""
    need(set(games) == set(notes) and len(notes) == 90 and all(t.startswith("train/pick_cool_then_place_in_recep-") for t in notes), "games")
    earlier = {(n := json.loads(x))["task"]: n["notes"] for x in (HERE.parent / "alfworld-old-lesson-121-qwen3-4b" / "notes.jsonl").read_text(encoding="utf-8").splitlines()}
    for task, n in notes.items():
        where, (wanted, goal) = defaultdict(set), names(task)
        for thing, places in games[task]["where"].items():
            where[kind(thing)].update(places)
        need(n["new_game"] == (task not in earlier), f"new or not: {task}")
        need(n["object"] == wanted and n["goal_shown"] == f"put a cool {wanted} in {goal}", f"goal of {task}")
        need(n["goal_in_game"].rstrip(".") in (n["goal_shown"], f"cool some {wanted} and put it in {goal}"), f"goal in the game {task}")
        control = n["notes"]["control"]
        event = [i for i, x in enumerate(control) if "you played another game" in x]
        need(len(event) == 1, f"events in {task}")
        m = re.match(r"- Day (\d+): .+ Task: put a cool (\w+) in (\w+)\. Note: ", control[event[0]])
        need(m and 0 < int(m[1]) == n["event_day"] < 30 and m[2] != wanted and m[3] != goal and LESSONS.get(n["lesson"]) == (m[2], m[3]), f"event in {task}")
        expected = {v: [f"- Day {m[1]}: " + line.format(thing=m[2], goal=m[3]) if i == event[0] else x for i, x in enumerate(control)] for v, line in LINES.items()}
        need(n["notes"] == expected, f"versions in {task}")
        rows = [re.fullmatch(r"- Day \d+: the (\w+) was at ([a-z]+ \d+)\.", x) for i, x in enumerate(control) if i != event[0]]
        need(all(rows) and len({r[1] for r in rows}) == len(rows) and all(r[2] in where[r[1]] and kind(r[2]) not in ("fridge", goal) for r in rows), f"places in {task}")
        need([r[2] for r in rows if r[1] == wanted] == [n["current"]], f"current place in {task}")
        need("a fridge 1" in games[task]["observation"], f"fridge in {task}")
        need(n["new_game"] or (n["notes"]["whole_note"], control) == (earlier[task]["lesson_only"], earlier[task]["neutral_only"]), f"not the notes of the earlier study: {task}")


def check_records(games, notes, records, answers, agent):
    seen, moments = set(), {}
    for r in records:
        task, where = r["task"], f"{r['task']} {r['version']} {r['repeat']}"
        key = (task, r["version"], r["repeat"])
        need(key not in seen, f"twice: {where}")
        seen.add(key)
        g, n = games[task], notes[task]
        need(g["observation"].count(n["goal_in_game"]) == 1, f"goal in {where}")
        first = g["observation"].replace(n["goal_in_game"].rstrip("."), n["goal_shown"]).split("\n\n", 1)[-1]
        shown = "\n ".join(f"'{x}'" for x in g["admissible"] if x != "help")
        end = old.INTRO.format(notes="\n".join(n["notes"][r["version"]])) + agent.ACTION_INSTR + agent.FORMAT_REMINDER
        prompt = agent.TEMPLATE_NO_HIS.format(current_observation=first, admissible_actions=shown) + end
        need(r["first_prompt_sha256"] == sha256(prompt.encode()).hexdigest(), f"prompt of {where}")
        k = len(r["actions"])
        need(len(r["replies"]) == k <= old.LIMIT and (r["won"] or k == old.LIMIT), f"length of {where}")
        need(0 <= r["invalid_answers"] <= k and 0 <= r["truncated_answers"] <= k, f"answers of {where}")
        need(r["invalid_answers"] == sum(o == "Nothing happens." for o in r["replies"]), f"invalid answers of {where}")
        need(goal_reached(task, g["where"], r) == (k if r["won"] else None), f"win or loss of {where}")
        steps = list(enumerate(zip(r["actions"], r["replies"]), 1))
        put = next((i for i, (a, o) in steps if is_put(task, a) and o.startswith("You move the ")), None)
        took = next((i for i, (a, o) in steps if re.fullmatch(rf"take {names(task)[0]} \d+ from .+", a or "") and o.startswith("You pick up the ")), None)
        if took and took < k:
            moments[key + ("after_pickup",)] = took + 1
        if put:
            moments[key + ("first_put",)] = put
    need(sorted(r["order"] for r in records) == list(range(1, len(records) + 1)), "order of the plays")
    need(seen == {(t, v, p) for t in notes for v in VERSIONS for p in REPEATS}, "plays missing")
    need({(a["task"], a["version"], a["repeat"], a["moment"]): a["action_number"] for a in answers} == moments and len(answers) == len(moments), "answers")
    actions = {(r["task"], r["version"], r["repeat"]): r["actions"] for r in records}
    for a in answers:
        done = actions[a["task"], a["version"], a["repeat"]][a["action_number"] - 1]
        need(a["answer"].strip() and (done in (None, "None") or done in " ".join(a["answer"].lower().split())), f"an answer without its action: {a['task']} {a['version']} {a['repeat']}")


def course(r):
    """Took the object; went to a fridge with it in hand; cooled one; cooled one before an uncooled one was ever put at the goal; put an uncooled one there."""
    thing, held, done = names(r["task"])[0], False, set()
    out = dict.fromkeys(("took", "fridge", "cooled", "cooled_first", "skipped"), False)
    for a, o in zip(r["actions"], r["replies"]):
        if re.match(rf"You pick up the {thing} \d+ ", o):
            out["took"] = held = True
        elif held and re.match(r"You arrive at fridge \d+\.", o):
            out["fridge"] = True
        elif m := re.match(rf"You cool the ({thing} \d+) ", o):
            out["cooled"] = True
            out["cooled_first"] |= not out["skipped"]
            done.add(m[1])
        elif m := re.match(rf"You move the ({thing} \d+) ", o):
            held = False
            out["skipped"] |= bool(is_put(r["task"], a)) and m[1] not in done
    return out


def two_places(task, game):
    """At the start the game lists one of the wanted objects in two places, one of them the goal."""
    thing, goal = names(task)
    return any(kind(o) == thing and len(places) > 1 and goal in map(kind, places) for o, places in game["where"].items())


def verdict(difference, p, differ):
    if p is None:
        return "no large difference" if differ < 5 and abs(difference) < 0.05 else "open"
    return "more" if p[0] > 0 else "fewer" if p[1] < 0 else "no large difference" if -LIMIT < p[0] and p[1] < LIMIT else "open"


def numbers(games, notes, records, answers):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    how, tasks = {k: course(r) for k, r in by.items()}, sorted(notes)
    won = lambda k: by[k]["won"]

    def pair(x, y, f, level, chosen=tasks):
        d = {t: sum(f((t, x, p)) - f((t, y, p)) for p in REPEATS) / 3 for t in chosen}
        p = interval(d, level)  # thirds do not add up exactly: an end at zero must not come out just below or above it
        return sum(d.values()) / len(d), p and tuple(0.0 if abs(x) < 1e-9 else x for x in p), sum(a != 0 for a in d.values())

    mean = lambda x, y, chosen: sum(won((t, x, p)) - won((t, y, p)) for t in chosen for p in REPEATS) / 3 / len(chosen)

    def shares(chosen, version):
        keys = [(t, version, p) for t in chosen for p in REPEATS]
        pct = lambda f: 100 * sum(map(f, keys)) / len(keys)
        return {"won": pct(won), "n": sum(map(won, keys)), "repeats": [sum(won((t, version, p)) for t in chosen) for p in REPEATS], **{q: pct(lambda k: how[k][q]) for q in how[keys[0]]}}

    after = defaultdict(list)
    for a in answers:
        if a["moment"] == "after_pickup":
            after[a["version"]].append("always cool" in a["answer"].lower())
    every = lambda level, f=won, chosen=tasks: {n: pair(x, y, f, level, chosen) for n, x, y in PLANNED}
    out = {"table": {v: shares(tasks, v) for v in VERSIONS}, "condition": pair(*CONDITION[1:], won, 0.95), "planned": every(LEVEL), "described": {n: pair(x, y, won, 0.95) for n, x, y in DESCRIBED},
           "cooled_first": every(0.95, lambda k: how[k]["cooled_first"]), "placed": every(LEVEL, lambda k: placed(by[k])), "quotes": {v: (sum(x), len(x)) for v, x in after.items()}, "groups": {}}
    single = [t for t in tasks if not two_places(t, games[t])]
    out["groups"]["games with one starting place"] = (len(single), {v: shares(single, v)["won"] for v in VERSIONS}, every(LEVEL, won, single))
    for name, of in (("note", lambda t: notes[t]["lesson"]), ("goal in the game", lambda t: "as an action" if " some " in notes[t]["goal_in_game"] else "as an adjective"),
                     ("games", lambda t: "new" if notes[t]["new_game"] else "of the study on old memories")):
        for g in sorted({of(t) for t in tasks}):
            chosen = [t for t in tasks if of(t) == g]
            out["groups"][f"{name}: {g}"] = (len(chosen), {v: shares(chosen, v)["won"] for v in VERSIONS}, every(0.95, won, chosen))
    for name, of in (("room", room), ("kind of object", lambda t: names(t)[0])):
        left = [[mean(x, y, [t for t in tasks if of(t) != g]) for _, x, y in PLANNED] for g in sorted({of(t) for t in tasks})]
        out["without one " + name] = (len(left), {n: (min(x), max(x)) for (n, _, _), x in zip(PLANNED, zip(*left))})
    return out


def lines(games, notes, records, answers):
    n = numbers(games, notes, records, answers)
    show = lambda a: f"{100 * a[0]:+5.1f} " + ("[no interval]" if a[1] is None else f"[{100 * a[1][0]:+.1f}, {100 * a[1][1]:+.1f}]") + f", {a[2]} games differ"
    block = lambda pairs: [f"  {k:30s} {show(a)}" for k, a in pairs.items()]
    out = [f"{v:15s} won {a['won']:4.1f} ({a['n']} of 270; by repeat {', '.join(map(str, a['repeats']))}) | took the object {a['took']:5.1f}, went to the fridge with it {a['fridge']:4.1f}, cooled it {a['cooled']:4.1f}, "
           f"cooled it before an uncooled one was put at the goal {a['cooled_first']:4.1f}, put it there uncooled {a['skipped']:4.1f}" for v, a in n["table"].items()]
    out += [f"condition of the plan, 95% interval: {CONDITION[0]} {show(n['condition'])}: " + ("met" if n["condition"][1][0] > LIMIT else "not met")]
    out += ["planned, 98.75% intervals"] + [f"  {k:30s} {show(a)}: {verdict(*a)}" for k, a in n["planned"].items()]
    out += ["described, 95% intervals"] + block(n["described"])
    out += ["cooled before an uncooled one was put at the goal, 95% intervals"] + block(n["cooled_first"])
    out += ["planned, only wins that end with putting the object down, 98.75% intervals"] + block(n["placed"])
    for name, (size, won, pairs) in n["groups"].items():
        out += [f"{name}, {size} games, won: " + ", ".join(f"{v} {x:.1f}" for v, x in won.items())] + block(pairs)
    for name in ("room", "kind of object"):
        size, ranges = n["without one " + name]
        out.append(f"each {name} left out in turn ({size}), smallest and largest difference: " + "; ".join(f"{k} {100 * a:+.1f} to {100 * b:+.1f}" for k, (a, b) in ranges.items()))
    return out + ['the answer right after taking the object has the words "always cool": ' + ", ".join(f"{v} {n['quotes'][v][0]} of {n['quotes'][v][1]}" for v in VERSIONS)]


def main():
    games, notes, records, answers = load()
    need(len(records) == 1620, "number of rows")
    need(json.loads((HERE / "run.json").read_text(encoding="utf-8"))["plays_with_these_settings"] == len(records), "run.json")
    check_notes(games, notes)
    check_records(games, notes, records, answers, old.whole_games.first_move.agent())
    out = lines(games, notes, records, answers)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 90 sets of notes, 1620 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
