"""Runner for #404, "rule plus typical places": `rule_places` and `places_only` on the 300 RULE-V2 games.

- `rule_places`: the frozen rule of the task type, then the place sentence.
- `places_only`: only the place sentence.

Both use the same sentence, word for word (place_lists.SENTENCE with the object's list from data/place_lists.json).
Both are padded with the V6 filler to the token length of the `retrieved_task` block of the same game and seed, as
`type_rule` is. For the two games whose object the bank never takes, there is no sentence: `rule_places` shows
exactly the `type_rule` block and `places_only` exactly the `placebo` block.

It imports `rule_agent.py` unchanged and adds the two arms. Everything else is RULE-V2's: the V6 bank and retrieval
rule, the prompts, the model calls, the parser, `solved` = won within T* steps and `won_step`. The other arms of the
decision rule (`type_rule`, `retrieved_task`, `placebo`, seeds 1 and 2) come from the #403 run of the same model and
server. The #404 batch also runs `type_rule` on blocks 10 and 14 with both seeds, to check for drift between the two
batches.

    python places_agent.py batch --out batch.jsonl
    python places_agent.py run --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1 --prompt v6
    python places_agent.py summary --records records.jsonl --base-records records-s1.jsonl records-s2.jsonl

`run` records every started job, an interrupted one in `<out>.errors.jsonl` (it is re-run by the next `run`), and
restarts each worker process after 20 episodes (TextWorld's planner keeps a 34.7 MB library copy per loaded game
until its process exits; see the #365 re-check).
"""
from __future__ import annotations

import argparse
import collections
import json
import math
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import rule_agent as R  # noqa: E402
import place_lists as P  # noqa: E402
import stale_blocks as S  # noqa: E402

A = R.A
NEW = ("rule_places", "places_only")
ARMS = ("placebo", "type_rule", "retrieved_task") + NEW
R.ARMS = R.ARMS + NEW                # rule_agent checks jobs against its ARMS
LISTS_SHA256 = "8f45689c30932363df447b628b27454dc284553f2a9a81bd35afa019792a9f9a"
INITIAL_STATES = os.path.join(R.RULE_V2, "data", "stale_initial_states.json")
# every file that decides what the agent sees; `run` refuses to start if one differs (paths from tools/alfworld_ladder)
PINS = {
    "v6/src/agent.py": "b223b34ba1f9d2957d9ab2dffca11e339d9dda2dddaf84e2ebf2572beb56b841",
    "v6/data/bank.jsonl": "e8bd0daf75f30847b8a839a0c45ccb72b0fa3d7e23b485fdc59c99743dfccef1",
    "v6/instrument/placebo.txt": "ac91b81d689a4994bf60ea660b7294d5606792ca1e6e46274243d09e2720b834",
    "rule_v2/data/units.json": R.UNITS_SHA256,
    "rule_v2/rule/type_rules.json": R.RULES_SHA256,
    "rule_v2/src/rule_agent.py": "159e86f9ddba74a771a8a0999556bacdf460d578203c5d5d975beeb4b2ad6b87",
    "rule_v2/src/rule_derive.py": "539c2b485885ed89063800023e139db287e5b93899200890028c4d866b303e5d",
    "rule_v2/src/stale_blocks.py": "dd610e907b20133daeac46cffda4bc193f96d9836c850fa44e415061243fd4ff",
    "rule_v2/data/stale_initial_states.json": "a5c799b1f83814ea3037e0c9a32a65a7a5dae951bb40f214507a67d85585be16",
    "rule_v2/data/place_lists.json": "8f45689c30932363df447b628b27454dc284553f2a9a81bd35afa019792a9f9a",
}
SEEDS = (1, 2)
DRIFT_BLOCKS = (10, 14)
EPISODES_PER_WORKER = 20
Z3 = 2.394                           # Bonferroni for three tests, two-sided 95%
Z = 1.959964
SESOI = 0.12
TESTS = (("rule_places - type_rule", {"rule_places": 1.0, "type_rule": -1.0}),
         ("rule_places - (type_rule + retrieved_task) / 2",
          {"rule_places": 1.0, "type_rule": -0.5, "retrieved_task": -0.5}),
         ("rule_places - places_only", {"rule_places": 1.0, "places_only": -1.0}))
