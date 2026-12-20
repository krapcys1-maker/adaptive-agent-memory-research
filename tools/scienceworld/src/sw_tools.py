r"""CPU checks of ScienceWorld gold paths, before any model runs. Needs scienceworld==1.2.3 and Java.

    python sw_tools.py survey  --split train --out runs/train.jsonl [--workers 8] [--preset easy]
    python sw_tools.py survey  --split dev   --out runs/dev.jsonl
    python sw_tools.py overlap --train runs/train.jsonl --dev runs/dev.jsonl [--out runs/overlap.jsonl]

`survey` takes the gold path of every variation of one split from a fresh load, replays it there, then replays the
same actions in a second fresh load, and writes one row per variation: steps to the end, whether both replays solved
it, whether they gave the same text (goal, first observation and every turn), whether the second load had the same
gold path of its own, the rooms visited and, for `train`, the walkthrough as an experience_memory item. Every row
carries the game version and the preset; a resume with other settings is refused. `test` variations are refused (#186:
they stay unused until the variations reserved for confirmation are marked). A survey holds <out>.lock from the
resume check through the last write. After a crash, remove that file only once the writer has stopped.

`overlap` takes the two goal-similar `train` walkthroughs that the measured memory would show for each `dev` variation
(k = 2, only walkthroughs that both replays solved) and counts, per task type, how often they visit every room the
`dev` gold path goes to after its starting room (among the variations whose gold path leaves its starting room), and
how often one of them has the same actions as the `dev` gold path. It refuses inputs played with other settings,
repeated rows, and an `--out` that is one of its inputs.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sciworld as W  # noqa: E402

em = W.em
SETTINGS = ("scienceworld", "preset")   # a row is only comparable with rows played under the same values
_GAME: W.Game | None = None


def _init(preset: str) -> None:
    global _GAME
    _GAME = W.open_game(preset=preset)


def digest(item: em.Trajectory, turns: list) -> str:
    """The text of one replay: goal, first observation, and action, score and observation of every turn."""
    lines = [item.goal, item.initial_observation, *(f"{t.action}\t{t.score}\t{t.observation}" for t in turns)]
    return hashlib.sha256("\n".join(lines).encode()).hexdigest()


def survey_one(unit: tuple) -> dict:
    task, variation = unit
    t0 = time.time()
    first, turns1, path = W.walkthrough_with_path(_GAME, task, variation)
    second, turns2 = W.walkthrough(_GAME, task, variation, actions=path)
    row = {"task": task, "variation": variation, "split": first.metadata["split"], "preset": first.metadata["preset"],
           "scienceworld": W.VERSION, "difficulty": first.metadata["difficulty"], "goal": first.goal,
           "steps": len(first.steps), "solved": [first.success, second.success],
           "same": digest(first, turns1) == digest(second, turns2), "gold_same": second.metadata["own_gold_path"],
           "score": [first.metadata["score"], second.metadata["score"]],
           "ambiguous": [first.metadata["ambiguous"], second.metadata["ambiguous"]],
           "rooms": list(W.walkthrough_rooms(first)), "actions": [s.action for s in first.steps],
           "seconds": round(time.time() - t0, 2)}
    if row["split"] == "train":
        row["item"] = first.to_dict()
    return row


def read(path) -> list:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def problem(rows: list, name: str, split: str, settings: dict) -> str | None:
    """Why rows of one file cannot be used together, or None: a repeated (task, variation), another split, or other
    settings than `settings`."""
    seen = set()
    for r in rows:
        key = (r.get("task"), r.get("variation"))
        if key in seen:
            return f"{name}: {key[0]}/{key[1]} appears more than once"
        seen.add(key)
        if r.get("split") != split:
            return f"{name}: {key[0]}/{key[1]} is a {r.get('split')} row, not {split}"
        got = {k: r.get(k) for k in SETTINGS}
        if got != settings:
            return f"{name}: {key[0]}/{key[1]} was played with {got}, not {settings}"
    return None


def same_file(a, b) -> bool:
    a, b = Path(a), Path(b)
    return a.resolve() == b.resolve() or (a.exists() and b.exists() and os.path.samefile(a, b))


def cmd_survey(a) -> int:
    if a.split == "test":
        print("refusing: test variations stay unused until part (b) of #186 marks the reserved ones")
        return 2
    tasks = a.tasks or list(W.TASKS)
    if len(set(tasks)) != len(tasks):
        print(f"refusing: a task name is given more than once in --tasks: {tasks}")
        return 2
    out = Path(a.out).resolve()
    out.parent.mkdir(parents=True, exist_ok=True)
    lock = out.with_name(out.name + ".lock")
    try:
        lock.touch(exist_ok=False)
    except FileExistsError:
        print(f"refusing: survey lock {lock} already exists")
        return 2
    try:
        return run_survey(a, tasks, out)
    finally:
        lock.unlink()


def run_survey(a, tasks, out: Path) -> int:
    settings = {"scienceworld": W.VERSION, "preset": a.preset}
    old = read(out) if out.exists() else []
    why = problem(old, str(out), a.split, settings)
    if why:
        print(f"refusing to resume: {why}")
        return 2
    probe = W.open_game(preset=a.preset)
    units = [(t, v) for t in tasks for v in probe.splits(t)[a.split]]
    probe.close()
    done = {(r["task"], r["variation"]) for r in old}
    todo = [u for u in units if u not in done]
    print(f"{len(units)} {a.split} variations, {len(done)} already in {out}, {len(todo)} to replay", flush=True)
    t0, n = time.time(), 0
    with ProcessPoolExecutor(a.workers, initializer=_init, initargs=(a.preset,)) as pool, \
            open(out, "a", encoding="utf-8", newline="\n") as f:
        for row in pool.map(survey_one, todo, chunksize=1):
            f.write(json.dumps(row, ensure_ascii=False) + "\n")
            f.flush()
            n += 1
            if n % 200 == 0:
                print(f"{n}/{len(todo)} in {time.time() - t0:.0f} s", flush=True)
    print(f"done: {n} rows in {time.time() - t0:.0f} s")
    return 0


def cmd_overlap(a) -> int:
    if a.out and (same_file(a.out, a.train) or same_file(a.out, a.dev)):
        print(f"refusing: --out {a.out} is one of the inputs")
        return 2
    train, dev = read(a.train), read(a.dev)
    if not train:
        print(f"refusing: {a.train} has no rows")
        return 2
    settings = {k: train[0].get(k) for k in SETTINGS}
    if settings["scienceworld"] != W.VERSION:
        print(f"refusing: {a.train} was played with ScienceWorld {settings['scienceworld']}, not {W.VERSION}")
        return 2
    if not isinstance(settings["preset"], str) or settings["preset"] not in W.PRESETS:
        print(f"refusing: {a.train} has missing or unknown preset {settings['preset']!r}")
        return 2
    why = problem(train, a.train, "train", settings) or problem(dev, a.dev, "dev", settings)
    if why:
        print(f"refusing: {why}")
        return 2
    good = [r for r in train if all(r["solved"])]
    bank = em.ExperienceBank(em.Trajectory.from_dict(r["item"]) for r in good)
    rooms = {r["item"]["item_id"]: set(r["rooms"]) for r in good}
    actions = {r["item"]["item_id"]: r["actions"] for r in good}
    memory = em.ExperienceMemory(bank)
    per = collections.defaultdict(collections.Counter)
    rows = []
    for r in dev:
        per[r["task"]]["dev"] += 1
        if not all(r["solved"]):
            per[r["task"]]["dev_unsolved"] += 1
            continue
        qid = f"{r['task']}/{r['variation']}"
        shown = memory.for_task(r["goal"], query_id=qid, query_family=qid)
        ids = list(shown.block.item_ids)
        need = set(r["rooms"][1:])
        seen = set().union(*(rooms[i] for i in ids)) if ids else set()
        same_type = sum(i.split("/")[0] == r["task"] for i in ids)
        leak = any(actions[i] == r["actions"] for i in ids)
        covered = bool(need) and need <= seen
        c = per[r["task"]]
        c["no_room_needed"] += not need
        c["all_rooms_shown"] += covered
        c["both_same_type"] += same_type == 2
        c["leak"] += leak
        rows.append({"task": r["task"], "variation": r["variation"], "shown": ids, "need": sorted(need),
                     "seen": sorted(seen), "all_rooms_shown": covered, "leak": leak, "same_type": same_type})
    if a.out:
        out = Path(a.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8", newline="\n")
    cols = ("dev", "dev_unsolved", "no_room_needed", "all_rooms_shown", "both_same_type", "leak")
    print(f"settings: {settings}")
    print(f"bank: {len(good)} of {len(train)} train walkthroughs solved twice")
    print("| task type | difficulty | " + " | ".join(cols) + " |")
    print("|---|---|" + "---:|" * len(cols))
    total = collections.Counter()
    for task in sorted(per):
        total.update(per[task])
        print(f"| {task} | {W.DIFFICULTY[task]} | " + " | ".join(str(per[task][k]) for k in cols) + " |")
    print("| all | | " + " | ".join(str(total[k]) for k in cols) + " |")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("survey")
    s.add_argument("--split", choices=W.SPLITS, required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--preset", choices=sorted(W.PRESETS), default="easy")
    s.add_argument("--workers", type=int, default=4)
    s.add_argument("--tasks", nargs="*", action="extend", choices=W.TASKS, metavar="TASK")   # --tasks a --tasks b: a, b
    o = sub.add_parser("overlap")
    o.add_argument("--train", required=True)
    o.add_argument("--dev", required=True)
    o.add_argument("--out")
    a = p.parse_args(argv)
    return {"survey": cmd_survey, "overlap": cmd_overlap}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
