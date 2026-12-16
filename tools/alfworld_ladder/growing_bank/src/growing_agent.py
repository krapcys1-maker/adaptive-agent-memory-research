"""Growing-bank study: does a bank of own wins help more after 300 games than after 50? See ../PLAN.md.

One chunk = one random stream of 300 games plus its tests on held-out games = 780 episodes.

    python growing_agent.py run --chunk 3 --out runs/chunk-3 --server-command serve.sh \\
        --data-root $ALFWORLD_DATA/json_2.1.1 --parallel 32
    python growing_agent.py summary runs/chunk-3                  # one chunk, any time
    python growing_agent.py check runs/chunk-3 --data-root ...    # CPU: banks, shown runs and a replay of every game
    python growing_agent.py decide runs/chunk-* --data-root ...   # checks all 8 chunks, then the registered test

It imports the RULE-V2 runner (../../rule_v2/src/rule_agent.py) unchanged for the prompts, the retrieval rule, the
trimming and padding of own runs, the model calls and the game loop. What it adds:

- The bank a game sees depends only on its place in the stream. The stream is played in rounds. Every game of a round
  sees the bank left by the rounds before it, and a round starts only when the previous one is complete. Wins enter
  the bank in stream order, not in the order in which parallel episodes happen to finish.
- A server failure or an empty answer ends the episode as an error. It is written to errors.jsonl and played again
  from the start. It is never a step and never a loss. Every start is written to starts.jsonl, so failed and
  interrupted starts are counted over all calls of `run`.
- Each worker process plays 20 episodes and is then replaced, because TextWorld keeps a 34.7 MB library copy per
  loaded game until its process exits. A worker that dies costs only the episode it was playing.
- A stopped run continues with the same command. Finished episodes are kept, the banks are built again from the
  records, and the run stops if a bank differs from the file written before.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.metadata
import json
import math
import multiprocessing as mp
import multiprocessing.connection as mpc
import os
import re
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
BASE = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(os.path.dirname(BASE), "rule_v2", "src"))
import rule_agent as R  # noqa: E402

A = R.A
PROGRAM = "growing-bank-v1"
MODEL = "Qwen/Qwen3.5-9B"            # the model of the registered test
CHUNKS = 8
ROUNDS = (25, 25, 50, 50, 50, 50, 50)
ENDS = tuple(sum(ROUNDS[:i + 1]) for i in range(len(ROUNDS)))
N_STREAM = ENDS[-1]
STREAM_PER_TYPE, HELDOUT_PER_TYPE, N_TYPES = 50, 20, 6
N_HELDOUT = N_TYPES * HELDOUT_PER_TYPE
EVAL_CONDS = ("none", "placebo", "grow@50", "grow@300")
N_JOBS = N_STREAM + N_HELDOUT * len(EVAL_CONDS)
PRIMARY = ("grow@300", "grow@50")
SECONDARY = (("grow@300", "none"), ("grow@300", "placebo"), ("grow@50", "none"), ("grow@50", "placebo"))
FLAT = 0.08                          # the gain that we call worth 250 more games (PLAN.md)
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.3646242515927844}
T_STAR = 20
LIMIT = {"stream": 50, "eval": T_STAR}      # steps per game
EPISODES_PER_WORKER = 20
MAX_TRIES = 5                        # failures of one episode, over all calls of `run`
# A slow episode is usually a losing one, so a tight time limit would drop losses. This one only catches a hang.
EPISODE_TIMEOUT = 21600
# The settings of the registered test. A set of chunks with another model may differ in OTHER_MODEL only.
REGISTERED = {"model": MODEL, "revision": "c202236235762e1c871ad0ccb60c8ee5ba337b9a", "precision": "bfloat16",
              "thinking": "off", "prompt": "v6", "t_star": T_STAR, "max_steps": LIMIT, "temperature": 0.7,
              "max_tokens": 2048, "min_tokens": 8, "format_reminder": True, "history_length": 50, "k": 2,
              "episode_timeout_s": EPISODE_TIMEOUT, "alfworld": "0.4.2", "textworld": "1.7.0"}
OTHER_MODEL = ("model", "revision", "precision", "thinking")
# These may differ between chunks, because every comparison is made inside a chunk.
FREE = ("chunk", "vllm", "max_model_len", "server_command")
GAMES_FILE = os.path.join(BASE, "data", "games.json")
GAMES_SHA256 = "7f98aaa8d3a2b603e4dfb98021364817a47821ba59fcde7e95c9b8931173f19b"
INSTRUMENT = [R.V6_AGENT, R.V6_BANK, os.path.join(R.LADDER, "v6", "instrument", "placebo.txt"),
              os.path.join(R.HERE, "rule_agent.py"), os.path.join(R.HERE, "rule_derive.py"), R.RULES_FILE,
              GAMES_FILE, os.path.join(HERE, "growing_agent.py")]


# --- the plan of a chunk ---------------------------------------------------------------------------------------------
def games() -> dict:
    if R.sha256(GAMES_FILE) != GAMES_SHA256:
        raise ValueError(f"{GAMES_FILE} differs from its pinned sha256")
    return json.load(open(GAMES_FILE, encoding="utf-8"))


def _key(*parts) -> str:
    return hashlib.sha256("|".join(map(str, (PROGRAM,) + parts)).encode()).hexdigest()


def family(task: str) -> str:
    return task.split("/")[1]


def plan(chunk: int, pool: dict | None = None) -> dict:
    """{"stream": [300 tasks in order], "heldout": [120 tasks]} of one chunk. Stream: 50 games per task type, drawn
    and ordered by hashes of (chunk, game). Held-out: 20 games per type from a fixed shuffled list, each chunk taking
    the next 20, so the eight chunks use the 300 games almost equally often."""
    pool = pool or games()
    stream, heldout = [], []
    for kind in sorted({A.ttype_of(g["task"]) for g in pool["heldout"]}):
        own = sorted((g["task"] for g in pool["stream"] if A.ttype_of(g["task"]) == kind),
                     key=lambda t: _key("stream", chunk, t))
        stream += own[:STREAM_PER_TYPE]
        held = sorted((g["task"] for g in pool["heldout"] if A.ttype_of(g["task"]) == kind),
                      key=lambda t: _key("heldout", t))
        at = (chunk - 1) * HELDOUT_PER_TYPE
        heldout += [held[(at + i) % len(held)] for i in range(HELDOUT_PER_TYPE)]
    return {"stream": sorted(stream, key=lambda t: _key("order", chunk, t)), "heldout": heldout}


def jobs_of(chunk: int, pool: dict | None = None) -> dict:
    """{key: job} of one chunk, key = (phase, cond, task). `bank` = after how many stream games, or None."""
    p, out = plan(chunk, pool), {}

    def add(phase, cond, task, bank, **extra):
        # The sampling seed depends on the unit, the arm and the chunk. So two banks that show the same runs of a
        # held-out game get the same luck; `none` and `placebo` have other seeds.
        out[(phase, cond, task)] = {"key": [phase, cond, task], "unit": f"{PROGRAM}-{phase}~{task}", "task": task,
                                    "arm": cond if cond in ("none", "placebo") else "retrieved_self" if bank else "none",
                                    "seed": chunk, "bank": bank, "chunk": chunk, **extra}

    for i, task in enumerate(p["stream"]):
        add("stream", "grow", task, max([0] + [e for e in ENDS if e <= i]) or None, position=i + 1)
    for task in p["heldout"]:
        for cond in EVAL_CONDS:
            n = cond.partition("@")[2]
            add("eval", cond, task, int(n) if n else None)
    return out


def bank_lines(records: dict, stream: list, n: int) -> list:
    """The bank after the first n stream games: the won ones, in stream order."""
    out = []
    for task in stream[:n]:
        r = records[("stream", "grow", task)]
        if r["metrics"]["won"]:
            tr = r["trajectory"]
            out.append(json.dumps({"task": task, "family": family(task), "type": A.ttype_of(task),
                                   "initial_observation": tr["initial_observation"], "steps": tr["steps"],
                                   "won": True, "all_admissible": tr["all_admissible"]}))
    return out


def as_bytes(lines: list) -> bytes:
    return "".join(x + "\n" for x in lines).encode("utf-8")


def parse_bank(raw: bytes) -> list:
    bank = [json.loads(x) for x in raw.decode("utf-8").split("\n") if x]
    for b in bank:
        b["goal"] = A.goal_of(b["initial_observation"])
    return bank


# --- one episode (worker process) ------------------------------------------------------------------------------------
class EmptyAnswer(RuntimeError):
    """The model returned nothing in every attempt."""


ACTION_TAG = re.compile(r"<action>.*?</action>", re.S)
_CHAT, _FIT = A.chat, R.fit_items
_NOW: dict = {"multi": 0, "seed_shift": 0, "kept": []}
_BANK: dict = {"sha": None, "bank": []}
_REF_BANK: list = []


def _chat(prompt: str, seed: int) -> tuple:
    """A.chat, except that an answer that stays empty, or that the server broke off, ends the episode instead of
    becoming a step. Counts answers with more than one action (the parser plays the last one)."""
    text, used, n_empty, finish = _CHAT(prompt, (seed + _NOW["seed_shift"]) % (2 ** 31))
    if not text.strip():
        raise EmptyAnswer(f"{n_empty} empty answers")
    if finish not in ("stop", "length"):                     # the server broke off: not an answer of the model
        raise RuntimeError(f"an answer ended with finish_reason {finish}")
    _NOW["multi"] += len(ACTION_TAG.findall(text)) > 1
    return text, used, n_empty, finish


def _fit_items(picks: list, target: int) -> tuple:
    """R.fit_items, and remembers which steps of the two runs were shown."""
    items, _NOW["kept"] = _FIT(picks, target)
    return items, _NOW["kept"]


def init_worker(data_root: str) -> None:
    A.init(data_root, R.V6_BANK, None)
    _REF_BANK[:] = A.BANK
    R.CFG.update(mode=REGISTERED["prompt"], t_star=T_STAR)
    os.environ["LADDER_EPISODE_TIMEOUT"] = str(EPISODE_TIMEOUT)          # whatever it was set to before
    A.chat, R.fit_items = _chat, _fit_items


def load_bank(path: str, sha: str) -> list:
    if _BANK["sha"] != sha:
        raw = open(path, "rb").read()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError(f"{path} changed")
        _BANK.update(sha=sha, bank=parse_bank(raw))
    return _BANK["bank"]


def play(job: dict) -> dict:
    """One episode by rule_agent.episode. The V6 expert walkthroughs only set the length of the memory block and are
    never shown. For a stream game, the walkthrough of its own family is left out of them."""
    task = job["task"]
    bank = load_bank(job["bank_path"], job["bank_sha256"]) if job.get("bank_path") else []
    if any(b["family"] == family(task) for b in bank):
        raise ValueError(f"the bank holds a game of the family of {task}")
    A.BANK = [b for b in _REF_BANK if b["family"] != family(task)]
    by_task = {b["task"]: b for b in bank}
    R.STATE["self"], R.STATE["self_by_task"] = bank, by_task
    _NOW.update(multi=0, seed_shift=104729 * job.get("empties", 0), kept=[])
    R.CFG["max_steps"] = LIMIT[job["key"][0]]
    arm = "none" if job["arm"] == "retrieved_self" and not bank else job["arm"]       # nothing won yet, nothing to show
    r = R.episode({"unit": job["unit"], "task": task, "arm": arm, "seed": job["seed"],
                   "stage": R.SELF_BUILD if job["key"][0] == "stream" else None})
    if "error" in r:
        return {"error": r["error"], "key": job["key"]}
    shown = [by_task[t] for t in r["memory_sources"]] if arm == "retrieved_self" else []
    goal = r["evidence"].split("goal: ", 1)[1].split(" | won:", 1)[0]
    m = r["metrics"]
    for k in ("top1_similarity", "memory_similarity"):       # these refer to the expert bank, which is not shown
        m.pop(k, None)
    m.update(stage=PROGRAM, multi_action_answers=_NOW["multi"], bank_size=len(bank),
             bank_sha256=job.get("bank_sha256"), attempt=job.get("attempt", 1), empty_repeats=job.get("empties", 0),
             shown_steps=_NOW["kept"], shown_same_type=sum(b["type"] == A.ttype_of(task) for b in shown),
             shown_similarity=[round(A.jaccard(goal, b["goal"]), 4) for b in shown])
    phase, cond, _ = job["key"]
    return {"program": PROGRAM, "chunk": job["chunk"], "phase": phase, "cond": cond, "task": task,
            "position": job.get("position"), **r}


def worker(conn, init: tuple) -> None:
    init_worker(*init)
    for _ in range(EPISODES_PER_WORKER):
        try:
            job = conn.recv()
        except EOFError:
            return                   # the runner is gone
        try:
            r = play(job)
        except Exception as e:  # noqa: BLE001  an episode that failed is played again, never counted
            r = {"error": repr(e)[:300], "key": job["key"]}
        conn.send(r)


class Crew:
    """Up to n worker processes, each replaced after EPISODES_PER_WORKER episodes or when it dies."""

    def __init__(self, n: int, init: tuple):
        self.n, self.init, self.ctx, self.members = n, init, mp.get_context("spawn"), []

    def _hire(self) -> dict:
        mine, theirs = self.ctx.Pipe()
        p = self.ctx.Process(target=worker, args=(theirs, self.init), daemon=True)
        p.start()
        theirs.close()
        w = {"p": p, "conn": mine, "job": None, "left": EPISODES_PER_WORKER}
        self.members.append(w)
        return w

    def playing(self) -> set:
        return {tuple(w["job"]["key"]) for w in self.members if w["job"]}

    def give(self, job: dict) -> None:
        """The caller makes sure that fewer than n episodes are being played."""
        w = next((w for w in self.members if w["job"] is None), None) or self._hire()
        w["job"], w["left"] = job, w["left"] - 1
        try:
            w["conn"].send(job)
        except OSError:
            pass                     # it died while idle: results() reports the episode as an error

    def results(self):
        busy = {w["conn"]: w for w in self.members if w["job"]}
        for conn in mpc.wait(list(busy), timeout=5):
            w = busy[conn]
            job, dead = w["job"], False
            try:
                r = conn.recv()
            except (EOFError, OSError):
                r, dead = {"error": "the worker process died", "key": job["key"]}, True
            w["job"] = None
            if dead or w["left"] == 0:
                self._release(w)
            yield job, r

    def _release(self, w: dict, kill: bool = False) -> None:
        self.members.remove(w)
        if kill:
            w["p"].terminate()
        w["conn"].close()
        w["p"].join(30)
        if w["p"].is_alive():
            w["p"].terminate()

    def close(self) -> None:
        for w in list(self.members):
            self._release(w, kill=True)


# --- files of a chunk ------------------------------------------------------------------------------------------------
def read_rows(folder: str, name: str, repair: bool = False) -> list:
    """The complete lines of a file. With `repair`, a last line torn by a crash is moved to <name>.torn.jsonl."""
    path = os.path.join(folder, name + ".jsonl")
    if not os.path.exists(path):
        return []
    raw = open(path, "rb").read()
    good = raw[: raw.rfind(b"\n") + 1]
    if good != raw and repair:
        with open(os.path.join(folder, name + ".torn.jsonl"), "ab") as f:
            f.write(raw[len(good):] + b"\n")
        with open(path, "r+b") as f:
            f.truncate(len(good))
    return [json.loads(x) for x in good.decode("utf-8").split("\n")[:-1]]


def read_records(folder: str, repair: bool = False) -> dict:
    out = {}
    for r in read_rows(folder, "records", repair):
        key = (r["phase"], r["cond"], r["task"])
        if key in out:
            raise ValueError(f"two records for {key} in {folder}")
        out[key] = r
    return out


def read_history(folder: str, repair: bool = False) -> dict:
    """Per episode, over all calls of `run`: how often it was started, how often it failed by itself, how often it
    failed because the server was down, and how many failures were empty answers (a repeat then uses other seeds)."""
    h = {k: collections.Counter() for k in ("starts", "failed", "server_down", "empty")}
    h["starts"].update(tuple(x["key"]) for x in read_rows(folder, "starts", repair))
    for x in read_rows(folder, "errors", repair):
        key = tuple(x["key"])
        h[x["kind"]][key] += 1
        h["empty"][key] += "EmptyAnswer" in x["error"]
    return h


def append(path: str, row: dict) -> None:
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())


def bank_path(folder: str, n: int) -> str:
    return os.path.join(folder, "banks", f"grow-{n:03d}.jsonl")


def write_bank(folder: str, n: int, data: bytes) -> tuple:
    path = bank_path(folder, n)
    if os.path.exists(path):
        if open(path, "rb").read() != data:
            raise ValueError(f"{path} does not match the bank built from records.jsonl")
    else:
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        os.replace(path + ".tmp", path)
    return os.path.abspath(path), hashlib.sha256(data).hexdigest()


def sync_banks(folder: str, jobs: dict, records: dict, stream: list) -> dict:
    """{n: (path, sha256)} of every bank whose stream games are all finished: written if new, compared with the
    records if it is already there."""
    return {n: write_bank(folder, n, as_bytes(bank_lines(records, stream, n)))
            for n in sorted({j["bank"] for j in jobs.values() if j["bank"]})
            if all(("stream", "grow", t) in records for t in stream[:n])}


def lock(folder: str):
    """One runner per folder. The operating system releases the lock when the process ends, also after a crash."""
    f = open(os.path.join(folder, "run.lock"), "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit(f"another runner is working in {folder}")
    return f


# --- run ---------------------------------------------------------------------------------------------------------------
def server() -> dict | None:
    def get(path):
        with urllib.request.urlopen(A.CFG["base_url"] + path, timeout=10) as r:
            return json.load(r)
    try:
        models = {m["id"]: m for m in get("/v1/models")["data"]}
        here = models.get(A.CFG["model"], {})
        return {"vllm": get("/version").get("version"), "models": sorted(models), "root": here.get("root"),
                "max_model_len": here.get("max_model_len")}
    except Exception:  # noqa: BLE001  not reachable
        return None


def answers_directly() -> bool:
    """A one-word question. A server with the model's own thinking mode left on runs into the token limit here."""
    body = {"model": A.CFG["model"], "messages": [{"role": "user", "content": "Reply with the single word OK."}],
            "temperature": 0, "max_tokens": 32}
    req = urllib.request.Request(A.CFG["base_url"] + "/v1/chat/completions", method="POST",
                                 data=json.dumps(body).encode(), headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=300) as r:
        c = json.load(r)["choices"][0]
    return c["finish_reason"] == "stop" and (c["message"]["content"] or "").strip().removesuffix(".") == "OK"


