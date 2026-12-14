"""Runner for the #357 test, "when does stale experience hurt?": `none`, `placebo` and `retrieved_task` as in
RULE-V2, plus `loc_masked` and `loc_stale` (see stale_blocks.py), on the 300 RULE-V2 games.

It imports `rule_agent.py` unchanged and adds the two arms to it. Everything else is RULE-V2's: the V6 bank and
retrieval rule, the prompts, the model calls, the parser, `solved` = won within T* steps and `won_step`.

    python stale_agent.py batch --out batch.jsonl [--block 3]
    python stale_agent.py pr-table --out pr_table.csv
    python stale_agent.py run --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1 --prompt v6
    python stale_agent.py summary --records records.jsonl [--model-4b]
    python stale_agent.py initial-states --data-root $ALFWORLD_DATA/json_2.1.1 --out ../data/stale_initial_states.json

What `run` adds to `rule_agent.py run`: every started job leaves a line, an interrupted one in
`<out>.errors.jsonl` (it is re-run by the next `run`); and each worker process is restarted after 20 episodes,
because TextWorld's planner keeps a 34.7 MB library copy per loaded game until its process exits (see the #365
re-check).
"""
from __future__ import annotations

import argparse
import collections
import csv
import json
import math
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_agent as R  # noqa: E402
import stale_blocks as S  # noqa: E402

A = R.A
ARMS = ("none", "placebo", "retrieved_task") + S.ARMS
R.ARMS = R.ARMS + S.ARMS            # rule_agent checks jobs and builds batches against its ARMS
INITIAL_STATES = os.path.join(R.RULE_V2, "data", "stale_initial_states.json")
EPISODES_PER_WORKER = 20
Z3 = 2.394                           # Bonferroni for three primary contrasts, two-sided 95%
SESOI = 0.12
PRIMARY = (("retrieved_task", "loc_masked"), ("loc_stale", "loc_masked"), ("loc_stale", "placebo"))
DESCRIPTIVE = (("retrieved_task", "loc_stale"), ("loc_masked", "placebo"), ("retrieved_task", "placebo"),
               ("placebo", "none"))
RT_4B_PUBLISHED = 0.473              # retrieved_task within 20 steps in the RULE-V2 Qwen3-4B package (drift check)
_STATS: dict = {}


def stats() -> dict:
    if id(A.BANK) not in _STATS:
        _STATS.clear()
        _STATS[id(A.BANK)] = S.bank_stats(A.BANK)
    return _STATS[id(A.BANK)]


def shown(task: str, goal: str, seed: int) -> list:
    """The two bank walkthroughs `retrieved_task` shows for this (game, seed)."""
    A.BLOCK_INFO.clear()
    _, sources = A.choose_memory(task, goal, "retrieved_task", seed, A.BANK)
    A.BLOCK_INFO.clear()
    by_task = {b["task"]: b for b in A.BANK}
    return [by_task[s] for s in sources]


def stale_block(task: str, goal: str, seed: int, arm: str) -> tuple:
    """(block, sources, ref block, metrics). The rewritten walkthroughs are padded with the V6 filler (filler first)
    to the token length of the `retrieved_task` block of the same game and seed. In `loc_masked` the block starts
    with the line that defines P."""
    ref = R._ref_block(task, goal, seed)
    target = A.count_tokens(ref)
    entries = shown(task, goal, seed)
    contents, places = [], []
    for entry in entries:
        choice = S.choose_stale(entry, stats(), task, seed)
        new, counts = S.rewrite(entry, arm, choice)
        contents.append(A.render(new))
        places.append([{"P": c["P"], "shown_as": S.SYMBOL if arm == "loc_masked" else c["R"],
                        "relax_level": c["relax_level"], "mentions_changed": n} for c, n in zip(choice, counts)])
    header = S.DEFINITION + "\n" if arm == "loc_masked" else ""
    extra = A.count_tokens(header + A.wrap(contents)) - A.count_tokens(A.wrap(contents)) if header else 0
    items = A.padded_items(contents, target - extra)
    block = header + A.wrap(items)
    m = {"stale_places": places, "stale_filler_items": len(items) - len(contents),
         "content_tokens": A.count_tokens(header + A.wrap(contents))}
    return block, [e["task"] for e in entries], ref, m


