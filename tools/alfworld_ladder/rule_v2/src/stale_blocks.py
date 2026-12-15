"""Masked and stale walkthroughs for the #357 test ("when does stale experience hurt?"). No model, no server.

The two new arms show the same two walkthroughs as `retrieved_task` (the V6 expert bank, the V6 retrieval rule), with
one change: the place where the walkthrough's target object was found.

- P is a receptacle named in a `take <target> N from P` step of the walkthrough, where <target> is the object of the
  walkthrough's own task. A walkthrough can have two different P's (two-object tasks); each is handled on its own.
- Which mentions change: every mention of P in the actions and in the observations of the steps up to and including
  the last `take <target> N from P`. A later mention, where P is the destination of a `move`, stays, so the
  walkthrough still ends where its goal says. The room description before the first step is not an observation of a
  step and stays as it is; it lists the receptacles of that room.
- `loc_masked` writes the symbol `P` instead of the name. `loc_stale` writes another receptacle R of the same room.

R meets all of these conditions (the plan in #357, posted 2026-12-13 23:42 UTC):
- it is listed in the walkthrough's room;
- it is in the same open/closed class as P;
- it is not named in any action of the walkthrough;
- it is not of the destination's type;
- the object type is never taken from R's type, and never seen in R's type, in any bank walkthrough (so R is never
  of the type of a P);
- R's type is one from which something is taken somewhere in the bank, so it is a plausible place.
If no receptacle meets them, the rule is relaxed in two levels, and `relax_level` records which one was used:
1. "never taken from" and "never seen" become "seen least often";
2. as 1, and "not of the destination's type" is dropped too (needed when P is also the destination and the room has
   no other receptacle of P's open/closed class).
Among the candidates of the level, those whose name is not longer than P's (in characters) are preferred, so that the
block stays close to the `retrieved_task` length without a tokenizer; a stale block cannot be padded down. Two P's of
one walkthrough get two different R's; the P with fewer candidates draws first. The draw among the candidates uses
a generator seeded with SHA-256 of (tested task, seed, walkthrough task, P), so it is fixed before any run.
"""
from __future__ import annotations

import collections
import copy
import hashlib
import random
import re

OPENABLE = frozenset({"drawer", "cabinet", "fridge", "microwave", "safe"})
SYMBOL = "P"
DEFINITION = "In these walkthroughs, P stands for the place where the object was found; its name is hidden."
ARMS = ("loc_masked", "loc_stale")

_TAKE = re.compile(r"^take (\S+) \d+ from (.+)$")
_PLACE = re.compile(r"([a-z]+ \d+)")
_SEEN = re.compile(r"^(?:You arrive at|You open the) ([a-z]+ \d+)\..*?(?:you see|In it, you see) (.+)$")


