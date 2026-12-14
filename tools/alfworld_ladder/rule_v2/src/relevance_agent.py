"""Runner for the relevance test: does a walkthrough from memory help because it is RELEVANT, or is any example enough?
Plan, predictions and decision table: ../RELEVANCE_PLAN.md.

Arms, all played in one interleaved run on the 300 RULE-V2 games:

- `placebo`, `retrieved_task`: as in RULE-V2, through `rule_agent.py` (unchanged);
- `random_same_type`: two random walkthroughs of the game's own task type (control by @Yusyer174, #373);
- `random_other_type`: two random walkthroughs of the five other task types: the whole-bank sampler of @Yusyer174
  (#332) on the bank without the game's own type (why: ../RELEVANCE_PLAN.md, "Change to the second control").
Optional, not in the plan's comparisons: `random_bank` (#332 on the whole bank), `type_rule_bare` and `none`.

Both samplers are called as they are in `../../agent.py`: 400 seeded candidate pairs, the 8 closest in characters
measured in tokens, the closest one shown. They get a bank without the tested game, its family and the two
walkthroughs `retrieved_task` shows for the game. The pairs are drawn once, before any episode, and stored in
`../data/relevance_blocks.csv`; `run` shows exactly those pairs and refuses a changed table.

What `run` does differently from `rule_agent.py run`, without editing any earlier file:

- an answer that is still empty after V6's four attempts, or a server that failed, ends the episode as an ERROR. V6
  goes on with an empty action when empty answers and failures are mixed, which can turn an outage into a loss (found
  by @2018cx, #241). An error is never written as a result; the job is played again;
- every answer with more than one complete <action> pair is counted (`multi_action_answers`); V6 silently takes the
  last pair (found by @2018cx, #240). `multi_action_conflicts` counts those whose pairs differ;
- every start of a job is logged, so an episode that was started again after an interruption can be recognised;
- a STOP file or `--max-hours` stops new episodes and lets the running ones finish, so long episodes are not cut off;
- an episode that ended in an error is played at most three times. A failure of the infrastructure (the server does
  not answer its health check, a worker process died) is logged apart and uses up none of the three;
- if many episodes fail in a row, or the server died, the run stops with exit code 3: restart the server, run again;
- `run` compares the live server with `card.json`: another vLLM version or other weights are refused.

    python relevance_agent.py blocks --tokenizer <model folder>/tokenizer.json     # rebuilds the table, CPU only
    python relevance_agent.py batch --out batch.jsonl
    python relevance_agent.py card --batch batch.jsonl --out card.json             # once, with the server running
    python relevance_agent.py run --batch batch.jsonl --card card.json --out records.jsonl \\
        --data-root $ALFWORLD_DATA/json_2.1.1                                      # the same command resumes
    python relevance_agent.py status --batch batch.jsonl --records records.jsonl   # progress and format, no results
    python relevance_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1   # CPU
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import importlib.util
import io
import json
import os
import queue
import random
import re
import sys
import time
import urllib.request
from multiprocessing import get_context

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str, path: str):
    """A private copy of a module, so that the hooks below cannot leak into another runner in the same process."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    spec.loader.exec_module(mod)
    sys.dont_write_bytecode = old
    return mod


R = _load("relevance_rule_agent", os.path.join(HERE, "rule_agent.py"))
A = R.A                                                                      # the V6 runner
B = _load("relevance_ladder_agent", os.path.join(R.LADDER, "agent.py"))      # the two random samplers
B.count_tokens = lambda text: A.count_tokens(text)                           # one token counter for both
S = _load("relevance_stale_blocks", os.path.join(HERE, "stale_blocks.py"))   # where a walkthrough found its object (#357)