def server_problem(srv: dict) -> str | None:
    """Why the runner must not use this server, or None."""
    if A.CFG["model"] not in srv["models"]:
        return f"the server offers {srv['models']}, not {A.CFG['model']} (set LADDER_MODEL)"
    if (srv["max_model_len"] or 0) < 16384:
        return "start vLLM with --max-model-len 16384 or more"
    if srv["root"] != A.CFG["model"]:
        return f"the server loaded {srv['root']}. Start it with --model {A.CFG['model']}, so that --revision counts"
    if not answers_directly():
        return ("the server does not answer a simple question with OK. Is the model's thinking mode on? Start it with "
                "--default-chat-template-kwargs '{\"enable_thinking\": false}'")
    return None


def versions() -> dict:
    out = {}
    for name in ("alfworld", "textworld"):
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = None
    return out


def server_flags(command: str) -> dict:
    """What the command that started vLLM says about the weights. The server itself does not report these."""
    def flag(name):
        m = re.search(rf"--{name}[ =]+(\S+)", command)
        return m and m.group(1).strip("'\"")
    return {"revision": flag("revision"), "precision": flag("quantization") or flag("dtype"),
            "thinking": "off" if re.search(r'"enable_thinking"\s*:\s*false', command) else None}


def settings(chunk: int, srv: dict, command: str) -> dict:
    return {"program": PROGRAM, "chunk": chunk, "model": A.CFG["model"], **server_flags(command),
            "prompt": REGISTERED["prompt"], "t_star": T_STAR, "max_steps": LIMIT,
            **{k: A.CFG[k] for k in ("temperature", "max_tokens", "min_tokens", "format_reminder", "history_length", "k")},
            "episode_timeout_s": EPISODE_TIMEOUT, **versions(), "vllm": srv["vllm"],
            "max_model_len": srv["max_model_len"], "server_command": command,
            "instrument_sha256": {os.path.relpath(f, R.LADDER).replace(os.sep, "/"): R.sha256(f) for f in INSTRUMENT}}


