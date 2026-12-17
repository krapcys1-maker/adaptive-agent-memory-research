"""The six arms of ALFWORLD-API-HAIKU-RULE-V1 ("rule, demonstration or own experience"): the block of one episode,
chosen once and shown at every step.

- ``none``, ``placebo``, ``retrieved_task``, ``retrieved_self``: study C's arms unchanged (``selfbank_arms.select``:
  A's V6 code on the V6 expert bank, and C's self bank with C's fit + pad rule). So this program shows exactly C's
  blocks for these arms on the same (game, seed): byte-identical suffixes (tests/test_rule.py checks it against C's
  own instrument folder).
- ``type_rule`` (new): the frozen procedure description of the unit's task type (``rule/type_rules.json``, derived
  mechanically from the V6 expert bank by ``rule_derive``, sha256 ``RULES_SHA256``). The type comes from the goal text
  (``rule_derive.classify``: the goal must match the wording of exactly one type; otherwise the episode is an error,
  never a result). The rule item goes through V6 ``agent.padded_items`` (filler items first, the rule item last, as
  the V6 padded arms retrieved_steps / retrieved_plan) to the token length of the retrieved_task block of the same
  (game, seed) (Qwen3 tokens), in the same retrieval wrapper and HARD / action-only suffix as every arm.
  ``memory_sources`` = [] (no walkthrough is shown; the rule's derivation set is the whole V6 bank of the type, named
  in the rules file). Metrics: ``rule_type``, ``rule_type_matches_task`` (the goal-derived type equals the task id's
  type; a check, the id is not used to choose), ``rule_filler_items``, ``rule_tokens``.
- ``type_rule_bare`` (new, coordinator decision 9.12 after the V6 filler was shown to harm Haiku in heat on its own):
  the SAME frozen rule item of the same type, in the same retrieval wrapper and suffix, WITHOUT filler and without a
  length contract (``A.wrap([rule])``). ``memory_sources`` = []. Metrics as ``type_rule`` (``rule_filler_items`` = 0);
  ``block_length_diff`` is None (no length matching claimed); ``matched_block_tokens`` (the retrieved_task block of
  the same game and seed) is kept so the bare block's relative length is descriptive.

Contracts (``CONTRACTS``): C's for C's arms; ``type_rule`` exact rules without ``_share`` (the lab checks a share
against the current n): |block_length_diff| <= 0.03, content and memory tokens >= 1, the goal-derived type equals the
task's type, prompt parity 0; ``type_rule_bare`` the same without the length rule, plus ``rule_filler_items`` = 0.
``check_blocks`` evaluates every arm on all 300 units at seed 0 ->
``instrument/rule_block_check.json`` (``python -X utf8 -m alfworld_api.rule_arms``).
"""
from __future__ import annotations

import json
import sys
from collections import Counter
from pathlib import Path

from . import block_check, prompts, rule_derive, selfbank, selfbank_arms, units
from . import tokenizer as tok
from .v6 import LOCK, A, init

ARMS = ("none", "placebo", "retrieved_task", "retrieved_self", "type_rule", "type_rule_bare")
RULE_ARM = "type_rule"
BARE_ARM = "type_rule_bare"
C_ARMS = selfbank_arms.ARMS
NO_MEMORY_ARMS = ("none",)
TREATMENTS = ("retrieved_task", "retrieved_self", "type_rule", "type_rule_bare")
MAX_ABS_DIFF = 0.03
RULES_FILE = rule_derive.RULES_FILE
RULES_SHA256 = "e7961f036b30a2fca6f515db0d2b4c2d0f2eef3940e034536d7a2365dac5a8f2"
CONTRACTS = {**selfbank_arms.CONTRACTS,
             RULE_ARM: {"memory_tokens": {"min": 1}, "block_length_diff": {"max_abs": MAX_ABS_DIFF},
                        "content_tokens": {"min": 1}, "rule_type_matches_task": {"eq": 1},
                        "prompt_parity_mismatch_steps": {"eq": 0}},
             BARE_ARM: {"memory_tokens": {"min": 1}, "content_tokens": {"min": 1}, "rule_type_matches_task": {"eq": 1},
                        "rule_filler_items": {"eq": 0}, "prompt_parity_mismatch_steps": {"eq": 0}}}
