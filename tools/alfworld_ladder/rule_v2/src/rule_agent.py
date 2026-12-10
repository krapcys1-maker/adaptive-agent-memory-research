"""Local-model runner for the six arms of the lab program ALFWORLD-API-HAIKU-RULE-V2 ("rule, demonstration or own
experience"), on a vLLM server you run yourself.

The lab measured these arms with Claude Haiku 5.5 through the API (`data/lab/autolab-alfworld-api-haiku-rule-v2/`).
This runner lets anyone repeat the design with an open model on their own GPU. It imports the public V6 runner
(`../../v6/src/agent.py`, unchanged) for the bank, the retrieval rule, the placebo, the padding, the parser and the
model calls, and adds only what RULE-V2 added:

- `type_rule`: the frozen procedure of the goal's task type (`../rule/type_rules.json`, derived mechanically from the
  V6 expert bank by `rule_derive.py`), padded with the V6 filler to the token length of the `retrieved_task` block of
  the same game and seed;
- `type_rule_bare`: the same rule text without filler;
- `retrieved_self`: two of YOUR model's own successful episodes (a self bank built by stage 1 below), chosen by the
  same retrieval rule as `retrieved_task`, trimmed (no-op steps first) and padded to the same length;
- the HARD prompt of the Haiku programs: no admissible-action list (a command grammar instead) and an action-only
  instruction (`--prompt hard`, the default), or the V6 prompt with the action list and step-by-step reasoning
  (`--prompt v6`) for models that cannot play without the list;
- `solved` = won within T* steps (`--t-star`, default 20, as in RULE-V2), with `won_step` recorded, so any other
  step limit up to `--max-steps` can be computed afterwards.

Subcommands (see ../README.md for the full procedure):

    python rule_agent.py check-rules
    python rule_agent.py batch --out batch.jsonl [--arms none,placebo,...] [--block 3]
    python rule_agent.py batch --self-build --out build_batch.jsonl [--block 2]
    python rule_agent.py run --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
    python rule_agent.py self-bank --records build_records.jsonl --out self_bank.jsonl
    python rule_agent.py run --batch batch.jsonl --out records.jsonl --self-bank self_bank.jsonl ...
    python rule_agent.py summary --records records.jsonl [--card-dir data/contrib/<cell-id>]
"""
from __future__ import annotations

import argparse
import hashlib
import importlib.util
import json
import math
import os
import subprocess
import sys
import time
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
RULE_V2 = os.path.dirname(HERE)
LADDER = os.path.dirname(RULE_V2)
V6_AGENT = os.path.join(LADDER, "v6", "src", "agent.py")
V6_BANK = os.path.join(LADDER, "v6", "data", "bank.jsonl")
UNITS_FILE = os.path.join(RULE_V2, "data", "units.json")
RULES_FILE = os.path.join(RULE_V2, "rule", "type_rules.json")
RULES_SHA256 = "e7961f036b30a2fca6f515db0d2b4c2d0f2eef3940e034536d7a2365dac5a8f2"
UNITS_SHA256 = "ef16c88986382f51988eb974de31910f03ea95b3bc603ac18d40a385fdded3d6"

_spec = importlib.util.spec_from_file_location("ladder_v6_agent", V6_AGENT)
A = importlib.util.module_from_spec(_spec)
_dwb, sys.dont_write_bytecode = sys.dont_write_bytecode, True   # no __pycache__ in ../v6: that folder is pinned file by file
_spec.loader.exec_module(A)
sys.dont_write_bytecode = _dwb
sys.path.insert(0, HERE)
import rule_derive  # noqa: E402  (byte-identical copy of the lab's derivation)

ARMS = ("none", "placebo", "retrieved_task", "retrieved_self", "type_rule", "type_rule_bare")
SELF_BUILD = "self-build"
PROMPTS = ("hard", "v6")
MAIN_BLOCK, BUILD_BLOCK = 20, 50
NOOP = "Nothing happens."