RANDOM_ARMS = ("random_same_type", "random_other_type", "random_bank")
ARMS = ("placebo", "retrieved_task", "random_same_type", "random_other_type")
ALL_ARMS = ARMS + ("random_bank", "type_rule_bare", "none")
PROGRAM = "relevance-v1"
TABLE = os.path.join(R.RULE_V2, "data", "relevance_blocks.csv")
TABLE_SHA256 = "8b81ef1152022a5a33fb26cfb43d4084586fc37a7defcbcdf6edb2d64f54e79a"
TABLE_SEED = 0
# every file that decides what the agent sees; `run` refuses to start if one differs
PINS = {
    "v6/src/agent.py": "b223b34ba1f9d2957d9ab2dffca11e339d9dda2dddaf84e2ebf2572beb56b841",
    "v6/data/bank.jsonl": "e8bd0daf75f30847b8a839a0c45ccb72b0fa3d7e23b485fdc59c99743dfccef1",
    "v6/instrument/placebo.txt": "ac91b81d689a4994bf60ea660b7294d5606792ca1e6e46274243d09e2720b834",
    "rule_v2/data/units.json": R.UNITS_SHA256,
    "rule_v2/src/rule_agent.py": "159e86f9ddba74a771a8a0999556bacdf460d578203c5d5d975beeb4b2ad6b87",
    "rule_v2/src/rule_derive.py": "539c2b485885ed89063800023e139db287e5b93899200890028c4d866b303e5d",
    "rule_v2/src/stale_blocks.py": "dd610e907b20133daeac46cffda4bc193f96d9836c850fa44e415061243fd4ff",
    "rule_v2/data/stale_initial_states.json": "a5c799b1f83814ea3037e0c9a32a65a7a5dae951bb40f214507a67d85585be16",
    "rule_v2/rule/type_rules.json": R.RULES_SHA256,
    "agent.py": "b3523bc117c4c6ee8bcd072fda0812d0550e74c18b96246f7ae186c99166beae",
    "random_bank.py": "05a51936c3184d840ecb0a034944ed84a34f8e06ffe4dc30f70723f29139542d",
    "rule_v2/data/relevance_blocks.csv": TABLE_SHA256,
}
EPISODES_PER_WORKER = 20          # TextWorld keeps a 34.7 MB library copy per loaded game until the process exits
MAX_TRIES = 3                     # plays of a job that end in an error of the episode itself
LOGS = ("", ".started.jsonl", ".errors.jsonl")
_PAIR = re.compile(r"<action>(.*?)</action>", re.S)


# --- what is shown -------------------------------------------------------------------------------------------------
def family(task: str) -> str:
    return task.split("/")[1]


def parts(task: str) -> dict:
    """Task type, target object, destination and floor plan, read from the family name."""
    p = family(task).split("-")
    return {"type": p[0], "object": p[1].lower(), "destination": p[3].lower(), "floor_plan": p[4]}


_STATES: dict = {}


def exposure(task: str, sources: list, bank: list) -> dict:
    """What the shown walkthroughs have to do with this game, known before it is played.
    place_right: how many of them found their own object in a kind of place which holds the tested game's object at
    the start (the definition of `P_holds_target` in stale_pr_table.csv, here for any shown walkthrough);
    same_pair: how many have the game's object and destination; pair_in_bank: whether any bank walkthrough has both."""
    if not _STATES:
        _STATES.update(json.load(open(os.path.join(R.RULE_V2, "data", "stale_initial_states.json"), encoding="utf-8")))
    by_task = {b["task"]: b for b in bank}
    pair = S.target_and_dest(task)
    return {"place_right": sum(any(S.holds_target(_STATES[task], S.rtype(p)) for p, _ in S.places(by_task[s]))
                               for s in sources),
            "same_pair": sum(S.target_and_dest(s) == pair for s in sources),
            "pair_in_bank": int(any(S.target_and_dest(b["task"]) == pair for b in bank))}


def eligible(task: str, retrieved: list, arm: str, bank: list) -> list:
    """The bank a random arm may draw from: never the tested game, its family, or a walkthrough `retrieved_task`
    shows for this game; only other task types for `random_other_type`. (`random_same_type` filters by type itself.)"""
    return [b for b in bank if b["task"] != task and family(b["task"]) != family(task) and b["task"] not in retrieved
            and not (arm == "random_other_type" and b["type"] == A.ttype_of(task))]


