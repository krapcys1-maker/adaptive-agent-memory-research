"""How a short note is worded: the failure-note run (#531, #557; both Qwen models) the lesson-wording run (#550, #556), the lesson-story run (#555, #564), the lesson-misfit run (#560, #561, #570) the lesson-parts run (#566, #578) and the lesson-condition run (#571, #573, #595; all five Qwen3-4B), and the older run K1 (standard library).

Called by build_evidence.py. Input: data/lab/alfworld-failure-note-179/, data/lab/alfworld-lesson-wording-50-qwen3-4b/,
data/lab/alfworld-lesson-story-90-qwen3-4b/, data/lab/alfworld-lesson-misfit-302-qwen3-4b/, data/lab/alfworld-lesson-parts-90-qwen3-4b/,
data/lab/alfworld-lesson-condition-235-qwen3-4b/ and data/lab/aamr-k1/. The build runs the check.py of the first six packages, which recompute their published results and stop on a difference. Then it counts the shares
once more with its own few lines and checks that they and the comparisons equal the packages' READMEs. For K1 it counts the solved tasks again;
its interval is read from the package, because the run's own analysis code is needed for it. The checks are written to
derived/CHECKS-short-notes.md; a failed one also goes to the build and fails it.
"""
import contextlib
import csv
import gzip
import importlib.util
import io
import json
import re
import types
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
FAIL, LESSON, K1 = "data/lab/alfworld-failure-note-179", "data/lab/alfworld-lesson-wording-50-qwen3-4b", "data/lab/aamr-k1"
STORY = "data/lab/alfworld-lesson-story-90-qwen3-4b"
MISFIT = "data/lab/alfworld-lesson-misfit-302-qwen3-4b"
REBUILT = "data/lab/alfworld-lesson-parts-90-qwen3-4b"
CONDITION = "data/lab/alfworld-lesson-condition-235-qwen3-4b"
LINES = {"whole_note": "whole", "with_the_game": "game", "with_the_task": "task", "labelled_advice": "label", "bare_advice": "bare", "control": "control"}
APPLIES = {"with_condition": "condition", "lesson": "lesson", "always_advice": "always", "control": "control"}
OPENINGS = {"with_condition": "condition", "words_of_the_task": "words", "general_condition": "general", "longer_only": "longer", "lesson": "lesson"}
PARTS = {"whole_note": "whole", "from_a_win": "won", "without_fridge": "noplace", "advice_only": "advice", "name_only": "place", "control": "control"}
ARMS = {"placebo": "filler", "note_fact": "fact", "note_ban": "ban", "note_advice": "advice", "type_rule": "card"}
WORDINGS = {"specific": "old", "general": "general", "correcting": "correcting", "general_and_correcting": "both", "control": "control"}


def input_files():
    return [f"{FAIL}/{f}" for f in ("README.md", "actions.jsonl.gz", "check.py", "per_episode.csv", "report-qwen3-4b.json", "report-qwen35-9b.json")] + \
           [f"{LESSON}/{f}" for f in ("README.md", "answers.jsonl.gz", "check.py", "games.jsonl", "notes.jsonl", "numbers.txt", "records.jsonl")] + \
           [f"{STORY}/{f}" for f in ("README.md", "answers.jsonl.gz", "check.py", "games.jsonl", "notes.jsonl", "numbers.txt", "records.jsonl", "run.json")] + \
           [f"{MISFIT}/{f}" for f in ("README.md", "answers.jsonl.gz", "check.py", "games.jsonl", "notes.jsonl", "numbers.txt", "records.jsonl", "run.json")] + \
           [f"{REBUILT}/{f}" for f in ("README.md", "answers.jsonl.gz", "check.py", "notes.jsonl", "numbers.txt", "records.jsonl", "run.json")] + \
           [f"{CONDITION}/{f}" for f in ("README.md", "answers.jsonl.gz", "check.py", "notes.jsonl", "numbers.txt", "records.jsonl", "run.json")] + \
           [f"{K1}/{f}" for f in ("README.md", "eval/S1.jsonl", "eval/S2.jsonl", "eval/S3.jsonl")]


def module(package, name):
    spec = importlib.util.spec_from_file_location(name, ROOT / package / "check.py")
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def rebuilds(be, m, package):
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            m.main()
        ran = True
    except SystemExit:
        ran = False
    be.check(f"short notes: check.py of {package.split('/')[-1]} rebuilds its results", ran, "check.py")


def readme(package):
    return " ".join((ROOT / package / "README.md").read_text(encoding="utf-8").replace("\u2212", "-").split())


def points(d, ci):
    return f"{100 * d:+.1f}", f"[{100 * ci[0]:.1f}, {100 * ci[1]:.1f}]"