ROOT = Path(__file__).resolve().parents[1]
BLOCK_OUT = ROOT / "instrument" / "rule_block_check.json"
SELF_BUILD = ROOT / "selfbank" / "build-47fc9b14ec39" / "build_result.json"
_RULES: dict = {"types": None, "sha256": None}


def load_rules(path=RULES_FILE, want: str = RULES_SHA256) -> dict:
    """The frozen rules (sha256 checked; ValueError otherwise), loaded once per process."""
    got = rule_derive.sha256(path)
    if got != want:
        raise ValueError(f"type rules {Path(path).name} differ from the frozen sha256 {want[:12]}")
    with LOCK:
        if _RULES["sha256"] != got:
            doc = json.loads(Path(path).read_text(encoding="utf-8"))
            if doc.get("schema") != rule_derive.SCHEMA or rule_derive.problems(doc):
                raise ValueError("type rules file fails its checks")
            _RULES.update(types=doc["types"], sha256=got)
        return _RULES["types"]


def rule_block(task: str, goal: str, seed: int, padded: bool = True) -> tuple[str, dict]:
    """The rule item of the goal's type: padded to the retrieved_task block length (``type_rule``) or bare."""
    types = _RULES["types"]
    if types is None:
        raise RuntimeError("type rules not loaded (rule_arms.load_rules)")
    ttype = rule_derive.classify(goal, types)
    if ttype is None:
        raise RuntimeError(f"goal {goal!r} matches no single task type wording")
    item = types[ttype]["text"]
    with LOCK:
        init()
        A.BLOCK_INFO.clear()
        A.MISMATCH_INFO.clear()
        ref_block, _ = A.choose_memory(task, goal, "retrieved_task", seed, A.BANK)       # the length target
        A.BLOCK_INFO.clear()
        target = tok.count_tokens(ref_block)
        items = A.padded_items([item], target) if padded else [item]
        block = A.wrap(items)
    m = {"rule_type": ttype, "rule_type_matches_task": int(ttype == A.ttype_of(task)),
         "rule_filler_items": len(items) - 1, "rule_tokens": tok.count_tokens(item),
         "content_tokens": tok.count_tokens(A.wrap([item])),
         "matched_block_tokens": tok.count_tokens(prompts.api_suffix(ref_block))}
    return block, m