# --- prompts -------------------------------------------------------------------------------------------------------
# HARD mode of the Haiku programs, built from the V6 strings: the admissible-action line becomes a command grammar,
# and the trailing instruction (reasoning in <think> tags + format reminder) becomes a one-line action-only request.
ADMISSIBLE_LINE = "Your admissible actions of the current situation are: [{admissible_actions}]."
GRAMMAR = ("Valid commands have these forms: go to [receptacle]; open [receptacle]; close [receptacle]; "
           "take [object] from [receptacle]; move [object] to [receptacle]; use [object]; "
           "heat [object] with [receptacle]; cool [object] with [receptacle]; clean [object] with [receptacle]; "
           "slice [object] with [object]; examine [something]; inventory; look. "
           "Use the exact object and receptacle names with their numbers, e.g. 'take apple 1 from countertop 2'.")
ACTION_ONLY = ("\nChoose one valid action for this step. Reply with exactly that action between "
               "<action> and </action> tags.\n")
HARD_TEMPLATE_NO_HIS = A.TEMPLATE_NO_HIS.replace(ADMISSIBLE_LINE, GRAMMAR)
HARD_TEMPLATE = A.TEMPLATE.replace(ADMISSIBLE_LINE, GRAMMAR)
MEMORY_HEADER = A.MEMORY_WRAPPER[: -len(A.ACTION_INSTR)]
if HARD_TEMPLATE == A.TEMPLATE or HARD_TEMPLATE_NO_HIS == A.TEMPLATE_NO_HIS or \
        not A.MEMORY_WRAPPER.endswith(A.ACTION_INSTR):
    raise RuntimeError("the V6 prompt strings changed; the HARD prompt cannot be built")


def suffix(block, mode: str) -> str:
    """The text after the step prompt: memory header + block (if any) + the closing instruction of the mode."""
    if mode == "hard":
        return ACTION_ONLY if block is None else MEMORY_HEADER.format(retrieved_exp=block) + ACTION_ONLY
    s = A.ACTION_INSTR if block is None else A.MEMORY_WRAPPER.format(retrieved_exp=block)
    return s + (A.FORMAT_REMINDER if A.CFG["format_reminder"] else "")


def base_prompt(step: int, goal: str, hist: list, cur: str, admissible: list, mode: str) -> str:
    """The step prompt of the V6 game loop; in HARD mode without the action list."""
    t0, t = (HARD_TEMPLATE_NO_HIS, HARD_TEMPLATE) if mode == "hard" else (A.TEMPLATE_NO_HIS, A.TEMPLATE)
    adm = "" if mode == "hard" else "\n ".join(f"'{s}'" for s in admissible if s != "help")
    if step == 0:
        return t0.format(current_observation=cur, admissible_actions=adm)
    recent = hist[-A.CFG["history_length"]:]
    start = len(hist) - len(recent)
    ah = "\n".join(f"[Observation {start + j + 1}: '{o}', Action {start + j + 1}: '{a}']"
                   for j, (o, a) in enumerate(recent))
    return t.format(task_description=goal, step_count=len(hist), history_length=len(recent), action_history=ah,
                    current_step=len(hist) + 1, current_observation=cur, admissible_actions=adm)


# --- arms ----------------------------------------------------------------------------------------------------------
STATE: dict = {"rules": None, "self": None, "self_by_task": None}