def draw(task: str, goal: str, arm: str, seed: int, bank: list) -> tuple:
    """(sources, tokens, target tokens) of one random arm, drawn by the unchanged sampler of `../../agent.py`."""
    ref, retrieved = A.choose_memory(task, goal, "retrieved_task", seed, bank)
    A.BLOCK_INFO.clear()
    pool = eligible(task, retrieved, arm, bank)
    if arm == "random_same_type":
        _, sources = B.random_same_type_items(task, seed, pool, ref, retrieved)
        info, key = B.RANDOM_SAME_TYPE_INFO, "random_same_type"
    else:
        _, sources = B.random_bank_items(task, seed, pool, ref, retrieved)
        info, key = B.RANDOM_BANK_INFO, "random_bank"
    return sources, info[f"{key}_memory_tokens"], info[f"{key}_target_tokens"]


FIELDS = ("task", "arm", "source_1", "source_2", "tokens", "target_tokens", "length_diff", "same_type", "same_object",
          "same_destination", "same_floor_plan", "place_right", "same_pair", "pair_in_bank")


def table_rows(seed: int = TABLE_SEED) -> list:
    """One row per game and walkthrough arm: the pair shown, its length in tokens (in the memory wrapper) against the
    `retrieved_task` block, and what the two have in common with the game (see `exposure`)."""
    goals = json.load(open(os.path.join(R.LADDER, "v6", "data", "unit_goals.json"), encoding="utf-8"))
    rows = []
    for task in R.units():
        ref, retrieved = A.choose_memory(task, goals[task], "retrieved_task", seed, A.BANK)
        n = A.count_tokens(A.MEMORY_WRAPPER.format(retrieved_exp=ref))
        shown = {"retrieved_task": (retrieved, n, n)}
        shown.update({arm: draw(task, goals[task], arm, seed, A.BANK) for arm in RANDOM_ARMS})
        me = parts(task)
        for arm, (src, tokens, target) in shown.items():
            same = [sum(parts(s)[k] == me[k] for s in src) for k in ("type", "object", "destination", "floor_plan")]
            rows.append({**dict(zip(FIELDS, (task, arm, *src, tokens, target, f"{tokens / target - 1:.4f}", *same))),
                         **exposure(task, src, A.BANK)})
    return rows


def table_text(rows: list) -> str:
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=FIELDS, lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buf.getvalue()


_TABLE: dict = {}


def load_table(path: str = TABLE) -> dict:
    """(task, arm) -> row of the frozen table."""
    if path not in _TABLE:
        rows = list(csv.DictReader(open(path, encoding="utf-8", newline="")))
        _TABLE[path] = {(r["task"], r["arm"]): r for r in rows}
    return _TABLE[path]


_RULE_V2_SELECT = R.select


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """rule_agent.select plus the random arms. The shown pair must be the one in the frozen table."""
    if arm not in RANDOM_ARMS:
        sel = _RULE_V2_SELECT(task, goal, arm, seed, mode)
        if arm == "retrieved_task":
            row = load_table()[(task, arm)]
            if sel["sources"] != [row["source_1"], row["source_2"]]:
                raise RuntimeError(f"retrieved_task picks differ from the frozen table for {task}")
        sel["metrics"].update(exposure(task, sel["sources"], A.BANK))
        return sel
    if seed != TABLE_SEED:
        raise ValueError(f"the frozen table holds seed {TABLE_SEED} only")
    row = load_table()[(task, arm)]
    sources = [row["source_1"], row["source_2"]]
    ref = R._ref_block(task, goal, seed)
    by_task = {b["task"]: b for b in A.BANK}
    block = A.wrap([A.render(by_task[s]) for s in sources])
    sfx, ref_sfx = R.suffix(block, mode), R.suffix(ref, mode)
    mem, matched = A.count_tokens(sfx), A.count_tokens(ref_sfx)
    return {"block": block, "sources": sources, "suffix": sfx, "memory_tokens": mem,
            "metrics": {"matched_block_tokens": matched, "block_length_diff": round(mem / matched - 1, 4),
                        "content_tokens": A.count_tokens(block), **exposure(task, sources, A.BANK)}}


