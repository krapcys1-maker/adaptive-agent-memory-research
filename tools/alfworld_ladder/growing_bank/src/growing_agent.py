"""Growing-bank study: does an agent keep getting better as it collects its own successful runs? See ../PLAN.md.

One chunk = one random stream of 300 games plus its tests on held-out games = 1,320 episodes.

    python growing_agent.py run --chunk 3 --out runs/chunk-3 --data-root $ALFWORLD_DATA/json_2.1.1 --parallel 32
    python growing_agent.py summary runs/chunk-3                  # one chunk, any time
    python growing_agent.py check runs/chunk-3 [--data-root ...]  # CPU: banks, shown runs and (with the games) replay
    python growing_agent.py decide runs/chunk-*                   # the registered test, only with all 8 chunks

It imports the RULE-V2 runner (../../rule_v2/src/rule_agent.py) unchanged for the prompts, the retrieval rule, the
trimming and padding of own runs, the model calls and the game loop. What it adds:

- The bank a game sees depends only on its place in the stream. The stream is played in rounds. Every game of a round
  sees the bank left by the rounds before it, and a round starts only when the previous one is complete. Wins enter
  the bank in stream order, not in the order in which parallel episodes happen to finish.
- A server failure or an empty answer ends the episode as an error. It is written to errors.jsonl and played again
  from the start. It is never a step and never a loss.
- Each worker process plays 20 episodes and is then replaced, because TextWorld keeps a 34.7 MB library copy per
  loaded game until its process exits. A worker that dies costs only the episode it was playing.
- A stopped run continues with the same command. Finished episodes are kept, the banks are built again from the
  records, and the run stops if a bank differs from the file written before.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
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
STREAM_CONDS = ("grow", "none")
EVAL_CONDS = ("none", "placebo", "grow@50", "grow@150", "grow@300", "nomem@300")
N_JOBS = N_STREAM * len(STREAM_CONDS) + N_HELDOUT * len(EVAL_CONDS)
PRIMARY = ("grow@300", "grow@50")
SECONDARY = (("grow@300", "none"), ("grow@300", "placebo"), ("grow@300", "grow@150"), ("grow@300", "nomem@300"))
FLAT = 0.08                          # the growth that the published runs lead us to expect (PLAN.md)
T975 = {1: 12.706, 2: 4.303, 3: 3.182, 4: 2.776, 5: 2.571, 6: 2.447, 7: 2.365}
T_STAR, MAX_STEPS = 20, 50
EPISODES_PER_WORKER = 20
MAX_TRIES = 5                        # per episode and call of `run`
GAMES_FILE = os.path.join(BASE, "data", "games.json")
GAMES_SHA256 = "630ed47dbb284a1cd69581c15aafc5a2f20fd82ddb1a470bbb107d78f09bd56a"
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
    """{key: job} of one chunk, key = (phase, cond, task). `bank` = (which stream, after how many games) or None."""
    p, out = plan(chunk, pool), {}

    def add(phase, cond, task, bank, **extra):
        arm = cond if cond in ("none", "placebo") else "retrieved_self" if bank else "none"
        # Held-out conditions share the sampling seeds of a game, so two banks that show the same runs get the same
        # luck. The two streams do not: their first round is the same prompt twice and shows the noise of a repeat.
        unit = f"{PROGRAM}-{phase}" + (f"-{cond}" if phase == "stream" else "") + f"~{task}"
        out[(phase, cond, task)] = {"key": [phase, cond, task], "unit": unit, "task": task, "arm": arm,
                                    "seed": chunk, "bank": bank, "chunk": chunk, **extra}

    for i, task in enumerate(p["stream"]):
        start = max([0] + [e for e in ENDS if e <= i])
        for cond in STREAM_CONDS:
            add("stream", cond, task, ("grow", start) if cond == "grow" and start else None, position=i + 1)
    for task in p["heldout"]:
        for cond in EVAL_CONDS:
            source, _, n = cond.partition("@")
            add("eval", cond, task, (source, int(n)) if n else None)
    return out


def bank_lines(records: dict, stream: list, source: str, n: int) -> list:
    """The bank after the first n stream games: the won ones, in stream order. `source` is grow, or nomem for the wins
    of the stream played without memory."""
    out = []
    for task in stream[:n]:
        r = records[("stream", "none" if source == "nomem" else source, task)]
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
_CHAT = A.chat
_NOW = {"multi": 0, "seed_shift": 0}
_BANK: dict = {"sha": None, "bank": []}
_REF_BANK: list = []


def _chat(prompt: str, seed: int) -> tuple:
    """A.chat, except that an answer that stays empty ends the episode instead of becoming a step. Counts answers
    with more than one action (the parser plays the last one)."""
    text, used, n_empty, finish = _CHAT(prompt, (seed + _NOW["seed_shift"]) % (2 ** 31))
    if not text.strip():
        raise EmptyAnswer(f"{n_empty} empty answers")
    _NOW["multi"] += len(ACTION_TAG.findall(text)) > 1
    return text, used, n_empty, finish


def init_worker(data_root: str, prompt: str) -> None:
    A.init(data_root, R.V6_BANK, None)
    _REF_BANK[:] = A.BANK
    R.CFG.update(mode=prompt, t_star=T_STAR, max_steps=MAX_STEPS)
    A.chat = _chat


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
    _NOW.update(multi=0, seed_shift=104729 * job.get("empties", 0))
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
             bank_sha256=job.get("bank_sha256"), shown_same_type=sum(b["type"] == A.ttype_of(task) for b in shown),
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
def read_records(folder: str, repair: bool = False) -> dict:
    """{key: record}. With `repair`, a last line torn by a crash is moved to records.torn.jsonl."""
    path, out = os.path.join(folder, "records.jsonl"), {}
    if not os.path.exists(path):
        return out
    raw = open(path, "rb").read()
    good = raw[: raw.rfind(b"\n") + 1]
    if good != raw and repair:
        with open(os.path.join(folder, "records.torn.jsonl"), "ab") as f:
            f.write(raw[len(good):] + b"\n")
        with open(path, "r+b") as f:
            f.truncate(len(good))
    for line in good.decode("utf-8").split("\n")[:-1]:
        r = json.loads(line)
        key = (r["phase"], r["cond"], r["task"])
        if key in out:
            raise ValueError(f"two records for {key} in {path}")
        out[key] = r
    return out


def append(path: str, row: dict) -> None:
    with open(path, "a", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(row) + "\n")
        f.flush()
        os.fsync(f.fileno())


def bank_path(folder: str, source: str, n: int) -> str:
    return os.path.join(folder, "banks", f"{source}-{n:03d}.jsonl")


def write_bank(folder: str, source: str, n: int, data: bytes) -> tuple:
    path = bank_path(folder, source, n)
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
    """{(source, n): (path, sha256)} of every bank whose stream games are all finished: written if new, compared with
    the records if it is already there."""
    out = {}
    for source, n in sorted({j["bank"] for j in jobs.values() if j["bank"]}):
        cond = "none" if source == "nomem" else source
        if all(("stream", cond, t) in records for t in stream[:n]):
            out[(source, n)] = write_bank(folder, source, n, as_bytes(bank_lines(records, stream, source, n)))
    return out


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
        return {"vllm": get("/version").get("version"), "models": sorted(models),
                "max_model_len": models.get(A.CFG["model"], {}).get("max_model_len")}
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
    return c["finish_reason"] == "stop" and "think" not in (c["message"]["content"] or "")


def settings(chunk: int, prompt: str, srv: dict) -> dict:
    return {"program": PROGRAM, "chunk": chunk, "model": A.CFG["model"], "prompt": prompt, "t_star": T_STAR,
            "max_steps": MAX_STEPS, **{k: A.CFG[k] for k in ("temperature", "max_tokens", "min_tokens",
                                                              "format_reminder", "history_length", "k")},
            "vllm": srv["vllm"], "max_model_len": srv["max_model_len"],
            "instrument_sha256": {os.path.relpath(f, R.LADDER).replace(os.sep, "/"): R.sha256(f) for f in INSTRUMENT}}


def check_games(tasks, data_root: str, pool: dict) -> None:
    sha = {g["task"]: g["sha256"] for g in pool["stream"] + pool["heldout"]}
    for t in sorted(tasks):
        path = os.path.join(data_root, *t.split("/"), "game.tw-pddl")
        if not os.path.exists(path):
            sys.exit(f"missing game {t}: --data-root must be the json_2.1.1 folder that alfworld-download created")
        if R.sha256(path) != sha[t]:
            sys.exit(f"game {t} differs from the reference archive (json_2.1.2_tw-pddl)")


def ready(jobs: dict, records: dict, stream: list) -> list:
    """Keys that may start now, in order. The growing stream goes first (its current round only), then the stream
    without memory. The held-out games wait for both streams and then run in one mixed order, so no condition is
    tested earlier than another."""
    out, start = [], 0
    for end in ENDS:
        out = [k for t in stream[start:end] if (k := ("stream", "grow", t)) not in records]
        if out:
            break
        start = end
    out += [k for t in stream if (k := ("stream", "none", t)) not in records]
    return out or sorted((k for k in jobs if k not in records), key=lambda k: _key("eval-order", jobs[k]["chunk"], *k))


def read_errors(path: str) -> collections.Counter:
    """How often each episode has ended in an empty answer; a repeat then uses other sampling seeds."""
    n = collections.Counter()
    if os.path.exists(path):
        for x in open(path, encoding="utf-8"):
            if "EmptyAnswer" in x and x.endswith("\n"):
                n[tuple(json.loads(x)["key"])] += 1
    return n


def wait_for_server(minutes: int = 30) -> bool:
    end = time.time() + 60 * minutes
    while server() is None:
        if time.time() > end:
            return False
        print("the server does not answer, waiting", file=sys.stderr, flush=True)
        time.sleep(10)
    return True


def cmd_run(a) -> int:
    if not 1 <= a.chunk <= CHUNKS:
        sys.exit(f"--chunk must be 1..{CHUNKS}")
    # A slow episode is usually a losing one, so a tight time limit would drop losses. This one only catches a hang.
    os.environ.setdefault("LADDER_EPISODE_TIMEOUT", "21600")
    pool = games()
    jobs, stream = jobs_of(a.chunk, pool), plan(a.chunk, pool)["stream"]
    check_games({k[2] for k in jobs}, a.data_root, pool)
    srv = server()
    if srv is None:
        sys.exit(f"no vLLM server at {A.CFG['base_url']} (set LADDER_VLLM)")
    if A.CFG["model"] not in srv["models"]:
        sys.exit(f"the server offers {srv['models']}, not {A.CFG['model']} (set LADDER_MODEL)")
    if (srv["max_model_len"] or 0) < 16384:
        sys.exit("start vLLM with --max-model-len 16384 or more")
    if not answers_directly():
        sys.exit("the server has the model's thinking mode on; start it with "
                 "--default-chat-template-kwargs '{\"enable_thinking\": false}'")
    if A.CFG["model"] != MODEL:
        print(f"note: the registered test uses {MODEL}. Chunks of {A.CFG['model']} are a separate set.")
    os.makedirs(a.out, exist_ok=True)
    held = lock(a.out)
    now, cfg_path = settings(a.chunk, a.prompt, srv), os.path.join(a.out, "run.json")
    if os.path.exists(cfg_path):
        old = json.load(open(cfg_path, encoding="utf-8"))
        diff = [k for k in now if now[k] != old.get(k)]
        if diff:
            sys.exit(f"{a.out} was started with other settings: {diff}")
    else:
        with open(cfg_path, "w", encoding="utf-8", newline="\n") as f:
            json.dump(now, f, indent=1)
    records = read_records(a.out, repair=True)
    if set(records) - set(jobs):
        sys.exit(f"{a.out}/records.jsonl holds episodes that are not in chunk {a.chunk}")
    err_path, rec_path = os.path.join(a.out, "errors.jsonl"), os.path.join(a.out, "records.jsonl")
    empties, tries, gave_up = read_errors(err_path), collections.Counter(), None
    banks = sync_banks(a.out, jobs, records, stream)
    print(f"chunk {a.chunk}: {len(records)} of {len(jobs)} episodes done", flush=True)
    t0, n0 = time.time(), len(records)
    crew = Crew(a.parallel, (os.path.abspath(a.data_root), a.prompt))
    try:
        while len(records) < len(jobs):
            playing = crew.playing()
            todo = [] if gave_up else [k for k in ready(jobs, records, stream) if k not in playing]
            for key in todo[: a.parallel - len(playing)]:
                job = dict(jobs[key], empties=empties[key])
                if job["bank"]:
                    if job["bank"] not in banks:
                        banks = sync_banks(a.out, jobs, records, stream)
                    job["bank_path"], job["bank_sha256"] = banks[job["bank"]]
                crew.give(job)
            if not crew.playing():
                break
            failed = False
            for job, r in crew.results():
                key = tuple(job["key"])
                if "error" not in r:
                    append(rec_path, r)
                    records[key] = r
                    if len(records) % 20 == 0:
                        rate = (len(records) - n0) / (time.time() - t0) * 3600
                        print(f"{len(records)}/{len(jobs)} episodes, {rate:.0f} per hour", flush=True)
                    continue
                failed = True
                append(err_path, {**r, "time": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())})
                print("this episode will be played again:", r["error"], file=sys.stderr, flush=True)
                tries[key] += 1
                empties[key] += "EmptyAnswer" in r["error"]
                if tries[key] >= MAX_TRIES:
                    gave_up = f"{MAX_TRIES} failures of {key}"
            if failed and not gave_up and not wait_for_server():
                gave_up = "the server is down"
    finally:
        crew.close()
        append(os.path.join(a.out, "sessions.jsonl"),
               {"start": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t0)), "parallel": a.parallel,
                "hours": round((time.time() - t0) / 3600, 2), "episodes": len(records) - n0,
                "gpu": R.server_info()["gpu"]})
        held.close()
    if len(records) < len(jobs):
        print(f"stopped at {len(records)} of {len(jobs)} episodes: {gave_up}. The same command continues the run.")
        return 3
    print(f"chunk {a.chunk} is complete")
    return cmd_summary(argparse.Namespace(folder=a.out))


# --- results -----------------------------------------------------------------------------------------------------------
def won(r: dict, t: int) -> bool:
    ws = r["metrics"]["won_step"]
    return ws is not None and ws <= t


def share(rs: list, t: int = T_STAR):
    return round(sum(won(r, t) for r in rs) / len(rs), 4) if rs else None


def per_step(rs: list, field: str) -> float:
    return round(sum(r["metrics"][field] for r in rs) / max(1, sum(r["metrics"]["steps"] for r in rs)), 4)


def load_chunk(folder: str) -> tuple:
    return json.load(open(os.path.join(folder, "run.json"), encoding="utf-8")), read_records(folder)


def summarize(cfg: dict, records: dict) -> dict:
    jobs, stream = jobs_of(cfg["chunk"]), plan(cfg["chunk"])["stream"]
    by = {c: [r for k, r in records.items() if k[:2] == ("eval", c)] for c in EVAL_CONDS}
    out = {"chunk": cfg["chunk"], "model": cfg["model"], "episodes": len(records), "of": len(jobs),
           "complete": set(records) == set(jobs), "heldout": {}, "stream_by_round": [], "differences": {}}
    for c, rs in by.items():
        if not rs:
            continue
        kinds = collections.defaultdict(list)
        for r in rs:
            kinds[A.ttype_of(r["task"])].append(r)
        out["heldout"][c] = {
            "n": len(rs), "solved": share(rs), "solved_50": share(rs, MAX_STEPS),
            "solved_by_type": {k: share(v) for k, v in sorted(kinds.items())}, "bank": rs[0]["metrics"]["bank_size"],
            "shown_same_type": round(sum(r["metrics"]["shown_same_type"] for r in rs) / (A.CFG["k"] * len(rs)), 3),
            "untagged_per_step": per_step(rs, "untagged_not_truncated"), "truncated_per_step": per_step(rs, "truncated"),
            "invalid_per_step": per_step(rs, "invalid_actions"),
            "block_length_diff_max_abs": max(abs(r["metrics"].get("block_length_diff") or 0) for r in rs),
            "multi_action_answers": sum(r["metrics"]["multi_action_answers"] for r in rs),
            "empty_retries": sum(r["metrics"]["empty_retries"] for r in rs)}
    start = 0
    for end in ENDS:
        rs = {c: [records[k] for t in stream[start:end] if (k := ("stream", c, t)) in records] for c in STREAM_CONDS}
        out["stream_by_round"].append({"games": f"{start + 1}-{end}", "grow": share(rs["grow"]), "none": share(rs["none"]),
                                       "bank": rs["grow"][0]["metrics"]["bank_size"] if rs["grow"] else None})
        start = end
    for x, y in (PRIMARY,) + SECONDARY:
        if len(by[x]) == len(by[y]) == N_HELDOUT:
            out["differences"][f"{x} - {y}"] = {f"at_{t}": round(share(by[x], t) - share(by[y], t), 4)
                                                for t in (T_STAR, MAX_STEPS)}
    return out


def cmd_summary(a) -> int:
    s = summarize(*load_chunk(a.folder))
    print(json.dumps(s, indent=1))
    with open(os.path.join(a.folder, "summary.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(s, f, indent=1)
    return 0


def interval(d: list) -> dict:
    """Mean and 95% t interval over chunks: the chunk, not the game, is the unit."""
    n, mean = len(d), sum(d) / len(d)
    h = T975[n - 1] * math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1) / n)
    return {"mean": round(mean, 4), "ci95": [round(mean - h, 4), round(mean + h, 4)], "per_chunk": d}


def reading(lo: float, hi: float) -> str:
    if lo > 0:
        return "keeps learning" + (", by less than 8 points" if hi < FLAT else "")
    if hi < 0:
        return "gets worse"
    return "levels off (within 8 points)" if lo > -FLAT and hi < FLAT else "open"


def decide(chunks: list) -> dict:
    """chunks: [(run.json, records)]. The registered answer needs chunks 1-8, complete, with the registered model and
    one set of settings. Anything else gets the numbers without an answer."""
    sums = sorted((summarize(c, r) for c, r in chunks), key=lambda s: s["chunk"])
    full, problems = [s for s in sums if s["complete"]], []
    if [s["chunk"] for s in sums] != list(range(1, CHUNKS + 1)):
        problems.append(f"chunks {[s['chunk'] for s in sums]}, needed 1-{CHUNKS} once each")
    if len(full) != len(sums):
        problems.append("an incomplete chunk")
    # vLLM version and context length may differ between chunks: every comparison is made inside a chunk
    free = ("chunk", "vllm", "max_model_len")
    if len({json.dumps({k: v for k, v in c.items() if k not in free}, sort_keys=True) for c, _ in chunks}) != 1:
        problems.append("the chunks were run with different settings")
    if any(c["model"] != MODEL or c["prompt"] != "v6" for c, _ in chunks):
        problems.append(f"not the registered model and prompt ({MODEL}, v6)")
    out = {"program": PROGRAM, "chunks": [s["chunk"] for s in sums], "vllm": sorted({str(c["vllm"]) for c, _ in chunks}),
           "primary": None, "secondary": {}, "checks": {}}
    if 2 <= len(full) <= CHUNKS:
        for t in (T_STAR, MAX_STEPS):
            for pair in (PRIMARY,) + SECONDARY:
                name = " - ".join(pair)
                iv = interval([s["differences"][name][f"at_{t}"] for s in full])
                if pair == PRIMARY and t == T_STAR:
                    out["primary"] = {"difference": name, **iv}
                else:
                    out["secondary"][f"{name}, {t} steps"] = iv
        lead = [[q["grow"] - q["none"] for q in s["stream_by_round"]] for s in full]
        out["stream_lead_by_round"] = [round(sum(x) / len(x), 4) for x in zip(*lead)]
        rs = {c: [r for _, rec in chunks for k, r in rec.items() if k[:2] == ("eval", c)] for c in EVAL_CONDS}
        gap = abs(per_step(rs[PRIMARY[0]], "untagged_not_truncated") - per_step(rs[PRIMARY[1]], "untagged_not_truncated"))
        off = max(s["heldout"][c]["block_length_diff_max_abs"] for s in full for c in PRIMARY)
        base = share(rs["none"])
        out["checks"] = {"format_gap_per_step": round(gap, 4), "block_length_diff_max_abs": off, "none_solved": base}
        if gap > 0.03:
            problems.append("the two compared conditions differ in answer format by more than 0.03 per step")
        if off > 0.03:
            problems.append("a compared memory block is off its length by more than 3%")
        if not 0.15 <= base <= 0.85:
            problems.append("the share solved without memory is outside 0.15-0.85")
    out["problems"] = problems
    out["reading"] = reading(*out["primary"]["ci95"]) if not problems else "no registered answer"
    return out


def cmd_decide(a) -> int:
    print(json.dumps(decide([load_chunk(f) for f in a.folders]), indent=1))
    return 0


# --- check (CPU) ---------------------------------------------------------------------------------------------------------
def replay(job: tuple) -> str | None:
    """Plays the recorded actions again. Returns a description of the first mismatch."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    root, r = job
    game = os.path.join(root, *r["task"].split("/"), "game.tw-pddl")
    env = textworld.gym.make(textworld.gym.register_game(
        game, textworld.EnvInfos(won=True, admissible_commands=True), max_episode_steps=r["metrics"]["max_steps"],
        wrappers=[AlfredDemangler(), AlfredInfos]))
    name, won_step, seen = f"{r['phase']} {r['cond']} {r['task']}", None, []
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
    if tr and (tr["initial_observation"] != first or tr["steps"] != seen[:won_step]):
        return f"{name}: the stored run differs from the replay"
    return None


