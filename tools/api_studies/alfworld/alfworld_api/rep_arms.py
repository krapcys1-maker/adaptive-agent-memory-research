"""The five arms of F2-1 ALFWORLD-API-HAIKU-REP-T20-V1: the block of one episode, chosen once, shown at every step.

Bank: the V5B bank (``rep_units.bank``, 360 planner walkthroughs, disjoint from the units by family), loaded once per
process. Every block is in the V6 rendering (``agent.render``) and the V6 two-item layout (``agent.wrap``), sent in the
HARD/action-only wrapper of study A (``prompts.api_suffix``), exactly as A's arms.

- ``none``            no block.
- ``placebo``         V6 code (``agent.choose_memory``) on the V5B bank: neutral filler token-matched (Qwen3) to the
                      retrieved_task block of the same (game, seed).
- ``retrieved_task``  V6 code on the V5B bank: the 2 walkthroughs whose goal is most similar (content-word Jaccard;
                      V5B/V6 rule, ties by the sha256 rng of (game, seed, 'ret')).
- ``type_only``       2 walkthroughs of the SAME task type that share no entity with the unit's goal: the entity
                      names of a game are the object / movable receptacle / receptacle of its family name (lower case,
                      'Sliced' dropped), minus the type's own tool (heat: microwave, cool: fridge, clean: sinkbasin,
                      look_at: the lamp; the tool belongs to the procedure). Candidates ranked by goal similarity after
                      masking both games' entity words (template similarity), ties by sha256 of (game, seed, 'type').
- ``entity_only``     2 walkthroughs of OTHER task types with maximal entity overlap (r1 I1/I2): ranked by (1) the
                      number of the unit's entity names (tool excluded) among the walkthrough's family entities,
                      (2) for heat/cool/clean units: types without a transformation (simple, pick_two, look_at)
                      before the related transforming types, (3) the unit's entity names (tool included) in the
                      walkthrough's goal, (4) the Jaccard of the receptacle words of the two first observations
                      (room listing), ties by sha256 of (game, seed, 'entity'). Only pairs with >= 1 entity-sharing
                      walkthrough are admissible (when the bank has one); a unit without any is a recorded exception.
  Both exclude the retrieved_task picks and are LENGTH-MATCHED to the retrieved_task block of the same (game, seed)
  with the V6 mismatched_type pair search (estimated Qwen3 tokens of the two rendered items + the wrapper overhead,
  cached per walkthrough): among the best-ranked candidates (top 20, then 40, then 80, then all) the admissible pair
  within 3% of the target with the best rank sum; if none, the admissible pair closest BELOW the target, padded with
  V6 filler (``agent.padded_items``) to the target; if none is below, the closest admissible pair above (content is
  never cut). The real difference is measured on the wrapped suffix (``block_length_diff``).

Contracts (r1 C1): ``CONTRACTS`` is the EXECUTED contract (envelope ``arm_contracts``; the lab checks it on every
prefix of the records, from 100 records on), so it has no ``_share``: exact rules and hard length bounds that every
seed-0 block meets. ``BLOCK_RULES`` are the plan's rules on the complete 300-unit set (|diff| <= 0.05 in >= 97% of the
games for type_only; for entity_only |diff| <= 0.05 in >= 93% (an entity pair may be up to +25% longer, see
ENTITY_LONG_CAP) and goal_entity_overlap >= 1 in >= 98%, the exceptions named in instrument/rep_block_check.json
before any data), checked only by the block check.

Metrics (besides A's ``memory_tokens``, ``matched_block_tokens``, ``block_length_diff``, ``content_tokens``):
``overlap_with_retrieved`` (picks shared with retrieved_task; 0 by construction), ``goal_entity_overlap`` (entity names
of the unit shared with the picks' entity names, tool excluded; type_only: 0 by contract), ``entity_words_in_block``
(the unit's entity names, tool excluded, found anywhere in the block text: descriptive, room listings mention many
receptacles), ``same_type_items`` (picks of the unit's type: type_only 2, entity_only 0 by contract),
``pick_rank_sum`` (rank sum of the chosen pair in its ranking), ``match_pool`` (pool size the pair came from),
``filler_items`` (V6 filler items added by the length match), ``same_scene_items`` (picks from the unit's scene =
family scene number; r1 M2), ``related_type_items`` (picks of a transforming type heat/cool/clean when the unit is one;
r1 I2, descriptive split).

    python -X utf8 -m alfworld_api.rep_arms      block check of every arm on the 300 units, seed 0
                                                 -> instrument/rep_block_check.json (exit 1 on a contract violation)
"""
from __future__ import annotations