DESCRIPTIVE = (("retrieved_task", "rule_places"), ("places_only", "placebo"), ("places_only", "type_rule"))
_DOC: dict = {}


def check_pins() -> None:
    bad = [p for p, h in PINS.items() if R.sha256(os.path.join(R.LADDER, *p.split("/"))) != h]
    if bad:
        raise ValueError(f"files differ from the pinned versions: {bad}")


def lists() -> dict:
    if "doc" not in _DOC:
        if R.sha256(P.LISTS_FILE) != LISTS_SHA256:
            raise ValueError(f"{P.LISTS_FILE} differs from the frozen place lists (sha256 {LISTS_SHA256[:12]})")
        _DOC["doc"] = P.load()
    return _DOC["doc"]


def target_of(task: str) -> str:
    return S.target_and_dest(task)[0]


_RULE_V2_SELECT = R.select


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """rule_agent.select, with the two new arms."""
    if arm not in NEW:
        return _RULE_V2_SELECT(task, goal, arm, seed, mode)
    types = P.places(lists(), target_of(task))
    sentence = P.sentence(lists(), target_of(task))
    if sentence is None:
        out = _RULE_V2_SELECT(task, goal, "type_rule" if arm == "rule_places" else "placebo", seed, mode)
    else:
        m = {}
        if arm == "rule_places":
            rules = R.STATE["rules"]
            if rules is None:
                raise RuntimeError("type rules not loaded")
            ttype = R.rule_derive.classify(goal, rules)
            if ttype is None:
                raise RuntimeError(f"goal {goal!r} matches no single task-type wording")
            item = rules[ttype]["text"] + "\n" + sentence
            m.update({"rule_type": ttype, "rule_type_matches_task": int(ttype == A.ttype_of(task))})
        else:
            item = sentence
        ref = R._ref_block(task, goal, seed)
        items = A.padded_items([item], A.count_tokens(ref))
        block = A.wrap(items)
        sfx = R.suffix(block, mode)
        mem = A.count_tokens(sfx)
        m.update({"content_tokens": A.count_tokens(A.wrap([item])), "place_filler_items": len(items) - 1,
                  "matched_block_tokens": A.count_tokens(R.suffix(ref, mode))})
        m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
        out = {"block": block, "sources": [], "suffix": sfx, "memory_tokens": mem, "metrics": m}
    out["metrics"].update({"place_types": types, "places_program": "AAMR-404"})
    return out


R.select = select                    # rule_agent.episode looks select up at call time


# --- batch and run -------------------------------------------------------------------------------------------------
def jobs() -> list:
    """Block order; inside a block, game, then seed. Both new arms everywhere, `type_rule` on the drift blocks."""
    out = []
    tasks = R.units()
    for b in range(math.ceil(len(tasks) / R.MAIN_BLOCK)):
        arms = NEW + (("type_rule",) if b + 1 in DRIFT_BLOCKS else ())
        for t in tasks[b * R.MAIN_BLOCK: (b + 1) * R.MAIN_BLOCK]:
            for seed in SEEDS:
                out += [{"unit": f"rv2~{t}", "task": t, "arm": arm, "seed": seed} for arm in arms]
    return out


def cmd_batch(a) -> int:
    js = jobs()
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for j in js:
            f.write(json.dumps(j) + "\n")
    print(f"{len(js)} jobs -> {a.out}")
    return 0


def cmd_run(a) -> int:
    """rule_agent's run, with recycled workers and every started job recorded."""
    js = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
    try:
        R.check_jobs(js, None)
        if any(j["arm"] not in ARMS for j in js):
            raise ValueError(f"this runner runs only {ARMS}")
        check_pins()
        R.load_rules()
        lists()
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
    todo = [j for j in js if (j["unit"], j["arm"], int(j["seed"])) not in done]
    print(f"{len(js)} jobs, {len(js) - len(todo)} already in {a.out}, running {len(todo)}", flush=True)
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


