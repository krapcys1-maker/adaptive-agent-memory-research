"""Where does the agent go first, when most of its notes are old?  Needs a vLLM server, not ALFWorld. Standard library only. See PLAN.md.

    python first_move.py run OUT.jsonl [--games N]     plays what is missing in OUT.jsonl; a file STOP next to OUT.jsonl ends the run
    python first_move.py report OUT.jsonl              only when every play is there

LADDER_VLLM and LADDER_MODEL give the address and the name of the model, as for the other studies here."""
import concurrent.futures as cf
import hashlib
import importlib.util
import json
import os
import random
import re
import sys
import threading
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
DATA = ROOT / "data/lab/alfworld-dated-notes-217-qwen3-4b"
MOVES, REPEATS, ANSWERS, AT_ONCE = 4, (1, 2), 4, 16
OLDEST = " The notes about each thing are listed from oldest to newest."
NEWEST = " The notes about each thing are listed from newest to oldest."
WARNING = " Things in this room are moved from time to time, so a note can be out of date."
# version: (notes of the published package, sentence added, warning shown, latest note marked)
VERSIONS = {
    "undated_mixed": ("undated_mixed", "", True, False),
    "undated_oldest_first": ("undated_oldest_first", "", True, False),
    "order_said_oldest_first": ("undated_oldest_first", OLDEST, True, False),
    "order_said_newest_first": ("undated_newest_first", NEWEST, True, False),
    "latest_marked_mixed": ("undated_mixed", "", True, True),
    "dated_mixed": ("dated_mixed", "", True, False),
    "dated_oldest_first": ("dated_oldest_first", "", True, False),
    "dated_mixed_no_warning": ("dated_mixed", "", False, False),
}
PLANNED = (("1. order said - not said, oldest first, no dates", "order_said_oldest_first", "undated_oldest_first"),
           ("2. order said - dates, oldest first", "order_said_oldest_first", "dated_oldest_first"),
           ("3. latest note marked - dates, mixed", "latest_marked_mixed", "dated_mixed"),
           ("4. dates without - with the warning, mixed", "dated_mixed_no_warning", "dated_mixed"))
DESCRIBED = (("dates - no dates, mixed", "dated_mixed", "undated_mixed"),
             ("order said: newest first - oldest first", "order_said_newest_first", "order_said_oldest_first"),
             ("latest note marked - no dates, mixed", "latest_marked_mixed", "undated_mixed"))