import hashlib
import json
import re
import sys
from pathlib import Path

from . import block_check, prompts, rep_units, units
from . import tokenizer as tok
from .v6 import LOCK, A, init

ARMS = ("none", "placebo", "retrieved_task", "type_only", "entity_only")
NO_MEMORY_ARMS = ("none",)
TREATMENTS = ("retrieved_task", "type_only", "entity_only")
CONTENT_ARMS = ("type_only", "entity_only")
REFERENCE_ARM: dict = {}
TOL = 0.03
MAX_ABS_DIFF = 0.05
POOLS = (20, 40, 80, None)
TOOLS = {"pick_heat_then_place_in_recep": {"microwave"}, "pick_cool_then_place_in_recep": {"fridge"},
         "pick_clean_then_place_in_recep": {"sinkbasin"}, "look_at_obj_in_light": {"desklamp", "floorlamp"}}
TRANSFORM = ("pick_heat_then_place_in_recep", "pick_cool_then_place_in_recep", "pick_clean_then_place_in_recep")
# hard bounds of the executed contract = the seed-0 maxima of the complete block check (instrument/rep_block_check.json),
# rounded up to 0.01 + 0.01; the blocks are deterministic per (game, seed), so a record outside them is a real fault
TYPE_ONLY_MAX_ABS, ENTITY_ONLY_MAX_ABS = 0.23, 0.21
# entity_only (r1 I1, chosen and recorded in the plan before data): an entity-sharing pair may be LONGER than the
# retrieved_task block (look_at: same-object walkthroughs are long) up to +25% (estimate); beyond that the unit takes the
# closest pair without the entity constraint and is a named exception (goal_entity_overlap 0)
ENTITY_LONG_CAP = 0.25
CONTRACTS = {
    "none": block_check.CONTRACTS["none"],
    "placebo": block_check.CONTRACTS["placebo"],
    "retrieved_task": block_check.CONTRACTS["retrieved_task"],
    "type_only": {"memory_tokens": {"min": 1}, "content_tokens": {"min": 1},
                  "block_length_diff": {"max_abs": TYPE_ONLY_MAX_ABS}, "overlap_with_retrieved": {"eq": 0},
                  "goal_entity_overlap": {"eq": 0}, "same_type_items": {"eq": 2}},
    "entity_only": {"memory_tokens": {"min": 1}, "content_tokens": {"min": 1},
                    "block_length_diff": {"max_abs": ENTITY_ONLY_MAX_ABS}, "overlap_with_retrieved": {"eq": 0},
                    "same_type_items": {"eq": 0}},
}
# plan rules on the complete 300-unit set (block check only): share of games allowed to break each rule
BLOCK_RULES = {      # arm -> metric -> (rule, largest share of the 300 games that may break it)
    "type_only": {"block_length_diff": ({"max_abs": MAX_ABS_DIFF}, 0.03)},
    "entity_only": {"block_length_diff": ({"max_abs": MAX_ABS_DIFF}, 0.07), "goal_entity_overlap": ({"min": 1}, 0.02)},
}
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "instrument" / "rep_block_check.json"
_BANK: dict = {"bank": None}
_TOKENS: dict = {}


