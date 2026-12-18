r"""CPU checks of ScienceWorld gold paths, before any model runs. Needs scienceworld==1.2.3 and Java.

    python sw_tools.py survey  --split train --out runs/train.jsonl [--workers 8] [--preset easy]
    python sw_tools.py survey  --split dev   --out runs/dev.jsonl
    python sw_tools.py overlap --train runs/train.jsonl --dev runs/dev.jsonl [--out runs/overlap.jsonl]

`survey` replays the gold path of every variation of one split twice, each time in a fresh load, and writes one row
per variation: steps to the end, whether both replays solved it, whether they gave the same text, the rooms visited
and, for `train`, the walkthrough as an experience_memory item. `test` variations are refused (#186: they stay unused
until the variations reserved for confirmation are marked).

`overlap` takes the two goal-similar `train` walkthroughs that the measured memory would show for each `dev` variation
(k = 2, only walkthroughs that both replays solved) and counts, per task type, how often they visit every room the
`dev` gold path goes to after its starting room, and how often one of them has the same actions as the `dev` gold path.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import sciworld as W  # noqa: E402

em = W.em
_GAME: W.Game | None = None


def _init(preset: str) -> None:
    global _GAME
    _GAME = W.open_game(preset=preset)


def digest(turns: list) -> str:
    return hashlib.sha256("\n".join(f"{t.action}\t{t.score}\t{t.observation}" for t in turns).encode()).hexdigest()


def survey_one(unit: tuple) -> dict:
    task, variation = unit
    t0 = time.time()
    first, turns1 = W.walkthrough(_GAME, task, variation)
    second, turns2 = W.walkthrough(_GAME, task, variation)
    row = {"task": task, "variation": variation, "split": first.metadata["split"], "preset": first.metadata["preset"],
           "difficulty": first.metadata["difficulty"], "goal": first.goal, "steps": len(first.steps),
           "solved": [first.success, second.success], "same": digest(turns1) == digest(turns2),
           "score": [first.metadata["score"], second.metadata["score"]],
           "ambiguous": [first.metadata["ambiguous"], second.metadata["ambiguous"]],
           "rooms": list(W.walkthrough_rooms(first)), "actions": [s.action for s in first.steps],
           "seconds": round(time.time() - t0, 2)}
    if row["split"] == "train":
        row["item"] = first.to_dict()
    return row


def cmd_survey(a) -> int:
    if a.split == "test":
        print("refusing: test variations stay unused until part (b) of #186 marks the reserved ones")
        return 2
    probe = W.open_game(preset=a.preset)
    tasks = a.tasks or list(W.TASKS)
    units = [(t, v) for t in tasks for v in probe.splits(t)[a.split]]
    probe.close()
    out = Path(a.out)
    done = set()
    if out.exists():
        for line in out.read_text(encoding="utf-8").splitlines():
            if line.strip():
                r = json.loads(line)
                done.add((r["task"], r["variation"]))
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


def read(path: str) -> list:
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8").splitlines() if line.strip()]


def cmd_overlap(a) -> int:
    train = [r for r in read(a.train) if r["split"] == "train"]
    dev = [r for r in read(a.dev) if r["split"] == "dev"]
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
        c = per[r["task"]]
        c["all_rooms_shown"] += need <= seen
        c["no_room_needed"] += not need
        c["both_same_type"] += same_type == 2
        c["leak"] += leak
        rows.append({"task": r["task"], "variation": r["variation"], "shown": ids, "need": sorted(need),
                     "seen": sorted(seen), "all_rooms_shown": need <= seen, "leak": leak, "same_type": same_type})
    if a.out:
        Path(a.out).write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8", newline="\n")
    cols = ("dev", "dev_unsolved", "no_room_needed", "all_rooms_shown", "both_same_type", "leak")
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
    s.add_argument("--tasks", nargs="*")
    o = sub.add_parser("overlap")
    o.add_argument("--train", required=True)
    o.add_argument("--dev", required=True)
    o.add_argument("--out")
    a = p.parse_args(argv)
    return {"survey": cmd_survey, "overlap": cmd_overlap}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
