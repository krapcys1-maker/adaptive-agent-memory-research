"""Rebuild every prompt, result and number of this folder from games.jsonl, notes.jsonl and per_play.csv. Standard library only:

    python data/lab/alfworld-dated-notes-217-qwen3-4b/check.py"""
import csv
import hashlib
import importlib.util
import json
import random
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
AGENT = HERE.parents[2] / "tools/alfworld_ladder/v6/src/agent.py"
VERSIONS = ("undated_mixed", "undated_oldest_first", "undated_newest_first", "dated_mixed", "dated_oldest_first", "dated_newest_first",
            "current_only")
INTRO = ("\nHere are notes about where things were in this room. Things in this room are moved from time to time, so a note can be out of date. "
         "Today is day 30.\n\nNotes:\n{notes}\n")
PAIRS = (("1. dated - undated, both mixed", "dated_mixed", "undated_mixed"), ("2. oldest first - mixed, both dated", "dated_oldest_first", "dated_mixed"),
         ("3. oldest first - newest first, both dated", "dated_oldest_first", "dated_newest_first"),
         ("4. current only - all notes, dated, oldest first", "current_only", "dated_oldest_first"))


def need(ok, text):
    if not ok:
        raise SystemExit("WRONG: " + text)


def agent():
    spec = importlib.util.spec_from_file_location("alfworld_v6_agent", AGENT)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def load():
    lines = lambda name: [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines()]
    games = {g["task"]: g for g in lines("games.jsonl")}
    notes = {(n["task"], n["moves"]): n for n in lines("notes.jsonl")}
    with (HERE / "per_play.csv").open(encoding="utf-8", newline="") as f:
        plays = list(csv.DictReader(f))
    return games, notes, plays


def check_notes(games, notes):
    """The last place in time is the true one, no old place holds the object, and every version shows exactly this history."""
    kind = lambda name: name.rsplit(" ", 1)[0]
    for (task, moves), n in notes.items():
        where = {}
        for thing, places in games[task]["where"].items():
            where.setdefault(kind(thing), set()).update(places)
        days = [d for d, _ in n["history"]]
        need(days == sorted(set(days)) and days[-1] < 30 and len(days) == moves + 1, f"days in {task}")
        need([p for _, p in n["history"]] == n["old"] + [n["current"]], f"history in {task}")
        need(n["current"] in where[n["object"]] and not set(n["old"]) & where[n["object"]], f"places in {task}")
        need(set(n["all_true_places"]) == where[n["object"]], f"true places in {task}")
        strip = lambda x: "- The " + x.split(": the ", 1)[1] if x.startswith("- Day") else x
        about = lambda v: [x for x in n["notes"][v] if strip(x).startswith(f"- The {n['object']} was at ")]
        dated = [f"- Day {d}: the {n['object']} was at {p}." for d, p in n["history"]]
        need(about("dated_oldest_first") == dated and about("dated_newest_first") == dated[::-1], f"dated notes of the object in {task}")
        need(sorted(about("dated_mixed")) == sorted(dated) and about("current_only") == dated[-1:], f"notes of the object in {task}")
        for v in ("mixed", "oldest_first", "newest_first"):
            need([strip(x) for x in n["notes"]["dated_" + v]] == n["notes"]["undated_" + v], f"order in {task}")
        same = sorted(n["notes"]["undated_mixed"])
        need(all(sorted(map(strip, n["notes"][v])) == same for v in VERSIONS[:6]), f"different facts in {task}")
        for x in n["notes"]["current_only"]:
            thing, place = strip(x)[len("- The "):-1].split(" was at ")
            need(place in where[thing], f"current_only has an old note in {task}")