# --- answers: no silent losses, and a count of answers with several actions ------------------------------------------
STEP: dict = {"multi": 0, "conflict": 0, "samples": [], "answers": []}
_V6_CHAT = A.chat


def chat(prompt: str, seed: int) -> tuple:
    """V6 `chat`, but an answer that is still empty after its four attempts raises, whatever the mix of empty answers
    and server failures was; and answers with several <action> pairs are counted."""
    text, used, empty, finish = _V6_CHAT(prompt, seed)
    if not text.strip():
        raise A.ServerError(f"no answer after 4 attempts ({empty} empty, {4 - empty} failed)")
    pairs = [" ".join(x.split()).lower() for x in _PAIR.findall(text)]
    if len(pairs) > 1:
        STEP["multi"] += 1
        STEP["conflict"] += len(set(pairs)) > 1
        if len(STEP["samples"]) < 3:
            STEP["samples"].append([x[:60] for x in pairs[:4]])
    STEP["answers"].append(text)
    return text, used, empty, finish


R.select = select                 # rule_agent.episode looks both up at call time, in this private copy only
A.chat = chat


def server_alive() -> bool:
    """vLLM's health check: False when the server is gone or its engine died."""
    for wait in (10, 30):
        try:
            with urllib.request.urlopen(A.CFG["base_url"] + "/health", timeout=wait) as r:
                return r.status == 200
        except Exception:  # noqa: BLE001  any failure of the check counts as "not alive"
            continue
    return False


def episode(job: dict) -> dict:
    STEP.update(multi=0, conflict=0, samples=[], answers=[])
    rec = R.episode({k: job[k] for k in ("unit", "task", "arm", "seed")})
    if "error" not in rec:
        rec["metrics"].update(stage=PROGRAM, multi_action_answers=STEP["multi"], multi_action_conflicts=STEP["conflict"],
                              multi_action_samples=STEP["samples"], attempt=job["attempt"], runner=job["runner"])
        if job.get("answers_dir"):
            name = hashlib.sha256(f"{rec['unit']}|{rec['arm']}".encode()).hexdigest()[:16] + ".json"
            with open(os.path.join(job["answers_dir"], name), "w", encoding="utf-8") as f:
                json.dump({"unit": rec["unit"], "arm": rec["arm"], "answers": STEP["answers"]}, f)
    else:
        rec["kind"] = "episode" if server_alive() else "infrastructure"
    return rec


# --- jobs ----------------------------------------------------------------------------------------------------------
def key(x: dict) -> tuple:
    return x["unit"], x["arm"], int(x["seed"])


def jobs_for(tasks: list, arms: list, seed: int = TABLE_SEED) -> list:
    """All arms of a game next to each other; the games in a seeded random order (the file of games is sorted by task
    type, so a partial run in file order would hold only some types), the arms of each game in a seeded random order.
    The unit prefix `rel1~` gives every episode other sampling seeds than the earlier runs, so `placebo` and
    `retrieved_task` are a fresh sample."""
    rng = random.Random(A._h(PROGRAM, "order"))
    tasks = list(tasks)
    rng.shuffle(tasks)
    out = []
    for t in tasks:
        order = list(arms)
        rng.shuffle(order)
        out += [{"unit": f"rel1~{t}", "task": t, "arm": a, "seed": seed} for a in order]
    return out


def check_jobs(jobs: list) -> None:
    games = set(R.units())
    seen = set()
    for j in jobs:
        if key(j) in seen:
            raise ValueError(f"duplicate job {key(j)}")
        seen.add(key(j))
        if j["arm"] not in ALL_ARMS or j["task"] not in games or j["unit"] != f"rel1~{j['task']}":
            raise ValueError(f"jobs run {ALL_ARMS} on the 300 RULE-V2 games only: {j}")