def load_bank() -> list[dict]:
    """The V5B bank with V6 goals (sha256 checked by ``rep_units.bank``), loaded once per process."""
    with LOCK:
        if _BANK["bank"] is None:
            b = rep_units.bank()
            for x in b:
                x["goal"] = A.goal_of(x["initial_observation"])
            _BANK["bank"] = b
        return _BANK["bank"]


def entities(task_or_family: str) -> set:
    """Entity names of a game: object, movable receptacle, receptacle of its family name (lower case, no 'Sliced')."""
    fam = task_or_family.split("/")[1] if "/" in task_or_family else task_or_family
    parts = fam.split("-")
    return {x.lower().replace("sliced", "") for x in parts[1:4] if x and x != "None"}


def goal_entities(task: str) -> set:
    """The unit's entity names minus its type's tool (the tool is part of the procedure)."""
    return entities(task) - TOOLS.get(A.ttype_of(task), set())


def room_words(initial_observation: str) -> set:
    rooms = [r for r in initial_observation.split("\n\n") if "Looking quickly around you" in r]
    return set(re.findall(r"a ([a-z]+) \d+", rooms[0])) if rooms else set()


def _h(*parts) -> str:
    return hashlib.sha256("|".join(map(str, parts)).encode()).hexdigest()


def _item_tokens(b: dict) -> int:
    t = _TOKENS.get(b["task"])
    if t is None:
        t = _TOKENS[b["task"]] = tok.count_tokens(A.render(b))
    return t


def ranked_type_only(task: str, goal: str, seed: int, bank: list, exclude: set) -> list[dict]:
    ty, ge = A.ttype_of(task), goal_entities(task)
    cands = [b for b in bank if b["type"] == ty and b["task"] not in exclude and not (entities(b["task"]) & ge)]

    def masked_sim(b):
        mask = entities(task) | entities(b["task"])
        g1, g2 = A.words(goal) - mask, A.words(b["goal"]) - mask
        return len(g1 & g2) / max(1, len(g1 | g2))
    return sorted(cands, key=lambda b: (-masked_sim(b), _h(task, seed, "type", b["task"])))


def entity_hits(task: str, b: dict) -> int:
    """Unit's entity names (tool excluded) among the walkthrough's family entities (= goal_entity_overlap of one item)."""
    return len(goal_entities(task) & entities(b["task"]))


def ranked_entity_only(task: str, goal: str, obs0: str, seed: int, bank: list, exclude: set) -> list[dict]:
    ty, ents, rw = A.ttype_of(task), entities(task), room_words(obs0)
    cands = [b for b in bank if b["type"] != ty and b["task"] not in exclude]

    def key(b):
        rb = room_words(b["initial_observation"])
        related = int(ty in TRANSFORM and b["type"] in TRANSFORM)
        return (-entity_hits(task, b), related, -len(ents & A.words(b["goal"])),
                -len(rw & rb) / max(1, len(rw | rb)), _h(task, seed, "entity", b["task"]))
    return sorted(cands, key=key)