def select(task: str, goal: str, arm: str, seed: int) -> dict:
    """The same result shape as ``arms.select``; C's arms are delegated to ``selfbank_arms.select`` unchanged."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not in the catalogue {ARMS}")
    if arm in C_ARMS:
        return selfbank_arms.select(task, goal, arm, seed)
    block, rm = rule_block(task, goal, seed, padded=arm == RULE_ARM)
    suffix = prompts.api_suffix(block)
    mem = tok.count_tokens(suffix)
    m = {"matched_block_tokens": rm["matched_block_tokens"], "block_length_diff": None,
         "content_tokens": rm["content_tokens"], "mismatched_pool": None, "mismatched_length_diff": None,
         "overlap_with_retrieved": None, "sources_parity": None, "package_excluded_items": None,
         **{k: rm[k] for k in ("rule_type", "rule_type_matches_task", "rule_filler_items", "rule_tokens")}}
    if arm == RULE_ARM:
        m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
    return {"calls": 0, "package": None, "suffix": suffix, "ref_suffix": suffix, "block": block, "sources": [],
            "memory_tokens": mem, "metrics": m, "reference_arm": arm}


def check_blocks(tasks: list[str], goals: dict, arm_list=ARMS) -> dict:
    """Every arm's planned block for every game at seed 0, with the contracts (no _share for type_rule); for
    type_rule_bare also the block length of every game (descriptive, no length contract)."""
    per = {a: {"n": 0, "memory_tokens": [], "diff": [], "violations": []} for a in arm_list}
    rule_types, filler, bare = Counter(), [], {}
    for t in tasks:
        for a in arm_list:
            s = select(t, goals[t], a, 0)
            m = {**s["metrics"], "memory_tokens": s["memory_tokens"],
                 "prompt_parity_mismatch_steps": int(s["suffix"] != s["ref_suffix"])}
            d = per[a]
            d["n"] += 1
            d["memory_tokens"].append(s["memory_tokens"])
            if m.get("block_length_diff") is not None:
                d["diff"].append(m["block_length_diff"])
            if a == RULE_ARM:
                rule_types[m["rule_type"]] += 1
                filler.append(m["rule_filler_items"])
            if a == BARE_ARM:
                bare[t] = {"memory_tokens": s["memory_tokens"], "content_tokens": m["content_tokens"],
                           "rule_tokens": m["rule_tokens"], "matched_block_tokens": m["matched_block_tokens"]}
            bad = [k for k, rule in CONTRACTS[a].items() if k != "_share" and not block_check._ok(m.get(k), rule)]
            if bad:
                d["violations"].append({"task": t, "metrics": bad, "values": {k: m.get(k) for k in bad}})
    out = {}
    for a, d in per.items():
        mt, df = d["memory_tokens"], d["diff"]
        out[a] = {"n": d["n"], "memory_tokens_mean": round(sum(mt) / len(mt), 1) if mt else None,
                  "memory_tokens_max": max(mt) if mt else None,
                  "block_length_diff_max_abs": max((abs(x) for x in df), default=None),
                  "block_length_diff_mean": round(sum(df) / len(df), 4) if df else None,
                  "violations": len(d["violations"]), "violation_examples": d["violations"][:5],
                  "ok": len(d["violations"]) <= CONTRACTS[a].get("_share", 0) * d["n"]}
    if RULE_ARM in per and filler:
        out[RULE_ARM].update(rule_types=dict(sorted(rule_types.items())),
                             filler_items_mean=round(sum(filler) / len(filler), 3), filler_items_min=min(filler))
    if BARE_ARM in per and bare:
        mt = [v["memory_tokens"] for v in bare.values()]
        ratio = [v["memory_tokens"] / v["matched_block_tokens"] for v in bare.values()]
        out[BARE_ARM].update(memory_tokens_min=min(mt),
                             to_retrieved_task_ratio_mean=round(sum(ratio) / len(ratio), 4),
                             to_retrieved_task_ratio_max=round(max(ratio), 4),
                             per_unit=dict(sorted(bare.items())))
    return out


def main(argv=None) -> int:
    """Block check of all six arms on the 300 main games, seed 0 (real self bank of C's build, frozen rules)."""
    from . import selfbank_agent
    goals = json.loads((ROOT / "instr" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
    _, _, stage2 = selfbank_agent.load_build_result(SELF_BUILD)
    load_rules()
    rep = {"contracts": CONTRACTS, "seed": 0, "units": len(stage2),
           "units_sha256": units.sha256(SELF_BUILD.parent / "stage2_units.json"),
           "rules": {"file": RULES_FILE.relative_to(ROOT).as_posix(), "sha256": RULES_SHA256},
           "self_bank_sha256": selfbank.sha256(SELF_BUILD.parent / "self_bank.jsonl"),
           "arms": check_blocks(stage2, goals)}
    rep["ok"] = all(v["ok"] for v in rep["arms"].values()) and rep["units"] == 300
    BLOCK_OUT.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({a: {k: v.get(k) for k in ("memory_tokens_mean", "block_length_diff_max_abs",
                                                "block_length_diff_mean", "violations", "rule_types",
                                                "filler_items_mean", "memory_tokens_min",
                                                "to_retrieved_task_ratio_mean") if k in v}
                      for a, v in rep["arms"].items()}))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