def sha256(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def load_rules(path: str = RULES_FILE) -> dict:
    if sha256(path) != RULES_SHA256:
        raise ValueError(f"{path} differs from the frozen type rules (sha256 {RULES_SHA256[:12]})")
    doc = json.load(open(path, encoding="utf-8"))
    if rule_derive.problems(doc):
        raise ValueError("type rules fail their checks")
    STATE["rules"] = doc["types"]
    return doc["types"]


def load_self_bank(path: str) -> list:
    bank = [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    if len(bank) < A.CFG["k"]:
        raise ValueError(f"the self bank needs at least {A.CFG['k']} episodes")
    bank_tasks = {json.loads(x)["task"] for x in open(V6_BANK, encoding="utf-8") if x.strip()}
    for b in bank:
        if b["task"] not in bank_tasks:
            raise ValueError(f"self-bank episode on a game outside the V6 bank games: {b['task']}")
        b["goal"] = A.goal_of(b["initial_observation"])
    STATE["self"], STATE["self_by_task"] = bank, {b["task"]: b for b in bank}
    return bank


def _ref_block(task: str, goal: str, seed: int) -> str:
    """The retrieved_task block of the same (game, seed): the length target of every padded arm."""
    A.BLOCK_INFO.clear()
    block, _ = A.choose_memory(task, goal, "retrieved_task", seed, A.BANK)
    A.BLOCK_INFO.clear()
    return block


def rule_block(task: str, goal: str, seed: int, padded: bool) -> tuple:
    types = STATE["rules"]
    if types is None:
        raise RuntimeError("type rules not loaded")
    ttype = rule_derive.classify(goal, types)
    if ttype is None:
        raise RuntimeError(f"goal {goal!r} matches no single task-type wording")
    item = types[ttype]["text"]
    ref = _ref_block(task, goal, seed)
    items = A.padded_items([item], A.count_tokens(ref)) if padded else [item]
    m = {"rule_type": ttype, "rule_type_matches_task": int(ttype == A.ttype_of(task)),
         "rule_filler_items": len(items) - 1, "rule_tokens": A.count_tokens(item),
         "content_tokens": A.count_tokens(A.wrap([item]))}
    return A.wrap(items), ref, m


def _noop(step: dict) -> bool:
    return " ".join(step["observation"].split()) == NOOP


def render_kept(entry: dict, kept) -> str:
    """V6 `render` of the kept steps (original numbering). A kept step right after dropped no-op steps shows the
    observation from before those no-ops. With every step kept this is exactly V6 `render`."""
    def cut(o):
        return " ".join(o.split())[: A.CFG["obs_chars_in_memory"]]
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


def fit_items(picks: list, target: int) -> tuple:
    """While the two items are longer than the target block, drop the earliest kept no-op step of the longer item
    among those that still have one, else the earliest kept step of the longer item; the winning step stays."""
    kept = [list(range(len(p["steps"]))) for p in picks]
    items = [render_kept(p, k) for p, k in zip(picks, kept)]
    sizes = [A.count_tokens(x) for x in items]
    while A.count_tokens(A.wrap(items)) > target:
        noop = {i: [j for j in kept[i][:-1] if _noop(p["steps"][j])] for i, p in enumerate(picks)}
        cand = [i for i in noop if noop[i]] or [i for i in range(len(picks)) if len(kept[i]) > 1]
        if not cand:
            break
        i = max(cand, key=lambda x: (sizes[x], -x))
        kept[i].remove(noop[i][0] if noop[i] else kept[i][0])
        items[i] = render_kept(picks[i], kept[i])
        sizes[i] = A.count_tokens(items[i])
    return items, kept


def self_block(task: str, goal: str, seed: int) -> tuple:
    if STATE["self"] is None:
        raise RuntimeError("retrieved_self needs --self-bank")
    ref = _ref_block(task, goal, seed)
    _, picks = A.choose_memory(task, goal, "retrieved_task", seed, STATE["self"])
    A.BLOCK_INFO.clear()
    entries = [STATE["self_by_task"][t] for t in picks]
    target = A.count_tokens(ref)
    contents, kept = fit_items(entries, target)
    padded = A.padded_items(contents, target)
    m = {"self_steps_total": sum(len(p["steps"]) for p in entries),
         "self_steps_shown": sum(len(k) for k in kept),
         "self_items_cut": sum(1 for p, k in zip(entries, kept) if len(k) < len(p["steps"])),
         "self_noop_dropped": sum(1 for p, k in zip(entries, kept) for j, s in enumerate(p["steps"])
                                  if j not in k and _noop(s)),
         "self_filler_items": len(padded) - len(contents), "content_tokens": A.count_tokens(A.wrap(contents))}
    return A.wrap(padded), list(picks), ref, m


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """{block, sources, suffix, memory_tokens, metrics} of one episode (chosen once, shown at every step)."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not one of {ARMS}")
    m = {"matched_block_tokens": None, "block_length_diff": None, "content_tokens": None}
    ref = None
    if arm == "none":
        block, sources = None, []
    elif arm in ("placebo", "retrieved_task"):
        A.BLOCK_INFO.clear()
        block, sources = A.choose_memory(task, goal, arm, seed, A.BANK)
        ref = A.BLOCK_INFO.get("target_block")
        A.BLOCK_INFO.clear()
        m["content_tokens"] = 0 if arm == "placebo" else A.count_tokens(block)
    elif arm == "retrieved_self":
        block, sources, ref, sm = self_block(task, goal, seed)
        m.update(sm)
    else:
        block, ref, rm = rule_block(task, goal, seed, padded=arm == "type_rule")
        sources = []
        m.update(rm)
    sfx = suffix(block, mode)
    mem = 0 if block is None else A.count_tokens(sfx)
    if ref is not None:
        m["matched_block_tokens"] = A.count_tokens(suffix(ref, mode))
        if arm != "type_rule_bare":          # the bare rule claims no length match
            m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
    return {"block": block, "sources": sources, "suffix": sfx, "memory_tokens": mem, "metrics": m}


# --- episodes ------------------------------------------------------------------------------------------------------
CFG = {"mode": "hard", "t_star": 20, "max_steps": 50}


def episode(job: dict) -> dict:
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    t0 = time.time()
    task, arm, seed = job["task"], job["arm"], int(job["seed"])
    build = job.get("stage") == SELF_BUILD
    mode, t_star, max_steps = CFG["mode"], CFG["t_star"], CFG["max_steps"]
    env = None
    try:
        game = os.path.join(A.DATA_ROOT, *task.split("/"), "game.tw-pddl")
        infos = textworld.EnvInfos(won=True, admissible_commands=True)
        env_id = textworld.gym.register_game(game, infos, max_episode_steps=max_steps,
                                             wrappers=[AlfredDemangler(), AlfredInfos])
        env = textworld.gym.make(env_id)
        obs, info = env.reset()
        tail = obs.split("\n\n", 1)[-1]
        cur = tail if "Your task is to" in tail else obs
        goal = A.goal_of(obs)
        if not goal:
            raise RuntimeError("no goal line in the first observation")
        sel = select(task, goal, arm, seed, mode)
        hist, steps_log, all_adm = [], [], True
        tokens = invalid = no_tag = empty_retries = truncated = untagged_nt = 0
        won, won_step, bad_samples, first_prompt = False, None, [], None
        limit = float(os.environ.get("LADDER_EPISODE_TIMEOUT", "5400"))
        for step in range(max_steps):
            if time.time() - t0 > limit:
                raise TimeoutError(f"episode over {limit:.0f} s at step {step}")
            p = base_prompt(step, goal, hist, cur, info["admissible_commands"], mode) + sel["suffix"]
            if first_prompt is None:
                first_prompt = hashlib.sha256(p.encode()).hexdigest()
            text, used, n_empty, finish = A.chat(p, A._h(job["unit"], arm, seed, step) % (2 ** 31))
            tokens += used
            empty_retries += n_empty
            c = A.classify_answer(text, finish)
            truncated += c["truncated"]
            untagged_nt += c["untagged_not_truncated"]
            action, ok = A.parse_action(text, info["admissible_commands"])
            invalid += (not ok)
            all_adm = all_adm and ok
            if not ok:
                no_tag += ("<action>" not in text)
                if len(bad_samples) < 3:
                    bad_samples.append(text[-160:])
            hist.append((cur, action))
            cur, _r, done, info = env.step(action)
            steps_log.append({"action": action, "observation": cur})
            if info["won"] and not won:
                won, won_step = True, len(hist)
            if done:
                break
        rec = {"unit": job["unit"], "arm": arm, "seed": seed, "solved": bool(won and won_step <= t_star),
               "memory_sources": sel["sources"], "actions": [a for _, a in hist],
               "metrics": {"won": won, "won_step": won_step, "t_star": t_star, "memory_tokens": sel["memory_tokens"],
                           "tokens": tokens, "steps": len(hist), "invalid_actions": invalid,
                           "invalid_no_action_tag": no_tag, "truncated": truncated,
                           "untagged_not_truncated": untagged_nt, **A.similarity_metrics(goal, sel["sources"], A.BANK),
                           **sel["metrics"], "invalid_samples": bad_samples, "empty_retries": empty_retries,
                           "prompt_sha256_step0": first_prompt, "seconds": round(time.time() - t0, 1),
                           "prompt": mode, "temperature": A.CFG["temperature"], "max_tokens": A.CFG["max_tokens"],
                           "min_tokens": A.CFG["min_tokens"], "max_steps": max_steps,
                           "history_length": A.CFG["history_length"], "model": A.CFG["model"],
                           "stage": SELF_BUILD if build else "rule-v2"},
               "evidence": (f"goal: {goal} | won: {won} at {won_step} | last: " +
                            " ; ".join(f"{a} -> {' '.join(o.split())[:60]}" for o, a in
                                       list(zip([h[0] for h in hist[1:]] + [cur], [h[1] for h in hist]))[-4:]))[:500]}
        if build and won:
            rec["trajectory"] = {"initial_observation": obs, "steps": steps_log[:won_step], "all_admissible": all_adm}
        return rec
    except Exception as e:  # noqa: BLE001  a missing result is re-run; never a fake 'solved'
        return {"unit": job["unit"], "arm": arm, "seed": seed, "error": repr(e)[:300]}
    finally:
        if env is not None:
            env.close()


def init_worker(data_root: str, self_bank, mode: str, t_star: int, max_steps: int) -> None:
    A.init(data_root, V6_BANK, None)
    load_rules()
    if self_bank:
        load_self_bank(self_bank)
    CFG.update(mode=mode, t_star=t_star, max_steps=max_steps)


# --- jobs ----------------------------------------------------------------------------------------------------------
def units() -> list:
    if sha256(UNITS_FILE) != UNITS_SHA256:
        raise ValueError(f"{UNITS_FILE} differs from its pinned sha256")
    return json.load(open(UNITS_FILE, encoding="utf-8"))


def build_tasks() -> list:
    return [json.loads(x)["task"] for x in open(V6_BANK, encoding="utf-8") if x.strip()]


def check_jobs(jobs: list, self_bank) -> None:
    main, build = set(units()), set(build_tasks())
    seen = set()
    for j in jobs:
        key = (j["unit"], j["arm"], int(j["seed"]))
        if key in seen:
            raise ValueError(f"duplicate job {key}")
        seen.add(key)
        if j["task"].split("/")[0] != "train":
            raise ValueError(f"refusing a game outside the train split: {j['task']}")
        if j.get("stage") == SELF_BUILD:
            if j["arm"] != "none" or j["task"] not in build:
                raise ValueError(f"self-build jobs run arm none on the V6 bank games only: {j}")
        elif j["arm"] not in ARMS or j["task"] not in main:
            raise ValueError(f"main jobs run the RULE-V2 arms on the 300 RULE-V2 games only: {j}")
        elif j["arm"] == "retrieved_self" and not self_bank:
            raise ValueError("retrieved_self jobs need --self-bank")


def cmd_batch(a) -> int:
    if a.self_build:
        tasks, size, arms, extra = build_tasks(), BUILD_BLOCK, ["none"], {"stage": SELF_BUILD}
    else:
        tasks, size, extra = units(), MAIN_BLOCK, {}
        arms = [x.strip() for x in a.arms.split(",") if x.strip()]
        bad = [x for x in arms if x not in ARMS]
        if bad:
            sys.exit(f"unknown arms {bad}; choose from {ARMS}")
    if a.block is not None:
        n_blocks = math.ceil(len(tasks) / size)
        if not 1 <= a.block <= n_blocks:
            sys.exit(f"--block must be 1..{n_blocks}")
        tasks = tasks[(a.block - 1) * size: a.block * size]
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for t in tasks:
            for arm in arms:
                f.write(json.dumps({"unit": f"rv2~{t}", "task": t, "arm": arm, "seed": a.seed, **extra}) + "\n")
    print(f"{len(tasks)} games x {len(arms)} arms -> {a.out}")
    return 0


def cmd_run(a) -> int:
    jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
    try:
        check_jobs(jobs, a.self_bank)
        load_rules()
        if a.self_bank:
            load_self_bank(a.self_bank)
    except (ValueError, KeyError) as e:
        sys.exit(f"config error: {e}")
    done = set()
    want = {"prompt": a.prompt, "max_steps": a.max_steps, "model": A.CFG["model"]}
    if os.path.exists(a.out):
        for x in open(a.out, encoding="utf-8"):
            try:
                r = json.loads(x)
            except ValueError:
                continue
            got = {k: r["metrics"].get(k) for k in want}
            if got != want:
                sys.exit(f"{a.out} holds a record made with other settings ({got}, now {want}); use a new file")
            done.add((r["unit"], r["arm"], int(r["seed"])))
    todo = [j for j in jobs if (j["unit"], j["arm"], int(j["seed"])) not in done]
    print(f"{len(jobs)} jobs, {len(jobs) - len(todo)} already in {a.out}, running {len(todo)}", flush=True)
    with Pool(a.parallel, initializer=init_worker,
              initargs=(a.data_root, a.self_bank, a.prompt, a.t_star, a.max_steps)) as p, \
            open(a.out, "a", encoding="utf-8", newline="\n") as f:
        for r in p.imap_unordered(episode, todo):
            if "error" in r:
                print("episode error", json.dumps(r), file=sys.stderr, flush=True)
                continue
            f.write(json.dumps(r) + "\n")
            f.flush()
            os.fsync(f.fileno())
    return 0


def cmd_self_bank(a) -> int:
    """Self bank = the won stage-1 episodes, as V6 bank entries, in V6 bank order."""
    recs = [json.loads(x) for x in open(a.records, encoding="utf-8") if x.strip()]
    recs = [r for r in recs if r.get("metrics", {}).get("stage") == SELF_BUILD]
    by_task = {}
    for r in recs:
        t = r["unit"].split("~", 1)[1]
        if t in by_task:
            sys.exit(f"two stage-1 records for {t}")
        by_task[t] = r
    out, types = [], {}
    for t in build_tasks():
        r = by_task.get(t)
        if r is None or not r["metrics"]["won"] or "trajectory" not in r:
            continue
        tr = r["trajectory"]
        fam = t.split("/")[1]
        out.append({"task": t, "family": fam, "type": fam.split("-")[0], "initial_observation": tr["initial_observation"],
                    "steps": tr["steps"], "won": True, "all_admissible": tr["all_admissible"]})
        types[fam.split("-")[0]] = types.get(fam.split("-")[0], 0) + 1
    if len(out) < A.CFG["k"]:
        sys.exit(f"only {len(out)} won episodes: the self bank needs at least {A.CFG['k']}")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for e in out:
            f.write(json.dumps(e) + "\n")
    won20 = sum(1 for r in by_task.values() if r["metrics"]["won"] and r["metrics"]["won_step"] <= 20)
    rep = {"stage1_records": len(by_task), "of_games": len(build_tasks()), "self_bank_episodes": len(out),
           "per_type": dict(sorted(types.items())), "won_within_20_share": round(won20 / max(1, len(by_task)), 4),
           "sha256": sha256(a.out)}
    print(json.dumps(rep, indent=1))
    if not 0.15 <= rep["won_within_20_share"] <= 0.85:
        print("note: the stage-1 win share within 20 steps is outside [0.15, 0.85] (the lab's ceiling band); "
              "say so in your submission")
    return 0


CONTRASTS = (("retrieved_task", "type_rule"), ("retrieved_task", "type_rule_bare"), ("type_rule_bare", "none"),
             ("type_rule", "none"), ("retrieved_self", "retrieved_task"), ("retrieved_task", "placebo"),
             ("retrieved_task", "none"), ("placebo", "none"))
LAB = {"none": 0.670, "placebo": 0.570, "retrieved_task": 0.793, "retrieved_self": 0.783, "type_rule": 0.637,
       "type_rule_bare": 0.670}


def paired(x: dict, y: dict) -> dict | None:
    common = sorted(set(x) & set(y))
    if not common:
        return None
    d = [int(x[u]) - int(y[u]) for u in common]
    n, mean = len(d), sum(d) / len(d)
    sd = math.sqrt(sum((v - mean) ** 2 for v in d) / (n - 1)) if n > 1 else 0.0
    h = 1.96 * sd / math.sqrt(n)
    return {"n": n, "diff": round(mean, 4), "ci95_wald": [round(mean - h, 4), round(mean + h, 4)],
            "gains": d.count(1), "losses": d.count(-1)}


def summarize(recs: list, t_star: int) -> dict:
    main = [r for r in recs if r.get("metrics", {}).get("stage") != SELF_BUILD and "error" not in r]
    if any(t_star > r["metrics"]["max_steps"] for r in main):
        raise ValueError(f"--t-star {t_star} is beyond the max_steps of some records")
    by_arm: dict = {}
    if len({(r["unit"], r["arm"], r["seed"]) for r in main}) != len(main) or len({r["seed"] for r in main}) > 1:
        raise ValueError("summary needs one record per (game, arm) and a single seed")
    for r in main:
        ws = r["metrics"].get("won_step")
        by_arm.setdefault(r["arm"], {})[r["unit"]] = {"t": bool(ws is not None and ws <= t_star), "m": r["metrics"]}
    arms = {}
    for arm, d in sorted(by_arm.items()):
        n = len(d)
        steps = sum(v["m"]["steps"] for v in d.values())
        diffs = [abs(v["m"]["block_length_diff"]) for v in d.values() if v["m"].get("block_length_diff") is not None]
        horizon = min(v["m"]["max_steps"] for v in d.values())     # a step limit beyond max_steps is unknown
        arms[arm] = {"n": n, "solved": round(sum(v["t"] for v in d.values()) / n, 4),
                     **{f"solved_{T}": round(sum(1 for v in d.values() if v["m"]["won_step"] is not None
                                                 and v["m"]["won_step"] <= T) / n, 4)
                        for T in (10, 20, 30, 40, 50) if T <= horizon},
                     "invalid_actions_per_step": round(sum(v["m"]["invalid_actions"] for v in d.values())
                                                       / max(1, steps), 4),
                     "truncated_per_step": round(sum(v["m"]["truncated"] for v in d.values()) / max(1, steps), 4),
                     "block_length_diff_max_abs": max(diffs) if diffs else None,
                     "haiku_solved_t20": LAB.get(arm)}
    con = {}
    for x, y in CONTRASTS:
        if x in by_arm and y in by_arm:
            con[f"{x} - {y}"] = paired({u: v["t"] for u, v in by_arm[x].items()},
                                       {u: v["t"] for u, v in by_arm[y].items()})
    return {"t_star": t_star, "arms": arms, "contrasts": con}


def server_info() -> dict:
    def get(path):
        try:
            import urllib.request
            with urllib.request.urlopen(A.CFG["base_url"] + path, timeout=10) as r:
                return json.load(r)
        except Exception:  # noqa: BLE001  the card records what it can reach
            return None
    gpu = None
    try:
        gpu = subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                             capture_output=True, text=True, timeout=20).stdout.strip() or None
    except (OSError, subprocess.SubprocessError):
        pass
    return {"vllm_version": (get("/version") or {}).get("version"), "served_models":
            [m.get("id") for m in (get("/v1/models") or {}).get("data", [])], "gpu": gpu}


def cmd_summary(a) -> int:
    recs = []
    for path in a.records:
        recs += [json.loads(x) for x in open(path, encoding="utf-8") if x.strip()]
    s = summarize(recs, a.t_star)
    print(json.dumps(s, indent=1))
    if a.card_dir:
        os.makedirs(a.card_dir, exist_ok=True)
        files = [V6_AGENT, V6_BANK, os.path.join(LADDER, "v6", "instrument", "placebo.txt"), RULES_FILE, UNITS_FILE,
                 os.path.join(HERE, "rule_agent.py"), os.path.join(HERE, "rule_derive.py")]
        models = sorted({r["metrics"].get("model") for r in recs if "metrics" in r})
        prompts = sorted({r["metrics"].get("prompt") for r in recs if "metrics" in r})
        card = {"program": "ALFWORLD-API-HAIKU-RULE-V2 (local-model replication)", "model": models,
                "prompt": prompts, "t_star": a.t_star,
                "settings": sorted({json.dumps({k: r["metrics"].get(k) for k in
                                                ("temperature", "max_tokens", "min_tokens", "max_steps")})
                                    for r in recs if "metrics" in r}),
                "instrument_sha256": {os.path.relpath(f, LADDER).replace(os.sep, "/"): sha256(f) for f in files},
                "records_sha256": {os.path.basename(p): sha256(p) for p in a.records},
                **server_info(), "written": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
        json.dump(card, open(os.path.join(a.card_dir, "card.json"), "w", encoding="utf-8", newline="\n"), indent=1)
        json.dump(s, open(os.path.join(a.card_dir, "summary.json"), "w", encoding="utf-8", newline="\n"), indent=1)
        print(f"card.json and summary.json written to {a.card_dir}")
    return 0


def cmd_check_rules(_a) -> int:
    """The frozen rules file: sha256, its checks, and a fresh derivation from the public V6 bank (byte for byte)."""
    v6_goals = os.path.join(LADDER, "v6", "data", "unit_goals.json")
    doc = rule_derive.build(bank_path=V6_BANK, goals_path=v6_goals)
    fresh = rule_derive.dumps(doc)
    stored = open(RULES_FILE, encoding="utf-8", newline="").read()
    ok = sha256(RULES_FILE) == RULES_SHA256 and fresh == stored and not rule_derive.problems(doc)
    print(rule_derive.table(doc))
    print(f"type_rules.json sha256 {sha256(RULES_FILE)}; fresh derivation identical: {fresh == stored}")
    return 0 if ok else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="RULE-V2 arms on a local vLLM model")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("check-rules")
    s.set_defaults(f=cmd_check_rules)
    s = sub.add_parser("batch")
    s.add_argument("--out", required=True)
    s.add_argument("--arms", default=",".join(ARMS))
    s.add_argument("--block", type=int, help=f"1-based block: {MAIN_BLOCK} games (main) or {BUILD_BLOCK} (self-build)")
    s.add_argument("--seed", type=int, default=0)
    s.add_argument("--self-build", action="store_true", help="stage 1: arm none on the 350 V6 bank games")
    s.set_defaults(f=cmd_batch)
    s = sub.add_parser("run")
    s.add_argument("--batch", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
    s.add_argument("--self-bank")
    s.add_argument("--prompt", choices=PROMPTS, default="hard")
    s.add_argument("--t-star", type=int, default=20)
    s.add_argument("--max-steps", type=int, default=50)
    s.add_argument("--parallel", type=int, default=16)
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("self-bank")
    s.add_argument("--records", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(f=cmd_self_bank)
    s = sub.add_parser("summary")
    s.add_argument("--records", nargs="+", required=True)
    s.add_argument("--t-star", type=int, default=20)
    s.add_argument("--card-dir")
    s.set_defaults(f=cmd_summary)
    a = ap.parse_args(argv)
    if getattr(a, "t_star", None) is not None and getattr(a, "max_steps", None) is not None \
            and not 1 <= a.t_star <= a.max_steps:
        ap.error("--t-star must be between 1 and --max-steps")
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
