"""Runner for the place-or-procedure test: does a walkthrough help through the places it names or through its steps?
Plan, arms, thresholds and the decision table: ../PLACE_PLAN.md.

The 134 `valid_unseen` games of ../UNSEEN_PLAN.md, the two walkthroughs `retrieved_task` showed there
(../data/unseen_blocks.csv, seed 0), the V6 game loop and prompt (`rule_agent.episode`, `--prompt v6`), unchanged. New:
the player is an OpenAI model called through the API, and four of the six arms rewrite the same two walkthroughs.

- `none`: no memory block.
- `placebo`: V6 filler of the length of the `full` block.
- `full`: the two walkthroughs, as `retrieved_task` in #499.
- `masked`: the same walkthroughs, the place where the object was found written as P (`loc_masked` of #357).
- `stale`: the same walkthroughs, that place replaced by another receptacle of the walkthrough's room (`loc_stale` of #357).
- `places_only`: for each walkthrough its task line and the place where its object was found, no steps.

Every block except `none` is padded with the V6 filler (filler first) to the token length of the `full` block of the
same game; tokens are counted with the player's tokenizer family (tiktoken `o200k_base`). A `stale` block that is longer
than `full` cannot be padded down; its length difference is recorded.

    python place_agent.py blocks --out blocks.jsonl                                 # no model, no game engine needed
    python place_agent.py batch --games unseen --repeats 3 --out batch.jsonl
    python place_agent.py run --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1 \\
        --model gpt-6-luna --workers 4 --stop-usd 38 --spent-before <USD spent on this study before this run>
    python place_agent.py status --batch batch.jsonl --records records.jsonl
    python place_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1

`run` resumes: jobs with a record are skipped, error records are played again. It stops starting new games when the
study's OpenAI spend (counted from the API token counters of every call, at the prices below) reaches `--stop-usd`, or
when a file `<records>.STOP` exists. The API key is read from the environment variable OPENAI_API_KEY and is never
written anywhere.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
from multiprocessing import get_context

import importlib.util

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stale_blocks as S  # noqa: E402


def _load(name: str, path: str):
    """A private copy of a runner (with its own copy of the V6 agent), so that the changes below stay in it."""
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod            # worker processes look the functions up by module name
    spec.loader.exec_module(mod)
    return mod


R = _load("place_rule_agent", os.path.join(HERE, "rule_agent.py"))

A = R.A
PROGRAM = "place-or-procedure-v1"
ARMS = ("none", "placebo", "full", "masked", "stale", "places_only")
DATA = os.path.join(R.RULE_V2, "data")
GAMES = os.path.join(DATA, "unseen_games.json")
TABLE = os.path.join(DATA, "unseen_blocks.csv")
PILOT_GAMES = 20                                   # RULE-V2 games (rooms the bank knows), never the 134 test games
PILOT_ALL_ARMS = 10                                # the first 10 in all arms, the other 10 in `none` and `full` only
SEED = 0                                           # the walkthrough pair and the stale draw, as in #499 and #357
T_STAR, MAX_STEPS = 20, 50
# USD per 1M tokens (input, cached input, output), https://developers.openai.com/api/docs/pricing, read 2026-12-21.
PRICES = {"gpt-6-luna": (0.10, 0.01, 0.50), "gpt-4o-mini": (0.15, 0.075, 0.60), "gpt-5.4-nano": (0.20, 0.02, 1.25),
          "gpt-6.3-astra": (8.00, 0.40, 40.00)}
API = "https://api.openai.com/v1/chat/completions"
PLAYER = {"model": None, "temperature": 0.7, "reasoning_effort": None, "max_tokens": 2048}
PLACE_LINE = "The {obj} was found at {places}."

# --- tokens --------------------------------------------------------------------------------------------------------
_ENC: dict = {}


def count_tokens(text: str) -> int:
    if "enc" not in _ENC:
        import tiktoken
        _ENC["enc"] = tiktoken.get_encoding("o200k_base")
    return len(_ENC["enc"].encode(text, disallowed_special=()))


A.count_tokens = count_tokens          # placebo_items and padded_items look it up at call time


# --- games and the shown walkthroughs ------------------------------------------------------------------------------
_CACHE: dict = {}


def bank() -> dict:
    if "bank" not in _CACHE:
        if not getattr(A, "BANK", None):
            A.init(getattr(A, "DATA_ROOT", None), R.V6_BANK, None)
        _CACHE["bank"] = {b["task"]: b for b in A.BANK}
        _CACHE["stats"] = S.bank_stats(A.BANK)
    return _CACHE["bank"]


def unseen_games() -> list:
    if "unseen" not in _CACHE:
        with open(GAMES, encoding="utf-8") as f:
            _CACHE["unseen"] = json.load(f)["games"]
    return _CACHE["unseen"]


def unseen_pairs() -> dict:
    """task -> [source_1, source_2] of the `retrieved_task` rows of #499."""
    if "pairs" not in _CACHE:
        with open(TABLE, encoding="utf-8", newline="") as f:
            _CACHE["pairs"] = {r["task"]: [r["source_1"], r["source_2"]] for r in csv.DictReader(f)
                               if r["arm"] == "retrieved_task"}
    return _CACHE["pairs"]