_RULE_V2_SELECT = R.select


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """rule_agent.select, with the two new arms."""
    if arm not in S.ARMS:
        return _RULE_V2_SELECT(task, goal, arm, seed, mode)
    block, sources, ref, m = stale_block(task, goal, seed, arm)
    sfx = R.suffix(block, mode)
    mem = A.count_tokens(sfx)
    m["matched_block_tokens"] = A.count_tokens(R.suffix(ref, mode))
    m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
    m["stale_program"] = "AAMR-357"
    return {"block": block, "sources": sources, "suffix": sfx, "memory_tokens": mem, "metrics": m}


R.select = select                    # rule_agent.episode looks select up at call time


# --- P/R table -----------------------------------------------------------------------------------------------------
def load_initial_states(path: str = INITIAL_STATES) -> dict:
    return json.load(open(path, encoding="utf-8"))


def pr_rows(seed: int = 0, states: dict | None = None) -> list:
    """One row per tested game, shown walkthrough and P: P and R with their types, whether each type holds an object
    of the tested game's target type at the start, and the relaxation level of R. No model and no tokens."""
    states = load_initial_states() if states is None else states
    goals = json.load(open(os.path.join(R.LADDER, "v6", "data", "unit_goals.json"), encoding="utf-8"))
    rows = []
    for task in R.units():
        st = states[task]
        if st["target"] != S.target_and_dest(task)[0]:
            raise ValueError(f"initial state of {task} names another target")
        for item, entry in enumerate(shown(task, goals[task], seed)):
            for k, c in enumerate(S.choose_stale(entry, stats(), task, seed)):
                rows.append({"unit": f"rv2~{task}", "seed": seed, "item": item, "walkthrough": entry["task"],
                             "place": k + 1, "target": st["target"], "P": c["P"], "P_type": S.rtype(c["P"]),
                             "P_holds_target": int(S.holds_target(st, S.rtype(c["P"]))), "R": c["R"],
                             "R_type": S.rtype(c["R"]), "R_holds_target": int(S.holds_target(st, S.rtype(c["R"]))),
                             "relax_level": c["relax_level"]})
    return rows


def p_right(rows: list) -> dict:
    """unit -> number of shown walkthroughs (0, 1 or 2) with a P whose type holds the target at the start."""
    hit = collections.defaultdict(set)
    units = set()
    for r in rows:
        units.add(r["unit"])
        if int(r["P_holds_target"]):
            hit[r["unit"]].add(r["item"])
    return {u: len(hit[u]) for u in units}


def cmd_pr_table(a) -> int:
    A.init("unused", R.V6_BANK, None)
    rows = pr_rows(a.seed)
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    pr = collections.Counter(p_right(rows).values())
    walk = {}
    for r in rows:
        walk[r["walkthrough"]] = max(walk.get(r["walkthrough"], 0), r["relax_level"])
    print(f"{len(rows)} rows -> {a.out}")
    print(f"games by shown walkthroughs with a right P (0/1/2): {dict(sorted(pr.items()))}")
    print(f"distinct shown walkthroughs by relax level: {dict(sorted(collections.Counter(walk.values()).items()))}")
    return 0


def cmd_initial_states(a) -> int:
    out = {}
    for task in R.units():
        p = json.load(open(os.path.join(a.data_root, *task.split("/"), "game.tw-pddl"), encoding="utf-8"))
        out[task] = S.initial_state(p["pddl_problem"], S.target_and_dest(task)[0])
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1, sort_keys=True)
        f.write("\n")
    print(f"{len(out)} games -> {a.out}")
    return 0