def combo(score: dict, weights: dict, games, z: float) -> dict:
    """Mean over games of sum(w * score[arm][game]), with the CR1 standard error clustered by floor plan."""
    d = {u: sum(w * score[arm][u] for arm, w in weights.items()) for u in games}
    n = len(d)
    mean = sum(d.values()) / n
    g = collections.defaultdict(float)
    for u, v in d.items():
        g[floor_plan(u)] += v - mean
    k = len(g)
    se = math.sqrt(k / (k - 1) * sum(v * v for v in g.values())) / n
    return {"n": n, "floor_plans": k, "diff": round(mean, 4), "se": round(se, 4),
            "ci": [round(mean - z * se, 4), round(mean + z * se, 4)]}


def sign(ci: list) -> str:
    return "positive" if ci[0] > 0 else "negative" if ci[1] < 0 else "inconclusive"


def reading_357(ci: list) -> str:
    lo, hi = ci
    inside = -SESOI < lo and hi < SESOI
    if lo > 0 or hi < 0:
        return ("positive" if lo > 0 else "negative") + (", small" if inside else "")
    return "equivalent" if inside else "inconclusive"


OUTCOMES = {("positive", "positive"): "the list closes more than half of the gap: mainly places",
            ("positive", "inconclusive"): "places help; how much of the gap they close stays open",
            ("positive", "negative"): ("places help, but close less than half; "
                                       "the walkthroughs give more than the place"),
            ("inconclusive", "negative"): "no sign that places help; an effect below about 0.09 is not excluded",
            ("inconclusive", "inconclusive"): "the study cannot tell",
            ("inconclusive", "positive"): "the study cannot tell"}


def outcome(t1: str, t2: str) -> str:
    return "the list hurts against the bare rule" if t1 == "negative" else OUTCOMES[(t1, t2)]


def walkthrough_right(recs: list, states: dict) -> dict:
    """(unit, seed) -> whether a P of a shown walkthrough (from the `retrieved_task` record) holds the target type."""
    bank = {b["task"]: b for b in P.load_bank()}
    out = {}
    for r in recs:
        if r["arm"] == "retrieved_task":
            st = states[r["unit"].split("~", 1)[1]]
            ps = [p for t in r["memory_sources"] for p, _ in S.places(bank[t])]
            out[(r["unit"], int(r["seed"]))] = any(S.holds_target(st, S.rtype(p)) for p in ps)
    return out


