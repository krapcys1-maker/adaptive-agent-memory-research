"""Rebuild every note, first prompt, result and number of this folder from its data files. Standard library only:

    python data/lab/alfworld-lesson-condition-235-qwen3-4b/check.py"""
import importlib.util
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
MISFIT = HERE.parent / "alfworld-lesson-misfit-302-qwen3-4b"
VERSIONS = {"cleaning": ("lesson", "with_condition", "general_condition", "words_of_the_task", "longer_only"), "heating": ("with_condition", "control")}
REPEATS = {"cleaning": (1, 2), "heating": (1, 2, 3, 4, 5, 6)}
GAMES = {"cleaning": 108, "heating": 127}
LEVEL = 1 - 0.05 / 5
OPENINGS = {"lesson": "", "with_condition": "when the task asks for a clean object, ", "general_condition": "when the task at hand depends on it, ",
            "words_of_the_task": "some tasks ask you for a clean object: ", "longer_only": "this is what was written down that day: "}
PLANNED = (("cleaning", "with_condition", "lesson"), ("cleaning", "longer_only", "lesson"), ("cleaning", "general_condition", "longer_only"),
           ("cleaning", "words_of_the_task", "longer_only"), ("heating", "with_condition", "control"))
DESCRIBED = (("cleaning", "with_condition", "longer_only"), ("cleaning", "with_condition", "general_condition"), ("cleaning", "with_condition", "words_of_the_task"),
             ("cleaning", "general_condition", "words_of_the_task"), ("cleaning", "general_condition", "lesson"), ("cleaning", "words_of_the_task", "lesson"))
RULE = "counts as clean"
NO_STEP = re.compile(r"(not|n't) (\w+ ){0,3}(include|list|have|contain|offer|provide)|\bno (\w+ ){0,3}(action|option|way)\b|not (\w+ ){0,3}(available|listed|admissible)|n't (available|listed)")
DONE = re.compile(r"\b(taken|performed|occurred|recorded|happened|been|mention|mentioned|notes?|record)\b")
SETTINGS = {"format_reminder": True, "max_tokens": 2048, "min_tokens": 8, "model": "Qwen/Qwen3-4B-Instruct-2507-FP8", "temperature": 0.7}
SENTENCE = re.compile(r"(?<=[.!?:])\s|\n")


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


misfit = module(MISFIT / "check.py", "lesson_condition_misfit_check")  # our own copy: the same checks of prompts, wins and answers, for these versions
old, need, names, room, course, two_places, verdict = misfit.old, misfit.need, misfit.names, misfit.room, misfit.course, misfit.two_places, misfit.verdict
name = lambda x: f"{x[0]}: {x[1]} - {x[2]}"