def deviations(cfg: dict) -> list:
    """Settings of a run.json that are not the registered ones. Another model must still name its revision."""
    other = cfg["model"] != MODEL
    out = [f"{k} is {cfg.get(k)}, not {v}" for k, v in REGISTERED.items()
           if cfg.get(k) != v and not (other and k in OTHER_MODEL)]
    return out + (["revision is missing"] if other and not cfg.get("revision") else [])


def check_games(tasks, data_root: str, pool: dict) -> None:
    sha = {g["task"]: g["sha256"] for g in pool["stream"] + pool["heldout"]}
    for t in sorted(tasks):
        path = os.path.join(data_root, *t.split("/"), "game.tw-pddl")
        if not os.path.exists(path):
            sys.exit(f"missing game {t}: --data-root must be the json_2.1.1 folder that alfworld-download created")
        if R.sha256(path) != sha[t]:
            sys.exit(f"game {t} differs from the reference archive (json_2.1.2_tw-pddl)")


def ready(jobs: dict, records: dict, stream: list) -> list:
    """Keys that may start now, in order. First the stream, one round after the other. The held-out games wait for the
    whole stream and then run in one mixed order, so no condition is tested earlier than another."""
    start = 0
    for end in ENDS:
        out = [k for t in stream[start:end] if (k := ("stream", "grow", t)) not in records]
        if out:
            return out
        start = end
    return sorted((k for k in jobs if k not in records), key=lambda k: _key("eval-order", jobs[k]["chunk"], *k))


