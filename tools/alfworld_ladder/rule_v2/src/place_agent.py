"""Runner for the place-or-procedure test: does a walkthrough help through the place it names or through the rest of it?
Plan, arms, thresholds and the decision table: ../PLACE_PLAN.md. Linux or WSL only (the pool forks).

The 134 `valid_unseen` games of ../UNSEEN_PLAN.md, the two walkthroughs `retrieved_task` showed there
(../data/unseen_blocks.csv, seed 0), the V6 game loop and prompt (`rule_agent.episode`, `--prompt v6`), unchanged. New:
the player is an OpenAI model called through the API, and four of the six arms rewrite the same two walkthroughs.

- `none`: no memory block.
- `placebo`: V6 filler of the length of the `full` block.
- `full`: the two walkthroughs, as `retrieved_task` in #499.
- `masked`: the same walkthroughs, the place where the object was found written as P (P1 and P2 for two different
  places of one walkthrough), with one line that says so (`loc_masked` of #357, with distinct symbols).
- `stale`: the same walkthroughs, that place replaced by another receptacle of the walkthrough's room (`loc_stale` of #357).
- `places_only`: for each walkthrough its task line and the place where its object was found, no steps.

Every block except `none` is padded with the V6 filler (filler first) to the token length of the `full` block of the
same game (tiktoken `o200k_base`). A block longer than `full` cannot be padded down; its length difference is recorded.

    python place_agent.py blocks --out blocks.jsonl                    # no model, no game engine
    python place_agent.py freeze --games pilot --model gpt-6-luna --out pilot.manifest.json [--keep-prompts]
    python place_agent.py freeze --games unseen --model <pilot's choice> --repeats R --primary-steps S --out main.manifest.json
    python place_agent.py run --manifest M --out records.jsonl --ledger <study ledger> --data-root $ALFWORLD_DATA/json_2.1.1
    python place_agent.py status --manifest M --records records.jsonl --ledger <study ledger>
    python place_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1

Money: one ledger file for the whole study (every candidate, the pilot and the main run). Before every HTTP attempt the
runner reserves an upper bound of its cost; the answer's token counters settle it. A reservation that is never settled
(timeout, an answer without counters) stays counted. No attempt starts once settled spend plus open reservations reach
STOP_USD (38), and none may take them past HARD_USD (40). Only one run holds the ledger at a time. The API key is read
from the environment variable OPENAI_API_KEY and never written anywhere.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.request
import uuid
from multiprocessing import get_context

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
PLAN = os.path.join(R.RULE_V2, "PLACE_PLAN.md")
PILOT_GAMES = 20                                   # RULE-V2 games (rooms the bank knows), never the 134 test games
PILOT_ALL_ARMS = 10                                # the first 10 in all arms, the other 10 in `none` and `full` only
SEED = 0                                           # the walkthrough pair and the stale draw, as in #499 and #357
MAX_STEPS = 50
MAX_WORKERS = 4                                    # the maintainer's computer: at most 4 games at a time
STOP_USD, HARD_USD = 38.0, 40.0
# The maintainer's exception for this one study (reports/TABLICA, 21.12): a cheap OpenAI model as the player, tried in
# this order, within 40 USD for the whole study. A price alone never allows a model.
ALLOWED_PLAYERS = ("gpt-6-luna", "gpt-4o-mini", "gpt-5.4-nano")
# USD per 1M tokens (input, cached input, output), https://developers.openai.com/api/docs/pricing, read 2026-12-21.
PRICES = {"gpt-6-luna": (0.10, 0.01, 0.50), "gpt-4o-mini": (0.15, 0.075, 0.60), "gpt-5.4-nano": (0.20, 0.02, 1.25)}
API = "https://api.openai.com/v1/chat/completions"
PLACE_LINE = "The {obj} was found at {places}."
MASK_DEFINITION = "P, P1 and P2 stand for hidden names of the places where the object was found."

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
    """PILOT_GAMES of the 300 RULE-V2 games, drawn with a fixed seed, in draw order (task types mixed). Their rooms are
    in the bank; they never enter the analysis."""
    tasks = sorted(R.units())
    return random.Random(A._h(PROGRAM, "pilot")).sample(tasks, PILOT_GAMES)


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


def mask_choice(entry: dict, choice: list) -> list:
    """The #357 choice with the stand-in set to a symbol: P for one place, P1 and P2 for two different places."""
    syms = ["P"] if len(choice) == 1 else [f"P{i + 1}" for i in range(len(choice))]
    return [{**c, "R": s} for c, s in zip(choice, syms)]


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
        contents, info = [], []
        for e in entries:
            choice = S.choose_stale(e, _CACHE["stats"], task, SEED)
            if arm == "masked":
                choice = mask_choice(e, choice)
            new, counts = S.rewrite(e, "loc_stale", choice)          # writes c["R"] in place of P
            contents.append(A.render(new))
            info.append([{"P": c["P"], "shown_as": c["R"], "relax_level": c["relax_level"], "mentions_changed": n}
                         for c, n in zip(choice, counts)])
        header = MASK_DEFINITION + "\n" if arm == "masked" else ""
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