def module(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


def number(*parts):
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def shown_notes(n, version):
    """The lines of one version. The latest note of each thing is found by the days of the same notes with dates."""
    source, _, _, mark = VERSIONS[version]
    lines = list(n["notes"][source])
    if mark:
        latest = {}
        for i, line in enumerate(n["notes"]["dated_mixed"]):
            day, thing = re.fullmatch(r"- Day (\d+): the (.+) was at .+\.", line).groups()
            latest[thing] = max(latest.get(thing, (0, 0)), (int(day), i))
        for _, i in latest.values():
            lines[i] = lines[i][:-1] + " (latest note)."
    return lines


def ending(a, n, version):
    _, sentence, warning, _ = VERSIONS[version]
    return (f"\nHere are notes about where things were in this room.{WARNING if warning else ''} Today is day 30.{sentence}\n\nNotes:\n"
            + "\n".join(shown_notes(n, version)) + "\n" + a.ACTION_INSTR + a.FORMAT_REMINDER)


def prompt(a, g, history, now, end):
    allowed = "\n ".join(f"'{x}'" for x in g["admissible"] if x != "help")
    if not history:
        return a.TEMPLATE_NO_HIS.format(current_observation=now, admissible_actions=allowed) + end
    past = "\n".join(f"[Observation {i}: '{o}', Action {i}: '{x}']" for i, (o, x) in enumerate(history, 1))
    return a.TEMPLATE.format(task_description=a.goal_of(g["observation"]), step_count=len(history), history_length=len(history), action_history=past,
                             current_step=len(history) + 1, current_observation=now, admissible_actions=allowed) + end


def settings(a):
    """What must not change within one file of plays."""
    return {**{k: a.CFG[k] for k in ("model", "temperature", "max_tokens", "min_tokens", "format_reminder")}, "seeds": "note-order"}


def ask(a, p, seed):
    """a.chat gives back an empty text both when the model said nothing four times and when the server failed after an empty answer.
    Only the first is an answer of the model."""
    text, _, empty, finish = a.chat(p, seed)
    if finish not in ("stop", "length") and not (not text.strip() and empty >= 4):
        raise a.ServerError(f"no usable answer: {empty} empty, finish {finish}")
    return text, empty, finish


def play(a, g, n, version, repeat, stopped=lambda: False):
    """Ends with the first valid "go to". Every other valid first action, and an invalid one, gets the recorded answer of the game.
    None when the run was stopped in between; the play then starts anew the next time."""
    end, history, now, answers, place, first = ending(a, n, version), [], g["observation"].split("\n\n", 1)[-1], [], None, None
    for step in range(ANSWERS):
        if stopped():
            return None
        p = prompt(a, g, history, now, end)
        first = first or hashlib.sha256(p.encode()).hexdigest()
        seed = number("note-order", g["task"], version, repeat, step) % 2**31
        text, empty, finish = ask(a, p, seed)
        action, valid = a.parse_action(text, g["admissible"])
        answers.append({"text": text, "action": action, "valid": valid, "finish": finish, "seed": seed, "empty_before": empty})
        history.append((now, action))
        if valid and action.startswith("go to "):
            place = action[6:]
            break
        if valid and action not in ("look", "inventory", "help"):
            raise RuntimeError(f"unexpected first action: {action}")
        now = g[action] if valid and action in ("look", "inventory") else g["invalid"]
    result = "none" if place is None else "current" if place == n["current"] else "old" if place in n["old"] else "other"
    return {"task": g["task"], "version": version, "repeat": repeat, "went_to": place, "result": result, "first_prompt_sha256": first, "settings": settings(a), "answers": answers}


def jobs():
    games, notes, _ = module("dated_notes_check", DATA / "check.py").load()
    tasks = [t for t in games if "look_at_obj" not in t]
    for repeat in REPEATS:
        for t in sorted(tasks, key=lambda t: number("games", repeat, t)):
            for v in sorted(VERSIONS, key=lambda v: number("versions", repeat, t, v)):
                yield games[t], notes[t, MOVES], v, repeat


def read(out):
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()] if out.exists() else []
    keys = [(r["task"], r["version"], r["repeat"]) for r in rows]
    if len(set(keys)) != len(keys):
        raise SystemExit("a play is there twice")
    if len({json.dumps(r["settings"], sort_keys=True) for r in rows}) > 1:
        raise SystemExit("plays with different models or settings in one file")
    return rows, set(keys)