def matched_pair(task: str, seed: int, ranked: list[dict], target: int, tag: str,
                 hit: list | None = None) -> tuple[list[dict], dict]:
    """The V6 mismatched_type pair search on a ranked candidate list (see module doc). Returns the picks and
    {pick_rank_sum, match_pool, pad}: pad = True when no pair is within 3% and the closest pair BELOW the target is
    taken (the caller pads it with V6 filler to the target, as the V6 padded arms)."""
    if len(ranked) < 2:
        raise RuntimeError(f"{tag}: fewer than 2 candidates for {task}")
    overhead = tok.count_tokens(A.wrap(["x", "x"])) - 2 * tok.count_tokens("x")
    toks = [_item_tokens(b) for b in ranked]
    hit = [True] * len(ranked) if hit is None or not any(hit) else hit
    for size in POOLS:
        n = len(ranked) if size is None else min(size, len(ranked))
        best = None
        for i in range(n):
            for j in range(i + 1, n):
                if not (hit[i] or hit[j]):
                    continue
                diff = abs(toks[i] + toks[j] + overhead - target)
                key = (i + j, diff, _h(task, seed, tag, ranked[i]["task"], ranked[j]["task"]))
                if diff <= TOL * target and (best is None or key < best[0]):
                    best = (key, i, j)
        if best is not None:
            _, i, j = best
            return [ranked[i], ranked[j]], {"pick_rank_sum": i + j, "match_pool": n, "pad": False, "over": 0.0}
        if size is None or n == len(ranked):
            break
    below, above = None, None
    for i in range(len(ranked)):
        for j in range(i + 1, len(ranked)):
            if not (hit[i] or hit[j]):
                continue
            est = toks[i] + toks[j] + overhead
            key = (abs(est - target), i + j, _h(task, seed, tag, ranked[i]["task"], ranked[j]["task"]))
            if est < target and (below is None or key < below[0]):
                below = (key, i, j)
            if est >= target and (above is None or key < above[0]):
                above = (key, i, j)
    _, i, j = below or above
    over = (toks[i] + toks[j] + overhead - target) / max(1, target) if below is None else 0.0
    return [ranked[i], ranked[j]], {"pick_rank_sum": i + j, "match_pool": len(ranked), "pad": below is not None,
                                    "over": over}


def _wrapped_tokens(block: str | None) -> int:
    return 0 if block is None else tok.count_tokens(prompts.api_suffix(block))