def pilot_tasks() -> list:
    """PILOT_GAMES of the 300 RULE-V2 games, drawn with a fixed seed. Their rooms are in the bank; they only test the
    format, the cost and the blocks, and never enter the analysis."""
    tasks = sorted(R.units())
    return random.Random(A._h(PROGRAM, "pilot")).sample(tasks, PILOT_GAMES)        # in draw order: types mixed


def shown(task: str, goal: str) -> list:
    """The two bank walkthroughs of `retrieved_task`: the #499 table for the 134 games, the V6 rule otherwise."""
    b = bank()
    if task in unseen_pairs():
        return [b[s] for s in unseen_pairs()[task]]
    A.BLOCK_INFO.clear()
    _, sources = A.choose_memory(task, goal, "retrieved_task", SEED, A.BANK)
    A.BLOCK_INFO.clear()
    return [b[s] for s in sources]


# --- blocks --------------------------------------------------------------------------------------------------------
def places_text(entry: dict) -> str:
    """The places-only item of one walkthrough: its task line and where its object was found, in the walkthrough's own
    words (`countertop 2`). A two-object walkthrough can name two places."""
    obj = S.target_and_dest(entry["task"])[0]
    ps = [p for p, _ in S.places(entry)]
    if not ps:
        raise ValueError(f"no take of the target in {entry['task']}")
    return "\n".join([f"Task: {A.goal_of(entry['initial_observation'])}.",
                      PLACE_LINE.format(obj=obj, places=" and at ".join(ps))])


def block(task: str, goal: str, arm: str) -> tuple:
    """(block or None, sources, metrics) of one game and arm. The block is the same in every repeat."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not one of {ARMS}")
    if arm == "none":
        return None, [], {"target_tokens": None, "content_tokens": 0, "stale_places": None}
    entries = shown(task, goal)
    full = A.wrap([A.render(e) for e in entries])
    target = count_tokens(full)
    m = {"target_tokens": target, "stale_places": None}
    if arm == "full":
        out, m["content_tokens"] = full, target
    elif arm == "placebo":
        out, m["content_tokens"] = A.wrap(A.placebo_items(target)), 0
    elif arm == "places_only":
        contents = [places_text(e) for e in entries]
        out, m["content_tokens"] = A.wrap(A.padded_items(contents, target)), count_tokens(A.wrap(contents))
    else:
        s_arm = "loc_masked" if arm == "masked" else "loc_stale"
        contents, info = [], []
        for e in entries:
            choice = S.choose_stale(e, _CACHE["stats"], task, SEED)
            new, counts = S.rewrite(e, s_arm, choice)
            contents.append(A.render(new))
            info.append([{"P": c["P"], "shown_as": S.SYMBOL if arm == "masked" else c["R"],
                          "relax_level": c["relax_level"], "mentions_changed": n} for c, n in zip(choice, counts)])
        header = S.DEFINITION + "\n" if arm == "masked" else ""
        extra = count_tokens(header + A.wrap(contents)) - count_tokens(A.wrap(contents)) if header else 0
        out = header + A.wrap(A.padded_items(contents, target - extra))
        m["content_tokens"], m["stale_places"] = count_tokens(header + A.wrap(contents)), info
    m["block_tokens"] = count_tokens(out)
    m["length_diff"] = round(m["block_tokens"] / target - 1, 4)
    return out, [] if arm == "placebo" else [e["task"] for e in entries], m


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """rule_agent.select for this program; rule_agent.episode looks it up at call time."""
    blk, sources, m = block(task, goal, arm)
    sfx = R.suffix(blk, mode)
    return {"block": blk, "sources": sources, "suffix": sfx, "memory_tokens": 0 if blk is None else count_tokens(sfx),
            "metrics": {"place_" + k: v for k, v in m.items()}}


R.select = select


# --- the player: OpenAI chat completions ---------------------------------------------------------------------------
USAGE: dict = {}
ANSWERS: list = []
RUN: dict = {"answers_dir": None, "keep_prompts": False}
_SPEND = {"file": None, "before": 0.0, "stop": None, "read_at": 0.0, "value": 0.0}


class Stop(RuntimeError):
    """The study's spend reached the stop line: the game ends as an error and is not counted."""


