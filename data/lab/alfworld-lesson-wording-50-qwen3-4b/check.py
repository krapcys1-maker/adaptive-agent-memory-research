"""Rebuild every note, first prompt, result and number of this folder from its data files. Standard library only:

    python data/lab/alfworld-lesson-wording-50-qwen3-4b/check.py"""
import gzip
import importlib.util
import json
import re
from collections import defaultdict
from hashlib import sha256
from pathlib import Path

HERE = Path(__file__).resolve().parent
VERSIONS = ("specific", "general", "correcting", "general_and_correcting", "control")
PLANNED = tuple((f"{v} - specific", v, "specific") for v in VERSIONS[1:4])
DESCRIBED = (("both - general", "general_and_correcting", "general"), ("both - correcting", "general_and_correcting", "correcting"), ("specific - control", "specific", "control"),
             ("both - control", "general_and_correcting", "control"))
REPEATS = (1, 2, 3)
LEVEL = 1 - 0.05 / 3
DO_FIRST = "always clean the {thing} in the sinkbasin first, before putting it in the {goal}."
COUNTS_AS = "the {thing} only counts as clean after you clean it in the sinkbasin, even if it looks clean."
SENTENCES = {"specific": (DO_FIRST, False), "general": (DO_FIRST, True), "correcting": (COUNTS_AS, False), "general_and_correcting": (COUNTS_AS, True),
             "control": ("the {thing} was not found in any of the places that were searched on that day.", False)}


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


old = module(HERE.parent / "alfworld-old-lesson-121-qwen3-4b" / "check.py", "lesson_wording_old_lesson_check")
need, course, interval, is_put, placed, goal_reached = old.need, old.course, old.interval, old.is_put, old.placed, old.goal_reached
names = lambda task: (task.split("/")[1].split("-")[1].lower(), task.split("/")[1].split("-")[3].lower())