def check(folder: str, data_root=None, workers: int = 4) -> list:
    cfg, records = load_chunk(folder)
    pool = games()
    jobs, stream = jobs_of(cfg["chunk"], pool), plan(cfg["chunk"], pool)["stream"]
    goal = {g["task"]: g["goal"] for g in pool["stream"] + pool["heldout"]}
    bad, banks = [], {}
    for k, r in records.items():
        if k not in jobs:
            bad.append(f"{k} is not in chunk {cfg['chunk']}")
            continue
        m, spec = r["metrics"], jobs[k]["bank"]
        if bool(m["won"]) != (m["won_step"] is not None) or r["solved"] != won(r, T_STAR):
            bad.append(f"{k}: won, won_step and solved disagree")
        if k[0] == "stream" and m["won"] != ("trajectory" in r):
            bad.append(f"{k}: a won stream game without its stored run, or the reverse")
        if not spec:
            if r["memory_sources"] or m["bank_size"]:
                bad.append(f"{k}: memory in a condition without memory")
            continue
        if spec not in banks:
            try:
                data = as_bytes(bank_lines(records, stream, *spec))
            except KeyError:
                data = b""
                bad.append(f"bank {spec} was used before its stream games were finished")
            path = bank_path(folder, *spec)
            if not os.path.exists(path) or open(path, "rb").read() != data:
                bad.append(f"{os.path.basename(path)} is not the bank that the records give")
            banks[spec] = (hashlib.sha256(data).hexdigest(), parse_bank(data))
        sha, bank = banks[spec]
        if m["bank_sha256"] != sha or m["bank_size"] != len(bank):
            bad.append(f"{k}: played with another bank")
        want = A.choose_memory(k[2], goal[k[2]], "retrieved_task", cfg["chunk"], bank)[1] if bank else []
        if r["memory_sources"] != want:
            bad.append(f"{k}: the shown runs are not the ones the rule picks")
    if data_root:
        check_games({k[2] for k in records}, data_root, pool)
        with mp.get_context("spawn").Pool(workers, maxtasksperchild=EPISODES_PER_WORKER) as p:
            bad += [x for x in p.imap_unordered(replay, [(data_root, r) for r in records.values()]) if x]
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
    s.add_argument("--prompt", choices=R.PROMPTS, default="v6")
    s.add_argument("--parallel", type=int, default=32)
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("summary")
    s.add_argument("folder")
    s.set_defaults(f=cmd_summary)
    s = sub.add_parser("decide")
    s.add_argument("folders", nargs="+")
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