def wait_for_server(cfg: dict, minutes: int = 30) -> str | None:
    """After a failed episode: wait until the server answers, then check it like at the start, because it may have been
    started again in another way. Returns why the run cannot go on, or None."""
    end = time.time() + 60 * minutes
    while time.time() < end:
        srv = server()
        try:
            if srv:
                changed = [f"{k} {srv[k]} instead of {cfg[k]}" for k in ("vllm", "max_model_len") if srv[k] != cfg[k]]
                return server_problem(srv) or ("the server came back with " + ", ".join(changed) if changed else None)
        except OSError:
            pass                     # it went down again during the check
        print("the server does not answer, waiting", file=sys.stderr, flush=True)
        time.sleep(10)
    return "the server is down"


def utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


def cmd_run(a) -> int:
    if not 1 <= a.chunk <= CHUNKS:
        sys.exit(f"--chunk must be 1..{CHUNKS}")
    pool = games()
    jobs, stream = jobs_of(a.chunk, pool), plan(a.chunk, pool)["stream"]
    check_games({k[2] for k in jobs}, a.data_root, pool)
    srv = server()
    if srv is None:
        sys.exit(f"no vLLM server at {A.CFG['base_url']} (set LADDER_VLLM)")
    if problem := server_problem(srv):
        sys.exit(problem)
    with open(a.server_command, encoding="utf-8") as f:
        now = settings(a.chunk, srv, f.read())
    if deviations(now):
        sys.exit("not the settings of the plan: " + "; ".join(deviations(now)))
    if A.CFG["model"] != MODEL:
        print(f"note: the registered test uses {MODEL}. Chunks of {A.CFG['model']} are a separate set.")
    os.makedirs(a.out, exist_ok=True)
    held = lock(a.out)
    cfg_path = os.path.join(a.out, "run.json")
    if os.path.exists(cfg_path):
        old = json.load(open(cfg_path, encoding="utf-8"))
        diff = [k for k in now if now[k] != old.get(k) and k != "server_command"]      # e.g. another memory share
        if diff:
            sys.exit(f"{a.out} was started with other settings: {diff}")
    else:
        old = [x for x in ("records.jsonl", "starts.jsonl", "errors.jsonl", "banks")
               if os.path.exists(os.path.join(a.out, x))]
        if old:
            sys.exit(f"{a.out} holds {', '.join(old)} but no run.json, so nobody can tell with which settings they were "
                     "made. Put run.json back, or start the chunk in a new folder")
        with open(cfg_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(now, f, indent=1)
    records = read_records(a.out, repair=True)
    if set(records) - set(jobs):
        sys.exit(f"{a.out}/records.jsonl holds episodes that are not in chunk {a.chunk}")
    logs = {x: os.path.join(a.out, x + ".jsonl") for x in ("records", "errors", "starts", "sessions")}
    past = read_history(a.out, repair=True)
    read_rows(a.out, "sessions", repair=True)
    gave_up = next((f"{MAX_TRIES} failures of {k}" for k, n in past["failed"].items()
                    if n >= MAX_TRIES and k not in records), None)
    banks = sync_banks(a.out, jobs, records, stream)
    print(f"chunk {a.chunk}: {len(records)} of {len(jobs)} episodes done", flush=True)
    t0, n0 = time.time(), len(records)
    append(logs["sessions"], {"start": utc(), "parallel": a.parallel, "gpu": R.server_info()["gpu"],
                              "server_command": now["server_command"]})
    crew = Crew(a.parallel, (os.path.abspath(a.data_root),))
    try:
        while len(records) < len(jobs):
            playing = crew.playing()
            todo = [] if gave_up else [k for k in ready(jobs, records, stream) if k not in playing]
            for key in todo[: a.parallel - len(playing)]:
                past["starts"][key] += 1
                job = dict(jobs[key], empties=past["empty"][key], attempt=past["starts"][key])
                if job["bank"]:
                    if job["bank"] not in banks:
                        banks = sync_banks(a.out, jobs, records, stream)
                    job["bank_path"], job["bank_sha256"] = banks[job["bank"]]
                append(logs["starts"], {"key": key, "time": utc()})
                crew.give(job)
            if not crew.playing():
                break
            failed = False
            for job, r in crew.results():
                key = tuple(job["key"])
                if "error" not in r:
                    append(logs["records"], r)
                    records[key] = r
                    if len(records) % 20 == 0:
                        rate = (len(records) - n0) / (time.time() - t0) * 3600
                        print(f"{len(records)}/{len(jobs)} episodes, {rate:.0f} per hour", flush=True)
                    continue
                failed = True
                kind = "failed" if server() else "server_down"
                append(logs["errors"], {**r, "kind": kind, "time": utc()})
                print("this episode will be played again:", r["error"], file=sys.stderr, flush=True)
                past[kind][key] += 1
                past["empty"][key] += "EmptyAnswer" in r["error"]
                if past["failed"][key] >= MAX_TRIES:
                    gave_up = f"{MAX_TRIES} failures of {key}"
            if failed and not gave_up:
                gave_up = wait_for_server(now)
    finally:
        crew.close()
        append(logs["sessions"], {"end": utc(), "hours": round((time.time() - t0) / 3600, 2),
                                  "episodes": len(records) - n0})
        held.close()
    if len(records) < len(jobs):
        print(f"stopped at {len(records)} of {len(jobs)} episodes: {gave_up}. " +
              ("This chunk cannot be completed. Hand it in as it is and write in the issue."
               if gave_up and "failures of" in gave_up else "The same command continues the run."))
        return 3
    print(f"chunk {a.chunk} is complete")
    return cmd_summary(argparse.Namespace(folder=a.out))


# --- results -----------------------------------------------------------------------------------------------------------
def won(r: dict, t: int) -> bool:
    ws = r["metrics"]["won_step"]
    return ws is not None and ws <= t


def share(rs: list, t: int = T_STAR):
    return sum(won(r, t) for r in rs) / len(rs) if rs else None


def per_step(rs: list, field: str) -> float:
    return sum(r["metrics"][field] for r in rs) / max(1, sum(r["metrics"]["steps"] for r in rs))


def rounded(x):
    """For printing only. Every verdict is taken from the exact numbers."""
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rounded(v) for v in x]
    return round(x, 4) if isinstance(x, float) else x