def load():
    read = lambda name: [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines()]
    answers = [json.loads(x) for x in gzip.decompress((HERE / "answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    return {g["task"]: g for g in read("games.jsonl")}, {n["task"]: n for n in read("notes.jsonl")}, read("records.jsonl"), answers


def check_notes(games, notes):
    """The five lists of a game differ only in the sentence after "Note:"; every other line is true in the room."""
    need(set(games) == set(notes) and len(notes) == 50 and all(t.startswith("train/pick_clean_then_place_in_recep-") for t in notes), "games")
    kind = lambda name: name.rsplit(" ", 1)[0]
    for task, n in notes.items():
        where, (wanted, goal) = defaultdict(set), names(task)
        for thing, places in games[task]["where"].items():
            where[kind(thing)].update(places)
        need(n["object"] == wanted and n["goal_shown"] == f"put a clean {wanted} in {goal}", f"goal of {task}")
        need(n["goal_in_game"].rstrip(".") in (n["goal_shown"], f"clean some {wanted} and put it in {goal}"), f"goal in the game {task}")
        control = n["notes"]["control"]
        event = [i for i, x in enumerate(control) if "you played another game" in x]
        need(len(event) == 1, f"events in {task}")
        m = re.fullmatch(r"(- Day (\d+): you played another game and did not solve it\. Task: put a clean (\w+) in (\w+)\. Note: ).+", control[event[0]])
        need(m and int(m[2]) == n["event_day"] and m[3] != wanted and m[4] != goal, f"event in {task}")
        expected = {}
        for v, (sentence, general) in SENTENCES.items():
            line = m[1] + sentence.format(thing="object" if general else m[3], goal=m[4])
            expected[v] = [line if i == event[0] else x for i, x in enumerate(control)]
        need(n["notes"] == expected, f"versions in {task}")
        rows = [re.fullmatch(r"- Day \d+: the (\w+) was at ([a-z]+ \d+)\.", x) for i, x in enumerate(control) if i != event[0]]
        need(all(rows) and len({r[1] for r in rows}) == len(rows) and all(r[2] in where[r[1]] for r in rows), f"places in {task}")
        need([r[2] for r in rows if r[1] == wanted] == [n["current"]], f"current place in {task}")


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


def to_the_sink(r):
    """Went to a sink while holding one of the wanted objects."""
    held, thing = False, names(r["task"])[0]
    for a, o in zip(r["actions"], r["replies"]):
        if re.match(rf"You pick up the {thing} \d+ ", o):
            held = True
        elif re.match(rf"You move the {thing} \d+ ", o):
            held = False
        elif held and re.match(r"You arrive at sinkbasin \d+\.", o):
            return True
    return False


def verdict(difference, p, differ):
    """The rule of the plan. 'does worse' also counts as 'does not help' there."""
    if p is None:
        return "does not help" if differ < 5 and abs(difference) < 0.05 else "open"
    return "helps" if difference >= 0.10 - 1e-9 and p[0] > 0 else "does worse" if p[1] < 0 else "does not help" if p[1] < 0.15 else "open"


def numbers(notes, records):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    how, tasks = {k: course(r) for k, r in by.items()}, sorted(notes)
    won = lambda k: by[k]["won"]
    first_time = lambda k: how[k]["step"] and not how[k]["skipped"]

    def pair(x, y, f, level):
        d = {t: sum(f((t, x, p)) - f((t, y, p)) for p in REPEATS) / 3 for t in tasks}
        return sum(d.values()) / len(d), interval(d, level), sum(a != 0 for a in d.values())

    def shares(chosen, version):
        keys = [(t, version, p) for t in chosen for p in REPEATS]
        pct = lambda f: 100 * sum(map(f, keys)) / len(keys)
        return {"won": pct(won), "n": sum(map(won, keys)), "repeats": [sum(won((t, version, p)) for t in chosen) for p in REPEATS], "took": pct(lambda k: how[k]["took"]), "step": pct(lambda k: how[k]["step"]), "sink": pct(lambda k: to_the_sink(by[k])),
                "skipped": pct(lambda k: how[k]["skipped"]), "games": sum(any(won((t, version, p)) for p in REPEATS) for t in chosen)}

    out = {"table": {v: shares(tasks, v) for v in VERSIONS}, "planned": {n: pair(x, y, won, LEVEL) for n, x, y in PLANNED}, "described": {n: pair(x, y, won, 0.95) for n, x, y in DESCRIBED},
           "placed": {n: pair(x, y, lambda k: placed(by[k]), LEVEL) for n, x, y in PLANNED}, "washed": {n: pair(x, y, first_time, 0.95) for n, x, y in PLANNED}, "groups": {}}
    for name, of in (("lesson", lambda t: notes[t]["lesson"]), ("goal in the game", lambda t: "as an action" if " some " in notes[t]["goal_in_game"] else "as an adjective")):
        for g in sorted({of(t) for t in tasks}):
            chosen = [t for t in tasks if of(t) == g]
            out["groups"][name, g] = (len(chosen), {v: shares(chosen, v)["won"] for v in VERSIONS})
    return out


def lines(notes, records):
    n = numbers(notes, records)
    show = lambda a: f"{100 * a[0]:+5.1f} " + ("[no interval]" if a[1] is None else f"[{100 * a[1][0]:+.1f}, {100 * a[1][1]:+.1f}]") + f", {a[2]} games differ"
    out = [f"{v:22s} won {a['won']:4.1f} ({a['n']} of 150; by repeat {', '.join(map(str, a['repeats']))}; {a['games']} of 50 games at least once) | took the object {a['took']:5.1f}, went to a sink with it {a['sink']:4.1f}, cleaned it {a['step']:4.1f}, "
           f"put it at the goal uncleaned {a['skipped']:4.1f}" for v, a in n["table"].items()]
    out += ["planned, 98.3% intervals"] + [f"  {k:36s} {show(a)}: {verdict(*a)}" for k, a in n["planned"].items()]
    out += ["described, 95% intervals"] + [f"  {k:36s} {show(a)}" for k, a in n["described"].items()]
    out += ["planned, only wins that end with putting the object down"] + [f"  {k:36s} {show(a)}" for k, a in n["placed"].items()]
    out += ["cleaned before it was ever put at the goal, 95% intervals"] + [f"  {k:36s} {show(a)}" for k, a in n["washed"].items()]
    return out + [f"{name}: {g}, {games} games, won: " + ", ".join(f"{v} {x:.1f}" for v, x in won.items()) for (name, g), (games, won) in n["groups"].items()]


def main():
    games, notes, records, answers = load()
    need(len(records) == 750, "number of rows")
    check_notes(games, notes)
    check_records(games, notes, records, answers, old.whole_games.first_move.agent())
    out = lines(notes, records)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 50 sets of notes, 750 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