# --- jobs ----------------------------------------------------------------------------------------------------------
def cmd_batch(a) -> int:
    a.self_build = False
    return R.cmd_batch(a)


def cmd_run(a) -> int:
    """rule_agent's run, with recycled workers and every started job recorded."""
    jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
    try:
        R.check_jobs(jobs, None)
        if any(j["arm"] not in ARMS for j in jobs):
            raise ValueError(f"this runner runs only {ARMS}")
        R.load_rules()
    except (ValueError, KeyError) as e:
        sys.exit(f"config error: {e}")
    done = set()
    want = {"prompt": a.prompt, "max_steps": a.max_steps, "model": A.CFG["model"]}
    if os.path.exists(a.out):
        for x in open(a.out, encoding="utf-8"):
            r = json.loads(x)
            got = {k: r["metrics"].get(k) for k in want}
            if got != want:
                sys.exit(f"{a.out} holds a record made with other settings ({got}, now {want}); use a new file")
            done.add((r["unit"], r["arm"], int(r["seed"])))
    todo = [j for j in jobs if (j["unit"], j["arm"], int(j["seed"])) not in done]
    print(f"{len(jobs)} jobs, {len(jobs) - len(todo)} already in {a.out}, running {len(todo)}", flush=True)
    with Pool(a.parallel, initializer=R.init_worker, initargs=(a.data_root, None, a.prompt, a.t_star, a.max_steps),
              maxtasksperchild=EPISODES_PER_WORKER) as p, \
            open(a.out, "a", encoding="utf-8", newline="\n") as f, \
            open(a.out + ".errors.jsonl", "a", encoding="utf-8", newline="\n") as fe:
        for r in p.imap_unordered(R.episode, todo):
            dst = fe if "error" in r else f
            dst.write(json.dumps(r) + "\n")
            dst.flush()
            os.fsync(dst.fileno())
    return 0


# --- summary: the decision rule of the plan -------------------------------------------------------------------------
def floor_plan(unit: str) -> str:
    return unit.split("/")[1].rsplit("-", 1)[1]


def contrast(win: dict, x: str, y: str, z: float) -> dict:
    """Paired difference over the games both arms have, with the CR1 standard error clustered by floor plan."""
    d = {u: int(win[x][u]) - int(win[y][u]) for u in win[x] if u in win[y]}
    n = len(d)
    mean = sum(d.values()) / n
    g = collections.defaultdict(float)
    for u, v in d.items():
        g[floor_plan(u)] += v - mean
    k = len(g)
    se = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    v = list(d.values())
    return {"n": n, "floor_plans": k, "diff": round(mean, 4), "ci": [round(mean - z * se, 4), round(mean + z * se, 4)],
            "gains": v.count(1), "losses": v.count(-1)}


def reading(ci: list) -> str:
    lo, hi = ci
    inside = -SESOI < lo and hi < SESOI
    if lo > 0 or hi < 0:
        return ("positive" if lo > 0 else "negative") + (", small" if inside else "")
    return "equivalent" if inside else "inconclusive"