def load_chunk(folder: str) -> dict:
    return {"cfg": json.load(open(os.path.join(folder, "run.json"), encoding="utf-8")),
            "records": read_records(folder), "history": read_history(folder)}


def measured(r: dict) -> bool:
    """Two own runs were shown, and the length of their block was measured against the target."""
    return len(r["memory_sources"]) == A.CFG["k"] and bool(r["metrics"].get("matched_block_tokens"))


def longest_gap(rs: list) -> float | None:
    """From the token counts: RULE-V2 stores block_length_diff rounded."""
    return max((abs(r["metrics"]["memory_tokens"] - r["metrics"]["matched_block_tokens"]) /
                r["metrics"]["matched_block_tokens"] for r in rs if measured(r)), default=None)


def off_length(r: dict) -> bool:
    """More than 3% off, in whole tokens."""
    have, target = r["metrics"]["memory_tokens"], r["metrics"]["matched_block_tokens"]
    return 100 * abs(have - target) > 3 * target


def same_solution(r: dict, records: dict) -> bool:
    """A won game whose actions are exactly those of a shown run."""
    return won(r, T_STAR) and r["actions"] in [
        [s["action"] for s in records[("stream", "grow", t)]["trajectory"]["steps"]] for t in r["memory_sources"]]


def changed_games(records: dict) -> list:
    """Every held-out game that is won with one of the two compared banks and lost with the other."""
    def shown(r):
        names, own = ("type", "object", "", "destination"), family(r["task"]).split("-")
        return [{"run": t, "same": [n for n, x, y in zip(names, own, family(t).split("-")) if n and x == y]}
                for t in r["memory_sources"]]
    out = []
    for task in sorted(k[2] for k in records if k[:2] == ("eval", PRIMARY[0])):
        rs = [records.get(("eval", c, task)) for c in PRIMARY]
        if rs[1] and won(rs[0], T_STAR) != won(rs[1], T_STAR):
            i = 0 if won(rs[0], T_STAR) else 1
            out.append({"task": task, "type": A.ttype_of(task), "won_with": PRIMARY[i],
                        "won_at": rs[i]["metrics"]["won_step"], "won_by_same_solution": same_solution(rs[i], records),
                        "lost_game_last_actions": rs[1 - i]["actions"][-3:],
                        "shown": {c: shown(r) for c, r in zip(PRIMARY, rs)}})
    return out


