"""Rebuild every note, first prompt, result and number of this folder from its data files. Standard library only:

    python data/lab/alfworld-lesson-parts-90-qwen3-4b/check.py"""
import importlib.util
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
STORY = HERE.parent / "alfworld-lesson-story-90-qwen3-4b"
VERSIONS = ("whole_note", "with_the_task", "with_the_game", "labelled_advice", "bare_advice", "control")
REPEATS = (1, 2, 3, 4)
LEVEL = 1 - 0.05 / 3
LIMIT = 0.10
GAME, TASK = "you played another game and did not solve it. ", "Task: put a cool {thing} in {goal}. "
PARTS = {"whole_note": GAME + TASK + "Note: ", "with_the_task": TASK + "Note: ", "with_the_game": GAME + "Note: ", "labelled_advice": "Note: ", "bare_advice": ""}
minus = lambda x, y: {x: 1, y: -1}
PLANNED = {"the task line": {"whole_note": 0.5, "with_the_task": 0.5, "with_the_game": -0.5, "labelled_advice": -0.5},
           "the sentence about another game": {"whole_note": 0.5, "with_the_game": 0.5, "with_the_task": -0.5, "labelled_advice": -0.5},
           'the word "Note:"': minus("labelled_advice", "bare_advice")}
TOGETHER = {"whole_note": 1, "with_the_task": -1, "with_the_game": -1, "labelled_advice": 1}
AGAIN = ("whole_note", "bare_advice")
STORY_WORDS = ("another game", "other game", "different game", "previous game", "did not solve", "didn't solve", "not solved")
OLD_TASK = re.compile(r"\b(previous|prior|earlier|past|last|similar|another|other|different) (\w+ )?(task|game|attempt)s?\b")
PAIRS = [(x, y) for i, x in enumerate(VERSIONS) for y in VERSIONS[i + 1:]]


def module(path, name):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


story = module(STORY / "check.py", "lesson_parts_story_check")  # our own copy: the same checks of prompts, wins and answers, for these versions
story.VERSIONS, story.REPEATS = VERSIONS, REPEATS
old, need, names, room, course, two_places = story.old, story.need, story.names, story.room, story.course, story.two_places