def check_instrument() -> str:
    """Every pinned file, the settings, and the digest of this runner (recorded in each episode)."""
    for rel, want in PINS.items():
        got = R.sha256(os.path.join(R.LADDER, *rel.split("/")))
        if got != want:
            raise ValueError(f"{rel} differs from its pinned sha256 ({got[:12]}, expected {want[:12]})")
    if A.CFG["min_tokens"] != 8 or not A.CFG["format_reminder"]:
        raise ValueError("unset LADDER_MIN_TOKENS and LADDER_FORMAT_REMINDER: the plan fixes 8 and on")
    return R.sha256(os.path.join(HERE, "relevance_agent.py"))[:12]


def read_jsonl(path: str) -> list:
    """The complete lines of a file; a last line cut off by a crash is ignored (its job runs again)."""
    if not os.path.exists(path):
        return []
    out = []
    lines = open(path, encoding="utf-8").read().split("\n")
    for i, x in enumerate(lines):
        if not x.strip():
            continue
        try:
            out.append(json.loads(x))
        except ValueError:
            if i != len(lines) - 1:
                raise ValueError(f"{path}: line {i + 1} is not JSON")
    return out


def repair_tail(path: str) -> None:
    """Make the file end with a newline before anything is read or added. A last line that is a complete JSON object
    only lost its newline and is kept; anything else there was cut off by a crash and is removed."""
    if not os.path.exists(path):
        return
    with open(path, "rb+") as f:
        data = f.read()
        if not data or data.endswith(b"\n"):
            return
        start = data.rfind(b"\n") + 1
        try:
            whole = isinstance(json.loads(data[start:]), dict)
        except ValueError:
            whole = False
        if whole:
            f.write(b"\n")
        else:
            f.truncate(start)


def used_up(out: str) -> set:
    """Jobs that ended in an error of the episode itself three times. They are not played again."""
    n = collections.Counter(key(e) for e in read_jsonl(out + ".errors.jsonl") if e.get("kind") != "infrastructure")
    return {k for k, v in n.items() if v >= MAX_TRIES}


def run_jobs(submit, todo: list, out: str, parallel: int, should_stop=lambda: None, wait_s: float = 7200) -> tuple:
    """Keep `parallel` episodes in flight until the list is used up or a reason to stop appears; then let the running
    ones finish. `submit(job, callback)` starts one job. Returns (written, errors, reason); the reason is "server" if
    the infrastructure failed or many episodes failed in a row."""
    done: queue.Queue = queue.Queue()
    starts = collections.Counter(key(x) for x in read_jsonl(out + ".started.jsonl"))
    pending, busy, written, errors, streak, reason = list(reversed(todo)), 0, 0, 0, 0, None
    infra = 0
    with open(out, "a", encoding="utf-8", newline="\n") as f, \
            open(out + ".errors.jsonl", "a", encoding="utf-8", newline="\n") as fe, \
            open(out + ".started.jsonl", "a", encoding="utf-8", newline="\n") as fs:
        def put(dst, obj):
            dst.write(json.dumps(obj) + "\n")
            dst.flush()
            os.fsync(dst.fileno())

        while pending or busy:
            reason = reason or should_stop()
            while pending and busy < parallel and not reason:
                job = pending.pop()
                starts[key(job)] += 1
                job = {**job, "attempt": starts[key(job)]}
                put(fs, {**{k: job[k] for k in ("unit", "arm", "seed", "attempt")}, "utc": _now()})
                submit(job, done.put)
                busy += 1
            if not busy:
                break
            try:
                r = done.get(timeout=wait_s)
            except queue.Empty:
                return written, errors, "no episode finished for a long time (a worker died)"
            busy -= 1
            r["finished_utc"] = _now()
            if "error" in r:
                errors, streak = errors + 1, streak + 1
                infra += r.get("kind") == "infrastructure"
                put(fe, r)
                if streak >= parallel:
                    reason = reason or "server"
            else:
                written, streak = written + 1, 0
                put(f, r)
    return written, errors, reason or ("server" if infra else None)