def summarize(ch: dict) -> dict:
    cfg, records, past = ch["cfg"], ch["records"], ch["history"]
    jobs, stream = jobs_of(cfg["chunk"]), plan(cfg["chunk"])["stream"]
    by = {c: [r for k, r in records.items() if k[:2] == ("eval", c)] for c in EVAL_CONDS}
    out = {"chunk": cfg["chunk"], "model": cfg["model"], "episodes": len(records), "of": len(jobs),
           "complete": set(records) == set(jobs), "heldout": {}, "stream_by_round": [], "differences": {},
           "repeats": {}, "changed_games": changed_games(records)}
    for c, rs in by.items():
        if not rs:
            continue
        kinds = collections.defaultdict(list)
        for r in rs:
            kinds[A.ttype_of(r["task"])].append(r)
        out["heldout"][c] = {
            "n": len(rs), "solved": share(rs), "solved_by_type": {k: share(v) for k, v in sorted(kinds.items())},
            "bank": rs[0]["metrics"]["bank_size"],
            "shown_same_type": sum(r["metrics"]["shown_same_type"] for r in rs) / (A.CFG["k"] * len(rs)),
            "won_by_same_solution": sum(same_solution(r, records) for r in rs),
            "untagged_not_truncated_per_step": per_step(rs, "untagged_not_truncated"),
            "truncated_per_step": per_step(rs, "truncated"), "invalid_per_step": per_step(rs, "invalid_actions"),
            "blocks_measured": sum(map(measured, rs)),
            "block_length_diff_max_abs": longest_gap(rs),
            "multi_action_answers": sum(r["metrics"]["multi_action_answers"] for r in rs),
            "empty_retries": sum(r["metrics"]["empty_retries"] for r in rs)}
    start = 0
    for end in ENDS:
        rs = [records[k] for t in stream[start:end] if (k := ("stream", "grow", t)) in records]
        out["stream_by_round"].append({"games": f"{start + 1}-{end}", "solved": share(rs),
                                       "bank": rs[0]["metrics"]["bank_size"] if rs else None})
        start = end
    for c in ("grow",) + EVAL_CONDS:
        n = {k: sum(v for key, v in past[k].items() if key[1] == c) for k in ("starts", "failed", "server_down")}
        done = sum(k[1] == c for k in records)
        out["repeats"][c] = {**n, "interrupted": n["starts"] - n["failed"] - n["server_down"] - done}
    for x, y in (PRIMARY,) + SECONDARY:
        if len(by[x]) == len(by[y]) == N_HELDOUT:
            out["differences"][f"{x} - {y}"] = share(by[x]) - share(by[y])
    return out


def cmd_summary(a) -> int:
    s = rounded(summarize(load_chunk(a.folder)))
    print(json.dumps({**s, "changed_games": f"{len(s['changed_games'])} games, listed in summary.json"}, indent=1))
    with open(os.path.join(a.folder, "summary.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(s, f, indent=1)
    return 0


def interval(d: list) -> dict:
    """Mean and 95% t interval over chunks: the chunk, not the game, is the unit."""
    n, mean = len(d), sum(d) / len(d)
    h = T975[n - 1] * math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1) / n)
    return {"mean": mean, "ci95": [mean - h, mean + h], "per_chunk": d}