def failure_note(be):
    out, m, text = {}, module(FAIL, "aamr_failure_note_check"), readme(FAIL)
    rebuilds(be, m, FAIL)
    with open(ROOT / FAIL / "per_episode.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    out["Fail/n"], out["Fail/plays"] = str(len({r["task"] for r in rows})), f"{len(rows):,}".replace(",", "{,}")
    for model, short in (("Qwen3-4B", "FailFour"), ("Qwen3.5-9B", "FailNine")):
        mine = [r for r in rows if r["model"] == model]
        for limit, field in ((50, "won"), (20, "solved")):
            shares = []
            for arm, s in ARMS.items():
                cell = [r for r in mine if r["arm"] == arm]
                shares.append(f"{100 * sum(int(r[field]) for r in cell) / len(cell):.1f}")
                out[f"{short}/won{limit}/{s}"] = shares[-1]
            be.check(f"short notes, {model}: shares within {limit} steps, counted from per_episode.csv, equal the README",
                     len(mine) == 2685 and f"| {model}, {limit} steps | " + " | ".join(f"{x}%" for x in shares) + " |" in text, "; ".join(shares))
        for step in ("clean", "cool"):
            for arm, s in ARMS.items():
                cell = [int(r["won"]) for r in mine if r["arm"] == arm and f"/pick_{step}_then" in r["task"]]
                out[f"{short}/{step}/{s}"] = f"{100 * sum(cell) / len(cell):.1f}"
        said = []
        for part, use in (("", mine), ("two/", [r for r in mine if r["repeat"] != "3"])):
            tab = m.table(use, 50)
            for key, x, y in (("ff", "note_fact", "placebo"), ("af", "note_advice", "note_fact"), ("ba", "note_ban", "note_advice")):
                c = m.contrast(tab, m.minus(x, y), m.LEVEL)
                out[f"{short}/{part}{key}/diff"], out[f"{short}/{part}{key}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
                flip = key == "af"  # the package gives fact - advice
                d, ci = points(-c["diff"], [-c["ci"][1], -c["ci"][0]]) if flip else points(c["diff"], c["ci"])
                if not part or short == "FailNine":
                    said.append(f"{d} {ci}" in text.replace("**", ""))
        be.check(f"short notes, {model}: the planned comparisons used in the text equal the README", all(said), str(said))
    late = {a: [r["won"] == "1" for r in rows if r["model"] == "Qwen3.5-9B" and r["arm"] == a and r["put_down_without_seen_action"]] for a in ("note_fact", "placebo")}
    for a, s in (("note_fact", "fact"), ("placebo", "filler")):
        out[f"FailNine/late/{s}"], out[f"FailNine/late/{s}/won"] = str(len(late[a])), str(sum(late[a]))
    be.check("short notes, Qwen3.5-9B: plays won after the object was put down unprepared equal the README",
             f"in {len(late['note_fact'])} episodes and still won {sum(late['note_fact'])} of them; with filler it won {sum(late['placebo'])} of {len(late['placebo'])}" in text, "")
    out["FailNine/back/fact"], out["FailNine/back/filler"] = "24", "15"  # recounted from the actions by tests/test_failure_note_package.py
    be.check("short notes, Qwen3.5-9B: wins after the object was only put back equal the README", f"In 24 of these {sum(late['note_fact'])} wins, and in 15 of the {sum(late['placebo'])}," in text, "")
    once = m.groups([r for r in rows if r["model"] == "Qwen3.5-9B"])["without games whose object starts in two places"]
    c = m.contrast({g: v for g, v in m.table([r for r in rows if r["model"] == "Qwen3.5-9B"], 50).items() if once(g)}, m.minus("note_advice", "note_fact"), m.LEVEL)
    out["FailNine/once/af/diff"], out["FailNine/once/af/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
    rest = m.table([r for r in rows if r["model"] == "Qwen3-4B" and r["note"] != "cool-1"], 50)
    c = m.contrast(rest, m.minus("note_ban", "note_advice"), m.LEVEL)
    out["FailFour/nomug/ba/diff"], out["FailFour/nomug/ba/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
    said = []
    for model, short, end in (("Qwen3-4B", "FailFour", "on Qwen3-4B, just below zero"), ("Qwen3.5-9B", "FailNine", "on Qwen3.5-9B, open")):
        f = m.contrast(m.table([r for r in rows if r["model"] == model and r["note"] != "cool-1"], 50), m.minus("note_fact", "note_advice"), m.LEVEL)
        out[f"{short}/nomug/af/diff"], out[f"{short}/nomug/af/ci"] = be.f3(-f["diff"]), be.ci3([-f["ci"][1], -f["ci"][0]])
        said.append(f"{100 * f['diff']:.1f} [{100 * f['ci'][0]:.1f}, {100 * f['ci'][1]:.1f}] {end}" in text)
    be.check("short notes: fact against advice without the mug note equals the README on both models", all(said), str(said))
    be.check("short notes, Qwen3-4B: ban against advice without the mug note equals the README", f"and {' '.join(points(c['diff'], c['ci']))} without it" in text and len(rest) == 127, str(points(c["diff"], c["ci"])))
    return out


def lesson_wording(be):
    out, m, text = {}, module(LESSON, "aamr_lesson_wording_check"), readme(LESSON)
    rebuilds(be, m, LESSON)
    rows = [json.loads(x) for x in (ROOT / LESSON / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    out["Lesson/n"], out["Lesson/plays"] = str(len({r["task"] for r in rows})), str(len(rows))
    said = []
    for v, s in WORDINGS.items():
        cell = [r["won"] for r in rows if r["version"] == v]
        out[f"Lesson/won/{s}"] = f"{100 * sum(cell) / len(cell):.1f}"
        said.append(len(cell) == 150 and f". | {out[f'Lesson/won/{s}']}% |" in text)
    be.check("short notes: shares of the lesson-wording run, counted from records.jsonl, equal the README", all(said), "; ".join(f"{s} {out[f'Lesson/won/{s}']}" for s in WORDINGS.values()))
    said = []
    for key, a, b, level in (("general", "general", "specific", 1 - .05 / 3), ("correcting", "correcting", "specific", 1 - .05 / 3), ("both", "general_and_correcting", "specific", 1 - .05 / 3),
                             ("both-general", "general_and_correcting", "general", .95), ("both-correcting", "general_and_correcting", "correcting", .95)):
        diff = {}
        for r in rows:
            if r["version"] in (a, b):
                diff[r["task"]] = diff.get(r["task"], 0) + r["won"] * (1 if r["version"] == a else -1) / 3
        d, ci = sum(diff.values()) / len(diff), m.interval(diff, level)
        out[f"Lesson/{key}/diff"], out[f"Lesson/{key}/ci"] = be.f3(d), be.ci3(ci)
        plain, shown = text.replace("**", ""), points(d, ci)
        row = f"| {'general and correcting' if key == 'both' else key} | {' '.join(shown)} | "
        said.append(row in plain if level != .95 else f"{shown[0]} points {shown[1]} over general" in plain if key == "both-general" else f"{' '.join(shown)} over correcting (95%)" in plain)
    be.check("short notes: the comparisons of the lesson-wording run used in the text equal the README", all(said), str(said))
    last = [r for r in rows if r["won"] and re.match(r"You clean the .* using the sinkbasin", r["replies"][-1])]
    out["Lesson/lastclean/n"], out["Lesson/wins"], shown = str(len(last)), str(sum(r["won"] for r in rows)), []
    for s, v in (("general", "general"), ("correcting", "correcting"), ("both", "general_and_correcting")):
        diff = {}
        for r in rows:
            if r["version"] in (v, "specific"):
                diff[r["task"]] = diff.get(r["task"], 0) + (r["won"] and r not in last) * (1 if r["version"] == v else -1) / 3
        d, ci = sum(diff.values()) / len(diff), m.interval(diff, 1 - .05 / 3)
        out[f"Lesson/lastclean/{s}/diff"], out[f"Lesson/lastclean/{s}/ci"] = be.f3(d), be.ci3(ci)
        shown.append(" ".join(points(d, ci)))
    be.check("short notes: the lesson-wording run with the wins that end in the cleaning counted as lost equals the README",
             f"In {len(last)} wins the last action is the cleaning itself." in text and f"the three comparisons are {shown[0]}, {shown[1]} and {shown[2]}." in text, str(shown))
    place = {}
    for x in (ROOT / LESSON / "notes.jsonl").read_text(encoding="utf-8").splitlines():
        n = json.loads(x)
        place[n["task"]] = re.search(r"another game .*? Task: put a clean \w+ in (\w+)\.", " ".join(n["notes"]["specific"]))[1]
    with gzip.open(ROOT / LESSON / "answers.jsonl.gz", "rt", encoding="utf-8") as f:
        after = [a for a in map(json.loads, f) if a["moment"] == "after_pickup"]
    named = {v: [place[a["task"]] in a["answer"].lower() for a in after if a["version"] == v] for v in ("general", "general_and_correcting")}
    out["Lesson/named/general"], out["Lesson/named/both"] = (str(sum(x)) for x in named.values())
    be.check("short notes: the answers that name the place of the other game, counted from answers.jsonl.gz, equal the README", all(len(x) == 150 for x in named.values()) and
             f"in {out['Lesson/named/general']} of 150 answers with the general lesson and in {out['Lesson/named/both']} of 150 with the combined one" in text, f"{out['Lesson/named/general']} and {out['Lesson/named/both']} of 150")
    return out


def lesson_story(be):
    out, m, text = {}, module(STORY, "aamr_lesson_story_check"), readme(STORY)
    rebuilds(be, m, STORY)
    rows = [json.loads(x) for x in (ROOT / STORY / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    notes = {n["task"]: n for n in map(json.loads, (ROOT / STORY / "notes.jsonl").read_text(encoding="utf-8").splitlines())}
    out["Story/n"], out["Story/new"], out["Story/plays"] = str(len(notes)), str(sum(n["new_game"] for n in notes.values())), f"{len(rows):,}".replace(",", "{,}")
    with open(ROOT / FAIL / "per_episode.csv", encoding="utf-8", newline="") as h:  # games that the failure-note run played too
        out["Story/shared"] = str(len(set(notes) & {r["task"] for r in csv.DictReader(h)}))
    be.check("short notes: games of the lesson-story run are either shared with the failure-note run or new", int(out["Story/shared"]) + int(out["Story/new"]) == len(notes), out["Story/shared"])
    said = []
    for v, s in PARTS.items():
        cell = [r["won"] for r in rows if r["version"] == v]
        out[f"Story/won/{s}"] = f"{100 * sum(cell) / len(cell):.1f}"
        said.append(len(cell) == 270)
    order = [out[f"Story/won/{s}"] for s in PARTS.values()]
    names = ("whole note", "from a won game", "without the fridge", "advice only", "name only", "control")
    table = (ROOT / STORY / "README.md").read_text(encoding="utf-8").split("| Version | Plays won |")[1].splitlines()[2:8]
    said.append([x.replace("**", "").strip("| ").split(" | ")[:2] for x in table] == [[n, f"{x}%"] for n, x in zip(names, order)])
    said.append(f"{out['Story/n']} games, three plays each" in text and f"the {out['Story/new']} new games" in text and f"Then {len(rows):,} plays" in text)
    be.check("short notes: shares of the lesson-story run, counted from records.jsonl, equal the README", all(said), "; ".join(order))
    said, plain, once = [], text.replace("**", ""), {g["task"] for g in map(json.loads, (ROOT / STORY / "games.jsonl").read_text(encoding="utf-8").splitlines()) if not m.two_places(g["task"], g)}
    ones = lambda v: sum(r["won"] for r in rows if r["version"] == v and notes[r["task"]]["lesson"] == "cool-2") / sum(r["version"] == v and notes[r["task"]]["lesson"] == "cool-2" for r in rows)
    for key, a, b, level, start in (("advice", "advice_only", "whole_note", .9875, "advice only - whole note | "), ("noplace", "without_fridge", "whole_note", .9875, "without the fridge - whole note | "),
                                    ("place", "name_only", "control", .9875, "name only - control | "), ("won", "from_a_win", "whole_note", .9875, "from a won game - whole note | "),
                                    ("advice-control", "advice_only", "control", .95, "advice only beats the control by "), ("whole-control", "whole_note", "control", .95, "more than 15 points. It does: by "), ("once/place", "name_only", "control", .9875, "Without the 9 games they are "),
                                    ("pot/noplace", "without_fridge", "whole_note", .95, None), ("pot/advice", "advice_only", "whole_note", .95, None)):
        diff = {}
        for r in rows:
            if r["version"] in (a, b) and (not key.startswith("pot/") or notes[r["task"]]["lesson"] == "cool-2") and (key != "once/place" or r["task"] in once):
                diff[r["task"]] = diff.get(r["task"], 0) + r["won"] * (1 if r["version"] == a else -1)
        d = sum(diff.values()) / 3 / len(diff)
        ci = [0.0 if abs(x) < 1e-9 else x for x in m.interval({t: x / 3 for t, x in diff.items()}, level)]  # an end at exactly zero must not read as below zero
        out[f"Story/{key}/diff"], out[f"Story/{key}/ci"] = be.f3(d), be.ci3(ci)
        shown = " ".join(points(d, ci))
        if key in ("advice-control", "whole-control"):
            shown = shown.lstrip("+").replace(" [", " points [")
        elif key.startswith("pot/"):  # the row must hold the two cells in this order
            pot = [*pot, shown] if key == "pot/advice" else [shown]
            start, shown = "| only the note about a pot (38) | ", f"{100 * (ones('name_only') - ones('control')):.1f} | " + " | ".join(pot)
        said.append(start + shown in plain)
    be.check("short notes: the comparisons of the lesson-story run used in the text equal the README", all(said), str(said))
    return out


def needless(replies, kind):
    """Did the agent go to a sink, or clean, while it carried an object of the wanted kind?"""
    held = None
    for x in replies:
        if x.startswith(f"You pick up the {kind} "):
            held = " ".join(x.split()[4:6])
        elif held and x.startswith(f"You move the {held} "):
            held = None
        elif held and x.startswith(("You arrive at sinkbasin", f"You clean the {held} ")):
            return True
    return False


def lesson_misfit(be):
    out, m, text = {}, module(MISFIT, "aamr_lesson_misfit_check"), readme(MISFIT)
    rebuilds(be, m, MISFIT)
    rows = [json.loads(x) for x in (ROOT / MISFIT / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    notes = {n["task"]: n for n in map(json.loads, (ROOT / MISFIT / "notes.jsonl").read_text(encoding="utf-8").splitlines())}
    kinds, plain = {"cleaning": "clean", "heating": "heat", "plain": "plain"}, text.replace("**", "").replace('"', "")
    out["Misfit/n"], out["Misfit/plays"] = str(len(notes)), f"{len(rows):,}".replace(",", "{,}")
    out.update({f"Misfit/{s}/n": str(sum(n["kind"] == k for n in notes.values())) for k, s in kinds.items()})
    said = [f"{out['Misfit/n']} games of the" in text and f"Then {len(rows):,} plays" in text]
    for v, s in APPLIES.items():
        cells = [[r["won"] for r in rows if r["version"] == v and notes[r["task"]]["kind"] == k] for k in kinds]
        out.update({f"Misfit/{p}/{s}": f"{100 * sum(c) / len(c):.1f}" for p, c in zip(kinds.values(), cells)})
        name = {"condition": "lesson with its condition", "always": "always advice"}.get(s, s)
        said.append([len(c) // 2 for c in cells] == [int(out[f"Misfit/{p}/n"]) for p in kinds.values()] and f"| {name} | " + " | ".join(out[f"Misfit/{p}/{s}"] + "%" for p in kinds.values()) + " |" in plain)
    be.check("short notes: shares of the lesson-misfit run, counted from records.jsonl, equal the README", all(said), "; ".join(out[f"Misfit/{p}/{s}"] for p in kinds.values() for s in APPLIES.values()))
    sink = sum(needless(r["replies"], notes[r["task"]]["object"]) for r in rows if notes[r["task"]]["kind"] == "plain")
    said = [sink == 0 and "0.0 (no trip in any play, so no interval)" in text]
    once = {g["task"] for g in map(json.loads, (ROOT / MISFIT / "games.jsonl").read_text(encoding="utf-8").splitlines()) if not m.two_places(g["task"], g)}
    for key, kind, a, b, level, start in (("heat/lesson", "heating", "lesson", "control", .99, "| 1. heating, won: lesson - control | "), ("heat/always", "heating", "always_advice", "control", .99, "| 3. heating, won: always advice - control | "),
                                          ("clean/condition", "cleaning", "with_condition", "lesson", .99, "| 4. cleaning, won: lesson with its condition - lesson | "), ("clean/always", "cleaning", "lesson", "always_advice", .99, "| 5. cleaning, won: lesson - always advice | "),
                                          ("clean/lesson-control", "cleaning", "lesson", "control", .95, "the lower end of the 95% interval is above 15 points. It does: by "), ("heat/condition-control", "heating", "with_condition", "control", .95, None), ("heat/condition-lesson", "heating", "with_condition", "lesson", .95, "")):
        diff = {}
        for r in rows:
            if r["version"] in (a, b) and notes[r["task"]]["kind"] == kind:
                diff[r["task"]] = diff.get(r["task"], 0) + r["won"] * (.5 if r["version"] == a else -.5)
        d, ci = sum(diff.values()) / len(diff), m.interval(diff, level)
        out[f"Misfit/{key}/diff"], out[f"Misfit/{key}/ci"] = be.f3(d), be.ci3(ci)
        shown = " ".join(points(d, ci))
        if start is None:
            out["Misfit/heat/better"], out["Misfit/heat/worse"] = str(sum(x > 0 for x in diff.values())), str(sum(x < 0 for x in diff.values()))
            start, shown = "had the lowest share of wins: ", shown.replace(" [", " points against the control [") + f", more wins in {out['Misfit/heat/better']} games and fewer in {out['Misfit/heat/worse']}"
        elif start == "":  # not in the README, but in numbers.txt
            part = (ROOT / MISFIT / "numbers.txt").read_text(encoding="utf-8").split("described, 95% intervals")[1].split("heating, the object")[0]
            said.append(f"{100 * d:+.1f} [{100 * ci[0]:+.1f}, {100 * ci[1]:+.1f}]" in part)
            continue
        elif level == .95:
            shown = shown.lstrip("+").replace(" [", " points [")
        said.append(start + shown in plain)
    with open(ROOT / FAIL / "per_episode.csv", encoding="utf-8", newline="") as h:
        out["Misfit/shared"] = str(len({r["task"] for r in csv.DictReader(h)} & {t for t, n in notes.items() if n["kind"] == "cleaning"}))
    out["Misfit/twoplaces"] = str(len(notes) - len(once))
    said.append(f"Without the {out['Misfit/twoplaces']} games" in text)
    plates = {t for t, n in notes.items() if n["kind"] == "heating" and n["object"] == "plate"}
    cell = [r for r in rows if r["task"] in plates]
    out["Misfit/plates/n"], out["Misfit/plates/plays"] = str(len(plates)), str(len(cell))
    said.append(not any(r["won"] or any(x.startswith("You pick up the plate ") for x in r["replies"]) for r in cell) and f"In {len(plates)} of the" in text and f"{len(cell)} plays, none won" in text)
    diff = {}
    for r in rows:
        if notes[r["task"]]["kind"] == "heating" and r["task"] not in plates and r["version"] in ("lesson", "control"):
            diff[r["task"]] = diff.get(r["task"], 0) + r["won"] * (.5 if r["version"] == "lesson" else -.5)
    d, ci = sum(diff.values()) / len(diff), m.interval(diff, .99)
    out["Misfit/noplates/diff"], out["Misfit/noplates/ci"] = be.f3(d), be.ci3(ci)
    said.append(" points ".join(points(d, ci)) in plain)
    part = plain.split("## A flaw")[1].split("\n## ")[0]
    for v, name in (("with_condition", "lesson with its condition"), ("lesson", "lesson"), ("always_advice", "always advice"), ("control", "control")):
        won = [r["won"] for r in rows if r["version"] == v and notes[r["task"]]["kind"] == "heating" and r["task"] not in plates]
        said.append(f"| {name} | {100 * sum(won) / len(won):.1f}% |" in part)
    be.check("short notes: the comparisons of the lesson-misfit run used in the text equal the README", all(said), str(said))
    return out


def lesson_parts(be):
    """The parts of the whole note put back one at a time, in the games of the lesson-story run."""
    out, m, text = {}, module(REBUILT, "aamr_lesson_parts_check"), readme(REBUILT)
    rebuilds(be, m, REBUILT)
    rows = [json.loads(x) for x in (ROOT / REBUILT / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    notes, before = ({n["task"]: n for n in map(json.loads, (ROOT / p / "notes.jsonl").read_text(encoding="utf-8").splitlines())} for p in (REBUILT, STORY))
    out["Parts/n"], out["Parts/plays"] = str(len(notes)), f"{len(rows):,}".replace(",", "{,}")
    out["Parts/mug"], out["Parts/pot"] = (str(sum(n["lesson"] == x for n in notes.values())) for x in ("cool-1", "cool-2"))
    said = [set(notes) == set(before), len(rows) == 6 * 4 * len(notes), f"For {out['Parts/mug']} games it is the one below; for the other {out['Parts/pot']} it speaks of a pot" in text]
    table = (ROOT / REBUILT / "README.md").read_text(encoding="utf-8").split("| Version | Plays won |")[1].splitlines()[2:8]
    for line, (v, s) in zip(table, LINES.items()):
        cell = [r["won"] for r in rows if r["version"] == v]
        out[f"Parts/won/{s}"] = f"{100 * sum(cell) / len(cell):.1f}"
        said += [len(cell) == 360, line.replace("**", "").strip("| ").split(" | ")[:2] == [v.replace("_", " "), f"{out[f'Parts/won/{s}']}%"]]
    be.check("short notes: shares of the lesson-parts run, counted from records.jsonl, equal the README; its games are those of the lesson-story run", all(said), "; ".join(out[f"Parts/won/{s}"] for s in LINES.values()))
    said, plain, once = [], text.replace("**", ""), {g["task"] for g in map(json.loads, (ROOT / STORY / "games.jsonl").read_text(encoding="utf-8").splitlines()) if not m.two_places(g["task"], g)}
    task, game = {"whole_note": .5, "with_the_task": .5, "with_the_game": -.5, "labelled_advice": -.5}, {"whole_note": .5, "with_the_game": .5, "with_the_task": -.5, "labelled_advice": -.5}
    label, both = {"labelled_advice": 1, "bare_advice": -1}, {"whole_note": 1, "with_the_task": -1, "with_the_game": -1, "labelled_advice": 1}
    level = 1 - .05 / 3
    for key, weights, conf, games, start in (("task", task, level, notes, "with the game and labelled advice) | "), ("game", game, level, notes, "with the task and labelled advice) | "), ("label", label, level, notes, "(labelled advice - bare advice) | "),
                                             ("together", both, .95, notes, "with the game + labelled advice is "), ("again", {"whole_note": 1, "bare_advice": -1}, .95, notes, "The whole note beats the bare advice by "),
                                             ("once/task", task, level, once, "one of them the goal | "), ("placed/task", task, level, notes, "wins that end with the cooling counted as lost | "),
                                             ("mug/task", task, .95, "cool-1", "only the note about a mug (52), 95% | "), ("mug/game", game, .95, "cool-1", None),
                                             ("pot/task", task, .95, "cool-2", "only the note about a pot (38), 95% | "), ("pot/game", game, .95, "cool-2", None),
                                             ("once/game", game, level, once, "one of them the goal | " + "+6.5 [-1.0, 13.1] | "), ("once/label", label, level, once, None),
                                             *((f"pair/{LINES[a]}-{LINES[b]}", {a: 1, b: -1}, .95, notes, f"| {a} - {b} | ".replace("_", " ")) for a, b in (("whole_note", "with_the_game"), ("with_the_task", "labelled_advice"), ("whole_note", "with_the_task"), ("with_the_game", "labelled_advice"), ("with_the_task", "with_the_game")))):
        chosen = {t for t in notes if notes[t]["lesson"] == games} if isinstance(games, str) else set(games)
        diff = dict.fromkeys(sorted(chosen), 0)  # the draws of the bootstrap follow this order
        for r in rows:
            if r["task"] in chosen:
                diff[r["task"]] += (m.old.placed(r) if key == "placed/task" else r["won"]) * weights.get(r["version"], 0) / 4
        d, ci = sum(diff.values()) / len(diff), m.interval(diff, conf)
        out[f"Parts/{key}/diff"], out[f"Parts/{key}/ci"] = be.f3(d), be.ci3(ci)
        shown = " ".join(points(d, ci))
        if key in ("together", "again"):
            shown = shown.lstrip("+").replace(" [", " points [")
        elif start is None:  # the next cell of the row that was just checked
            start = row
        row = start + shown + " | "
        said.append(start + shown in plain)
    cooled = [r["task"] for r in rows if r["won"] and str(r["actions"][-1]).startswith("cool ")]
    out["Parts/reworded"], out["Parts/once/n"] = str(sum(n["goal_in_game"].startswith("cool ") for n in notes.values())), str(len(once))
    out["Parts/cooled"], out["Parts/cooled/games"], out["Parts/twoplaces"] = str(len(cooled)), str(len(set(cooled))), str(len(notes) - len(once))
    out["Parts/rooms"] = str(len({t.split("/")[1].rsplit("-", 1)[1] for t in notes}))
    said += [f"In {out['Parts/reworded']} of them the goal names the action" in text, f"In {len(cooled)} wins the last action is the cooling itself. All are in {out['Parts/cooled/games']} of the {out['Parts/twoplaces']} games" in text, f"in {out['Parts/rooms']} rooms" in text]
    be.check("short notes: the comparisons of the lesson-parts run used in the text equal the README", all(said), str(said))
    return out


def lesson_condition(be):
    """The condition in front of the lesson taken apart, in the cleaning games of the lesson-misfit run and in its heating games without those about a plate."""
    out, m, text = {}, module(CONDITION, "aamr_lesson_condition_check"), readme(CONDITION)
    rebuilds(be, m, CONDITION)
    rows = [json.loads(x) for x in (ROOT / CONDITION / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    notes, before = ({n["task"]: n for n in map(json.loads, (ROOT / p / "notes.jsonl").read_text(encoding="utf-8").splitlines())} for p in (CONDITION, MISFIT))
    clean, heat = ({t for t, n in notes.items() if n["kind"] == k} for k in ("cleaning", "heating"))
    plain = text.replace("**", "")
    out["Cond/plays"], out["Cond/clean/n"], out["Cond/heat/n"] = f"{len(rows):,}".replace(",", "{,}"), str(len(clean)), str(len(heat))
    said = [set(notes) == {t for t, n in before.items() if n["kind"] == "cleaning" or n["kind"] == "heating" and n["object"] != "plate"}, len(rows) == 5 * 2 * len(clean) + 2 * 6 * len(heat), f"Then {len(rows):,} plays" in text]
    for kind, chosen, plays, versions in (("clean", clean, 2, OPENINGS), ("heat", heat, 6, {"with_condition": "condition", "control": "control"})):
        for v, s in versions.items():
            cell = [r["won"] for r in rows if r["version"] == v and r["task"] in chosen]
            out[f"Cond/{kind}/{s}"] = f"{100 * sum(cell) / len(cell):.1f}"
            name = {"control": "control, no lesson"}.get(v, v.removeprefix("with_").replace("_", " "))
            said += [len(cell) == plays * len(chosen), f"| {name} | {out[f'Cond/{kind}/{s}']}% |" in plain]
    be.check("short notes: shares of the lesson-condition run, counted from records.jsonl, equal the README; its games are those of the lesson-misfit run without the plates", all(said), "; ".join(v for k, v in out.items() if k.count("/") == 2))
    away, said = {t for t in heat if m.names(t)[1] != "fridge"}, []
    out["Cond/away/n"] = str(len(away))
    for key, chosen, a, b, level, start in (("clean/condition-lesson", clean, "with_condition", "lesson", .99, "| 1. cleaning: condition - lesson | "), ("clean/longer-lesson", clean, "longer_only", "lesson", .99, "| 2. cleaning: longer only - lesson | "),
                                            ("clean/general-longer", clean, "general_condition", "longer_only", .99, "| 3. cleaning: general condition - longer only | "), ("clean/words-longer", clean, "words_of_the_task", "longer_only", .99, "| 4. cleaning: words of the task - longer only | "),
                                            ("heat/condition-control", heat, "with_condition", "control", .99, "| 5. heating: condition - control | "), ("clean/condition-words", clean, "with_condition", "words_of_the_task", .95, "| condition - words of the task | "),
                                            ("clean/condition-longer", clean, "with_condition", "longer_only", .95, "| condition - longer only | "),
                                            ("away/condition-control", away, "with_condition", "control", .95, f"| goal is not a fridge ({len(away)}) | 48.1% | 56.9% | ")):
        diff, plays = dict.fromkeys(sorted(chosen), 0), 2 if chosen is clean else 6  # whole numbers until the end, so that a tie is exactly 0
        for r in rows:
            if r["task"] in chosen and r["version"] in (a, b):
                diff[r["task"]] += r["won"] if r["version"] == a else -r["won"]
        d, ci = sum(diff.values()) / len(diff) / plays, [x / plays for x in m.old.interval(diff, level)]
        out[f"Cond/{key}/diff"], out[f"Cond/{key}/ci"] = be.f3(d), be.ci3(ci)
        said.append(start + " ".join(points(d, ci)) + " |" in plain)
    be.check("short notes: the comparisons of the lesson-condition run used in the text equal the README", all(said), str(said))
    return out


def k1(be):
    text, solved = readme(K1), {}
    for part in ("S1", "S2", "S3"):
        for x in (ROOT / K1 / "eval" / f"{part}.jsonl").read_text(encoding="utf-8").splitlines():
            r = json.loads(x)
            solved.setdefault(r["arm"], []).append(r["solved"])
    out = {f"Kone/{s}": f"{100 * sum(solved[a]) / len(solved[a]):.1f}" for a, s in (("N", "none"), ("P", "placebo"), ("S", "random"), ("M", "memory"))}
    out["Kone/plays"], out["Kone/diff"], out["Kone/ci"] = str(len(solved["M"])), None, None
    import repeat_intervals
    for tag, (d, ci) in zip(("Kone/", "Kone/ms/"), map(repeat_intervals.k1_intervals().get, "PS")):  # points to shares
        out[f"{tag}diff"], out[f"{tag}ci"] = be.f3(d / 100), be.ci3([x / 100 for x in ci])
    be.check("short notes: solved tasks of K1, counted from its eval files, and its interval equal the README",
             all(len(v) == 444 for v in solved.values()) and f"N {out['Kone/none']}%, P {out['Kone/placebo']}%," in text and f"M {out['Kone/memory']}%" in text
             and f"S {out['Kone/random']}%," in text and "| M - P | +2.7 | [-6.0; 11.4] |" in text and "| M - S | -0.2 | [-8.1; 7.7] |" in text and abs(sum(solved["M"]) - sum(solved["P"])) / 444 - .027 < .0005, "; ".join(f"{k} {sum(v)}" for k, v in solved.items()))
    return out


def run(be):
    return {**failure_note(be), **lesson_wording(be), **lesson_story(be), **lesson_misfit(be), **lesson_parts(be), **lesson_condition(be), **k1(be)}


def build(be):
    """run(), with its checks in a file of their own; a failed check is passed on, so that the build fails."""
    checks = []
    out = run(types.SimpleNamespace(f3=be.f3, ci3=be.ci3, check=lambda name, ok, detail="": checks.append((name, bool(ok), detail))))
    lines = ["# Checks of the runs on the wording of a short note, and of K1", "", "Written by `scripts/short_notes.py`; not counted in `CHECKS.md`.", "",
             f"{sum(ok for _, ok, _ in checks)} of {len(checks)} checks passed.", "", "| Passed | Check | Detail |", "|---|---|---|"]
    lines += [f"| {'yes' if ok else '**NO**'} | {name} | {detail} |" for name, ok, detail in checks]
    (ROOT / "paper/preprint-1/derived/CHECKS-short-notes.md").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    for name, ok, detail in checks:
        if not ok:
            be.check(name, False, detail)
    return out
