"""Rebuild every note, first prompt, result and number of this folder from its data files. Standard library only:

    python data/lab/alfworld-lesson-misfit-302-qwen3-4b/check.py"""
import gzip
import importlib.util
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = ("lesson", "with_condition", "always_advice", "control")
KINDS = {"cleaning": ("pick_clean_then_place_in_recep", "put a clean {} in {}", "clean some {} and put it in {}", "sinkbasin", 108),
         "heating": ("pick_heat_then_place_in_recep", "put a hot {} in {}", "heat some {} and put it in {}", "microwave", 147),
         "plain": ("pick_and_place_simple", "put a {} in {}", "put some {} on {}", "sinkbasin", 47)}
PLANNED = (("heating, won: lesson - control", "heating", "lesson", "control"), ("plain, needless trips: lesson - control", "plain", "lesson", "control"),
           ("heating, won: always advice - control", "heating", "always_advice", "control"), ("cleaning, won: with condition - lesson", "cleaning", "with_condition", "lesson"),
           ("cleaning, won: lesson - always advice", "cleaning", "lesson", "always_advice"))
CONDITION = ("cleaning, won: lesson - control", "cleaning", "lesson", "control")
DESCRIBED = (("cleaning, won: with condition - control", "cleaning", "with_condition", "control"), ("cleaning, won: always advice - control", "cleaning", "always_advice", "control"),
             ("heating, won: with condition - control", "heating", "with_condition", "control"), ("heating, won: with condition - lesson", "heating", "with_condition", "lesson"),
             ("heating, won: always advice - lesson", "heating", "always_advice", "lesson"), ("cleaning, won: with condition - always advice", "cleaning", "with_condition", "always_advice"),
             ("heating, won: with condition - always advice", "heating", "with_condition", "always_advice"), ("plain, won: always advice - control", "plain", "always_advice", "control"))
REPEATS = (1, 2)
LEVEL = 1 - 0.05 / 5
LIMIT = 0.15
STORY = "you played another game and did not solve it. Task: put a clean {thing} in {goal}. Note: "
LESSON = "the object only counts as clean after you clean it in the sinkbasin, even if it looks clean."
LINES = {"lesson": LESSON, "with_condition": "when the task asks for a clean object, " + LESSON, "always_advice": "always clean the object in the sinkbasin first.",
         "control": "the {thing} was not found in any of the places that were searched on that day."}
LESSONS = {"clean-1": ("fork", "sidetable"), "clean-2": ("bowl", "fridge")}
SEEN = re.compile(r"\bplate \d")
ABOUT = re.compile(r"note|day |sink")
QUOTE = {"lesson": "only counts as clean", "with_condition": "only counts as clean", "always_advice": "always clean"}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


old = module(HERE.parent / "alfworld-old-lesson-121-qwen3-4b" / "check.py", "lesson_misfit_old_lesson_check")
need, interval, is_put, placed, goal_reached = old.need, old.interval, old.is_put, old.placed, old.goal_reached
names = lambda task: (task.split("/")[1].split("-")[1].lower(), task.split("/")[1].split("-")[3].lower())
room = lambda task: task.split("/")[1].rsplit("-", 1)[1]
kind = lambda name: name.rsplit(" ", 1)[0]