def select(task: str, goal: str, arm: str, seed: int, obs0: str | None = None) -> dict:
    """{suffix, ref_suffix, block, sources, memory_tokens, metrics{...}, calls, package, similarity_bank} as
    ``arms.select`` (A), on the V5B bank. ``obs0`` = the game's first observation (entity_only room words); when it is
    None the V6 bank's first observation of the game is used (the units are V6 bank games)."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not in the catalogue {ARMS}")
    bank = load_bank()
    with LOCK:
        init()
        A.BLOCK_INFO.clear()
        A.MISMATCH_INFO.clear()
        m = {"matched_block_tokens": None, "block_length_diff": None, "content_tokens": None,
             "overlap_with_retrieved": None, "goal_entity_overlap": None, "entity_words_in_block": None,
             "same_type_items": None, "pick_rank_sum": None, "match_pool": None, "filler_items": None,
             "same_scene_items": None, "related_type_items": None}
        if arm == "none":
            block, sources = None, []
        elif arm in ("placebo", "retrieved_task"):
            block, sources = A.choose_memory(task, goal, arm, seed, bank)
            target = A.BLOCK_INFO.get("target_block")
            if target is None:
                raise RuntimeError(f"V6 choose_memory gave no target block for {arm}")
            m["matched_block_tokens"] = _wrapped_tokens(target)
            m["content_tokens"] = 0 if arm == "placebo" else tok.count_tokens(block)
        else:
            ret_block, ret_sources = A.choose_memory(task, goal, "retrieved_task", seed, bank)
            target = _wrapped_tokens(ret_block)
            if obs0 is None:
                obs0 = _v6_obs0(task)
            excl = set(ret_sources)
            ranked = (ranked_type_only(task, goal, seed, bank, excl) if arm == "type_only"
                      else ranked_entity_only(task, goal, obs0, seed, bank, excl))
            hit = [entity_hits(task, b) > 0 for b in ranked] if arm == "entity_only" else None
            picks, info = matched_pair(task, seed, ranked, tok.count_tokens(ret_block), arm, hit)
            if hit is not None and info["over"] > ENTITY_LONG_CAP:      # entity pairs all far too long (r1 I1)
                picks, info = matched_pair(task, seed, ranked, tok.count_tokens(ret_block), arm, None)
            info.pop("over")
            contents = [A.render(b) for b in picks]
            items = A.padded_items(contents, tok.count_tokens(ret_block)) if info.pop("pad") else contents
            block, sources = A.wrap(items), [b["task"] for b in picks]
            m["filler_items"] = len(items) - len(contents)
            ge = goal_entities(task)
            m.update(info)
            m["matched_block_tokens"] = target
            m["content_tokens"] = tok.count_tokens(A.wrap(contents))
            m["overlap_with_retrieved"] = len(set(sources) & excl)
            m["goal_entity_overlap"] = len(ge & set().union(*(entities(s) for s in sources)))
            m["entity_words_in_block"] = len(ge & set(re.findall(r"[a-z]+", block.lower())))
            m["same_type_items"] = sum(A.ttype_of(s) == A.ttype_of(task) for s in sources)
            scene = units.family_of(task).rsplit("-", 1)[-1]
            m["same_scene_items"] = sum(units.family_of(s).rsplit("-", 1)[-1] == scene for s in sources)
            m["related_type_items"] = (sum(A.ttype_of(s) in TRANSFORM for s in sources)
                                       if A.ttype_of(task) in TRANSFORM else 0)
        A.BLOCK_INFO.clear()
        A.MISMATCH_INFO.clear()
    suffix = prompts.api_suffix(block)
    mem = _wrapped_tokens(block)
    if m["matched_block_tokens"]:
        m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
    return {"suffix": suffix, "ref_suffix": suffix, "block": block, "sources": list(sources), "memory_tokens": mem,
            "metrics": m, "reference_arm": arm, "calls": 0, "package": None, "similarity_bank": bank}


_V6_OBS0: dict = {}


def _v6_obs0(task: str) -> str:
    if not _V6_OBS0:
        for x in rep_units._jsonl(rep_units.V6_BANK_FILE):
            _V6_OBS0[x["task"]] = x["initial_observation"]
    return _V6_OBS0.get(task, "")


DESCRIPTIVE = ("goal_entity_overlap", "entity_words_in_block", "match_pool", "filler_items", "same_scene_items",
               "related_type_items")


def block_record(task: str, arm: str, s: dict) -> dict:
    """The block metrics of one (game, arm) as a runner record carries them (for the contract checks)."""
    return {"unit": units.lab_unit_id(rep_units.EXPERIMENT, task), "arm": arm,
            "metrics": {**s["metrics"], "memory_tokens": s["memory_tokens"],
                        "prompt_parity_mismatch_steps": int(s["suffix"] != s["ref_suffix"])}}


def check_units(tasks: list[str], goals: dict, arm_list=ARMS) -> tuple[dict, list[dict]]:
    """Per-arm summary: executed-contract violations (must be 0), plan rules on the complete set (BLOCK_RULES, with
    the games breaking them named), descriptive metrics overall and per type. Also returns the block records."""
    recs, per_arm = [], {a: {"n": 0, "memory_tokens": [], "block_length_diff": [], "violations": [], "extra": {},
                             "rule_breaks": {}, "by_type": {}} for a in arm_list}
    for t in tasks:
        for a in arm_list:
            r = block_record(t, a, select(t, goals[t], a, 0))
            recs.append(r)
            m, d = r["metrics"], per_arm[a]
            d["n"] += 1
            d["memory_tokens"].append(m["memory_tokens"])
            if m["block_length_diff"] is not None:
                d["block_length_diff"].append(m["block_length_diff"])
            ty = units.type_of(t)
            for k in DESCRIPTIVE:
                if m.get(k) is not None:
                    d["extra"].setdefault(k, []).append(m[k])
                    d["by_type"].setdefault(ty, {}).setdefault(k, []).append(m[k])
            bad = [k for k, rule in CONTRACTS[a].items() if not block_check._ok(m.get(k), rule)]
            if bad:
                d["violations"].append({"task": t, "metrics": bad, "values": {k: m.get(k) for k in bad}})
            for k, (rule, _share) in BLOCK_RULES.get(a, {}).items():
                if not block_check._ok(m.get(k), rule):
                    d["rule_breaks"].setdefault(k, []).append(t)
    out = {}
    for a, d in per_arm.items():
        mt, bl = d["memory_tokens"], d["block_length_diff"]
        rules = BLOCK_RULES.get(a, {})
        breaks = {k: {"n": len(v), "games": v} for k, v in d["rule_breaks"].items()}
        rules_ok = all(len(v) <= rules[k][1] * d["n"] for k, v in d["rule_breaks"].items())
        out[a] = {"n": d["n"], "memory_tokens_mean": round(sum(mt) / len(mt), 1) if mt else None,
                  "memory_tokens_max": max(mt) if mt else None,
                  "block_length_diff_max_abs": max((abs(x) for x in bl), default=None),
                  "block_length_diff_mean": round(sum(bl) / len(bl), 4) if bl else None,
                  "violations": len(d["violations"]), "violation_examples": d["violations"][:5],
                  "plan_rules": {k: {"rule": r, "max_share": sh} for k, (r, sh) in rules.items()}, "plan_rule_breaks": breaks, "plan_rules_ok": rules_ok,
                  "ok": not d["violations"] and rules_ok}
        for k, v in d["extra"].items():
            out[a][f"{k}_mean"] = round(sum(v) / len(v), 3)
            out[a][f"{k}_max"] = max(v)
            out[a][f"{k}_nonzero"] = sum(1 for x in v if x)
        if d["by_type"]:
            out[a]["by_type"] = {ty: {f"{k}_nonzero": sum(1 for x in v if x) for k, v in kv.items()
                                      if k in ("goal_entity_overlap", "same_scene_items", "related_type_items",
                                               "filler_items")}
                                 for ty, kv in sorted(d["by_type"].items())}
    return out, recs


def prefix_violations(recs: list[dict], contracts: dict = CONTRACTS) -> list[int]:
    """The lab's rule (``experiment.contract_violations``: len(bad) > _share x n per arm and metric) on every prefix
    of the records in the lab's job order (sorted lab unit id): the prefix lengths (in units) that would halt."""
    order = sorted({r["unit"] for r in recs})
    by_unit: dict = {}
    for r in recs:
        by_unit.setdefault(r["unit"], []).append(r)
    seen, halts = [], []
    for i, u in enumerate(order, 1):
        seen += by_unit[u]
        for arm, rules in contracts.items():
            rs = [r for r in seen if r["arm"] == arm]
            share = float(rules.get("_share", 0) or 0)
            if rs and any(len([r for r in rs if not block_check._ok(r["metrics"].get(k), rule)]) > share * len(rs)
                          for k, rule in rules.items() if k != "_share"):
                halts.append(i)
                break
    return halts


def main(argv=None) -> int:
    rep = rep_units.load()
    goals = json.loads(rep_units.GOALS_FILE.read_text(encoding="utf-8"))
    arms_out, recs = check_units(rep, goals)
    halts = prefix_violations(recs)
    out = {"contracts": CONTRACTS, "block_rules": {a: {k: {"rule": r, "max_share": sh} for k, (r, sh) in v.items()}
                                                   for a, v in BLOCK_RULES.items()}, "seed": 0, "units": len(rep),
           "units_sha256": units.sha256(rep_units.UNITS_FILE), "bank_sha256": rep_units.BANK_SHA256,
           "arms": arms_out, "lab_order_prefix_halts": halts[:10]}
    out["ok"] = all(v["ok"] for v in arms_out.values()) and not halts
    OUT.write_text(json.dumps(out, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({a: {k: v[k] for k in ("memory_tokens_mean", "block_length_diff_max_abs", "violations")}
                      | {"plan_rule_breaks": {k: x["n"] for k, x in v["plan_rule_breaks"].items()}}
                      for a, v in arms_out.items()} | {"prefix_halts": halts[:5], "ok": out["ok"]}))
    return 0 if out["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