def reading(mean: float, lo: float, hi: float) -> dict:
    """Two separate questions: do the banks differ, and is the gain worth 250 more games?"""
    if lo > 0:
        pays = "worth it" if mean >= FLAT else "not worth it" if hi < FLAT else "not settled"
        return {"difference": "the bank after 300 games helps more", "collecting_from_50_to_300": pays}
    if hi < 0:
        return {"difference": "the bank after 300 games helps less", "collecting_from_50_to_300": "not worth it"}
    if lo > -FLAT and hi < FLAT:
        return {"difference": "less than 8 points either way", "collecting_from_50_to_300": "not worth it"}
    return {"difference": "open", "collecting_from_50_to_300": "not settled"}


def decide(chunks: list) -> dict:
    """chunks: results of load_chunk, each with "bad" = the problems found by `check` with the games, or None if the
    games were not replayed. The registered answer needs chunks 1-8, complete, checked without a problem, with the
    registered settings. Anything else gets the numbers without an answer."""
    chunks = sorted(chunks, key=lambda c: c["cfg"]["chunk"])
    problems, use = [], []
    for c in chunks:
        s = summarize(c)
        if not s["complete"]:
            problems.append(f"chunk {s['chunk']} is incomplete")
        elif c["bad"]:
            problems.append(f"chunk {s['chunk']} failed the check ({len(c['bad'])} problems)")
        else:
            use.append((c, s))
            if c["bad"] is None:
                problems.append(f"chunk {s['chunk']} was not replayed (give --data-root)")
    if [c["cfg"]["chunk"] for c in chunks] != list(range(1, CHUNKS + 1)):
        problems.append(f"chunks {[c['cfg']['chunk'] for c in chunks]}, needed 1-{CHUNKS} once each")
    if len({json.dumps({k: v for k, v in c["cfg"].items() if k not in FREE}, sort_keys=True) for c in chunks}) != 1:
        problems.append("the chunks were run with different settings")
    problems += sorted({f"not registered: {x}" for c in chunks for x in deviations(c["cfg"])} |
                       {f"not the registered model ({MODEL})" for c in chunks if c["cfg"]["model"] != MODEL})
    out = {"program": PROGRAM, "chunks_used": [s["chunk"] for _, s in use],
           "vllm": sorted({str(c["cfg"]["vllm"]) for c in chunks}), "primary": None, "secondary": {}, "checks": {}}
    if 2 <= len(use) <= CHUNKS:
        for pair in (PRIMARY,) + SECONDARY:
            name = " - ".join(pair)
            iv = interval([s["differences"][name] for _, s in use])
            if pair == PRIMARY:
                out["primary"] = {"difference": name, **iv}
            else:
                out["secondary"][name] = iv
        rs = {c: [r for ch, _ in use for k, r in ch["records"].items() if k[:2] == ("eval", c)] for c in EVAL_CONDS}
        gap = {f: abs(per_step(rs[PRIMARY[0]], f) - per_step(rs[PRIMARY[1]], f))
               for f in ("untagged_not_truncated", "truncated")}
        both = [r for c in PRIMARY for r in rs[c]]
        missing = sum(not measured(r) for r in both)
        base = share(rs["none"])
        out["checks"] = {"untagged_not_truncated_gap_per_step": gap["untagged_not_truncated"],
                         "truncated_gap_per_step": gap["truncated"], "blocks_not_measured": missing,
                         "block_length_diff_max_abs": longest_gap(both), "none_solved": base}
        out["changed_games"] = dict(collections.Counter(g["won_with"] for _, s in use for g in s["changed_games"]))
        out["won_by_same_solution"] = {c: sum(s["heldout"][c]["won_by_same_solution"] for _, s in use) for c in PRIMARY}
        out["repeats"] = {c: {k: sum(s["repeats"][c][k] for _, s in use) for k in n}
                          for c, n in use[0][1]["repeats"].items()}
        if gap["untagged_not_truncated"] > 0.03:
            problems.append("the two compared conditions differ in answer format by more than 0.03 per step")
        if missing:
            problems.append(f"{missing} compared games without two shown runs of measured length")
        if any(off_length(r) for r in both if measured(r)):
            problems.append("a compared memory block is off its length by more than 3%")
        if not 0.15 <= base <= 0.85:
            problems.append("the share solved without memory is outside 0.15-0.85")
    out["problems"] = problems
    iv = out["primary"]
    out["reading"] = reading(iv["mean"], *iv["ci95"]) if iv and not problems else "no registered answer"
    return out


def cmd_decide(a) -> int:
    chunks = []
    for f in a.folders:
        print(f"checking {f}", file=sys.stderr, flush=True)
        bad = check(f, a.data_root, a.workers)
        chunks.append({**load_chunk(f), "bad": bad or ([] if a.data_root else None)})
    print(json.dumps(rounded(decide(chunks)), indent=1))
    return 0