def _h(*parts) -> int:
    return int(hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def rtype(name: str) -> str:
    """'drawer 2' -> 'drawer'."""
    return re.sub(r"\s*\d+$", "", name).replace(" ", "")


def target_and_dest(task: str) -> tuple:
    """(object, destination type) of a task id, e.g. train/pick_and_place_simple-Pen-None-Drawer-301/... ->
    ('pen', 'drawer')."""
    parts = task.split("/")[1].split("-")
    return parts[1].lower(), parts[3].lower()


def room(entry: dict) -> list:
    """The receptacles listed in the room description of a walkthrough, in order."""
    first = [r for r in entry["initial_observation"].split("\n\n") if "Looking quickly around you" in r]
    return re.findall(r"an? ([a-z]+ \d+)", first[0]) if first else []


def places(entry: dict) -> list:
    """[(P, index of the last `take <target> N from P`)] in order of the first take from each P."""
    obj = target_and_dest(entry["task"])[0]
    last, order = {}, []
    for i, s in enumerate(entry["steps"]):
        m = _TAKE.match(s["action"])
        if m and m.group(1) == obj:
            if m.group(2) not in last:
                order.append(m.group(2))
            last[m.group(2)] = i
    return [(p, last[p]) for p in order]


def named_in_actions(entry: dict) -> set:
    return {p for s in entry["steps"] for p in _PLACE.findall(s["action"])}


def bank_stats(bank: list) -> dict:
    """What the bank shows about object types and receptacle types: where each object type is taken from, how often
    it is seen in each receptacle type (arrive / open observations), and the receptacle types anything is taken
    from."""
    taken_from = collections.defaultdict(set)
    seen = collections.defaultdict(collections.Counter)
    take_types = set()
    for b in bank:
        for s in b["steps"]:
            m = _TAKE.match(s["action"])
            if m:
                taken_from[m.group(1)].add(rtype(m.group(2)))
                take_types.add(rtype(m.group(2)))
            m = _SEEN.match(" ".join(s["observation"].split()))
            if m:
                for o in re.findall(r"an? ([a-z]+) \d+", m.group(2)):
                    seen[o][rtype(m.group(1))] += 1
    return {"taken_from": taken_from, "seen": seen, "take_types": take_types}


def candidates(entry: dict, p: str, stats: dict, level: int = 0) -> list:
    """The receptacles that may stand in for P at a relaxation level (0 = every condition, see the module text)."""
    obj, dest = target_and_dest(entry["task"])
    used = named_in_actions(entry)
    out = []
    for r in room(entry):
        t = rtype(r)
        if r in used or (t in OPENABLE) != (rtype(p) in OPENABLE) or t not in stats["take_types"]:
            continue
        if level < 2 and t == dest:
            continue
        if level == 0 and (t in stats["taken_from"][obj] or stats["seen"][obj][t]):
            continue
        out.append(r)
    return out


def choose_stale(entry: dict, stats: dict, task: str, seed: int) -> list:
    """[{P, last_take, R, relax_level}] for one shown walkthrough in one (tested task, seed)."""
    obj = target_and_dest(entry["task"])[0]
    ps = places(entry)
    # the P with fewer candidates draws first, so a draw for one P never takes the only R of the other
    order = sorted(range(len(ps)), key=lambda i: (len(candidates(entry, ps[i][0], stats)), i))
    out, taken = {}, set()
    for i in order:
        p, last = ps[i]
        for level in (0, 1, 2):
            pool = [r for r in candidates(entry, p, stats, level) if r not in taken]
            if pool:
                break
        else:
            raise ValueError(f"no stale place for {p} in {entry['task']}")
        if level:
            low = min(stats["seen"][obj][rtype(r)] for r in pool)
            pool = [r for r in pool if stats["seen"][obj][rtype(r)] == low]
        pool = [r for r in pool if len(r) <= len(p)] or pool
        r = random.Random(_h(task, seed, "stale", entry["task"], p)).choice(sorted(pool))
        taken.add(r)
        out[i] = {"P": p, "last_take": last, "R": r, "relax_level": level}
    return [out[i] for i in range(len(ps))]


def _sub(text: str, old: str, new: str) -> tuple:
    return re.subn(r"(?<![a-z0-9])" + re.escape(old) + r"(?![a-z0-9])", new, text)


def rewrite(entry: dict, arm: str, choice: list) -> tuple:
    """(rewritten copy of the walkthrough, number of changed mentions per P). `choice` comes from choose_stale; for
    `loc_masked` only its P's and last takes are used."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not one of {ARMS}")
    out = copy.deepcopy(entry)
    counts = []
    for c in choice:
        new = SYMBOL if arm == "loc_masked" else c["R"]
        n = 0
        for s in out["steps"][: c["last_take"] + 1]:
            for k in ("action", "observation"):
                s[k], k_n = _sub(s[k], c["P"], new)
                n += k_n
        counts.append(n)
    return out, counts


def holds_target(state: dict, rec_type: str) -> bool:
    """Whether receptacles of this type hold an object of the tested game's target type at the start.
    `state` is {"target": object type, "holding": [receptacle types]} of one tested game."""
    return rec_type in set(state["holding"])


def initial_state(pddl_problem: str, target: str) -> dict:
    """From the PDDL problem of a game (its `game.tw-pddl` file): the receptacle types that hold an object of the
    target type at the start, from `objectType`, `receptacleType` and `inReceptacle` of the `:init` section only.
    The `:goal` section has the same predicates ("a box in a sofa"), so reading it would add the destination."""
    start, goal = pddl_problem.find("(:init"), pddl_problem.find("(:goal")
    if start < 0 or goal < start:
        raise ValueError("the PDDL problem has no (:init ...) section before its (:goal ...) section")
    init = pddl_problem[start:goal]
    ot = dict(re.findall(r"\(objectType\s+([^\s()]+)\s+([^\s()]+)Type\s*\)", init))
    rt = dict(re.findall(r"\(receptacleType\s+([^\s()]+)\s+([^\s()]+)Type\s*\)", init))
    hold = {rt[r].lower() for o, r in re.findall(r"\(inReceptacle\s+([^\s()]+)\s+([^\s()]+)\s*\)", init)
            if ot.get(o, "").lower() == target and r in rt}
    return {"target": target, "holding": sorted(hold)}