def only_one(out):
    """Keeps a second run away from the same file. The system lets go of the lock when the program ends, however it ends."""
    f = out.with_name(out.name + ".lock").open("a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        raise SystemExit("another run writes to this file") from None
    return f


def mend_end(out):
    """A run that was killed while writing leaves half a line. It goes to OUT.jsonl.half and the play is made again."""
    raw = out.read_bytes() if out.exists() else b""
    whole, half = raw[: raw.rfind(b"\n") + 1], raw[raw.rfind(b"\n") + 1:]
    if half:
        with out.with_name(out.name + ".half").open("ab") as f:
            f.write(half + b"\n")
        with out.open("r+b") as f:
            f.truncate(len(whole))


def run(out, games):
    a = module("alfworld_v6_agent", ROOT / "tools/alfworld_ladder/v6/src/agent.py")
    guard = only_one(out)
    mend_end(out)
    rows, done = read(out)
    if rows and rows[0]["settings"] != settings(a):
        raise SystemExit(f"this file was started with {rows[0]['settings']}, now {settings(a)}")
    todo = [j for j in list(jobs())[: games * len(VERSIONS)] if (j[0]["task"], j[2], j[3]) not in done]
    print(f"done {len(done)}, to play {len(todo)}", flush=True)
    lock, stop, failed = threading.Lock(), threading.Event(), []
    stopped = lambda: stop.is_set() or (out.parent / "STOP").exists()

    def one(job):
        if stopped():
            return
        try:
            row = play(a, *job, stopped)
        except a.ServerError as e:
            failed.append(repr(e))
            if len(failed) >= 5:
                stop.set()
            return
        if row:
            with lock, out.open("a", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(row, ensure_ascii=False) + "\n")

    with cf.ThreadPoolExecutor(AT_ONCE) as pool:
        for x in cf.as_completed([pool.submit(one, j) for j in todo]):
            x.result()
    left = len(todo) + len(done) - len(read(out)[1])
    guard.close()
    print(f"end, left {left}, server errors {len(failed)}", flush=True)
    return 5 if failed else 4 if left else 0


def interval(diff, level, draws=10000):
    """Bootstrap over families of games (same type, object, goal place and room), as in the first study."""
    groups = defaultdict(list)
    for task, d in diff.items():
        groups[task.split("/")[1]].append(d)
    sums, rng, means = [(sum(v), len(v)) for v in groups.values()], random.Random(7), []
    for _ in range(draws):
        x = rng.choices(sums, k=len(sums))
        means.append(sum(s for s, _ in x) / sum(c for _, c in x))
    means.sort()
    q = (1 - level) / 2
    return means[int(q * draws)], means[int((1 - q) * draws)]


def verdict(d, low, high):
    return "difference" if (low > 0 or high < 0) and abs(d) >= 0.10 else "the same" if low >= -0.10 and high <= 0.10 else "open"


def report(out):
    rows, done = read(out)
    if done != {(g["task"], v, r) for g, _, v, r in jobs()}:
        raise SystemExit("not every play of the plan is there (or there are others): no report")
    tasks = sorted({r["task"] for r in rows})
    share, old = Counter(), Counter()
    for r in rows:
        share[r["task"], r["version"]] += (r["result"] == "current") / len(REPEATS)
        old[r["task"], r["version"]] += (r["result"] == "old") / len(REPEATS)
    lines = [f"{len(rows)} plays, {len(tasks)} games, {rows[0]['settings']}", "share of plays by first place visited; 95% interval for old; answers of the model"]
    for v in VERSIONS:
        c = Counter(r["result"] for r in rows if r["version"] == v)
        said = [x for r in rows if r["version"] == v for x in r["answers"]]
        low, high = interval({t: old[t, v] for t in tasks}, 0.95)
        lines.append(f"{v:25s}" + " ".join(f"{k} {100 * c[k] / len(tasks) / len(REPEATS):5.1f}" for k in ("current", "old", "other", "none"))
                     + f" | old [{100 * low:.1f}, {100 * high:.1f}] | {len(said)} answers, {sum(not x['valid'] for x in said)} invalid, {sum(x['finish'] == 'length' for x in said)} cut")
    for title, pairs, level in (("planned, 98.75% intervals", PLANNED, 0.9875), ("described only, 95% intervals", DESCRIBED, 0.95)):
        lines.append(title)
        for name, x, y in pairs:
            diff = {t: share[t, x] - share[t, y] for t in tasks}
            d = sum(diff.values()) / len(diff)
            low, high = interval(diff, level)
            lines.append(f"  {name:48s} {100 * d:+5.1f} [{100 * low:+.1f}, {100 * high:+.1f}]" + (f"  {verdict(d, low, high)}" if pairs is PLANNED else ""))
    return lines


def main(argv):
    if len(argv) < 2 or argv[0] not in ("run", "report"):
        raise SystemExit(__doc__)
    out = Path(argv[1])
    if argv[0] == "report":
        print("\n".join(report(out)))
        return 0
    return run(out, int(argv[argv.index("--games") + 1]) if "--games" in argv else 10**6)


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