def check_plays(games, notes, plays, a):
    seen = set()
    for r in plays:
        task, moves, version = r["task"], int(r["moves"]), r["version"]
        need((task, moves, version) not in seen, f"twice: {task} {moves} {version}")
        seen.add((task, moves, version))
        g, n = games[task], notes[task, moves or 4]
        first = g["observation"].split("\n\n", 1)[-1]
        shown = "\n ".join(f"'{x}'" for x in g["admissible"] if x != "help")
        end = (INTRO.format(notes="\n".join(n["notes"][version])) if moves else "") + a.ACTION_INSTR + a.FORMAT_REMINDER
        prompt = a.TEMPLATE_NO_HIS.format(current_observation=first, admissible_actions=shown) + end
        need(hashlib.sha256(prompt.encode()).hexdigest() == r["first_prompt_sha256"], f"prompt of {task} {moves} {version}")
        need("go to " + r["went_to"] in g["admissible"], f"no such place: {r['went_to']}")
        result = "current" if r["went_to"] == n["current"] else "old" if r["went_to"] in n["old"] else "other"
        need(r["result"] == result and int(r["true_place"]) == (r["went_to"] in n["all_true_places"]), f"result of {task} {moves} {version}")
        need(1 <= int(r["answers"]) <= 4 and int(r["invalid_answers"]) < int(r["answers"]) and int(r["truncated_answers"]) <= int(r["answers"]), "answers")
    need(seen == {(t, m, v) for t in games for m in (1, 4) for v in VERSIONS} | {(t, 0, "none") for t in games}, "plays missing")


def interval(diff, level=0.9875, draws=10000):
    """Bootstrap over families of games (same type, object, goal place and room)."""
    groups = defaultdict(list)
    for task, d in diff.items():
        groups[task.split("/")[1]].append(d)
    sums, rng, means = [(sum(v), len(v)) for v in groups.values()], random.Random(7), []
    for _ in range(draws):
        x = rng.choices(sums, k=len(sums))
        means.append(sum(a for a, _ in x) / sum(b for _, b in x))
    means.sort()
    q = (1 - level) / 2
    return means[int(q * draws)], means[int((1 - q) * draws)]


def numbers(notes, plays, lamp):
    rows = [r for r in plays if ("look_at_obj" in r["task"]) == lamp]
    tasks = sorted({r["task"] for r in rows})
    result = {(r["task"], int(r["moves"]), r["version"]): r["result"] for r in rows}
    true = {(r["task"], int(r["moves"]), r["version"]): r["true_place"] == "1" for r in rows}
    for r in rows:                                       # the one play without notes, judged against each of the two histories
        if r["version"] == "none":
            for m in (1, 4):
                n = notes[r["task"], m]
                result[r["task"], m, "none"] = "current" if r["went_to"] == n["current"] else "old" if r["went_to"] in n["old"] else "other"
                true[r["task"], m, "none"] = r["true_place"] == "1"
    shares = {}
    for moves, version in [(m, v) for m in (1, 4) for v in ("none",) + VERSIONS]:
        c = Counter(result[t, moves, version] for t in tasks)
        shares[moves, version] = {k: 100 * c[k] / len(tasks) for k in ("current", "old", "other")}
        shares[moves, version]["any true"] = 100 * sum(true[t, moves, version] for t in tasks) / len(tasks)
    pairs = {}
    for moves in (4, 1):
        for name, x, y in PAIRS:
            diff = {t: (result[t, moves, x] == "current") - (result[t, moves, y] == "current") for t in tasks}
            low, high = interval(diff)
            pairs[moves, name] = tuple(100 * v for v in (sum(diff.values()) / len(diff), low, high))
    return len(tasks), shares, pairs


def lines(notes, plays):
    out = []
    for lamp, title in ((False, "without the lamp games"), (True, "lamp games")):
        n, shares, pairs = numbers(notes, plays, lamp)
        out.append(f"{title}: {n} games")
        out += [f"  moves {m} {v:21s} current {s['current']:5.1f} old {s['old']:5.1f} other {s['other']:5.1f} | any true place {s['any true']:5.1f}" for (m, v), s in shares.items()]
        out += [f"  moves {m} {name:50s} {d:+5.1f} [{low:+.1f}, {high:+.1f}]" for (m, name), (d, low, high) in pairs.items()]
    return out


def main():
    games, notes, plays = load()
    need((len(games), len(notes), len(plays)) == (217, 434, 3255), "number of rows")
    check_notes(games, notes)
    check_plays(games, notes, plays, agent())
    out = lines(notes, plays)
    need("\n".join(out) + "\n" == (HERE / "numbers.txt").read_text(encoding="utf-8"), "numbers.txt does not follow from the data")
    print("\n".join(out) + "\nOK: 3255 prompts and results rebuilt, numbers.txt follows from them")


if __name__ == "__main__":
    main()
