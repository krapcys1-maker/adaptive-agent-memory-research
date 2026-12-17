"""The four arms of ALFWORLD-API-HAIKU-SELFBANK-V1 (stage 2 of study C): the block of one episode, chosen once.

- ``none``, ``placebo``, ``retrieved_task``: A's arms unchanged (``arms.select``; V6 code, V6 expert bank). So stage 2
  shows exactly A's blocks for these arms on the same (game, seed).
- ``retrieved_self``: the self bank (Haiku's own replayed successes on the V6 bank games, ``selfbank.build``) through
  the SAME selection code as retrieved_task (V6 ``agent.choose_memory``, retrieved_task path, k = 2: goal content-word
  Jaccard, ties by the sha256 rng of (game, seed, 'ret')), each pick in the V6 rendering (``agent.render``), then
  brought to the token length of the retrieved_task block of the same (game, seed) (Qwen3 tokens, as every V6 length
  match):
  1. fit (r1 I-1): while the two items are longer than that block, (a) the earliest kept no-op step (observation
     "Nothing happens.", no state change) of the longer item among the items that still have one is dropped; (b) when
     no item has one left, the earliest kept step of the longer item (ties: item 0; the step numbers stay the original
     ones; the winning step and the task line are always kept). A kept step right after dropped no-op steps shows the
     observation from before that no-op chain. Haiku's own successes are about twice as long as the expert
     walkthroughs (median 12.5 vs 6 steps on the pilot P-A replays), so without this step the self block would be
     longer than the retrieved_task block in almost every game;
  2. pad: V6 ``agent.padded_items`` (filler items first, then the content items, closest token count), exactly as the
     V6 padded arms retrieved_steps / retrieved_plan.
  Metrics (besides A's): ``self_steps_total`` / ``self_steps_shown`` (both picks), ``self_items_cut``,
  ``self_noop_dropped``, ``self_first_pickup_shown`` (picks whose first ``take`` step is shown), ``self_filler_items``.

The rule is frozen in ``selfbank/selfbank_rule.json`` (it binds this file). The self bank is loaded once per process
(``load_self_bank``, sha256 checked).

    python -X utf8 -m alfworld_api.selfbank_arms --proxy     block check of every arm on the 300 main games, seed 0,
                                                             with the PROXY self bank (selfbank/proxy/, pilot P-A
                                                             replays) -> instrument/selfbank_block_check_proxy.json
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import arms, block_check, prompts, selfbank, units
from . import tokenizer as tok
from .v6 import LOCK, A, init

ARMS = ("none", "placebo", "retrieved_task", "retrieved_self")
SELF_ARM = "retrieved_self"
A_ARMS = ("none", "placebo", "retrieved_task")
NO_MEMORY_ARMS = ("none",)
TREATMENTS = ("retrieved_task", "retrieved_self")
MAX_ABS_DIFF = 0.03
NOOP = "Nothing happens."
CONTRACTS = {**{a: block_check.CONTRACTS[a] for a in A_ARMS},
             SELF_ARM: {"memory_tokens": {"min": 1}, "block_length_diff": {"max_abs": MAX_ABS_DIFF},
                        "content_tokens": {"min": 1}, "prompt_parity_mismatch_steps": {"eq": 0},
                        "_share": 0.01}}            # named fallback (rule length.contract_fallback): <= 3 of 300 games
ROOT = Path(__file__).resolve().parents[1]
PROXY_OUT = ROOT / "instrument" / "selfbank_block_check_proxy.json"
SELF_METRICS = ("self_steps_total", "self_steps_shown", "self_items_cut", "self_noop_dropped",
                "self_first_pickup_shown", "self_filler_items")
_SELF: dict = {"bank": None, "by_task": None, "sha256": None}


def load_self_bank(path, sha256: str | None = None) -> list[dict]:
    """Load (once per path + sha) the self bank for retrieved_self; ValueError on a sha mismatch or a bad file."""
    got = selfbank.sha256(path)
    if sha256 is not None and got != sha256:
        raise ValueError(f"self bank {path} differs from its pinned sha256")
    with LOCK:
        if _SELF["sha256"] == got and _SELF["bank"] is not None:
            return _SELF["bank"]
        bank = selfbank.read_bank(path)
        for b in bank:
            b["goal"] = A.goal_of(b["initial_observation"])
        _SELF.update(bank=bank, by_task={b["task"]: b for b in bank}, sha256=got)
        return bank


def _noop(step: dict) -> bool:
    return " ".join(step["observation"].split()) == NOOP


def render_kept(entry: dict, kept) -> str:
    """V6 ``render`` of the steps in ``kept`` (indices, original numbering); all indices = ``render`` exactly. A kept
    step whose preceding steps are dropped no-ops shows the observation from before those no-ops."""
    cut = lambda o: " ".join(o.split())[: A.CFG["obs_chars_in_memory"]]  # noqa: E731  (V6 render's cut)
    room = [r for r in entry["initial_observation"].split("\n\n")
            if r.strip() and "Welcome to TextWorld" not in r and "Your task is to" not in r]
    steps = entry["steps"]
    obs = [cut(room[0]) if room else ""] + [cut(s["observation"]) for s in steps]
    keep = set(kept)
    lines = [f"Task: {A.goal_of(entry['initial_observation'])}."]
    for i in sorted(keep):
        k = i
        while k > 0 and k - 1 not in keep and _noop(steps[k - 1]):
            k -= 1
        lines.append(f"[Observation {i + 1}: '{obs[k]}', Action {i + 1}: '{steps[i]['action']}']")
    lines.append(f"Final observation: '{obs[-1]}'")
    return "\n".join(lines)


def fit_items(picks: list[dict], target: int) -> tuple[list[str], list[list[int]]]:
    """(content items, kept step indices per item) under the fit rule: while the wrapped items exceed ``target``
    tokens, drop the earliest kept no-op step of the longer item among those that still have one, else the earliest
    kept step of the longer item; the last (winning) step of every item is always kept."""
    kept = [list(range(len(p["steps"]))) for p in picks]
    items = [render_kept(p, k) for p, k in zip(picks, kept)]
    sizes = [tok.count_tokens(x) for x in items]
    while tok.count_tokens(A.wrap(items)) > target:
        noop = {i: [j for j in kept[i][:-1] if _noop(p["steps"][j])] for i, p in enumerate(picks)}
        cand = [i for i in noop if noop[i]] or [i for i in range(len(picks)) if len(kept[i]) > 1]
        if not cand:
            break
        i = max(cand, key=lambda x: (sizes[x], -x))
        kept[i].remove(noop[i][0] if noop[i] else kept[i][0])
        items[i] = render_kept(picks[i], kept[i])
        sizes[i] = tok.count_tokens(items[i])
    return items, kept


def fit_metrics(picks: list[dict], kept: list[list[int]]) -> dict:
    def first_take(p):
        return next((j for j, s in enumerate(p["steps"]) if s["action"].startswith("take ")), None)
    return {"self_steps_total": sum(len(p["steps"]) for p in picks),
            "self_steps_shown": sum(len(k) for k in kept),
            "self_items_cut": sum(1 for p, k in zip(picks, kept) if len(k) < len(p["steps"])),
            "self_noop_dropped": sum(1 for p, k in zip(picks, kept) for j, s in enumerate(p["steps"])
                                     if j not in k and _noop(s)),
            "self_first_pickup_shown": sum(1 for p, k in zip(picks, kept) if first_take(p) in k)}


def _self_block(task: str, goal: str, seed: int) -> tuple[str, list[str], dict]:
    bank = _SELF["bank"]
    if bank is None:
        raise RuntimeError("self bank not loaded (selfbank_arms.load_self_bank)")
    with LOCK:
        init()
        A.BLOCK_INFO.clear()
        A.MISMATCH_INFO.clear()
        ref_block, _ = A.choose_memory(task, goal, "retrieved_task", seed, A.BANK)       # the length target
        A.BLOCK_INFO.clear()
        _, picks = A.choose_memory(task, goal, "retrieved_task", seed, bank)             # the same rule, self bank
        A.BLOCK_INFO.clear()
        entries = [_SELF["by_task"][t] for t in picks]
        target = tok.count_tokens(ref_block)
        contents, kept = fit_items(entries, target)
        padded = A.padded_items(contents, target)
        block = A.wrap(padded)
    m = {**fit_metrics(entries, kept), "self_filler_items": len(padded) - len(contents),
         "content_tokens": tok.count_tokens(A.wrap(contents)),
         "matched_block_tokens": tok.count_tokens(prompts.api_suffix(ref_block))}
    return block, list(picks), m


def select(task: str, goal: str, arm: str, seed: int) -> dict:
    """The same result shape as ``arms.select`` (A's arms are delegated to it unchanged)."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not in the catalogue {ARMS}")
    if arm in A_ARMS:
        return arms.select(task, goal, arm, seed)
    block, sources, sm = _self_block(task, goal, seed)
    suffix = prompts.api_suffix(block)
    mem = tok.count_tokens(suffix)
    m = {"matched_block_tokens": sm["matched_block_tokens"], "block_length_diff": None,
         "content_tokens": sm["content_tokens"], "mismatched_pool": None, "mismatched_length_diff": None,
         "overlap_with_retrieved": None, "sources_parity": None, "package_excluded_items": None,
         **{k: sm[k] for k in SELF_METRICS}}
    m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
    return {"calls": 0, "package": None, "suffix": suffix, "ref_suffix": suffix, "block": block, "sources": sources,
            "memory_tokens": mem, "metrics": m, "reference_arm": SELF_ARM}


SUMMARY = ("games_with_a_cut_item", "steps_shown_mean", "steps_total_mean", "items_cut_share", "noop_steps_dropped",
           "items_first_pickup_lost_share", "blocks_with_filler_items", "filler_items_mean")


def check_blocks(tasks: list[str], goals: dict, arm_list=ARMS) -> dict:
    """Every arm's planned block for every game at seed 0, with the contracts (as ``block_check.check_units``)."""
    per = {a: {"n": 0, "memory_tokens": [], "diff": [], "violations": [], "cut": 0, "shown": [], "total": [],
               "items_cut": 0, "noop": 0, "pickup": 0, "filler_blocks": 0, "filler_items": 0} for a in arm_list}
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
            if a == SELF_ARM:
                d["cut"] += m["self_items_cut"] > 0
                d["shown"].append(m["self_steps_shown"])
                d["total"].append(m["self_steps_total"])
                d["items_cut"] += m["self_items_cut"]
                d["noop"] += m["self_noop_dropped"]
                d["pickup"] += m["self_first_pickup_shown"]
                d["filler_blocks"] += m["self_filler_items"] > 0
                d["filler_items"] += m["self_filler_items"]
            bad = [k for k, rule in CONTRACTS[a].items() if k != "_share" and not block_check._ok(m.get(k), rule)]
            if bad:
                d["violations"].append({"task": t, "metrics": bad, "values": {k: m.get(k) for k in bad}})
    out = {}
    for a, d in per.items():
        mt = d["memory_tokens"]
        out[a] = {"n": d["n"], "memory_tokens_mean": round(sum(mt) / len(mt), 1) if mt else None,
                  "memory_tokens_max": max(mt) if mt else None,
                  "block_length_diff_max_abs": max((abs(x) for x in d["diff"]), default=None),
                  "violations": len(d["violations"]), "violation_examples": d["violations"][:5],
                  "ok": len(d["violations"]) <= CONTRACTS[a].get("_share", 0) * d["n"]}
        if a == SELF_ARM and d["n"]:
            out[a].update(games_with_a_cut_item=d["cut"], steps_shown_mean=round(sum(d["shown"]) / d["n"], 2),
                          steps_total_mean=round(sum(d["total"]) / d["n"], 2),
                          items_cut_share=round(d["items_cut"] / (2 * d["n"]), 4),
                          noop_steps_dropped=d["noop"],
                          items_first_pickup_lost_share=round(1 - d["pickup"] / (2 * d["n"]), 4),
                          blocks_with_filler_items=d["filler_blocks"],
                          filler_items_mean=round(d["filler_items"] / d["n"], 3))
    return out


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="offline block check of retrieved_self")
    ap.add_argument("--proxy", action="store_true", help="use the proxy self bank (pilot P-A replays)")
    a = ap.parse_args(argv)
    if not a.proxy:
        ap.error("only --proxy runs here; the real self bank is checked by the followup (selfbank_envelope)")
    goals = json.loads((ROOT / "instr" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
    _, main_ = units.load()
    load_self_bank(selfbank.PROXY_BANK)
    rep = {"contracts": CONTRACTS, "seed": 0, "self_bank": {"file": "selfbank/proxy/pilot_proxy_bank.jsonl",
           "sha256": selfbank.sha256(selfbank.PROXY_BANK), "transitions": len(_SELF["bank"]),
           "what": "PROXY: pilot P-A successes (60 A2 games), replayed; only for this length check"},
           "main": {"units": len(main_), "units_sha256": units.sha256(units.MAIN_FILE),
                    "arms": check_blocks(main_, goals)}}
    rep["ok"] = all(v["ok"] for v in rep["main"]["arms"].values())
    PROXY_OUT.write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps({x: {k: v.get(k) for k in ("memory_tokens_mean", "block_length_diff_max_abs", "violations",
                                                *SUMMARY)}
                      for x, v in rep["main"]["arms"].items()}))
    return 0 if rep["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