def _now() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def settings(a) -> dict:
    return {"prompt": a.prompt, "max_steps": a.max_steps, "t_star": a.t_star, "model": A.CFG["model"],
            "temperature": A.CFG["temperature"], "max_tokens": A.CFG["max_tokens"], "min_tokens": A.CFG["min_tokens"]}


def served_weights() -> dict | None:
    """What the server loaded: for a local model folder the Hugging Face revision and the SHA-256 of each weight file,
    read from the files themselves; for any other name only the name."""
    try:
        with urllib.request.urlopen(A.CFG["base_url"] + "/v1/models", timeout=30) as r:
            root = json.load(r)["data"][0].get("root")
    except Exception:  # noqa: BLE001  no server: the caller refuses to go on
        return None
    out = {"root": root}
    if root and os.path.isdir(root):
        files = sorted(x for x in os.listdir(root) if x.endswith(".safetensors"))
        out["sha256"] = {x: _sha256_big(os.path.join(root, x)) for x in files}
        meta = [os.path.join(root, ".cache", "huggingface", "download", x + ".metadata") for x in files]
        out["revision"] = sorted({open(m, encoding="utf-8").readline().strip() for m in meta if os.path.exists(m)})
    return out


def _sha256_big(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(1 << 24):
            h.update(chunk)
    return h.hexdigest()


def make_card(a, runner: str) -> dict:
    return {"program": PROGRAM, "runner_sha256": R.sha256(os.path.join(HERE, "relevance_agent.py")), "runner": runner,
            "instrument_sha256": PINS, "settings": settings(a), "parallel": a.parallel,
            "batch_sha256": R.sha256(a.batch), **R.server_info(), "weights": served_weights(), "written": _now()}


def check_card(a, runner: str) -> None:
    """A resumed run must have the batch, settings, vLLM version and weights of the run that was started."""
    with open(a.card, encoding="utf-8") as f:
        card = json.load(f)
    now = make_card(a, runner)
    for k in ("runner", "settings", "batch_sha256", "vllm_version", "weights"):
        if not now[k] or card.get(k) != now[k]:
            raise ValueError(f"{k} differs from {a.card}: it has {card.get(k)}, now {now[k]}")


def cmd_run(a) -> int:
    """Exit code: 0 every job has a record; 3 the server died or many episodes failed in a row (restart the server, run
    again); 5 stopped on request; 6 some jobs have no record yet (run again); 7 the only jobs without a record failed
    three times, so the run is over."""
    try:
        runner = check_instrument()
        jobs = read_jsonl(a.batch)
        check_jobs(jobs)
        check_card(a, runner)
        for suffix in LOGS:
            repair_tail(a.out + suffix)
        want = {**settings(a), "runner": runner}
        have = set()
        for r in read_jsonl(a.out):
            got = {k: r["metrics"].get(k) for k in want}
            if got != want:
                raise ValueError(f"{a.out} holds a record made with other settings or code ({got}, now {want}); "
                                 "use a new file")
            have.add(key(r))
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"config error: {e}")
    given_up = used_up(a.out) - have
    todo = [j for j in jobs if key(j) not in have | given_up]
    if a.limit:
        todo = todo[: a.limit]
    print(f"{_now()} {len(jobs)} jobs, {len(have)} recorded, {len(given_up)} given up after {MAX_TRIES} tries, "
          f"running {len(todo)} with {a.parallel} in parallel", flush=True)
    if not todo:
        return 7 if given_up else 0
    if a.answers_dir:
        os.makedirs(a.answers_dir, exist_ok=True)
    stop_file, t0 = a.out + ".STOP", time.time()

    def should_stop():
        if os.path.exists(stop_file):
            return "STOP file"
        return "--max-hours" if a.max_hours and time.time() - t0 > a.max_hours * 3600 else None

    # fork: the workers inherit the hooks and the loaded modules (ALFWorld runs on Linux or WSL)
    with get_context("fork").Pool(a.parallel, initializer=R.init_worker, maxtasksperchild=EPISODES_PER_WORKER,
                                  initargs=(a.data_root, None, a.prompt, a.t_star, a.max_steps)) as p:
        def submit(job, callback):
            job = {**job, "runner": runner, "answers_dir": a.answers_dir}
            ident = {k: job[k] for k in ("unit", "arm", "seed")}
            p.apply_async(episode, (job,), callback=callback,
                          error_callback=lambda e: callback({**ident, "error": f"worker: {e!r}"[:300],
                                                                  "kind": "infrastructure"}))
        written, errors, reason = run_jobs(submit, todo, a.out, a.parallel, should_stop)
    print(f"{_now()} wrote {written}, errors {errors}, stopped by: {reason}", flush=True)
    if reason:
        return 5 if reason in ("STOP file", "--max-hours") else 3
    left = {key(j) for j in jobs} - {key(r) for r in read_jsonl(a.out)}
    return 0 if not left else 7 if left <= used_up(a.out) else 6