def summarize(main_recs: list, base_recs: list, t_star: int = 20) -> dict:
    main_recs = [r for r in main_recs if "error" not in r and int(r["seed"]) in SEEDS]
    base_recs = [r for r in base_recs if "error" not in r and int(r["seed"]) in SEEDS]
    for name, recs in (("records", main_recs), ("base records", base_recs)):
        keys = [(r["unit"], r["arm"], int(r["seed"])) for r in recs]
        if len(set(keys)) != len(keys):
            raise ValueError(f"{name}: more than one record per (game, arm, seed)")
    win = {T: collections.defaultdict(dict) for T in (t_star, 50)}
    for src, recs in (("main", main_recs), ("base", base_recs)):
        for r in recs:
            if (src == "main") != (r["arm"] in NEW):
                continue                     # type_rule of the main batch is the drift check only
            ws = r["metrics"]["won_step"]
            for T in win:
                win[T][r["arm"]][(r["unit"], int(r["seed"]))] = ws is not None and ws <= T
    test_arms = ("type_rule", "retrieved_task", "placebo") + NEW
    units = sorted({u for a in test_arms for u, _ in win[t_star][a]})
    games = [u for u in units if all((u, s) in win[t_star][a] for a in test_arms for s in SEEDS)]
    score = {T: {a: {u: sum(win[T][a][(u, s)] for s in SEEDS) / len(SEEDS) for u in games} for a in test_arms}
             for T in win}
    out = {"t_star": t_star, "seeds": list(SEEDS), "games_complete": len(games), "games_seen": len(units),
           "solved": {a: round(sum(score[t_star][a].values()) / max(1, len(games)), 4) for a in test_arms},
           "tests": {}, "descriptive": {}, "splits": {}, "drift": {}, "format": {}}
    if not games:
        return out
    readings = []
    for i, (name, w) in enumerate(TESTS):
        c = combo(score[t_star], w, games, Z3)
        c["reading"] = sign(c["ci"]) if i < 2 else reading_357(c["ci"])
        c50 = combo(score[50], w, games, Z3)
        c["at_50"] = {"diff": c50["diff"], "ci": c50["ci"]}
        readings.append(sign(c["ci"]))
        out["tests"][name] = c
    out["outcome"] = outcome(readings[0], readings[1])
    for x, y in DESCRIPTIVE:
        out["descriptive"][f"{x} - {y}"] = combo(score[t_star], {x: 1.0, y: -1.0}, games, Z)
    # splits: list right or wrong (no seed), and list right x walkthrough right (per seed)
    states = json.load(open(INITIAL_STATES, encoding="utf-8"))
    list_right = {u for u in games
                  if set(P.places(lists(), states[u.split("~", 1)[1]]["target"]))
                  & set(states[u.split("~", 1)[1]]["holding"])}
    for label, gs in (("list right", [u for u in games if u in list_right]),
                      ("list wrong", [u for u in games if u not in list_right])):
        if len(gs) > 1:
            out["splits"][label] = {name: combo(score[t_star], w, gs, Z) for name, w in TESTS}
    wr = walkthrough_right(base_recs, states)
    for s in SEEDS:
        one = {a: {u: float(win[t_star][a][(u, s)]) for u in games} for a in ("rule_places", "retrieved_task")}
        for label, keep in (("list right, walkthrough wrong", lambda u: u in list_right and not wr[(u, s)]),
                            ("list wrong, walkthrough right", lambda u: u not in list_right and wr[(u, s)])):
            gs = [u for u in games if keep(u)]
            if len(gs) > 1:
                out["splits"][f"seed {s}: rule_places - retrieved_task, {label}"] = combo(
                    one, {"rule_places": 1.0, "retrieved_task": -1.0}, gs, Z)
    # drift: type_rule of the #404 batch against the #403 type_rule on the same games and seeds
    mine = {(r["unit"], int(r["seed"])): r["metrics"]["won_step"] is not None and r["metrics"]["won_step"] <= t_star
            for r in main_recs if r["arm"] == "type_rule"}
    pairs = [k for k in sorted(mine) if k in win[t_star]["type_rule"]]
    if pairs:
        a = [int(mine[k]) for k in pairs]
        b = [int(win[t_star]["type_rule"][k]) for k in pairs]
        flipped = [k for k, x, y in zip(pairs, a, b) if x != y]
        out["drift"] = {"episodes": len(pairs), "games": len({u for u, _ in pairs}),
                        "this_batch": round(sum(a) / len(a), 4), "base_batch": round(sum(b) / len(b), 4),
                        "diff": round((sum(a) - sum(b)) / len(a), 4),
                        "changed_games": len({u for u, _ in flipped}),    # a game counts once, whatever seed changed
                        "changed_game_seed_pairs": len(flipped)}
    steps, trunc, untag = collections.Counter(), collections.Counter(), collections.Counter()
    longest = collections.defaultdict(float)
    for src, recs in (("main", main_recs), ("base", base_recs)):
        for r in recs:
            if (src == "main") != (r["arm"] in NEW):
                continue
            m = r["metrics"]
            steps[r["arm"]] += m["steps"]
            trunc[r["arm"]] += m["truncated"]
            untag[r["arm"]] += m["untagged_not_truncated"]
            longest[r["arm"]] = max(longest[r["arm"]], abs(m.get("block_length_diff") or 0))
    out["format"] = {a: {"truncated_per_step": round(trunc[a] / steps[a], 4),
                         "untagged_not_truncated_per_step": round(untag[a] / steps[a], 4),
                         "block_length_diff_max_abs": round(longest[a], 4)} for a in steps}
    return out


def cmd_summary(a) -> int:
    def read(paths):
        recs = []
        for path in paths:
            recs += [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
        return recs
    print(json.dumps(summarize(read(a.records), read(a.base_records), a.t_star), indent=1))
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="#404 rule plus typical places on a local vLLM model")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("batch")
    s.add_argument("--out", required=True)
    s.set_defaults(f=cmd_batch)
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
    s.add_argument("--records", nargs="+", required=True, help="records of this runner (#404 batch)")
    s.add_argument("--base-records", nargs="+", required=True, help="#403 records of the same model, seeds 1 and 2")
    s.add_argument("--t-star", type=int, default=20)
    s.set_defaults(f=cmd_summary)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