def summarize(recs: list, t_star: int = 20, check_4b: bool = False) -> dict:
    recs = [r for r in recs if "error" not in r]
    keys = [(r["unit"], r["arm"], r["seed"]) for r in recs]
    if len(set(keys)) != len(keys) or len({r["seed"] for r in recs}) > 1:
        raise ValueError("summary needs one record per (game, arm) and a single seed")
    win = {T: collections.defaultdict(dict) for T in (t_star, 50)}
    steps = collections.Counter()
    untagged = collections.Counter()
    for r in recs:
        ws = r["metrics"]["won_step"]
        for T in win:
            win[T][r["arm"]][r["unit"]] = ws is not None and ws <= T
        steps[r["arm"]] += r["metrics"]["steps"]
        untagged[r["arm"]] += r["metrics"]["untagged_not_truncated"]
    rates = {a: round(sum(v.values()) / len(v), 4) for a, v in sorted(win[t_star].items())}
    unt = {a: round(untagged[a] / max(1, steps[a]), 4) for a in sorted(steps)}
    out = {"t_star": t_star, "solved": rates, "untagged_per_step": unt, "primary": {}, "descriptive": {}, "checks": {}}
    for x, y in PRIMARY:
        if x in win[t_star] and y in win[t_star]:
            c = contrast(win[t_star], x, y, Z3)
            c["reading"] = reading(c["ci"])
            c50 = contrast(win[50], x, y, Z3)
            c["at_50"] = {"diff": c50["diff"], "ci": c50["ci"]}
            # 20 and 50 steps disagree: the 50-step interval excludes 0 with the opposite sign
            c["speed_only"] = (c50["ci"][0] > 0 or c50["ci"][1] < 0) and (c50["diff"] > 0) != (c["diff"] > 0)
            c["format_gap"] = round(abs(unt[x] - unt[y]), 4)
            c["format_confounded"] = c["format_gap"] > 0.03
            out["primary"][f"{x} - {y}"] = c
    # the same contrasts without the games where a masked or stale block is off the length by more than 0.03
    off = {r["unit"] for r in recs
           if r["arm"] in S.ARMS and abs(r["metrics"].get("block_length_diff") or 0) > 0.03}
    if off:
        kept = {a: {u: w for u, w in v.items() if u not in off} for a, v in win[t_star].items()}
        out["primary_length_matched"] = {"games_left_out": len(off), **{
            f"{x} - {y}": contrast(kept, x, y, Z3) for x, y in PRIMARY if x in kept and y in kept}}
    for x, y in DESCRIPTIVE:
        if x in win[t_star] and y in win[t_star]:
            out["descriptive"][f"{x} - {y}"] = contrast(win[t_star], x, y, 1.959964)
    if "loc_masked" in rates and "loc_stale" in rates:
        out["checks"]["symbol_guard"] = {"loc_masked_above_loc_stale": rates["loc_masked"] > rates["loc_stale"],
                                         "note": "if false, contrast 1 is not read as a location effect"}
    if "none" in rates:
        out["checks"]["none_in_band"] = 0.15 <= rates["none"] <= 0.85
    if check_4b and "retrieved_task" in rates:
        out["checks"]["drift_4b"] = {"retrieved_task": rates["retrieved_task"], "published": RT_4B_PUBLISHED,
                                     "diff": round(rates["retrieved_task"] - RT_4B_PUBLISHED, 4)}
    return out


def cmd_summary(a) -> int:
    recs = []
    for path in a.records:
        recs += [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    print(json.dumps(summarize(recs, a.t_star, a.model_4b), indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="#357 stale-experience arms on a local vLLM model")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("batch")
    s.add_argument("--out", required=True)
    s.add_argument("--arms", default=",".join(ARMS))
    s.add_argument("--block", type=int, help=f"1-based block of {R.MAIN_BLOCK} games")
    s.add_argument("--seed", type=int, default=0)
    s.set_defaults(f=cmd_batch)
    s = sub.add_parser("pr-table")
    s.add_argument("--out", required=True)
    s.add_argument("--seed", type=int, default=0)
    s.set_defaults(f=cmd_pr_table)
    s = sub.add_parser("initial-states")
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
    s.add_argument("--out", required=True)
    s.set_defaults(f=cmd_initial_states)
    s = sub.add_parser("run")
    s.add_argument("--batch", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
    s.add_argument("--prompt", choices=R.PROMPTS, default="v6")
    s.add_argument("--t-star", type=int, default=20)
    s.add_argument("--max-steps", type=int, default=50)
    s.add_argument("--parallel", type=int, default=16)
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("summary")
    s.add_argument("--records", nargs="+", required=True)
    s.add_argument("--t-star", type=int, default=20)
    s.add_argument("--model-4b", action="store_true", help="add the drift check against the published 4B run")
    s.set_defaults(f=cmd_summary)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