def cmd_batch(a) -> int:
    arms = [x.strip() for x in a.arms.split(",") if x.strip()]
    bad = [x for x in arms if x not in ALL_ARMS]
    if bad or len(set(arms)) != len(arms):
        sys.exit(f"choose different arms from {ALL_ARMS}")
    jobs = jobs_for(R.units(), arms)
    if a.games:
        jobs = jobs[: a.games * len(arms)]
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(j) + "\n" for j in jobs)
    print(f"{len(jobs) // len(arms)} games x {len(arms)} arms -> {a.out}")
    return 0


def cmd_blocks(a) -> int:
    if a.tokenizer:
        from tokenizers import Tokenizer
        tok = Tokenizer.from_file(a.tokenizer)
        A.count_tokens = lambda text: len(tok.encode(text).ids)
    A.init("unused", R.V6_BANK, None)
    rows = table_rows()
    with open(a.out, "w", encoding="utf-8", newline="") as f:
        f.write(table_text(rows))
    print(f"{len(rows)} rows -> {a.out}, sha256 {R.sha256(a.out)}")
    for arm in ("retrieved_task",) + RANDOM_ARMS:
        rs = [r for r in rows if r["arm"] == arm]
        off = sum(abs(float(r["length_diff"])) > 0.03 for r in rs)
        c = {k: dict(sorted(collections.Counter(r[k] for r in rs).items())) for k in FIELDS[7:]}
        print(f"{arm}: {off} blocks more than 3% off the target length; walkthroughs sharing ... with the game: {c}")
    return 0


def cmd_status(a) -> int:
    """Progress and process counters. No result is shown, on purpose: nobody looks at wins before the run is over."""
    jobs, recs = read_jsonl(a.batch), read_jsonl(a.records)
    starts, errs = read_jsonl(a.records + ".started.jsonl"), read_jsonl(a.records + ".errors.jsonl")
    have = {key(r) for r in recs}
    print(f"{len(have)}/{len(jobs)} records; {len(starts)} starts, {len(errs)} errors, "
          f"{len(starts) - len(recs) - len(errs)} starts without an end (running or interrupted); "
          f"{len(used_up(a.records) - have)} jobs given up after {MAX_TRIES} tries")
    for (kind, e), n in collections.Counter((x.get("kind"), x["error"][:60]) for x in errs).most_common(5):
        print(f"  {kind} error x{n}: {e}")
    for arm in ALL_ARMS:
        ms = [r["metrics"] for r in recs if r["arm"] == arm]
        if ms:
            n = max(1, sum(m["steps"] for m in ms))
            print(f"{arm}: {len(ms)} episodes; per step: " + ", ".join(
                f"{k} {sum(m[k] for m in ms) / n:.3f}" for k in ("untagged_not_truncated", "truncated",
                                                                 "multi_action_answers", "empty_retries")))
    return 0