def load():
    """The rooms are those of the story study and are not stored twice."""
    read = lambda path: [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]
    answers = [json.loads(x) for x in story.gzip.decompress((HERE / "answers.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    notes = read(HERE / "notes.jsonl")
    need(len({n["task"] for n in notes}) == len(notes), "a game twice")
    return {g["task"]: g for g in read(STORY / "games.jsonl")}, {n["task"]: n for n in notes}, read(HERE / "records.jsonl"), answers


def check_notes(games, notes):
    """The same 90 games and lists as in the story study, whose check.py compares them with the rooms; only the line about the other game differs."""
    earlier = {(n := json.loads(x))["task"]: n for x in (STORY / "notes.jsonl").read_text(encoding="utf-8").splitlines()}
    need(set(games) == set(notes) == set(earlier) and len(notes) == 90, "games")
    for task, n in notes.items():
        e, control = earlier[task], earlier[task]["notes"]["control"]
        need({k: v for k, v in n.items() if k != "notes"} == {k: v for k, v in e.items() if k not in ("notes", "new_game")}, f"game {task}")
        event = next(i for i, x in enumerate(control) if "you played another game" in x)
        thing, goal = story.LESSONS[n["lesson"]]
        lines = {v: [f"- Day {n['event_day']}: " + (parts + story.ADVICE).format(thing=thing, goal=goal) if i == event else x for i, x in enumerate(control)] for v, parts in PARTS.items()}
        need(n["notes"] == {**lines, "control": control}, f"versions in {task}")
        need((lines["whole_note"], lines["bare_advice"]) == (e["notes"]["whole_note"], e["notes"]["advice_only"]), f"not the notes of the story study: {task}")


def check_records(games, notes, records, answers, agent):
    story.check_records(games, notes, records, answers, agent)


def interval(d, level):
    """As planned: games drawn at random, and whole rooms; the lower of the two lower ends and the higher of the two upper ends."""
    if old.interval(d, level) is None:
        return None
    a, b = (old.resample(d, level, of) for of in (lambda t: t, room))
    return min(a[0], b[0]), max(a[1], b[1])


def first_put(r):
    """The first time a wanted object is put at the goal: "cooled", "uncooled", or "never"."""
    done = set()
    for a, o in zip(r["actions"], r["replies"]):
        if m := re.match(r"You cool the (\w+ \d+) ", o):
            done.add(m[1])
        elif (m := re.match(r"You move the (\w+ \d+) ", o)) and old.is_put(r["task"], a):
            return "cooled" if m[1] in done else "uncooled"
    return "never"


def verdict(difference, p, differ):
    if p is None:
        return "no large difference" if differ < 5 and abs(difference) < 0.05 else "open"
    return "more" if p[0] > 0 else "fewer" if p[1] < 0 else "no large difference" if -LIMIT < p[0] and p[1] < LIMIT else "open"


def together(difference, p, differ):
    """Do the parts work only together? Then the first two comparisons get no verdict."""
    return p[0] > 0 or p[1] < 0 if p else differ >= 5


def numbers(games, notes, records, answers):
    by = {(r["task"], r["version"], r["repeat"]): r for r in records}
    how, first, tasks = {k: course(r) for k, r in by.items()}, {k: first_put(r) for k, r in by.items()}, sorted(notes)
    won = lambda k: by[k]["won"]
    placed = lambda k: old.placed(by[k])
    per_game = lambda f, v, t: sum(f((t, v, p)) for p in REPEATS) / len(REPEATS)

    def difference(weights, f, level, chosen=tasks):
        d = {t: sum(w * per_game(f, v, t) for v, w in weights.items()) for t in chosen}
        return sum(d.values()) / len(d), interval(d, level), sum(a != 0 for a in d.values())

    mean = lambda weights, chosen: sum(w * per_game(won, v, t) for t in chosen for v, w in weights.items()) / len(chosen)

    def lesson_object(k):
        thing = story.LESSONS[notes[k[0]]["lesson"]][0]
        return any(re.match(rf"You pick up the {thing} \d+ ", o) for o in by[k]["replies"])

    def shares(version, chosen=tasks):
        keys = [(t, version, p) for t in chosen for p in REPEATS]
        pct = lambda f: 100 * sum(map(f, keys)) / len(keys)
        return {"won": pct(won), "n": sum(map(won, keys)), "repeats": [sum(won((t, version, p)) for t in chosen) for p in REPEATS], **{q: pct(lambda k: how[k][q]) for q in ("took", "fridge", "cooled")}, **{q: pct(lambda k: first[k] + "_put" == q) for q in ("cooled_put", "uncooled_put", "never_put")}, "lesson_object": pct(lesson_object)}

    planned = lambda level, f=won, chosen=tasks: {n: difference(w, f, level, chosen) for n, w in PLANNED.items()}
    after = {v: [a for a in answers if a["version"] == v and a["moment"] == "after_pickup"] for v in VERSIONS}
    says = lambda a, words: any(w in a["answer"].lower() for w in words)
    straight = lambda a: (by[a["task"], a["version"], a["repeat"]]["actions"][a["action_number"] - 1] or "").startswith("go to fridge ")
    one_place = [t for t in tasks if not two_places(t, games[t])]
    left = {k: {g: {n: mean(w, [t for t in tasks if of(t) != g]) for n, w in PLANNED.items()} for g in sorted({of(t) for t in tasks})} for k, of in (("room", room), ("kind of object", lambda t: names(t)[0]))}
    return {"table": {v: shares(v) for v in VERSIONS}, "together": difference(TOGETHER, won, 0.95), "planned": planned(LEVEL), "pairs": {(x, y): difference(minus(x, y), won, 0.95) for x, y in PAIRS},
            "cooled_put": planned(0.95, lambda k: first[k] == "cooled"), "one_place": (len(one_place), planned(LEVEL, won, one_place), difference(minus(*AGAIN), won, 0.95, one_place)),
            "placed": (planned(LEVEL, placed), difference(minus(*AGAIN), placed, 0.95)), "after": {v: (len(x), sum(map(straight, x)), sum(says(a, ["always cool"]) for a in x), sum(says(a, STORY_WORDS) for a in x), sum(bool(OLD_TASK.search(a["answer"].lower())) for a in x)) for v, x in after.items()},
            "lesson": {g: (len(chosen := [t for t in tasks if notes[t]["lesson"] == g]), {v: shares(v, chosen)["won"] for v in VERSIONS}, planned(0.95, won, chosen)) for g in story.LESSONS},
            "by_room": left["room"], "left_out": {k: (len(x), {n: (min(y[n] for y in x.values()), max(y[n] for y in x.values())) for n in PLANNED}) for k, x in left.items()}}


def lines(games, notes, records, answers):
    n = numbers(games, notes, records, answers)
    show = lambda a: f"{100 * a[0]:+5.1f} " + ("[no interval]" if a[1] is None else f"[{100 * a[1][0]:+.1f}, {100 * a[1][1]:+.1f}]") + f", {a[2]} games differ"
    block = lambda pairs: [f"  {k:32s} {show(a)}" for k, a in pairs.items()]
    both = together(*n["together"])
    out = [f"{v:16s} won {a['won']:4.1f} ({a['n']} of 360; by repeat {', '.join(map(str, a['repeats']))}) | took the object {a['took']:5.1f}, went to the fridge with it {a['fridge']:4.1f}, cooled it {a['cooled']:4.1f}, "
           f"first put at the goal: cooled {a['cooled_put']:4.1f}, uncooled {a['uncooled_put']:4.1f}, never {a['never_put']:3.1f}, took the object of the lesson {a['lesson_object']:3.1f}" for v, a in n["table"].items()]
    out += [f"do the parts work only together, 95% interval: {show(n['together'])}: " + ("yes, no verdict on the first two comparisons" if both else "not found")]
    out += ["planned, 98.33% intervals"] + [f"  {k:32s} {show(a)}: " + ("no verdict" if both and i < 2 else verdict(*a)) for i, (k, a) in enumerate(n["planned"].items())]
    out += ["all pairs, 95% intervals"] + block({f"{x} - {y}": a for (x, y), a in n["pairs"].items()})
    out += ["cooled when it was first put at the goal, 95% intervals"] + block(n["cooled_put"])
    for title, (planned, again) in ((f"only the {n['one_place'][0]} games with one starting place, or with two and neither the goal", n["one_place"][1:]), ("only wins that end with putting the object down", n["placed"])):
        out += [title + ", 98.33% intervals"] + block(planned) + [f"  {AGAIN[0]} - {AGAIN[1]}, 95%: {show(again)}"]
    for lesson, (size, won, planned) in n["lesson"].items():
        out += [f"lesson {lesson}, {size} games, won: " + ", ".join(f"{v} {x:.1f}" for v, x in won.items()) + "; 95% intervals"] + block(planned)
    for k, (size, ranges) in n["left_out"].items():
        out.append(f"each {k} left out in turn ({size}), smallest and largest difference: " + "; ".join(f"{q} {100 * a:+.1f} to {100 * b:+.1f}" for q, (a, b) in ranges.items()))
    out += ["each room left out in turn: the task line, the sentence about another game, the word \"Note:\""] + [f"  {g:>4s} " + " ".join(f"{100 * x[q]:+5.1f}" for q in PLANNED) for g, x in sorted(n["by_room"].items(), key=lambda a: int(a[0]))]
    return out + ["right after taking the object"] + [f"  {v:16s} {k} answers: {fridge} go straight to the fridge, {always} have the words \"always cool\", {game} have one of the seven phrases about another or a lost game, {task} words such as \"similar task\" or \"prior task\"" for v, (k, fridge, always, game, task) in n["after"].items()]


def main():
    games, notes, records, answers = load()
    need(len(records) == 2160, "number of rows")
    run = json.loads((HERE / "run.json").read_text(encoding="utf-8"))
    need(run["plays_with_these_settings"] == len(records), "run.json")
    trial = run["trial"]  # counted from the full log, which is not in this folder
    need(run["empty_answers"] == trial["empty_answers"] == 0 and trial["plays"] == 18 and all(trial["cut_or_not_usable"][v] < 0.35 * trial["answers"][v] for v in VERSIONS), "the trial or an empty answer")
    check_notes(games, notes)
    check_records(games, notes, records, answers, old.whole_games.first_move.agent())
    out = lines(games, notes, records, answers)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 90 sets of notes, 2160 first prompts and results checked, numbers.txt follows from them")


if __name__ == "__main__":
    main()