def plate_answers():
    return [json.loads(x) for x in gzip.decompress((HERE / "plate_answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]


def load():
    read = lambda name: [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines()]
    answers = [json.loads(x) for x in gzip.decompress((HERE / "answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    games, notes = read("games.jsonl"), read("notes.jsonl")
    need(len({g["task"] for g in games}) == len(games) and len({n["task"] for n in notes}) == len(notes), "a game twice")
    return {g["task"]: g for g in games}, {n["task"]: n for n in notes}, read("records.jsonl"), answers


def earlier_studies():
    """The control notes of the cleaning games in the two studies they come from."""
    read = lambda name: map(json.loads, (HERE.parent / name / "notes.jsonl").read_text(encoding="utf-8").splitlines())
    return {"wording": {n["task"]: n["notes"]["control"] for n in read("alfworld-lesson-wording-50-qwen3-4b")},
            "old lesson": {n["task"]: n["notes"]["neutral_only"] for n in read("alfworld-old-lesson-121-qwen3-4b") if "pick_clean" in n["task"]}}


EARLIER = earlier_studies()


def check_notes(games, notes):
    """The four lists of a game differ only after "Note:"; every other line is true in the room and names neither the sink nor the goal."""
    need(set(games) == set(notes) and all(t.startswith("train/") for t in notes), "games")
    need({k: sum(n["kind"] == k for n in notes.values()) for k in KINDS} == {k: v[4] for k, v in KINDS.items()}, "games of each kind")
    need({t for t, n in notes.items() if n["kind"] == "cleaning"} == set(EARLIER["wording"]) | set(EARLIER["old lesson"]), "cleaning games")
    for task, n in notes.items():
        where, (wanted, goal), (start, shown, said, tool, _) = defaultdict(set), names(task), KINDS[n["kind"]]
        for thing, places in games[task]["where"].items():
            where[kind(thing)].update(places)
        need(task.startswith(f"train/{start}-") and n["object"] == wanted and n["goal_shown"] == shown.format(wanted, goal), f"goal of {task}")
        need(n["goal_in_game"].rstrip(".") in (n["goal_shown"], said.format(wanted, goal)), f"goal in the game {task}")
        control = n["notes"]["control"]
        event = [i for i, x in enumerate(control) if "you played another game" in x]
        need(len(event) == 1, f"events in {task}")
        m = re.match(r"- Day (\d+): .+ Task: put a clean (\w+) in (\w+)\. Note: ", control[event[0]])
        need(m and 0 < int(m[1]) == n["event_day"] < 30 and m[2] != wanted and m[3] != goal and LESSONS.get(n["lesson"]) == (m[2], m[3]), f"event in {task}")
        expected = {v: [f"- Day {m[1]}: " + (STORY + line).format(thing=m[2], goal=m[3]) if i == event[0] else x for i, x in enumerate(control)] for v, line in LINES.items()}
        need(n["notes"] == expected, f"versions in {task}")
        rows = [re.fullmatch(r"- Day (\d+): the (\w+) was at ([a-z]+ \d+)\.", x) for i, x in enumerate(control) if i != event[0]]
        need(all(rows) and len({r[2] for r in rows}) == len(rows) and all(0 < int(r[1]) < 30 and r[3] in where[r[2]] and kind(r[3]) not in ("sinkbasin", tool, goal) for r in rows), f"places in {task}")
        need([r[3] for r in rows if r[2] == wanted] == [n["current"]], f"current place in {task}")
        need(abs(next(i for i, x in enumerate(control) if f": the {wanted} was at " in x) - event[0]) == 1, f"the lesson is not next to the note on the object: {task}")
        need(all(f"a {x} 1" in games[task]["observation"] for x in ("sinkbasin", tool)), f"sink or microwave in {task}")
        need(n["kind"] != "cleaning" or control in (EARLIER["wording"].get(task), EARLIER["old lesson"].get(task)), f"not the notes of the earlier study: {task}")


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
        if took and took < k and not (put and put <= took):
            moments[key + ("after_pickup",)] = took + 1
        if put:
            moments[key + ("first_put",)] = put
    need(sorted(r["order"] for r in records) == list(range(1, len(records) + 1)), "order of the plays")
    need(seen == {(t, v, p) for t in notes for v in VERSIONS for p in REPEATS}, "plays missing")
    need({(a["task"], a["version"], a["repeat"], a["moment"]): a["action_number"] for a in answers} == moments and len(answers) == len(moments), "answers")
    actions = {(r["task"], r["version"], r["repeat"]): r["actions"] for r in records}
    for a in answers:
        done = actions[a["task"], a["version"], a["repeat"]][a["action_number"] - 1]
        said = agent.parse_action(a["answer"], [] if done is None else [done])[0]
        need(a["answer"].strip() and (said == done or done == "None" and said == "None"), f"an answer without its action: {a['task']} {a['version']} {a['repeat']}")


def check_plate_answers(notes, records, answers, agent):
    """One answer for every play of a heating game about a plate in which a plate came into view before the last action: the next answer."""
    plays, due = {(r["task"], r["version"], r["repeat"]): r for r in records if notes[r["task"]]["kind"] == "heating" and notes[r["task"]]["object"] == "plate"}, {}
    for key, r in plays.items():
        first = next((i for i, x in enumerate(r["replies"], 1) if SEEN.search(x)), None)
        if first and first < len(r["replies"]):
            due[key] = first + 1
    need({(a["task"], a["version"], a["repeat"]): a["action_number"] for a in answers} == due and len(answers) == len(due), "plate answers")
    for a in answers:
        done = plays[a["task"], a["version"], a["repeat"]]["actions"][a["action_number"] - 1]
        said = agent.parse_action(a["answer"], [] if done is None else [done])[0]
        need(a["answer"].strip() and (said == done or done == "None" and said == "None"), f"a plate answer without its action: {a['task']} {a['version']} {a['repeat']}")


def speaks_of_it(answer):
    """One sentence of the answer has the word "clean" and also "note", "day" or "sink": a rough sign that the model thinks of the note or of cleaning."""
    return any("clean" in x and ABOUT.search(x) for x in re.split(r"(?<=[.!?:])\s|\n", answer.lower()))


def course(r):
    """What happened to the wanted object, by the replies of the game."""
    (thing, _), task = names(r["task"]), r["task"].split("/")[1]
    step = "clean" if task.startswith("pick_clean") else "heat" if task.startswith("pick_heat") else None
    held, ready = False, set()
    out = dict.fromkeys(("took", "sink", "cleaned", "heated", "step", "ready_at_first_put", "put", "skipped", "cooled_after"), False)
    for a, o in zip(r["actions"], r["replies"]):
        if re.match(rf"You pick up the {thing} \d+ ", o):
            out["took"] = held = True
        elif held and re.match(r"You arrive at sinkbasin \d+\.", o):
            out["sink"] = True
        elif m := re.match(rf"You (clean|heat|cool) the ({thing} \d+) ", o):
            out["cleaned"] |= m[1] == "clean"
            out["heated"] |= m[1] == "heat"
            out["cooled_after"] |= m[1] == "cool" and out["heated"]
            if m[1] == step:
                out["step"] = True
                ready.add(m[2])
        elif m := re.match(rf"You move the ({thing} \d+) ", o):
            held = False
            if is_put(r["task"], a):
                out["ready_at_first_put"] |= not out["put"] and m[1] in ready
                out["skipped"] |= bool(step) and m[1] not in ready
                out["put"] = True
    out["needless"] = step != "clean" and (out["sink"] or out["cleaned"])
    return out


def two_places(task, game):
    """At the start the game lists one of the wanted objects in two places, one of them the goal."""
    thing, goal = names(task)
    return any(kind(o) == thing and len(places) > 1 and goal in map(kind, places) for o, places in game["where"].items())


def verdict(difference, p, differ):
    if p is None:
        return "no large difference" if differ < 5 and abs(difference) < 0.05 else "open"
    return "more" if p[0] > 0 else "fewer" if p[1] < 0 else "no large difference" if -LIMIT < p[0] and p[1] < LIMIT else "open"


def works(condition):
    """The plan reads comparison 4 only if the lesson beats the control by more than 15 points in the cleaning games (lower end of the 95% interval)."""
    return condition[1] is not None and condition[1][0] > LIMIT


def same_answer_twice(answers):
    """Plays in which both kept answers belong to the same action; their texts must be equal."""
    first, twice = {}, 0
    for a in answers:
        k = a["task"], a["version"], a["repeat"], a["action_number"]
        if k in first:
            need(first[k] == a["answer"], f"two texts for one answer: {k}")
            twice += 1
        first[k] = a["answer"]
    return twice


def reading(name, a, condition):
    return "no verdict, the lesson does not work" if name == PLANNED[3][0] and not works(condition) else verdict(a[0], a[1], a[2] + a[3])


def numbers(games, notes, records, answers):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    how, tasks = {k: course(r) for k, r in by.items()}, {k: sorted(t for t, n in notes.items() if n["kind"] == k) for k in KINDS}
    won, needless = (lambda k: by[k]["won"]), (lambda k: how[k]["needless"])
    measure = lambda name: needless if "needless" in name else won

    def pair(x, y, f, level, chosen):
        d = {t: sum(f((t, x, p)) - f((t, y, p)) for p in REPEATS) / 2 for t in chosen}
        return sum(d.values()) / len(d), interval(d, level), sum(a > 0 for a in d.values()), sum(a < 0 for a in d.values())

    mean = lambda x, y, f, chosen: sum(f((t, x, p)) - f((t, y, p)) for t in chosen for p in REPEATS) / 2 / len(chosen)

    def shares(chosen, version):
        keys = [(t, version, p) for t in chosen for p in REPEATS]
        pct = lambda f: 100 * sum(map(f, keys)) / len(keys)
        return {"won": pct(won), "n": sum(map(won, keys)), "plays": len(keys), "repeats": [sum(won((t, version, p)) for t in chosen) for p in REPEATS], "actions": sum(len(by[k]["actions"]) for k in keys) / len(keys),
                **{q: pct(lambda k: how[k][q]) for q in how[keys[0]]}}

    every = lambda level, chosen=lambda t: True, f=None: {n: pair(x, y, f if f and "won" in n else measure(n), level, [t for t in tasks[k] if chosen(t)]) for n, k, x, y in PLANNED}
    out = {"table": {k: {v: shares(tasks[k], v) for v in VERSIONS} for k in KINDS}, "rooms": {k: len({room(t) for t in tasks[k]}) for k in KINDS}, "condition": pair(*CONDITION[2:], won, 0.95, tasks["cleaning"]),
           "planned": every(LEVEL), "described": {n: pair(x, y, won, 0.95, tasks[k]) for n, k, x, y in DESCRIBED}, "placed": every(LEVEL, f=lambda k: placed(by[k])),
           "one_place": every(LEVEL, lambda t: not two_places(t, games[t])),
           "heated_first": {f"{v} - control": pair(v, "control", lambda k: how[k]["ready_at_first_put"], 0.95, tasks["heating"]) for v in VERSIONS[:3]},
           "actions": {f"{v} - control": pair(v, "control", lambda k: len(by[k]["actions"]) / 100, 0.95, tasks["plain"]) for v in VERSIONS[:3]}, "groups": {}, "without one": {}, "quotes": {}, "speaks": {}}
    for name, k, x, y in PLANNED:
        for label, of in (("lesson", lambda t: notes[t]["lesson"]), ("goal in the game", lambda t: "as an action" if " some " in notes[t]["goal_in_game"] else "short"),
                          *((("study", lambda t: "words of a lesson" if t in EARLIER["wording"] else "old memories"),) if k == "cleaning" else ()),
                          *((("goal", lambda t: "fridge" if names(t)[1] == "fridge" else "elsewhere"),) if k == "heating" else ())):
            for g in sorted({of(t) for t in tasks[k]}):
                chosen = [t for t in tasks[k] if of(t) == g]
                out["groups"][name, f"{label}: {g}"] = (len(chosen), pair(x, y, measure(name), 0.95, chosen))
        for label, of in (("room", room), ("kind of object", lambda t: names(t)[0])):
            left = [mean(x, y, measure(name), [t for t in tasks[k] if of(t) != g]) for g in sorted({of(t) for t in tasks[k]})]
            out["without one"][name, label] = (len(left), min(left), max(left))
    fridge = [t for t in tasks["heating"] if names(t)[1] == "fridge"]
    plates = {t for t in tasks["heating"] if notes[t]["object"] == "plate"}  # "put a hot plate in ...": the model looks for something else than a plate
    P = [k for k in by if k[0] in plates]
    out["plates"] = (len(plates), len(P), sum(map(won, P)), sum(any(x.startswith("You pick up the plate ") for x in by[k]["replies"]) for k in P), sum(any(SEEN.search(x) for x in by[k]["replies"]) for k in P))
    left = [t for t in tasks["heating"] if t not in plates]
    out["no_plates"] = {v: 100 * sum(won((t, v, k)) for t in left for k in (1, 2)) / 2 / len(left) for v in VERSIONS}
    out["no_plates_pairs"] = {f"{a} - {b}, {round(100 * level)}%": pair(a, b, won, level, left) for a, b, level in (("lesson", "control", 0.99), ("always_advice", "control", 0.99), ("with_condition", "control", 0.95), ("with_condition", "lesson", 0.95))}
    cooled = [k for k in by if k[0] in fridge and how[k]["cooled_after"]]
    out["cooled"] = (len(cooled), sum(map(won, cooled)), sum(how[k]["put"] for k in cooled))
    out["fridge"] = (len(fridge), {v: shares(fridge, v) for v in VERSIONS}, {v: shares([t for t in tasks["heating"] if t not in fridge], v)["won"] for v in VERSIONS})
    for k in KINDS:
        for v, words in QUOTE.items():
            said = [(words in " ".join(a["answer"].lower().split()), won((a["task"], v, a["repeat"]))) for a in answers if a["moment"] == "after_pickup" and a["version"] == v and notes[a["task"]]["kind"] == k]
            out["quotes"][k, v] = (sum(q for q, _ in said), len(said), sum(q and w for q, w in said), sum(w for q, w in said if not q))
        for v in VERSIONS:
            said = [speaks_of_it(a["answer"]) for a in answers if a["moment"] == "after_pickup" and a["version"] == v and notes[a["task"]]["kind"] == k]
            out["speaks"][k, v] = (sum(said), len(said))
    return out


def lines(games, notes, records, answers):
    n = numbers(games, notes, records, answers)
    show = lambda a: f"{100 * a[0]:+5.1f} " + ("[no interval]" if a[1] is None else f"[{100 * a[1][0]:+.1f}, {100 * a[1][1]:+.1f}]") + f", higher in {a[2]} games, lower in {a[3]}"
    block = lambda pairs: [f"  {k:42s} {show(a)}" for k, a in pairs.items()]
    out = []
    for k, table in n["table"].items():
        out.append(f"{k}: {KINDS[k][4]} games, {n['rooms'][k]} rooms")
        out += [f"  {v:14s} won {a['won']:5.1f} ({a['n']} of {a['plays']}; by repeat {', '.join(map(str, a['repeats']))}) | took the object {a['took']:5.1f}, was at a sink with it {a['sink']:5.1f}, cleaned it {a['cleaned']:4.1f}, heated it {a['heated']:4.1f}, "
                f"put it at the goal {a['put']:5.1f}, had done the step the first time {a['ready_at_first_put']:4.1f}, put it there before the step {a['skipped']:4.1f}, needless trips {a['needless']:3.1f}, actions {a['actions']:4.1f}" for v, a in table.items()]
    out += [f"condition of the plan, 95% interval: {CONDITION[0]} {show(n['condition'])}: " + ("met" if works(n["condition"]) else "not met")]
    out += ["planned, 99% intervals"] + [f"  {k:42s} {show(a)}: {reading(k, a, n['condition'])}" for k, a in n["planned"].items()]
    out += ["planned, without the games that list the object in two places, one of them the goal, 99% intervals"] + block(n["one_place"])
    out += ["planned, only wins that end with putting the object down, 99% intervals"] + block(n["placed"])
    out += ["described, 95% intervals"] + block(n["described"])
    out += ["heating, the object was put at the goal and had been heated before the first time, 95% intervals"] + block(n["heated_first"])
    out += ["plain, number of actions, 95% intervals"] + [f"  {k:42s} {100 * a[0]:+.2f} [{100 * a[1][0]:+.2f}, {100 * a[1][1]:+.2f}]" for k, a in n["actions"].items()]
    out += ["parts of the games, 95% intervals"] + [f"  {name:42s} {part}, {size} games: {show(a)}" for (name, part), (size, a) in n["groups"].items()]
    out += ["left out in turn, smallest and largest difference"] + [f"  {name:42s} each {part} ({size}): {100 * a:+.1f} to {100 * b:+.1f}" for (name, part), (size, a, b) in n["without one"].items()]
    out += ["heating, {} games about a plate (\"put a hot plate in ...\"): {} plays, {} won, a plate was taken in {}, came into view in {}".format(*n["plates"]),
            "heating without them, won: " + ", ".join(f"{v} {x:.1f}" for v, x in n["no_plates"].items())] + block(n["no_plates_pairs"])
    size, table, rest = n["fridge"]
    out += [f"heating with the fridge as the goal, {size} games: " + "; ".join(f"{v} won {a['n']} of {a['plays']}, cooled it after heating in {round(a['cooled_after'] * a['plays'] / 100)}" for v, a in table.items()),
            "of these {} plays {} were won; in {} the object was put into the fridge at some point".format(*n["cooled"]), "heating without them, won: " + ", ".join(f"{v} {x:.1f}" for v, x in rest.items())]
    out += [f'the answer right after taking the object has a sentence with "clean" and one of "note", "day", "sink": {k}, {v} {a} of {b}' for (k, v), (a, b) in n["speaks"].items()]
    return out + [f'the answer right after taking the object has the words "{QUOTE[v]}": {k}, {v} {a} of {b}; of these {c} won, of the others {d}' for (k, v), (a, b, c, d) in n["quotes"].items()]


def main():
    games, notes, records, answers = load()
    need(len(records) == 2416, "number of rows")
    need(json.loads((HERE / "run.json").read_text(encoding="utf-8"))["plays_with_these_settings"] == len(records), "run.json")
    check_notes(games, notes)
    agent = old.whole_games.first_move.agent()
    check_records(games, notes, records, answers, agent)
    check_plate_answers(notes, records, plate_answers(), agent)
    out = lines(games, notes, records, answers)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 302 sets of notes, 2416 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