def cmd_card(a) -> int:
    """The card of the run, written when it starts: instrument digests, settings, server, weights and GPU."""
    card = make_card(a, check_instrument())
    if not card["vllm_version"] or not card["weights"]:
        print("no card written: the vLLM server does not answer")
        return 1
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(card, f, indent=1)
    print(f"card -> {a.out}; vLLM {card['vllm_version']}, {card['gpu']}, weights {card['weights']}")
    return 0


# --- CPU replay ------------------------------------------------------------------------------------------------------
def replay_one(job: tuple) -> dict:
    """Play the recorded actions again: same win, winning step and length? And when was the target really picked up?"""
    root, r = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task = r["unit"].split("~", 1)[1]
    env_id = textworld.gym.register_game(os.path.join(root, *task.split("/"), "game.tw-pddl"),
                                         textworld.EnvInfos(won=True, admissible_commands=True),
                                         max_episode_steps=r["metrics"]["max_steps"],
                                         wrappers=[AlfredDemangler(), AlfredInfos])
    env = textworld.gym.make(env_id)
    won_step, pickup, n = None, None, 0
    try:
        env.reset()
        for act in r["actions"]:
            obs, _r, done, info = env.step(act)
            n += 1
            if pickup is None and re.search(rf"you pick up the {parts(task)['object']} \d+", obs.lower()):
                pickup = n
            if info["won"] and won_step is None:
                won_step = n
            if done:
                break
    finally:
        env.close()
    m = r["metrics"]
    return {"unit": r["unit"], "arm": r["arm"], "ok": won_step == m["won_step"] and n == m["steps"] == len(r["actions"]),
            "target_pickup_step": pickup}


def cmd_replay(a) -> int:
    recs = read_jsonl(a.records)
    with get_context("fork").Pool(a.workers, maxtasksperchild=EPISODES_PER_WORKER) as p:
        res = p.map(replay_one, [(a.data_root, r) for r in recs], chunksize=4)
    with open(a.records + ".replay.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(x) + "\n" for x in res)
    good = sum(x["ok"] for x in res)
    print(f"{good}/{len(res)} episodes reproduce won, won_step and steps")
    return 0 if good == len(res) else 1


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="relevance of walkthroughs: retrieved, random same type, random other type")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("blocks", help="draw every shown pair before the run")
    s.add_argument("--out", default=TABLE)
    s.add_argument("--tokenizer", help="the model's tokenizer.json (else the server's /tokenize is used)")
    s.set_defaults(f=cmd_blocks)
    s = sub.add_parser("batch")
    s.add_argument("--out", required=True)
    s.add_argument("--arms", default=",".join(ARMS))
    s.add_argument("--games", type=int, help="only the first N games of the random order (smoke test)")
    s.set_defaults(f=cmd_batch)
    for name, f in (("run", cmd_run), ("card", cmd_card)):
        s = sub.add_parser(name)
        s.add_argument("--batch", required=True)
        s.add_argument("--out", required=True)
        s.add_argument("--prompt", choices=R.PROMPTS, default="v6")
        s.add_argument("--t-star", type=int, default=20)
        s.add_argument("--max-steps", type=int, default=20)
        s.add_argument("--parallel", type=int, default=16)
        if name == "run":
            s.add_argument("--card", required=True, help="written by `card`; the server must still match it")
            s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
            s.add_argument("--max-hours", type=float, help="start no new episode after this many hours")
            s.add_argument("--limit", type=int, help="play at most N jobs now")
            s.add_argument("--answers-dir", help="keep the full model answers here (private, for the failure analysis)")
        s.set_defaults(f=f)
    s = sub.add_parser("status")
    s.add_argument("--batch", required=True)
    s.add_argument("--records", required=True)
    s.set_defaults(f=cmd_status)
    s = sub.add_parser("replay")
    s.add_argument("--records", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=4)
    s.set_defaults(f=cmd_replay)
    a = ap.parse_args(argv)
    if a.cmd in ("run", "card") and not 1 <= a.t_star <= a.max_steps:
        ap.error("--t-star must be between 1 and --max-steps")
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