def redact(text: str) -> str:
    return re.sub(r"sk-[A-Za-z0-9_\-\*]{4,}", "sk-<redacted>", str(text))


def cost(model: str, inp: int, cached: int, out: int) -> float:
    pi, pc, po = PRICES[model]
    return ((inp - cached) * pi + cached * pc + out * po) / 1e6


def spent() -> float:
    """USD spent by this study: the sum before this run plus every call in the spend file of this run."""
    if _SPEND["file"] is None:
        return _SPEND["before"]
    if time.time() - _SPEND["read_at"] > 15:
        total = 0.0
        if os.path.exists(_SPEND["file"]):
            with open(_SPEND["file"], encoding="utf-8") as f:
                total = sum(json.loads(x)["usd"] for x in f if x.strip())
        _SPEND.update(value=total, read_at=time.time())
    return _SPEND["before"] + _SPEND["value"]


def log_spend(model: str, u: dict) -> None:
    usd = cost(model, u.get("prompt_tokens", 0), (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0),
               u.get("completion_tokens", 0))
    if _SPEND["file"]:
        with open(_SPEND["file"], "a", encoding="utf-8") as f:     # one short line per call, O_APPEND
            f.write(json.dumps({"t": round(time.time(), 1), "model": model, "usd": usd}) + "\n")
    _SPEND["value"] += usd


