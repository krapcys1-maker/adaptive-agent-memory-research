"""Rebuild the first prompt of every play, read every answer again and recompute numbers.txt. Standard library only:

    python data/lab/alfworld-note-order-180-qwen3-4b/check.py

It does not use the program that made the run (tools/alfworld_ladder/dated_notes/first_move.py)."""
import gzip
import hashlib
import importlib.util
import json
import random
import re
from collections import Counter, defaultdict
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIRST = HERE.parent / "alfworld-dated-notes-217-qwen3-4b"
AGENT = HERE.parents[2] / "tools/alfworld_ladder/v6/src/agent.py"
# version: sentence after "Today is day 30."
VERSIONS = {"undated_mixed": "", "undated_oldest_first": "", "order_said_oldest_first": " The notes about each thing are listed from oldest to newest.",
            "order_said_newest_first": " The notes about each thing are listed from newest to oldest.", "latest_marked_mixed": "", "dated_mixed": "",
            "dated_oldest_first": "", "dated_mixed_no_warning": ""}
WARNING = " Things in this room are moved from time to time, so a note can be out of date."
PLANNED = (("1. order said - not said, oldest first, no dates", "order_said_oldest_first", "undated_oldest_first"),
           ("2. order said - dates, oldest first", "order_said_oldest_first", "dated_oldest_first"),
           ("3. latest note marked - dates, mixed", "latest_marked_mixed", "dated_mixed"),
           ("4. dates without - with the warning, mixed", "dated_mixed_no_warning", "dated_mixed"))
DESCRIBED = (("dates - no dates, mixed", "dated_mixed", "undated_mixed"),
             ("order said: newest first - oldest first", "order_said_newest_first", "order_said_oldest_first"),
             ("latest note marked - no dates, mixed", "latest_marked_mixed", "undated_mixed"))


def need(ok, text):
    if not ok:
        raise SystemExit("WRONG: " + text)


def load():
    lines = lambda text: [json.loads(x) for x in text.splitlines()]
    games = {g["task"]: g for g in lines((FIRST / "games.jsonl").read_text(encoding="utf-8")) if "look_at_obj" not in g["task"]}
    notes = {n["task"]: n for n in lines((FIRST / "notes.jsonl").read_text(encoding="utf-8")) if n["moves"] == 4 and n["task"] in games}
    return games, notes, lines(gzip.decompress((HERE / "plays.jsonl.gz").read_bytes()).decode("utf-8"))


def lines_shown(n, version):
    """Built from the dated notes alone: order by day, take the day away, mark the largest day of each thing."""
    dated = [re.fullmatch(r"- Day (\d+): the (.+) was at (.+)\.", x).groups() for x in n["notes"]["dated_mixed"]]
    things = list(dict.fromkeys(t for _, t, _ in dated))
    if not version.endswith(("mixed", "no_warning")):
        way = -1 if "newest" in version else 1
        dated = [x for t in things for x in sorted((y for y in dated if y[1] == t), key=lambda y: way * int(y[0]))]
    if version.startswith("dated"):
        return [f"- Day {d}: the {t} was at {p}." for d, t, p in dated]
    last = {t: max(int(d) for d, u, _ in dated if u == t) for t in things} if "marked" in version else {}
    return [f"- The {t} was at {p}{' (latest note)' if last.get(t) == int(d) else ''}." for d, t, p in dated]


def read_answer(text, allowed):
    """The last complete <action> of the answer and whether the game allows it. "None" when there is no text in it, as in the V6 agent."""
    found = re.findall(r"<action>(.*?)</action>", text, re.S)
    said = found[-1].strip().strip("'\"").strip() if found else ""
    action = next((x for x in allowed if x.lower() == said.lower()), None)
    return (action, True) if action else (said or "None", False)


def check_notes(games, notes):
    """The history that the results are judged by is the one in the dated notes, its last place holds the object and no old one does."""
    for task, n in notes.items():
        dated = [re.fullmatch(r"- Day (\d+): the (.+) was at (.+)\.", x).groups() for x in n["notes"]["dated_mixed"]]
        need(sorted([int(d), p] for d, t, p in dated if t == n["object"]) == n["history"] and len(n["history"]) == 5, "history of " + task)
        true = {p for thing, places in games[task]["where"].items() if thing.rsplit(" ", 1)[0] == n["object"] for p in places}
        need(n["history"][-1][1] in true and not true & {p for _, p in n["history"][:-1]}, "true place of " + task)