# --- money: one ledger for the study -------------------------------------------------------------------------------
class Stop(RuntimeError):
    """The study's spend or a STOP file ends the run: the game ends as an error and is not counted."""


LEDGER = {"path": None, "offset": 0, "reserved": {}, "settled": 0.0, "stop_file": None}


def redact(text: str) -> str:
    return re.sub(r"sk-[A-Za-z0-9_\-\*]{4,}", "sk-<redacted>", str(text))


def cost(model: str, inp: int, cached: int, out: int) -> float:
    pi, pc, po = PRICES[model]
    return ((inp - cached) * pi + cached * pc + out * po) / 1e6


def _read_ledger() -> None:
    """Read the lines added since the last read (append-only file shared by the workers)."""
    if not LEDGER["path"] or not os.path.exists(LEDGER["path"]):
        return
    with open(LEDGER["path"], "rb") as f:
        f.seek(LEDGER["offset"])
        data = f.read()
    end = data.rfind(b"\n") + 1                     # a half-written last line is read next time
    for line in data[:end].decode("utf-8").splitlines():
        if not line.strip():
            continue
        x = json.loads(line)
        if x["kind"] == "reserve":
            LEDGER["reserved"][x["id"]] = x["usd"]
        elif x["kind"] == "settle":
            LEDGER["reserved"].pop(x["id"], None)
            LEDGER["settled"] += x["usd"]
    LEDGER["offset"] += end


def spent() -> float:
    """Settled spend plus every open reservation of the study."""
    _read_ledger()
    return LEDGER["settled"] + sum(LEDGER["reserved"].values())