def call_openai(body: dict, timeout: int = 180) -> dict:
    """One request with retries on rate limits, server errors and timeouts. Errors never carry the key."""
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        raise A.ServerError("OPENAI_API_KEY is not set")
    last = None
    for attempt in range(8):
        req = urllib.request.Request(API, method="POST", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
        try:
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.load(r)
        except urllib.error.HTTPError as e:
            msg = redact(e.read().decode("utf-8", "replace")[:300])
            last = f"HTTP {e.code}: {msg}"
            if e.code not in (408, 409, 429, 500, 502, 503, 504):
                raise A.ServerError(last) from None
            wait = float(e.headers.get("retry-after") or 0) or min(60, 2 ** attempt)
        except Exception as e:  # noqa: BLE001  timeouts, resets
            last, wait = redact(repr(e))[:300], min(60, 2 ** attempt)
        time.sleep(wait + random.random())
    raise A.ServerError(f"OpenAI failed 8 times: {last}")


def fake_openai(body: dict, timeout: int = 0) -> dict:
    """A dry run without the API: the first admissible action of the prompt, zero tokens. Only with --fake."""
    m = re.search(r"admissible actions of the current situation are: \[\s*'([^']+)'", body["messages"][0]["content"])
    act = m.group(1) if m else "look"
    return {"usage": {"prompt_tokens": 0, "completion_tokens": 0},
            "choices": [{"message": {"content": f"<think>dry run</think><action>{act}</action>"}, "finish_reason": "stop"}]}


def chat(prompt: str, seed: int) -> tuple:
    """rule_agent.episode's model call: (text, tokens, empty retries, finish reason). Counts the usage of every call."""
    if PLAYER["model"] not in PRICES:
        raise A.ServerError(f"no price for {PLAYER['model']}")
    if _SPEND["stop"] is not None and spent() >= _SPEND["stop"]:
        raise Stop(f"spend {spent():.2f} USD reached the stop line {_SPEND['stop']}")
    body = {"model": PLAYER["model"], "messages": [{"role": "user", "content": prompt}],
            "max_completion_tokens": PLAYER["max_tokens"], "seed": seed}
    if PLAYER["temperature"] is not None:
        body["temperature"] = PLAYER["temperature"]
    if PLAYER["reasoning_effort"]:
        body["reasoning_effort"] = PLAYER["reasoning_effort"]
    empty = 0
    for attempt in range(4):
        j = call_openai(body)
        u = j.get("usage") or {}
        log_spend(PLAYER["model"], u)
        USAGE["calls"] = USAGE.get("calls", 0) + 1
        USAGE["input"] = USAGE.get("input", 0) + u.get("prompt_tokens", 0)
        USAGE["cached"] = USAGE.get("cached", 0) + (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        USAGE["output"] = USAGE.get("output", 0) + u.get("completion_tokens", 0)
        USAGE["reasoning"] = USAGE.get("reasoning", 0) + (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        choice = j["choices"][0]
        text = choice["message"].get("content") or ""
        if text.strip():
            ANSWERS.append({"prompt_tokens": u.get("prompt_tokens"), "text": text, "finish": choice.get("finish_reason"),
                            **({"prompt": prompt} if RUN.get("keep_prompts") else {})})
            return text, u.get("prompt_tokens", 0) + u.get("completion_tokens", 0), empty, choice.get("finish_reason")
        empty += 1
        body["seed"] = seed + 7919 * (attempt + 1)
    ANSWERS.append({"prompt_tokens": None, "text": "", "finish": "empty"})
    return "", 0, empty, None


A.chat = chat


# --- episodes ------------------------------------------------------------------------------------------------------
_EPISODE = R.episode


def episode(job: dict) -> dict:
    """rule_agent.episode with the usage, the cost and the repeat in the record; the answers go next to the records."""
    USAGE.clear()
    ANSWERS.clear()
    rec = _EPISODE(job)
    rec["repeat"] = job["repeat"]
    if "error" in rec:
        return rec
    u = dict(USAGE)
    rec["metrics"].update(usage=u, cost_usd=round(cost(PLAYER["model"], u.get("input", 0), u.get("cached", 0),
                                                        u.get("output", 0)), 6),
                          player=dict(PLAYER), program=PROGRAM, runner_sha256=R.sha256(os.path.abspath(__file__)))
    if len(ANSWERS) != rec["metrics"]["steps"]:
        return {**{k: rec[k] for k in ("unit", "arm", "seed", "repeat")}, "error": f"{len(ANSWERS)} answers in "
                f"{rec['metrics']['steps']} steps"}
    if RUN["answers_dir"]:
        name = hashlib.sha256(f"{job['unit']}|{job['arm']}".encode()).hexdigest()[:16]
        with open(os.path.join(RUN["answers_dir"], name + ".json"), "w", encoding="utf-8") as f:
            json.dump({"unit": job["unit"], "arm": job["arm"], "answers": ANSWERS}, f)
    return rec


MAX_WORKERS = 4                                    # the maintainer's computer: at most 4 games at a time


def init_worker(data_root: str, cfg: dict) -> None:
    if hasattr(os, "nice"):
        os.nice(19 - os.nice(0))                       # lowest priority
    A.init(data_root, R.V6_BANK, None)
    bank()
    PLAYER.update(cfg["player"])
    A.CFG.update(model=PLAYER["model"], temperature=PLAYER["temperature"], max_tokens=PLAYER["max_tokens"],
                 min_tokens=None)
    R.CFG.update(mode="v6", t_star=T_STAR, max_steps=cfg["max_steps"])
    _SPEND.update(file=cfg["spend_file"], before=cfg["spent_before"], stop=cfg["stop_usd"])
    RUN["answers_dir"], RUN["keep_prompts"] = cfg["answers_dir"], cfg.get("keep_prompts", False)
    if cfg.get("fake"):
        globals()["call_openai"] = fake_openai


# --- jobs ----------------------------------------------------------------------------------------------------------
def tasks_of(which: str) -> list:
    if which == "unseen":
        return [g["task"] for g in unseen_games()]
    if which == "pilot":
        return pilot_tasks()
    raise ValueError("games: unseen or pilot")


def pilot_jobs() -> list:
    """One play: the first PILOT_ALL_ARMS pilot games in all arms, the others in `none` and `full`, arms of a game together."""
    rng = random.Random(A._h(PROGRAM, "pilot", "order"))
    out = []
    for i, t in enumerate(pilot_tasks()):
        arms = list(ARMS if i < PILOT_ALL_ARMS else ("none", "full"))
        rng.shuffle(arms)
        out += [{"unit": f"pilot1~{t}", "task": t, "arm": a, "seed": SEED, "repeat": 1} for a in arms]
    return out


def jobs_for(tasks: list, repeats: int, prefix: str) -> list:
    """Repeat by repeat; within a repeat the games in a seeded random order, the six arms of a game next to each other
    in a seeded random order. A stopped run therefore leaves whole repeats behind it."""
    out = []
    for r in range(1, repeats + 1):
        rng = random.Random(A._h(PROGRAM, prefix, "order", r))
        order = list(tasks)
        rng.shuffle(order)
        for t in order:
            arms = list(ARMS)
            rng.shuffle(arms)
            out += [{"unit": f"{prefix}{r}~{t}", "task": t, "arm": a, "seed": SEED, "repeat": r} for a in arms]
    return out


def key(j: dict) -> tuple:
    return j["unit"], j["arm"]


def read_jsonl(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def cmd_blocks(a) -> int:
    """Every block of the 134 games, built without a model or a game engine (the goals are in unseen_games.json).
    The pilot games' blocks are built while they are played: their goals are read from the game."""
    A.init(None, R.V6_BANK, None)
    bank()
    n = 0
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for g in unseen_games():
            for arm in ARMS:
                blk, sources, m = block(g["task"], g["goal"], arm)
                f.write(json.dumps({"task": g["task"], "arm": arm, "sources": sources, "block": blk, **m}) + "\n")
                n += 1
    print(f"{n} blocks -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def cmd_batch(a) -> int:
    jobs = jobs_for(tasks_of(a.games), a.repeats, "pp") if a.games == "unseen" else pilot_jobs()
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(j) + "\n" for j in jobs)
    print(f"{len(jobs)} jobs -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def cmd_run(a) -> int:
    if a.model not in PRICES:
        sys.exit(f"no price for {a.model}; prices: {sorted(PRICES)}")
    if a.fake and not a.out.endswith(".fake.jsonl"):
        sys.exit("a dry run writes only to a file named *.fake.jsonl")
    if not a.fake and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is not set")
    if not 1 <= a.workers <= MAX_WORKERS:
        sys.exit(f"at most {MAX_WORKERS} games at a time")
    jobs = read_jsonl(a.batch)
    done = {key(r) for r in read_jsonl(a.out) if "error" not in r}
    todo = [j for j in jobs if key(j) not in done][: a.limit]
    answers = a.out + ".answers"
    os.makedirs(answers, exist_ok=True)
    cfg = {"player": {"model": a.model, "temperature": None if a.no_temperature else a.temperature,
                      "reasoning_effort": a.reasoning_effort, "max_tokens": a.max_tokens},
           "max_steps": a.max_steps, "spend_file": a.out + ".spend.jsonl", "spent_before": a.spent_before,
           "stop_usd": a.stop_usd, "answers_dir": answers, "keep_prompts": a.keep_prompts, "fake": a.fake}
    init_worker(a.data_root, cfg)                       # the dispatcher reads the spend the same way
    print(f"{len(todo)} of {len(jobs)} jobs to play; spent so far {spent():.2f} USD, stop at {a.stop_usd}", flush=True)
    stop_file = a.out + ".STOP"

    def feed():
        for j in todo:
            _SPEND["read_at"] = 0.0
            if os.path.exists(stop_file) or spent() >= a.stop_usd:
                print(f"no new games: {'STOP file' if os.path.exists(stop_file) else 'spend line'}; "
                      f"spent {spent():.2f} USD", flush=True)
                return
            yield j

    n = err = 0
    with get_context("fork").Pool(a.workers, initializer=init_worker, initargs=(a.data_root, cfg),
                                  maxtasksperchild=20) as pool:
        with open(a.out, "a", encoding="utf-8", newline="\n") as f:
            for rec in pool.imap_unordered(episode, feed(), chunksize=1):
                f.write(json.dumps(rec) + "\n")
                f.flush()
                n += 1
                err += "error" in rec
                if n % 25 == 0:
                    _SPEND["read_at"] = 0.0
                    print(f"{n} played ({err} errors), spent {spent():.2f} USD", flush=True)
    _SPEND["read_at"] = 0.0
    print(f"end: {n} played ({err} errors), spent {spent():.2f} USD", flush=True)
    return 0


def cmd_status(a) -> int:
    jobs, recs = read_jsonl(a.batch), read_jsonl(a.records)
    ok = {key(r): r for r in recs if "error" not in r}
    for r in range(1, max(j["repeat"] for j in jobs) + 1):
        mine = [j for j in jobs if j["repeat"] == r]
        print(f"repeat {r}: {sum(key(j) in ok for j in mine)} of {len(mine)} played")
    usd = sum(x["metrics"].get("cost_usd", 0) for x in ok.values())
    print(f"errors in file {sum('error' in r for r in recs)}; cost of the kept records {usd:.2f} USD")
    return 0


def replay_one(rec: dict) -> dict:
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task = rec["unit"].split("~", 1)[1]
    game = os.path.join(A.DATA_ROOT, *task.split("/"), "game.tw-pddl")
    env = textworld.gym.make(textworld.gym.register_game(game, textworld.EnvInfos(won=True),
                                                         max_episode_steps=len(rec["actions"]) + 1,
                                                         wrappers=[AlfredDemangler(), AlfredInfos]))
    try:
        env.reset()
        won_step = None
        for i, act in enumerate(rec["actions"]):
            _o, _r, done, info = env.step(act)
            if info["won"] and won_step is None:
                won_step = i + 1
            if done:
                break
    finally:
        env.close()
    same = won_step == rec["metrics"]["won_step"]
    return {"unit": rec["unit"], "arm": rec["arm"], "same": same, "won_step": won_step,
            "recorded": rec["metrics"]["won_step"]}


def _init_replay(data_root: str) -> None:
    A.DATA_ROOT = data_root


def cmd_replay(a) -> int:
    recs = [r for r in read_jsonl(a.records) if "error" not in r]
    with get_context("fork").Pool(min(a.workers, MAX_WORKERS), initializer=_init_replay, initargs=(a.data_root,)) as pool:
        out = pool.map(replay_one, recs, chunksize=4)
    bad = [x for x in out if not x["same"]]
    with open(a.records + ".replay.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(x) + "\n" for x in out)
    print(f"replayed {len(out)}: {len(out) - len(bad)} the same, {len(bad)} differ")
    return 1 if bad else 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="place_agent.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("blocks")
    s.add_argument("--out", required=True)
    s = sub.add_parser("batch")
    s.add_argument("--out", required=True)
    s.add_argument("--games", default="unseen", choices=("unseen", "pilot"))
    s.add_argument("--repeats", type=int, default=1)
    s = sub.add_parser("run")
    s.add_argument("--batch", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--model", required=True)
    s.add_argument("--temperature", type=float, default=0.7)
    s.add_argument("--no-temperature", action="store_true", help="for models that take no temperature")
    s.add_argument("--reasoning-effort", default=None)
    s.add_argument("--max-tokens", type=int, default=2048)
    s.add_argument("--max-steps", type=int, default=MAX_STEPS)
    s.add_argument("--workers", type=int, default=4)
    s.add_argument("--stop-usd", type=float, required=True)
    s.add_argument("--spent-before", type=float, required=True)
    s.add_argument("--keep-prompts", action="store_true", help="also keep every prompt (pilot only: large)")
    s.add_argument("--fake", action="store_true", help="dry run without the API (records end in .fake.jsonl)")
    s.add_argument("--limit", type=int, default=None, help="play only the first N jobs that are left")
    s = sub.add_parser("status")
    s.add_argument("--batch", required=True)
    s.add_argument("--records", required=True)
    s = sub.add_parser("replay")
    s.add_argument("--records", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=4)
    a = p.parse_args(argv)
    return {"blocks": cmd_blocks, "batch": cmd_batch, "run": cmd_run, "status": cmd_status, "replay": cmd_replay}[a.cmd](a)


for _f in (episode, replay_one):
    _f.__module__ = __name__


if __name__ == "__main__":
    sys.exit(main())
