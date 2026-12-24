"""Runner for the failure-note test: ../FAILURE_NOTE_PLAN.md.

One real mistake of the agent (it put an object down without cleaning or cooling it) is written into memory in three
forms: as a plain fact, as a ban and as advice. Everything else is the same. Arms: `placebo` (filler), `note_fact`,
`note_ban`, `note_advice` and `type_rule` (the card of steps of the earlier runs). All games are new and all state the
goal as "put a clean mug in cabinet", so the agent has to infer the step that the note is about.

It is `wording_agent.py` (unchanged, its digest is pinned: same prompt, samplers, settings, guards and replay) with
another list of games, other arms, and another check before the run. A unit is `fn<repeat>a~<game>`.

    python failure_note_agent.py pool --data-root ... --out games.json        # how the list of games was drawn
    python failure_note_agent.py check --data-root ... --tokenizer <model folder>/tokenizer.json --out check.json
    python failure_note_agent.py batch --out batch.jsonl [--test]
    python failure_note_agent.py card|run|status|replay ...                   # as in wording_agent.py

`check` plays, without a model, the solution that ALFWorld ships with every game, in the raw game and in the version of
this run: both must win and differ in nothing but the goal line. Then it plays the solution WITHOUT the cleaning or
cooling: the game must not be won. `card` and `run` refuse to start without its result (LADDER_EQUIV names the file).
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import os
import random
import re
import sys
from multiprocessing import get_context

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
_NAME = "failure_note_wording_agent"
_spec = importlib.util.spec_from_file_location(_NAME, os.path.join(HERE, "wording_agent.py"))
W = importlib.util.module_from_spec(_spec)
sys.modules[_NAME] = W                                    # the worker pool finds `episode` and `replay_one` by this name
_old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
_spec.loader.exec_module(W)
sys.dont_write_bytecode = _old
C, V, R, A = W.C, W.V, W.R, W.A

PROGRAM = "failure-note-v1"
NOTE_ARMS = ("note_fact", "note_ban", "note_advice")
ARMS = ("placebo", *NOTE_ARMS, "type_rule")
REPEATS, TEST, TEST_GAMES = 3, 9, 2                       # repeat 9: the technical test, refused by the analysis
GAMES = os.path.join(DATA, "failure_note_games.json")     # [{task, goal, target, holding, two_places}], the frozen list
NOTES = os.path.join(DATA, "failure_notes.json")
WORDING_SHA256 = "d5e8e8c2fb92e9c95374ee990113e8bdaf67c7774ad9042150595bf672aadc9d"
NOTES_SHA256 = "7ba9ce1b0712b17a44a08f812bd6cde5520ca5105f6e5c72aef50c629a799c5f"
GAMES_SHA256 = "083c3e959c95e78381df91f3f62e53310b9edc0c18a443b8fb43415f016ce3e8"
FILES_SHA256 = "29793028859e837467a45adcd2009f6958e01a02d92c498238b4ce3e18683dec"                                      # the game files of the list, in its order
POOL_SEED = "failure-note-v1-pool"
KINDS = ("pick_clean_then_place_in_recep", "pick_cool_then_place_in_recep")
FROZEN_FILES = ("FAILURE_NOTE_PLAN.md", "src/failure_note_analysis.py", "src/wording_analysis.py",
                "src/confirm_analysis.py", "../../alfworld_cpu/failure_tags.py")

_NOTES: list = []


def notes() -> list:
    if not _NOTES:
        if R.sha256(NOTES) != NOTES_SHA256:
            raise ValueError(f"{NOTES} differs from its pinned sha256")
        _NOTES.extend(json.load(open(NOTES, encoding="utf-8")))
    return _NOTES


def fitting_notes(task: str) -> list:
    """The notes about the same missing step that share neither the object nor the destination with this game."""
    me = V.parts(task)
    return [n for n in notes() if me["type"].startswith(f"pick_{n['verb']}_") and n["object"] != me["object"]
            and n["destination"] != me["destination"] and n["source_game"] != task]


def note_for(task: str) -> dict:
    """One of them, drawn by a hash of the game: the same for all three forms and in every repeat. A note whose place is
    also a kind of place where the object of this game lies at the start is taken only if there is no other."""
    fit = fitting_notes(task)
    fit = [n for n in fit if n["destination"] not in W.games()[task]["holding"]] or fit
    if not fit:
        raise ValueError(f"no note fits {task}")
    return fit[A._h(PROGRAM, "note", task) % len(fit)]


# --- the list of games --------------------------------------------------------------------------------------------------
def candidates() -> dict:
    """family -> its clean or cool games that no study of ours played, showed or reserved and that a note fits, in
    random order. The first one that passes `needs_the_step` is taken."""
    used = {g["task"] for g in json.load(open(os.path.join(DATA, "confirm_games.json"), encoding="utf-8"))}
    by = collections.defaultdict(list)
    for t in ("train/" + x for x in open(C.UNUSED, encoding="utf-8").read().split()):
        if V.parts(t)["type"] in KINDS and t not in used and fitting_notes(t):
            by[V.family(t)].append(t)
    rng, out = random.Random(POOL_SEED), {}
    for f in sorted(by):
        out[f] = sorted(by[f])
        rng.shuffle(out[f])
    return out


def solution(root: str, task: str) -> tuple:
    """(actions that ALFWorld ships as the solution, the same without the cleaning or cooling)."""
    doc = json.load(open(os.path.join(root, *task.split("/"), "game.tw-pddl"), encoding="utf-8"))
    verb = V.parts(task)["type"].split("_")[1]
    full = list(doc["walkthrough"])
    return full, [a for a in full if not a.startswith(verb + " ")]


def plays(env, actions: list) -> tuple:
    """(what the game answered at every step, won)."""
    obs, info = env.reset()
    seen, won = [(obs, tuple(info["admissible_commands"]))], False
    for a in actions:
        obs, _r, done, info = env.step(a)
        seen.append((obs, tuple(info["admissible_commands"])))
        won = won or bool(info["won"])
        if done:
            break
    return seen, won


def needs_the_step(root: str, task: str) -> str | None:
    """None if the shipped solution wins and wins no more once its cleaning or cooling is left out; else the reason."""
    full, without = solution(root, task)
    if len(without) != len(full) - 1:
        return "the solution does not hold the step exactly once"
    for actions, want in ((full, True), (without, False)):
        env = W.open_game(root, task, W.FIXED["max_steps"])
        try:
            if plays(env, actions)[1] is not want:
                return "the solution does not win" if want else "won without the step"
        finally:
            env.close()
    return None


def _draw(job: tuple) -> tuple:
    root, tasks = job
    refused = []
    for t in tasks:
        why = needs_the_step(root, t)
        if why is None:
            env = W.open_game(root, t, 5)
            obs, _ = env.reset()
            env.close()
            pddl = json.load(open(os.path.join(root, *t.split("/"), "game.tw-pddl"), encoding="utf-8"))["pddl_problem"]
            target = V.parts(t)["object"]
            return {"task": t, "goal": A.goal_of(obs), **V.S.initial_state(pddl, target),
                    "two_places": C.both_places(pddl, target)}, refused
        refused.append([t, why])
    return None, refused


def cmd_pool(a) -> int:
    pool = candidates()
    with get_context("fork").Pool(a.workers, maxtasksperchild=3) as p:
        res = p.map(_draw, [(a.data_root, v) for v in pool.values()], chunksize=1)
    games = [g for g, _ in res if g]
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(games, f, indent=0)
    h = hashlib.sha256()
    for g in games:
        h.update(R.sha256(os.path.join(a.data_root, *g["task"].split("/"), "game.tw-pddl")).encode())
    print(json.dumps({"families": len(pool), "candidates": sum(map(len, pool.values())), "games": len(games),
                      "refused": [x for _, r in res for x in r], "sha256": R.sha256(a.out), "files_sha256": h.hexdigest(),
                      "by_kind": dict(collections.Counter(V.parts(g["task"])["type"] for g in games)),
                      "two_places": sum(g["two_places"] for g in games)}, indent=1))
    return 0


# --- jobs ---------------------------------------------------------------------------------------------------------------
def split(unit: str) -> tuple:
    m = re.fullmatch(r"fn([1239])a~(.+)", unit)
    if not m:
        raise ValueError(f"not a unit of this run: {unit}")
    return int(m[1]), "a", m[2]


def jobs_for(tasks: list, arms: list = ARMS, repeats=range(1, REPEATS + 1)) -> list:
    """Repeat by repeat; in each, the games in a new random order and the five cells of a game next to each other in
    random order, so a run that ends early still holds complete games in random order."""
    out = []
    for r in repeats:
        rng = random.Random(A._h(PROGRAM, "order", r))
        order = list(tasks)
        rng.shuffle(order)
        for t in order:
            cells = list(arms)
            rng.shuffle(cells)
            out += [{"unit": f"fn{r}a~{t}", "task": t, "arm": x, "seed": 0} for x in cells]
    return out


def test_jobs() -> list:
    return jobs_for(W.units(), repeats=(TEST,))[: TEST_GAMES * len(ARMS)]


# --- the memory text ----------------------------------------------------------------------------------------------------
_OTHER_ARMS, _PLANNED_TEXT = W._SELECT, W.planned_text


def select_arm(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """The note is shown exactly like the card of `type_rule`: filler first, then the text, together as long as the
    two walkthroughs that `retrieved_task` would show for this game."""
    if arm not in NOTE_ARMS:
        return _OTHER_ARMS(task, goal, arm, seed, mode)
    note = note_for(task)
    text, ref = note["texts"][arm], R._ref_block(task, goal, seed)
    items = A.padded_items([text], A.count_tokens(ref))
    block = A.wrap(items)
    sfx = R.suffix(block, mode)
    mem, matched = A.count_tokens(sfx), A.count_tokens(R.suffix(ref, mode))
    return {"block": block, "sources": [], "suffix": sfx, "memory_tokens": mem,
            "metrics": {"matched_block_tokens": matched, "block_length_diff": round(mem / matched - 1, 4),
                        "content_tokens": A.count_tokens(A.wrap([text])), "note": note["id"],
                        "note_tokens": A.count_tokens(text)}}


def planned_text(task: str, arm: str) -> tuple:
    if arm in NOTE_ARMS:
        return [], W._filled(note_for(task)["texts"][arm])
    if arm not in ARMS:
        raise ValueError(f"not an arm of this run: {arm}")
    return _PLANNED_TEXT(task, arm)


# --- before the run -------------------------------------------------------------------------------------------------------
def check_one(job: tuple) -> dict:
    root, task = job
    own, problems, lengths, texts = W.games()[task]["goal"], [], {}, {}
    shown = W.goal_in(own, "a")

    def check(right, what):
        if not right:
            problems.append(f"{task}: {what}")
    try:
        why = needs_the_step(root, task)
        check(why is None, why)
        full, _ = solution(root, task)
        envs = {"raw": W.open_game(root, task, W.FIXED["max_steps"]),
                "shown": W.Reworded(W.open_game(root, task, W.FIXED["max_steps"]), own, shown)}
        try:
            got = {k: plays(e, full) for k, e in envs.items()}
        finally:
            for e in envs.values():
                e.close()
        check(got["raw"][1] and got["shown"][1], "the solution does not win in both versions")
        raw, new = got["raw"][0], got["shown"][0]
        check(A.goal_of(new[0][0]) == shown, "the shown goal is not the planned one")
        check(raw[0][0].replace(W.TASK_LINE + own, W.TASK_LINE + shown) == new[0][0] and raw[0][1] == new[0][1]
              and raw[1:] == new[1:], "the versions differ in more than the goal line")
        for arm in ARMS:
            W._NOW.clear()
            W._NOW.update(task=task, own=own, shown=shown)
            sel = W.select(task, shown, arm, 0, W.FIXED["prompt"])
            texts[arm], lengths[arm] = W.sha(sel["suffix"]), sel["metrics"]["block_length_diff"]
            check(abs(lengths[arm]) <= W.MAX_LENGTH_DIFF, f"the length of {arm} differs by {lengths[arm]}")
            if arm in NOTE_ARMS:
                lengths[arm + ", note alone"] = sel["metrics"]["note_tokens"]
        check(len(set(texts.values())) == len(ARMS), "two conditions show the same text")
    except Exception as e:  # noqa: BLE001  any fault here stops the run before it starts
        check(False, repr(e)[:300])
    return {"task": task, "problems": problems[:5], "lengths": lengths, "texts": texts}


def cmd_check(a) -> int:
    from tokenizers import Tokenizer
    runner = check_instrument()
    C.check_files(a.data_root)
    tok = Tokenizer.from_file(a.tokenizer)
    A.count_tokens = lambda text: len(tok.encode(text).ids)
    W.load_instrument(a.data_root)
    with get_context("fork").Pool(a.workers, maxtasksperchild=3) as p:
        res = p.map(check_one, [(a.data_root, t) for t in W.units()], chunksize=1)
    problems = [x for r in res for x in r["problems"]]
    out = {"program": PROGRAM, "runner": runner, "ok": not problems, "problems": problems[:50],
           "archive_sha256": FILES_SHA256, "games": len(res), "environment": W.environment(),
           "tokenizer_sha256": R.sha256(a.tokenizer), "texts": {r["task"]: r["texts"] for r in res},
           "largest_length_difference": {x: max(abs(r["lengths"].get(x, 9)) for r in res) for x in ARMS},
           "tokens_of_the_note_alone": {x: dict(sorted(collections.Counter(
               r["lengths"].get(x + ", note alone") for r in res).items(), key=str)) for x in NOTE_ARMS},
           "games_by_note": dict(sorted(collections.Counter(note_for(t)["id"] for t in W.units()).items()))}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "texts"}, indent=1))
    return 0 if out["ok"] else 1


def check_equiv(doc: dict, runner: str) -> dict:
    """The result of `check` that a run may rest on; what of it goes into the card."""
    want = {"program": PROGRAM, "runner": runner, "ok": True, "problems": [], "archive_sha256": FILES_SHA256,
            "games": len(W.games()), "environment": W.environment()}
    wrong, texts = {k: doc.get(k) for k, v in want.items() if doc.get(k) != v}, doc.get("texts") or {}
    if wrong:
        raise ValueError(f"the check of the games does not cover this run: {str(wrong)[:300]}")
    if set(texts) != set(W.games()) or any(set(x) != set(ARMS) for x in texts.values()):
        raise ValueError("`check` did not note the memory text of every game and condition")
    W._PLANNED.update(texts)
    return {**want, "texts": texts, "tokenizer_sha256": doc["tokenizer_sha256"]}


_CHECK = W.check_instrument


def check_instrument() -> str:
    """The pins of wording_agent.py, and the digest of all runners and of the notes together."""
    if R.sha256(os.path.join(HERE, "wording_agent.py")) != WORDING_SHA256:
        raise ValueError("wording_agent.py differs from its pinned sha256")
    notes()
    return hashlib.sha256((_CHECK() + NOTES_SHA256 + GAMES_SHA256 + R.sha256(os.path.abspath(__file__))).encode()
                          ).hexdigest()[:12]


# The runners below look these up when they run, in these private copies only.
C.GAMES, C.GAMES_SHA256, C.FILES_SHA256 = GAMES, GAMES_SHA256, FILES_SHA256
W.GAMES_SHA256, W.ARCHIVE_SHA256, W.FROZEN_FILES = GAMES_SHA256, FILES_SHA256, FROZEN_FILES
W.PROGRAM, W.ARMS, W.REPEATS = PROGRAM, ARMS, REPEATS
W.split, W.jobs_for, W.test_jobs, W.planned_text = split, jobs_for, test_jobs, planned_text
W._SELECT, W.check_equiv, W.check_instrument = select_arm, check_equiv, check_instrument
V.PROGRAM, V.ALL_ARMS, V.check_instrument = PROGRAM, ARMS, check_instrument


def cmd_batch(a) -> int:
    jobs = test_jobs() if a.test else jobs_for(W.units())
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(C.batch_text(jobs))
    print(f"{len(jobs)} jobs -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("card", "run", "status", "replay"):
        return C.main(argv)
    ap = argparse.ArgumentParser(description="one mistake, written as a fact, a ban or advice")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("batch")
    s.add_argument("--test", action="store_true", help="the technical test, never part of the result")
    s.set_defaults(f=cmd_batch)
    p = sub.add_parser("pool")
    p.set_defaults(f=cmd_pool)
    c = sub.add_parser("check")
    c.add_argument("--tokenizer", required=True, help="tokenizer.json of the model that will play")
    c.set_defaults(f=cmd_check)
    for x in (p, c):
        x.add_argument("--data-root", required=True)
        x.add_argument("--workers", type=int, default=4)
    for x in (s, p, c):
        x.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