def load():
    """The rooms are those of the misfit study and are not stored twice."""
    read = lambda path: [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    answers = [json.loads(x) for x in misfit.gzip.decompress((HERE / "answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    notes = read(HERE / "notes.jsonl")
    need(len({n["task"] for n in notes}) == len(notes), "a game twice")
    return {g["task"]: g for g in read(MISFIT / "games.jsonl")}, {n["task"]: n for n in notes}, read(HERE / "records.jsonl"), answers


def check_notes(games, notes):
    """The cleaning and heating games of the misfit study, without its heating games about a plate, with the same lists; its check.py compares them with the rooms."""
    earlier = {(n := json.loads(x))["task"]: n for x in (MISFIT / "notes.jsonl").read_text(encoding="utf-8").splitlines()}
    need(set(notes) == {t for t, n in earlier.items() if n["kind"] == "cleaning" or n["kind"] == "heating" and n["object"] != "plate"} and set(notes) <= set(games), "games")
    need({k: sum(n["kind"] == k for n in notes.values()) for k in GAMES} == GAMES, "games of each kind")
    for task, n in notes.items():
        e = earlier[task]
        need({k: v for k, v in n.items() if k != "notes"} == {k: v for k, v in e.items() if k != "notes"}, f"game {task}")
        control = e["notes"]["control"]
        event = next(i for i, x in enumerate(control) if "you played another game" in x)
        start = control[event].split(" Note: ")[0] + " Note: "
        expected = {v: [start + OPENINGS[v] + misfit.LESSON if i == event else x for i, x in enumerate(control)] if v != "control" else control for v in VERSIONS[n["kind"]]}
        need(n["notes"] == expected, f"versions in {task}")
        need(all(n["notes"][v] == e["notes"][v] for v in ("lesson", "with_condition", "control") if v in n["notes"]), f"not the notes of the misfit study: {task}")


def check_records(games, notes, records, answers, agent):
    """The checks of the misfit study, once for the cleaning and once for the heating games, which have other versions and numbers of plays."""
    need(sorted(r["order"] for r in records) == list(range(1, len(records) + 1)), "order of the plays")
    before = misfit.VERSIONS, misfit.REPEATS
    try:
        for kind in GAMES:
            of = lambda rows: [r for r in rows if notes[r["task"]]["kind"] == kind]
            misfit.VERSIONS, misfit.REPEATS = VERSIONS[kind], REPEATS[kind]
            rows = [{**r, "order": i} for i, r in enumerate(of(records), 1)]
            misfit.check_records(games, {t: n for t, n in notes.items() if n["kind"] == kind}, rows, of(answers), agent)
    finally:
        misfit.VERSIONS, misfit.REPEATS = before


def first_put(r):
    """The first time the wanted object is put at the goal: "ready" (cleaned, or heated and not cooled since), "not_ready", or "never"."""
    thing, step, ready = names(r["task"])[0], "clean" if "pick_clean" in r["task"] else "heat", set()
    for a, o in zip(r["actions"], r["replies"]):
        if m := re.match(rf"You (clean|heat|cool) the ({thing} \d+) ", o):
            ready = ready | {m[2]} if m[1] == step else ready - {m[2]} if (m[1], step) == ("cool", "heat") else ready
        elif (m := re.match(rf"You move the ({thing} \d+) ", o)) and misfit.is_put(r["task"], a):
            return "ready" if m[1] in ready else "not_ready"
    return "never"


def refused_put(r):
    """The object was cleaned (or heated), and the very next action, putting it at the goal, got "Nothing happens.": the agent was still at the sink (or the microwave)."""
    (thing, goal), verb = names(r["task"]), "clean" if "pick_clean" in r["task"] else "heat"
    steps = list(zip(r["actions"], r["replies"]))
    return any(re.match(rf"You {verb} the {thing} \d+ ", o) and re.match(rf"move {thing} \d+ to {goal} ", a or "") and answer == "Nothing happens." for (_, o), (a, answer) in zip(steps, steps[1:]))


def finds_no_step(answer):
    """A rough sign that the model misses the action "clean": one sentence has "clean" or "wash", "action", and words such as "does not include" or "no action";
    sentences about what was done or noted before ("no action has been taken to clean it") do not count."""
    return any(re.search("clean|wash", x) and "action" in x and NO_STEP.search(x) and not DONE.search(x) for x in SENTENCE.split(answer.lower()))


def numbers(games, notes, records, answers):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    how, first, tasks = {k: course(r) for k, r in by.items()}, {k: first_put(r) for k, r in by.items()}, {k: sorted(t for t, n in notes.items() if n["kind"] == k) for k in GAMES}
    won, placed = (lambda k: by[k]["won"]), (lambda k: old.placed(by[k]))

    def pair(x, f, level, chosen=None):
        """Whole numbers per game until the end, so that a tie is exactly 0."""
        kind, a, b = x
        plays = REPEATS[kind]
        d = {t: sum(bool(f((t, a, p))) - bool(f((t, b, p))) for p in plays) for t in chosen or tasks[kind]}
        p = old.interval(d, level)
        return sum(d.values()) / len(d) / len(plays), p and tuple(q / len(plays) for q in p), sum(v > 0 for v in d.values()), sum(v < 0 for v in d.values())

    def shares(kind, version, chosen=None):
        keys = [(t, version, p) for t in chosen or tasks[kind] for p in REPEATS[kind]]
        pct = lambda f: 100 * sum(map(f, keys)) / len(keys)
        return {"won": pct(won), "n": sum(map(won, keys)), "plays": len(keys), "repeats": [sum(won((t, version, p)) for t in chosen or tasks[kind]) for p in REPEATS[kind]], **{q: pct(lambda k: how[k][q]) for q in ("took", "sink", "step", "needless")},
                **{q: pct(lambda k: first[k] == q) for q in ("ready", "not_ready", "never")}}

    def after(kind, version):
        """The answer right after the object was taken, and the action it led to."""
        rows = [(a["answer"], by[k := (a["task"], version, a["repeat"])]["actions"][a["action_number"] - 1] or "", won(k)) for a in answers if a["moment"] == "after_pickup" and a["version"] == version and notes[a["task"]]["kind"] == kind]
        count = lambda f: (sum(map(f, rows)), sum(w for *x, w in rows if f((*x, w))))
        return {"n": len(rows), "straight": count(lambda x: x[1].startswith("go to sinkbasin ")), "looks": count(lambda x: x[1].startswith("examine ")), "rule": count(lambda x: RULE in " ".join(x[0].lower().split())),
                "no_step": count(lambda x: finds_no_step(x[0])), "rule_not_straight": count(lambda x: RULE in " ".join(x[0].lower().split()) and not x[1].startswith("go to sinkbasin "))}

    def wasted(kind, version):
        rows = [by[t, version, p] for t in tasks[kind] for p in REPEATS[kind]]
        lost = [r for r in rows if not r["won"]]
        return {"answers": sum(len(r["actions"]) for r in rows), "not_usable": sum(r["invalid_answers"] for r in rows), "cut": sum(r["truncated_answers"] for r in rows),
                "lost": len(lost), "lost_after_step": sum(course(r)["step"] for r in lost), "refused": sum(map(refused_put, lost))}

    one_place = {k: [t for t in tasks[k] if not two_places(t, games[t])] for k in GAMES}
    parts = {"lesson": lambda t: notes[t]["lesson"], "goal in the game": lambda t: "as an action" if " some " in notes[t]["goal_in_game"] else "short"}
    source = lambda t: "words of a lesson" if t in misfit.EARLIER["wording"] else "old memories"
    out = {"table": {k: {v: shares(k, v) for v in VERSIONS[k]} for k in GAMES}, "rooms": {k: len({room(t) for t in tasks[k]}) for k in GAMES}, "planned": {x: pair(x, won, LEVEL) for x in PLANNED}, "described": {x: pair(x, won, 0.95) for x in DESCRIBED},
           "one_place": ({k: len(v) for k, v in one_place.items()}, {x: pair(x, won, LEVEL, one_place[x[0]]) for x in PLANNED}), "placed": {x: pair(x, placed, LEVEL) for x in PLANNED},
           "heated": pair(PLANNED[4], lambda k: first[k] == "ready", 0.95), "needless": pair(PLANNED[4], lambda k: how[k]["needless"], 0.95), "after": {(k, v): after(k, v) for k in GAMES for v in VERSIONS[k]}, "wasted": {(k, v): wasted(k, v) for k in GAMES for v in VERSIONS[k]}, "groups": {}, "without one": {}}
    for x in PLANNED:
        for label, of in {**parts, **({"study": source} if x[0] == "cleaning" else {"goal": lambda t: "fridge" if names(t)[1] == "fridge" else "elsewhere", "goal in three parts": lambda t: g if (g := names(t)[1]) in ("coffeemachine", "fridge") else "other"})}.items():
            for g in sorted({of(t) for t in tasks[x[0]]}):
                chosen = [t for t in tasks[x[0]] if of(t) == g]
                out["groups"][x, f"{label}: {g}"] = (len(chosen), shares(x[0], x[1], chosen)["won"], shares(x[0], x[2], chosen)["won"], pair(x, won, 0.95, chosen))
        for label, of in (("room", room), ("kind of object", lambda t: names(t)[0])):
            m, a, b = len(REPEATS[x[0]]), x[1], x[2]
            left = [sum(won((t, a, p)) - won((t, b, p)) for t in chosen for p in REPEATS[x[0]]) / m / len(chosen) for g in sorted({of(t) for t in tasks[x[0]]}) for chosen in [[t for t in tasks[x[0]] if of(t) != g]]]
            out["without one"][x, label] = (len(left), min(left), max(left))
    return out


def lines(games, notes, records, answers):
    n = numbers(games, notes, records, answers)
    show = lambda a: f"{100 * a[0]:+5.1f} " + ("[no interval]" if a[1] is None else f"[{100 * a[1][0]:+.1f}, {100 * a[1][1]:+.1f}]") + f", higher in {a[2]} games, lower in {a[3]}"
    block = lambda pairs: [f"  {name(x):52s} {show(a)}" for x, a in pairs.items()]
    out = []
    for k, table in n["table"].items():
        step = {"cleaning": "cleaned", "heating": "heated"}[k]
        out.append(f"{k}: {GAMES[k]} games, {n['rooms'][k]} rooms")
        out += [f"  {v:17s} won {a['won']:4.1f} ({a['n']} of {a['plays']}; by repeat {', '.join(map(str, a['repeats']))}) | took the object {a['took']:4.1f}, was at a sink with it {a['sink']:4.1f}, {step} it {a['step']:4.1f}, "
                f"first put at the goal: {step} {a['ready']:4.1f}, not {step} {a['not_ready']:4.1f}, never {a['never']:4.1f}, needless trips {a['needless']:3.1f}" for v, a in table.items()]
    repeated = verdict(*(a := n["planned"][PLANNED[0]])[:2], a[2] + a[3]) == "more"
    out += ["planned, 99% intervals"] + [f"  {name(x):52s} {show(a)}: " + (verdict(a[0], a[1], a[2] + a[3]) if repeated or x in (PLANNED[0], PLANNED[4]) else "no verdict, the last result did not repeat") for x, a in n["planned"].items()]
    sizes, planned = n["one_place"]
    out += [f"planned, without the games that list the object in two places, one of them the goal ({sizes['cleaning']} and {sizes['heating']} games left), 99% intervals"] + block(planned)
    out += ["planned, only wins that end with putting the object down, 99% intervals"] + block(n["placed"])
    out += ["described, 95% intervals"] + block(n["described"])
    out += [f"heating, hot when it was first put at the goal, 95% interval: {name(PLANNED[4])} {show(n['heated'])}", f"heating, needless trips to the sink, 95% interval: {name(PLANNED[4])} {show(n['needless'])}"]
    out += ["parts of the games, share of plays won with each version, 95% intervals"] + [f"  {name(x):52s} {part}, {size} games: {a:.1f} and {b:.1f}, {show(d)}" for (x, part), (size, a, b, d) in n["groups"].items()]
    out += ["left out in turn, smallest and largest difference"] + [f"  {name(x):52s} each {part} ({size}): {100 * a:+.1f} to {100 * b:+.1f}" for (x, part), (size, a, b) in n["without one"].items()]
    of = lambda x: f"{x[0]} ({x[1]} won)"
    out += ["answers that could not be used, and lost plays"] + [f"  {k}, {v:17s} {a['answers']} answers: {a['not_usable']} not usable, {a['cut']} cut at the length limit | {a['lost']} plays lost, {a['lost_after_step']} of them after the object was {'cleaned' if k == 'cleaning' else 'heated'}, "
        f"in {a['refused']} the next action was a put at the goal that the game refused" for (k, v), a in n["wasted"].items()]
    return out + ["the answer right after taking the object, and the action it led to"] + [f"  {k}, {v:17s} {a['n']} answers: went straight to a sink {of(a['straight'])}, examined something {of(a['looks'])}, has the words \"{RULE}\" {of(a['rule'])}, "
        f"has them and did not go straight to a sink {of(a['rule_not_straight'])}, a sentence that seems to miss an action for cleaning {of(a['no_step'])}" for (k, v), a in n["after"].items()]


def main():
    games, notes, records, answers = load()
    need(len(records) == 2604, "number of rows")
    run = json.loads((HERE / "run.json").read_text(encoding="utf-8"))
    need(run["plays_with_these_settings"] == len(records) and run["settings"] == SETTINGS and run["exit_code"] == 0 and run["stopped"] == [], "run.json")
    trial = run["trial"]  # counted from the full log, which is not in this folder
    need(run["empty_answers"] == trial["empty_answers"] == 0 and trial["plays"] == 14 and trial["games"] == 4 and set(trial["answers"]) == set(trial["not_usable"]) == {v for x in VERSIONS.values() for v in x} and all(0 <= trial["not_usable"][v] <= a and a > 0 for v, a in trial["answers"].items()), "the trial or an empty answer")
    check_notes(games, notes)
    check_records(games, notes, records, answers, old.whole_games.first_move.agent())
    misfit.same_answer_twice(answers)
    out = lines(games, notes, records, answers)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 235 sets of notes, 2604 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