def _append(entry: dict) -> None:
    line = (json.dumps(entry) + "\n").encode("utf-8")
    fd = os.open(LEDGER["path"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        os.write(fd, line)                          # one write of a short line: atomic with O_APPEND
    finally:
        os.close(fd)


def reserve(model: str, prompt_chars: int, max_tokens: int) -> tuple:
    """(id, upper bound) of one HTTP attempt, written before it is sent. Raises Stop at the lines."""
    if LEDGER["stop_file"] and os.path.exists(LEDGER["stop_file"]):
        raise Stop("STOP file")
    bound = cost(model, prompt_chars // 2 + 50, 0, max_tokens)      # o200k: over 3 characters per token
    now = spent()
    if now >= STOP_USD or now + bound > HARD_USD:
        raise Stop(f"spend {now:.4f} USD at the stop line")
    rid = uuid.uuid4().hex
    _append({"kind": "reserve", "id": rid, "usd": bound, "model": model, "t": round(time.time(), 1)})
    return rid, bound                               # spent() counts it from the file, like every other worker


def settle(rid: str, usd: float) -> None:
    _append({"kind": "settle", "id": rid, "usd": usd, "t": round(time.time(), 1)})


# --- the player: OpenAI chat completions ---------------------------------------------------------------------------
PLAYER = {"model": None, "temperature": 0.7, "reasoning_effort": None, "max_tokens": 2048}
USAGE: dict = {}
ANSWERS: list = []
RUN: dict = {"answers_dir": None, "keep_prompts": False, "fake": False}


def post(body: dict, timeout: int) -> dict:
    key = os.environ.get("OPENAI_API_KEY", "")
    if not key:
        raise A.ServerError("OPENAI_API_KEY is not set")
    req = urllib.request.Request(API, method="POST", data=json.dumps(body).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": f"Bearer {key}"})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return json.load(r)


def fake_post(body: dict, timeout: int = 0) -> dict:
    """A dry run without the API: the first admissible action of the prompt, zero tokens. Only in a fake manifest."""
    m = re.search(r"admissible actions of the current situation are: \[\s*'([^']+)'", body["messages"][0]["content"])
    act = m.group(1) if m else "look"
    return {"usage": {"prompt_tokens": 0, "completion_tokens": 0},
            "choices": [{"message": {"content": f"<think>dry run</think><action>{act}</action>"}, "finish_reason": "stop"}]}


def call_openai(body: dict, timeout: int = 180) -> dict:
    """One answer, with up to 8 HTTP attempts. Every attempt is reserved first; an attempt that fails after it may have
    been billed keeps its reservation. A reply without token counters is settled at its reservation."""
    model, chars, last = body["model"], len(body["messages"][0]["content"]), None
    for attempt in range(8):
        rid, bound = reserve(model, chars, body["max_completion_tokens"])
        try:
            j = (fake_post if RUN["fake"] else post)(body, timeout)
        except urllib.error.HTTPError as e:
            msg = redact(e.read().decode("utf-8", "replace")[:300])
            last = f"HTTP {e.code}: {msg}"
            settle(rid, 0.0)                         # an HTTP error answer is not billed
            if e.code not in (408, 409, 429, 500, 502, 503, 504):
                raise A.ServerError(last) from None
            wait = float(e.headers.get("retry-after") or 0) or min(60, 2 ** attempt)
            time.sleep(wait + random.random())
            continue
        except Stop:
            raise
        except Exception as e:  # noqa: BLE001  timeouts and resets: maybe billed, the reservation stays open
            last = redact(repr(e))[:300]
            time.sleep(min(60, 2 ** attempt) + random.random())
            continue
        u = j.get("usage")
        if not u or "prompt_tokens" not in u or "completion_tokens" not in u:
            settle(rid, bound)
            USAGE["unmetered"] = USAGE.get("unmetered", 0) + 1
        else:
            settle(rid, cost(model, u["prompt_tokens"], (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0),
                             u["completion_tokens"]))
        return j
    raise A.ServerError(f"OpenAI failed 8 times: {last}")


def chat(prompt: str, seed: int) -> tuple:
    """rule_agent.episode's model call: (text, tokens, empty retries, finish reason). Counts the usage of every call."""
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
        USAGE["calls"] = USAGE.get("calls", 0) + 1
        USAGE["input"] = USAGE.get("input", 0) + u.get("prompt_tokens", 0)
        USAGE["cached"] = USAGE.get("cached", 0) + (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0)
        USAGE["output"] = USAGE.get("output", 0) + u.get("completion_tokens", 0)
        USAGE["reasoning"] = USAGE.get("reasoning", 0) + (u.get("completion_tokens_details") or {}).get("reasoning_tokens", 0)
        choice = j["choices"][0]
        text = choice["message"].get("content") or ""
        ANSWERS.append({"prompt_tokens": u.get("prompt_tokens"), "text": text, "finish": choice.get("finish_reason"),
                        **({"prompt": prompt} if RUN["keep_prompts"] else {})})
        if text.strip():
            return text, u.get("prompt_tokens", 0) + u.get("completion_tokens", 0), empty, choice.get("finish_reason")
        empty += 1
        body["seed"] = seed + 7919 * (attempt + 1)
    return "", 0, empty, None


A.chat = chat


# --- episodes ------------------------------------------------------------------------------------------------------
_EPISODE = R.episode
MANIFEST: dict = {}


def episode(job: dict) -> dict:
    """rule_agent.episode with the usage, the cost, the repeat and the manifest in the record. Every attempt keeps its
    answers in its own file, also when it fails."""
    USAGE.clear()
    ANSWERS.clear()
    attempt = uuid.uuid4().hex[:12]
    head = {"unit": job["unit"], "arm": job["arm"], "seed": job["seed"], "repeat": job["repeat"], "attempt": attempt,
            "manifest_sha256": MANIFEST["sha256"]}
    try:
        if LEDGER["stop_file"] and os.path.exists(LEDGER["stop_file"]) or spent() >= STOP_USD:
            return {**head, "error": "not started: stop line or STOP file", "stopped": True}
        rec = _EPISODE(job)
        rec.update(head)
        if "error" in rec:
            rec["stopped"] = "Stop(" in rec["error"]
        else:
            u = dict(USAGE)
            n_steps = rec["metrics"]["steps"]
            rec["metrics"].update(usage=u, player=dict(PLAYER), program=PROGRAM, fake=RUN["fake"],
                                  runner_sha256=R.sha256(os.path.abspath(__file__)),
                                  cost_usd=round(cost(PLAYER["model"], u.get("input", 0), u.get("cached", 0),
                                                      u.get("output", 0)), 6))
            if u.get("calls", 0) < n_steps:
                rec = {**head, "error": f"{u.get('calls', 0)} calls in {n_steps} steps"}
        if RUN["answers_dir"]:
            name = hashlib.sha256(f"{job['unit']}|{job['arm']}".encode()).hexdigest()[:16] + "-" + attempt
            with open(os.path.join(RUN["answers_dir"], name + ".json"), "w", encoding="utf-8") as f:
                json.dump({**head, "ok": "error" not in rec, "answers": ANSWERS}, f)
        return rec
    except Exception as e:  # noqa: BLE001  never let one game end the pool
        return {**head, "error": f"runner: {redact(repr(e))[:300]}"}


def init_worker(data_root: str, manifest: dict, ledger: str, answers_dir: str, stop_file: str) -> None:
    if hasattr(os, "nice"):
        os.nice(19 - os.nice(0))                       # lowest priority
    A.init(data_root, R.V6_BANK, None)
    bank()
    MANIFEST.clear()
    MANIFEST.update(manifest)
    PLAYER.update(manifest["player"])
    A.CFG.update(model=PLAYER["model"], temperature=PLAYER["temperature"], max_tokens=PLAYER["max_tokens"],
                 min_tokens=None)
    R.CFG.update(mode="v6", t_star=manifest["primary_steps"], max_steps=manifest["max_steps"])
    LEDGER.update(path=ledger, offset=0, reserved={}, settled=0.0, stop_file=stop_file)
    RUN.update(answers_dir=answers_dir, keep_prompts=manifest["keep_prompts"], fake=manifest["fake"])


# --- jobs and the manifest -----------------------------------------------------------------------------------------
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


def manifest_sha(doc: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in doc.items() if k != "sha256"}, sort_keys=True).encode()).hexdigest()


def make_manifest(games: str, model: str, temperature, reasoning_effort, max_tokens: int, repeats: int,
                  primary_steps: int, keep_prompts: bool, fake: bool) -> dict:
    if model not in ALLOWED_PLAYERS:
        raise ValueError(f"{model} is not an allowed player: {ALLOWED_PLAYERS}")
    if primary_steps not in (20, 50) or not 1 <= repeats <= 3 or not 1 <= max_tokens <= 4096:
        raise ValueError("primary steps 20 or 50, 1 to 3 repeats, at most 4096 output tokens")
    if temperature is not None and not (math.isfinite(temperature) and 0 <= temperature <= 2):
        raise ValueError("temperature must be finite, 0 to 2")
    jobs = pilot_jobs() if games == "pilot" else jobs_for([g["task"] for g in unseen_games()], repeats, "pp")
    if games == "pilot" and repeats != 1:
        raise ValueError("the pilot plays once")
    doc = {"program": PROGRAM, "games": games, "fake": fake, "keep_prompts": keep_prompts,
           "player": {"model": model, "temperature": temperature, "reasoning_effort": reasoning_effort,
                      "max_tokens": max_tokens},
           "max_steps": MAX_STEPS, "primary_steps": primary_steps, "repeats": repeats, "jobs": jobs,
           "runner_sha256": R.sha256(os.path.abspath(__file__)), "plan_sha256": R.sha256(PLAN),
           "stale_blocks_sha256": R.sha256(os.path.join(HERE, "stale_blocks.py")),
           "rule_agent_sha256": R.sha256(os.path.join(HERE, "rule_agent.py")),
           "v6_agent_sha256": R.sha256(R.V6_AGENT), "bank_sha256": R.sha256(R.V6_BANK),
           "games_sha256": R.sha256(GAMES), "table_sha256": R.sha256(TABLE),
           "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    doc["sha256"] = manifest_sha(doc)
    return doc


def load_manifest(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("sha256") != manifest_sha(doc):
        raise ValueError(f"{path} was changed after it was made")
    return doc


def check_manifest_files(doc: dict) -> None:
    """The instrument the manifest was made with is the one that runs."""
    now = {"runner_sha256": R.sha256(os.path.abspath(__file__)), "plan_sha256": R.sha256(PLAN),
           "stale_blocks_sha256": R.sha256(os.path.join(HERE, "stale_blocks.py")),
           "rule_agent_sha256": R.sha256(os.path.join(HERE, "rule_agent.py")),
           "v6_agent_sha256": R.sha256(R.V6_AGENT), "bank_sha256": R.sha256(R.V6_BANK),
           "games_sha256": R.sha256(GAMES), "table_sha256": R.sha256(TABLE)}
    changed = [k for k, v in now.items() if doc.get(k) != v]
    if changed:
        raise ValueError(f"changed since the manifest was made: {changed}")


# --- commands ------------------------------------------------------------------------------------------------------
def cmd_blocks(a) -> int:
    """Every block of the 134 games, built without a model or a game engine (the goals are in unseen_games.json)."""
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


def cmd_freeze(a) -> int:
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists: a manifest is never made twice")
    try:
        doc = make_manifest(a.games, a.model, None if a.no_temperature else a.temperature, a.reasoning_effort,
                            a.max_tokens, a.repeats, a.primary_steps, a.keep_prompts or a.games == "pilot", a.fake)
    except ValueError as e:
        sys.exit(f"no manifest: {e}")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=0)
    print(f"{len(doc['jobs'])} jobs, player {doc['player']}, primary {doc['primary_steps']} steps -> {a.out}, "
          f"manifest sha256 {doc['sha256']}")
    return 0


def cmd_run(a) -> int:
    """0: every job has a record; 3: some ended with an error (run again to replay them); 5: stopped by money or STOP."""
    try:
        doc = load_manifest(a.manifest)
        check_manifest_files(doc)
    except ValueError as e:
        sys.exit(f"config error: {e}")
    if doc["fake"] != a.out.endswith(".fake.jsonl"):
        sys.exit("a fake manifest writes only to *.fake.jsonl, a real one never")
    if not doc["fake"] and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is not set")
    if not 1 <= a.workers <= MAX_WORKERS:
        sys.exit(f"at most {MAX_WORKERS} games at a time")
    old = read_jsonl(a.out)
    if any(r.get("manifest_sha256") != doc["sha256"] for r in old):
        sys.exit(f"{a.out} holds records of another manifest; use a new file")
    import fcntl                                        # Linux only, as the pool
    lock = open(a.ledger + ".lock", "w")
    try:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        sys.exit("another run holds the study ledger")
    done = {key(r) for r in old if "error" not in r}
    todo = [j for j in doc["jobs"] if key(j) not in done][: a.limit]
    answers, stop_file = a.out + ".answers", a.out + ".STOP"
    os.makedirs(answers, exist_ok=True)
    init_worker(a.data_root, doc, a.ledger, answers, stop_file)
    print(f"{len(todo)} of {len(doc['jobs'])} jobs to play; study spend {spent():.4f} USD, stop at {STOP_USD}", flush=True)
    n = err = stopped = 0
    with get_context("fork").Pool(a.workers, initializer=init_worker,
                                  initargs=(a.data_root, doc, a.ledger, answers, stop_file), maxtasksperchild=20) as pool:
        with open(a.out, "a", encoding="utf-8", newline="\n") as f:
            # chunksize 1 and at most `workers` jobs taken ahead: the workers check the stop line before every game
            for rec in pool.imap_unordered(episode, iter(todo), chunksize=1):
                f.write(json.dumps(rec) + "\n")
                f.flush()
                n += 1
                err += "error" in rec
                stopped += bool(rec.get("stopped"))
                if n % 25 == 0:
                    print(f"{n} played ({err} errors), study spend {spent():.4f} USD", flush=True)
    print(f"end: {n} played ({err} errors, {stopped} stopped), study spend {spent():.4f} USD", flush=True)
    return 5 if stopped else 3 if err else 0


def cmd_status(a) -> int:
    doc = load_manifest(a.manifest)
    recs = read_jsonl(a.records)
    ok = {key(r): r for r in recs if "error" not in r and r.get("manifest_sha256") == doc["sha256"]}
    for r in range(1, doc["repeats"] + 1):
        mine = [j for j in doc["jobs"] if j["repeat"] == r]
        print(f"repeat {r}: {sum(key(j) in ok for j in mine)} of {len(mine)} played")
    LEDGER.update(path=a.ledger, offset=0, reserved={}, settled=0.0)
    print(f"error lines {sum('error' in r for r in recs)}; study spend {spent():.4f} USD "
          f"({len(LEDGER['reserved'])} open reservations)")
    return 0


def record_sha(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


def replay_one(rec: dict) -> dict:
    """The record's actions played again in the game: win step and every observation (for the mechanism measures)."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task = rec["unit"].split("~", 1)[1]
    game = os.path.join(A.DATA_ROOT, *task.split("/"), "game.tw-pddl")
    env = textworld.gym.make(textworld.gym.register_game(game, textworld.EnvInfos(won=True, admissible_commands=True),
                                                         max_episode_steps=len(rec["actions"]) + 1,
                                                         wrappers=[AlfredDemangler(), AlfredInfos]))
    obs_log, valid = [], []
    try:
        _obs, info = env.reset()
        won_step = None
        for i, act in enumerate(rec["actions"]):
            valid.append(act in info["admissible_commands"])
            obs, _r, done, info = env.step(act)
            obs_log.append(" ".join(obs.split())[:200])
            if info["won"] and won_step is None:
                won_step = i + 1
            if done:
                break
    finally:
        env.close()
    return {"unit": rec["unit"], "arm": rec["arm"], "record_sha256": record_sha(rec),
            "same": won_step == rec["metrics"]["won_step"], "won_step": won_step,
            "recorded": rec["metrics"]["won_step"], "observations": obs_log, "valid": valid}


def _init_replay(data_root: str) -> None:
    A.DATA_ROOT = data_root


def cmd_replay(a) -> int:
    recs = [r for r in read_jsonl(a.records) if "error" not in r]
    if not recs:
        print("nothing to replay")
        return 1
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
    s = sub.add_parser("freeze")
    s.add_argument("--out", required=True)
    s.add_argument("--games", required=True, choices=("unseen", "pilot"))
    s.add_argument("--model", required=True)
    s.add_argument("--temperature", type=float, default=0.7)
    s.add_argument("--no-temperature", action="store_true", help="for models that take no temperature")
    s.add_argument("--reasoning-effort", default=None)
    s.add_argument("--max-tokens", type=int, default=2048)
    s.add_argument("--repeats", type=int, default=1)
    s.add_argument("--primary-steps", type=int, default=20)
    s.add_argument("--keep-prompts", action="store_true", help="also keep every prompt (always in the pilot)")
    s.add_argument("--fake", action="store_true", help="dry run without the API (records end in .fake.jsonl)")
    s = sub.add_parser("run")
    s.add_argument("--manifest", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--ledger", required=True, help="the one spend ledger of the whole study")
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=4)
    s.add_argument("--limit", type=int, default=None, help="play only the first N jobs that are left (dry runs)")
    s = sub.add_parser("status")
    s.add_argument("--manifest", required=True)
    s.add_argument("--records", required=True)
    s.add_argument("--ledger", required=True)
    s = sub.add_parser("replay")
    s.add_argument("--records", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=4)
    a = p.parse_args(argv)
    return {"blocks": cmd_blocks, "freeze": cmd_freeze, "run": cmd_run, "status": cmd_status,
            "replay": cmd_replay}[a.cmd](a)


for _f in (episode, replay_one):
    _f.__module__ = __name__


if __name__ == "__main__":
    sys.exit(main())