def check(games, notes, plays):
    check_notes(games, notes)
    spec = importlib.util.spec_from_file_location("alfworld_v6_agent", AGENT)
    a = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(a)
    keys = [(p["task"], p["version"], p["repeat"]) for p in plays]
    need(len(games) == len(notes) == 180 and sorted(keys) == sorted((t, v, r) for t in games for v in VERSIONS for r in (1, 2)), "plays missing or twice")
    need(sorted(p["order"] for p in plays) == list(range(1, len(plays) + 1)), "order")
    for p in plays:
        g, n, version, name = games[p["task"]], notes[p["task"]], p["version"], f"{p['task']} {p['version']} {p['repeat']}"
        shown = "\n ".join(f"'{x}'" for x in g["admissible"] if x != "help")
        prompt = (a.TEMPLATE_NO_HIS.format(current_observation=g["observation"].split("\n\n", 1)[-1], admissible_actions=shown)
                  + f"\nHere are notes about where things were in this room.{'' if version.endswith('no_warning') else WARNING} Today is day 30.{VERSIONS[version]}\n\nNotes:\n"
                  + "\n".join(lines_shown(n, version)) + "\n" + a.ACTION_INSTR + a.FORMAT_REMINDER)
        need(hashlib.sha256(prompt.encode()).hexdigest() == p["first_prompt_sha256"], "prompt of " + name)
        need(1 <= len(p["answers"]) <= 4, "answers of " + name)
        for i, x in enumerate(p["answers"]):
            seed = int(hashlib.sha256(f"note-order|{p['task']}|{version}|{p['repeat']}|{i}".encode()).hexdigest()[:12], 16) % 2**31
            (action, valid), last = read_answer(x["text"], g["admissible"]), i == len(p["answers"]) - 1
            need((x["seed"], x["action"], x["valid"]) == (seed, action, valid), "answer of " + name)
            need(x["finish"] in ("stop", "length") and x["empty_before"] == 0, "end of an answer of " + name)
            need((valid and action.startswith("go to ")) == (last and p["went_to"] is not None), "end of " + name)
        need(p["went_to"] is not None or len(p["answers"]) == 4, "play ended early: " + name)
        need(p["went_to"] is None or action == "go to " + p["went_to"], "place of " + name)
        days = {d: q for d, q in n["history"]}
        need(p["result"] == ("none" if p["went_to"] is None else "current" if p["went_to"] == days[max(days)] else "old" if p["went_to"] in days.values() else "other"), "result of " + name)


def interval(diff, level, draws=10000):
    """Bootstrap over families of games (same type, object, goal place and room)."""
    families = defaultdict(list)
    for task, d in diff.items():
        families[task.split("/")[1]].append(d)
    sums, rng, means = [(sum(v), len(v)) for v in families.values()], random.Random(7), []
    for _ in range(draws):
        x = rng.choices(sums, k=len(sums))
        means.append(sum(s for s, _ in x) / sum(c for _, c in x))
    means.sort()
    q = (1 - level) / 2
    return means[int(q * draws)], means[int((1 - q) * draws)]


def verdict(d, low, high):
    return "difference" if (low > 0 or high < 0) and abs(d) >= 0.10 else "the same" if low >= -0.10 and high <= 0.10 else "open"


def share(plays, result):
    c = defaultdict(float)
    for p in plays:
        c[p["task"], p["version"]] += (p["result"] == result) / 2
    return c


def visited(notes, plays, version):
    """Plays by the visited place of the object's five notes, from the oldest note to the latest; the last number is any other place."""
    c = Counter()
    for p in plays:
        if p["version"] == version:
            places = [q for _, q in sorted(notes[p["task"]]["history"])]
            c[places.index(p["went_to"]) if p["went_to"] in places else 5] += 1
    return [c[i] for i in range(6)]


def numbers(notes, plays):
    tasks, current, old = sorted(notes), share(plays, "current"), share(plays, "old")
    out = [f"{len(plays)} plays, {len(tasks)} games", "",
           "share of plays by first place visited (%); 95% interval for current and old; answers of the model"]
    for v in VERSIONS:
        c, said = Counter(p["result"] for p in plays if p["version"] == v), [x for p in plays if p["version"] == v for x in p["answers"]]
        i = [interval({t: s[t, v] for t in tasks}, 0.95) for s in (current, old)]
        out.append(f"{v:25s}" + " ".join(f"{k} {100 * c[k] / 360:4.1f}" for k in ("current", "old", "other", "none"))
                   + "".join(f" | {k} [{100 * lo:.1f}, {100 * hi:.1f}]" for k, (lo, hi) in zip(("current", "old"), i))
                   + f" | {len(said)} answers, {sum(not x['valid'] for x in said)} invalid, {sum(x['finish'] == 'length' for x in said)} cut")
    for title, pairs, level in (("planned comparisons, points, 98.75% intervals", PLANNED, 0.9875), ("described only, points, 95% intervals", DESCRIBED, 0.95)):
        out += ["", title]
        for name, x, y in pairs:
            diff = {t: current[t, x] - current[t, y] for t in tasks}
            d = sum(diff.values()) / len(diff)
            low, high = interval(diff, level)
            out.append(f"{name:50s}{100 * d:+5.1f} [{100 * low:+.1f}, {100 * high:+.1f}]" + (f"  {verdict(d, low, high)}" if pairs is PLANNED else ""))
    out += ["", "not in the plan: plays by visited place, from the object's oldest note to its latest one; the last number is any other place"]
    out += [f"{v:25s}{visited(notes, plays, v)}" for v in VERSIONS]
    oldest = [p for p in plays if p["version"] == "order_said_newest_first" and p["went_to"] == min(notes[p["task"]]["history"])[1]]
    out += ["", f"not in the plan: order_said_newest_first, {len(oldest)} plays went to the place of the oldest note, the last of the five notes about the object; "
            f"in {sum('newest to oldest' in p['answers'][-1]['text'] for p in oldest)} of them the last answer contains the words 'newest to oldest'"]
    out += ["", "not in the plan: games in which the two plays gave the same result (current or not), of 180"]
    out += [f"{v:25s}{sum(current[t, v] in (0, 1) for t in tasks)}" for v in VERSIONS]
    return "\n".join(out) + "\n"


if __name__ == "__main__":
    data = load()
    check(*data)
    text = numbers(*data[1:])
    need((HERE / "numbers.txt").read_text(encoding="utf-8") == text, "numbers.txt")
    print(f"OK: {len(data[2])} first prompts, all answers and results checked, numbers.txt follows from them")