# --- check (CPU) ---------------------------------------------------------------------------------------------------------
def replay(job: tuple) -> str | None:
    """Plays the recorded actions again, up to the step limit of the plan. Returns the first mismatch."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    root, r = job
    game = os.path.join(root, *r["task"].split("/"), "game.tw-pddl")
    env = textworld.gym.make(textworld.gym.register_game(
        game, textworld.EnvInfos(won=True, admissible_commands=True), max_episode_steps=LIMIT[r["phase"]],
        wrappers=[AlfredDemangler(), AlfredInfos]))
    name, won_step, seen, done = f"{r['phase']} {r['cond']} {r['task']}", None, [], False
    try:
        first, _ = env.reset()
        for i, act in enumerate(r["actions"]):
            obs, _r, done, info = env.step(act)
            seen.append({"action": act, "observation": obs})
            if info["won"] and won_step is None:
                won_step = i + 1
            if done:
                break
    finally:
        env.close()
    m, tr = r["metrics"], r.get("trajectory")
    if won_step != m["won_step"] or not len(seen) == len(r["actions"]) == m["steps"]:
        return f"{name}: won at {won_step} after {len(seen)} steps, recorded {m['won_step']} after {m['steps']}"
    if not done:
        return f"{name}: the game was not over after {len(seen)} steps"
    if tr and (tr["initial_observation"] != first or tr["steps"] != seen[:won_step]):
        return f"{name}: the stored run differs from the replay"
    return None


def check(folder: str, data_root=None, workers: int = 4) -> list:
    """The problems of a chunk. With data_root (the games), every episode is also played again."""
    ch, pool = load_chunk(folder), games()
    cfg, records, starts = ch["cfg"], ch["records"], ch["history"]["starts"]
    jobs, stream = jobs_of(cfg["chunk"], pool), plan(cfg["chunk"], pool)["stream"]
    goal = {g["task"]: g["goal"] for g in pool["stream"] + pool["heldout"]}
    bad, banks = [f"run.json: {x}" for x in deviations(cfg)], {}
    if set(jobs) - set(records):
        bad.append(f"{len(set(jobs) - set(records))} of {len(jobs)} episodes are missing")
    for k, r in records.items():
        if k not in jobs:
            bad.append(f"{k} is not in chunk {cfg['chunk']}")
            continue
        m, spec = r["metrics"], jobs[k]["bank"]
        if bool(m["won"]) != (m["won_step"] is not None) or r["solved"] != won(r, T_STAR):
            bad.append(f"{k}: won, won_step and solved disagree")
        limit = LIMIT[k[0]]
        if m["max_steps"] != limit or not len(r["actions"]) == m["steps"] == (m["won_step"] if m["won"] else limit):
            bad.append(f"{k}: {m['steps']} steps, but a game ends with the win or after {limit} steps")
        other = [f for f in ("model", "prompt", "t_star", "temperature", "max_tokens", "min_tokens", "history_length")
                 if m.get(f) != cfg.get(f)]
        if other:
            bad.append(f"{k}: played with another {', '.join(other)} than run.json says")
        if m["attempt"] != starts[k]:
            bad.append(f"{k}: start {m['attempt']} was recorded, but starts.jsonl has {starts[k]}")
        if k[0] == "stream" and m["won"] != ("trajectory" in r):
            bad.append(f"{k}: a won stream game without its stored run, or the reverse")
        if not spec:
            if r["memory_sources"] or m["bank_size"]:
                bad.append(f"{k}: memory in a condition without memory")
            continue
        if spec not in banks:
            try:
                data = as_bytes(bank_lines(records, stream, spec))
            except KeyError:
                data = b""
                bad.append(f"the bank after {spec} games was used before its stream games were finished")
            path = bank_path(folder, spec)
            if not os.path.exists(path) or open(path, "rb").read() != data:
                bad.append(f"{os.path.basename(path)} is not the bank that the records give")
            banks[spec] = (hashlib.sha256(data).hexdigest(), parse_bank(data))
        sha, bank = banks[spec]
        if m["bank_sha256"] != sha or m["bank_size"] != len(bank):
            bad.append(f"{k}: played with another bank")
        want = A.choose_memory(k[2], goal[k[2]], "retrieved_task", cfg["chunk"], bank)[1] if bank else []
        if r["memory_sources"] != want:
            bad.append(f"{k}: the shown runs are not the ones the rule picks")
            continue
        last = [len(b["steps"]) - 1 for t in want for b in bank if b["task"] == t]
        if [s[-1] for s in m["shown_steps"]] != last or sum(map(len, m["shown_steps"])) != m.get("self_steps_shown", 0):
            bad.append(f"{k}: the list of shown steps does not fit the shown runs")
    if data_root:
        todo = [(data_root, r) for k, r in records.items() if k in jobs]
        check_games({r["task"] for _, r in todo}, data_root, pool)
        with mp.get_context("spawn").Pool(workers, maxtasksperchild=EPISODES_PER_WORKER) as p:
            bad += [x for x in p.imap_unordered(replay, todo) if x]
    return bad


def cmd_check(a) -> int:
    n, bad = len(read_records(a.folder)), check(a.folder, a.data_root, a.workers)
    print(f"{n} episodes checked" + (" and replayed" if a.data_root else "") + f", {len(bad)} problems")
    for x in bad[:20]:
        print(" ", x)
    return 1 if bad else 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Growing-bank study on a local vLLM model")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("run")
    s.add_argument("--chunk", type=int, required=True, help=f"1..{CHUNKS}")
    s.add_argument("--out", required=True, help="folder of this chunk; the same folder continues a stopped run")
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
    s.add_argument("--server-command", required=True, help="file with the exact command that started vLLM")
    s.add_argument("--parallel", type=int, default=32)
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("summary")
    s.add_argument("folder")
    s.set_defaults(f=cmd_summary)
    s = sub.add_parser("decide")
    s.add_argument("folders", nargs="+")
    s.add_argument("--data-root", help="the games; without them there is no registered answer")
    s.add_argument("--workers", type=int, default=4)
    s.set_defaults(f=cmd_decide)
    s = sub.add_parser("check")
    s.add_argument("folder")
    s.add_argument("--data-root")
    s.add_argument("--workers", type=int, default=4)
    s.set_defaults(f=cmd_check)
    a = ap.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
