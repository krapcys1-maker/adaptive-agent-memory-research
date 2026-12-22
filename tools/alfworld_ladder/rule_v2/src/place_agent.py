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
- `skeleton` (extra question, its own manifest after the main run): the `full` block with every field emptied.

Every block except `none` is padded with the V6 filler (filler first) to the token length of the `full` block of the
same game (tiktoken `o200k_base`). A block longer than `full` cannot be padded down; its length difference is recorded.

    python place_agent.py blocks --out blocks.jsonl                    # no model, no game engine
    python place_agent.py freeze --games pilot --model gpt-6-luna --out pilot.manifest.json [--keep-prompts]
    python place_agent.py freeze --games unseen --model <pilot's choice> --repeats R --primary-steps S --out main.manifest.json
    python place_agent.py run --manifest M --out records.jsonl --ledger <study ledger> --data-root $ALFWORLD_DATA/json_2.1.1
    python place_agent.py status --manifest M --records records.jsonl --ledger <study ledger>
    python place_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
    python place_agent.py blocks --extra --out skeleton_blocks.jsonl     # the skeleton blocks of the 134 games
    python place_agent.py freeze --games skeleton --main-manifest main.manifest.json --from-pilot D --ledger L --out sk.json
    python place_agent.py run --manifest sk.json --main-manifest main.manifest.json --main-records main.jsonl ...
        (the skeleton run is refused while any job of the main run has no record)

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
import shutil
import signal
import sys
import threading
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
EXTRA_ARMS = ("skeleton",)                         # the extra question (PLACE_PLAN.md): its own manifest, after the main run
BLANK = "..."                                      # what the skeleton writes in place of every piece of content
DATA = os.path.join(R.RULE_V2, "data")
GAMES = os.path.join(DATA, "unseen_games.json")
TABLE = os.path.join(DATA, "unseen_blocks.csv")
PLAN = os.path.join(R.RULE_V2, "PLACE_PLAN.md")
PILOT_GAMES = 20                                   # RULE-V2 games (rooms the bank knows), never the 134 test games
PILOT_ALL_ARMS = 10                                # the first 10 in all arms, the other 10 in `none` and `full` only
SEED = 0                                           # the walkthrough pair and the stale draw, as in #499 and #357
MAX_STEPS = 50
MAX_WORKERS = 4                                    # the maintainer's computer: at most 4 games at a time
REQUEST_TIMEOUT_S = 120                            # one HTTP request
TRANSIENT_ATTEMPTS = 40                            # 408/409/429/5xx, timeouts, resets: about 40 minutes of waiting
EPISODE_LIMIT_S = 1800                             # one game in a worker; past it the game ends as an error, alone
OVERDUE_S = 300                                    # a game this long past its clock: its worker is killed
LOST_GRACE_S = 10                                  # a game's worker gone this long without its result: the game is lost
LOST_TRIES = 3                                     # a game lost this often in one round waits for the next round
ROUNDS = 5                                         # rounds per repeat for the games that ended with an error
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


def blank(text: str) -> str:
    """As many BLANK marks as the text has tokens (at least one): the field keeps its place and size, not its words."""
    return " ".join([BLANK] * max(1, count_tokens(text)))


def skeleton_text(entry: dict) -> str:
    """The `full` item of one walkthrough with every field emptied: the task line, each step's observation and action
    and the final observation keep their labels, brackets, quotes, numbering and order, and each field holds BLANK
    marks for its tokens. No task, object, place, action or observation word is left."""
    def cut(o):
        return " ".join(o.split())[: A.CFG["obs_chars_in_memory"]]
    room = [r for r in entry["initial_observation"].split("\n\n")
            if r.strip() and "Welcome to TextWorld" not in r and "Your task is to" not in r]
    obs = [cut(room[0]) if room else ""] + [cut(st["observation"]) for st in entry["steps"]]
    lines = [f"Task: {blank(A.goal_of(entry['initial_observation']))}."]
    for i, st in enumerate(entry["steps"]):
        lines.append(f"[Observation {i + 1}: '{blank(obs[i])}', Action {i + 1}: '{blank(st['action'])}']")
    lines.append(f"Final observation: '{blank(obs[-1])}'")
    return "\n".join(lines)


def block(task: str, goal: str, arm: str) -> tuple:
    """(block or None, sources, metrics) of one game and arm. The block is the same in every repeat."""
    if arm not in ARMS + EXTRA_ARMS:
        raise ValueError(f"arm {arm} is not one of {ARMS + EXTRA_ARMS}")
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
    elif arm == "skeleton":
        out, m["content_tokens"] = A.wrap([skeleton_text(e) for e in entries]), 0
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
    return out, [] if arm in ("placebo", "skeleton") else [e["task"] for e in entries], m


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


class EpisodeTimeout(RuntimeError):
    """A game ran past EPISODE_LIMIT_S in its worker."""


CLOCK = {"held": 0, "rang": False}                 # ledger locks held now; the game clock rang meanwhile


def _let_clock_go() -> None:
    CLOCK["held"] -= 1
    if CLOCK["held"] == 0 and CLOCK["rang"]:
        CLOCK["rang"] = False
        raise EpisodeTimeout(f"the game ran past {EPISODE_LIMIT_S} s")


class _Lock:
    """An exclusive lock on a file, between processes (fcntl on Linux, msvcrt on Windows for the tests)."""

    def __init__(self, path: str, wait: bool = True):
        self.path, self.wait, self.f = path, wait, None

    def __enter__(self):
        self.f = open(self.path, "a+b")
        try:
            import fcntl
            fcntl.flock(self.f, fcntl.LOCK_EX | (0 if self.wait else fcntl.LOCK_NB))
        except ImportError:
            import msvcrt
            self.f.seek(0)
            while True:
                try:
                    msvcrt.locking(self.f.fileno(), msvcrt.LK_NBLCK, 1)
                    break
                except OSError:
                    if not self.wait:
                        self.f.close()
                        raise
                    time.sleep(0.01)
        CLOCK["held"] += 1                            # the game clock waits while a ledger lock is held
        return self

    def __exit__(self, *exc):
        try:
            import fcntl
            fcntl.flock(self.f, fcntl.LOCK_UN)
        except ImportError:
            import msvcrt
            self.f.seek(0)
            msvcrt.locking(self.f.fileno(), msvcrt.LK_UNLCK, 1)
        self.f.close()
        _let_clock_go()


_READ_LOCK = threading.Lock()


def _read_ledger() -> None:
    """Read the lines added since the last read (append-only file shared by the workers). A half-written last line is
    left for the next read; a line that does not parse is read again for about two seconds, then stops every paid
    call. One thread at a time: in the run, the pool's feeding thread (stop_now) and the main thread (the progress
    line) both read, and on 2026-12-21 they moved the shared offset into the middle of a line twice."""
    with _READ_LOCK:
        CLOCK["held"] += 1                            # nor in the middle of moving the offset
        try:
            _read_ledger_unlocked()
        finally:
            _let_clock_go()


def _read_ledger_unlocked() -> None:
    if not LEDGER["path"] or not os.path.exists(LEDGER["path"]):
        return
    for wait in range(21):
        with open(LEDGER["path"], "rb") as f:
            f.seek(LEDGER["offset"])
            data = f.read()
        end = data.rfind(b"\n") + 1
        try:
            rows = [json.loads(line) for line in data[:end].decode("utf-8").split("\n") if line.strip()]
            break
        except ValueError:
            if wait == 20:
                raise Stop(f"broken line in the ledger {LEDGER['path']}") from None
            time.sleep(0.1)
    for x in rows:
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
    """One whole line, on disk before the function returns; anything else stops every paid call."""
    line = (json.dumps(entry) + "\n").encode("utf-8")
    with _Lock(LEDGER["path"] + ".append.lock"):        # one writer at a time, also for settle lines
        _write_line(line)


def _write_line(line: bytes) -> None:
    fd = os.open(LEDGER["path"], os.O_WRONLY | os.O_APPEND | os.O_CREAT, 0o600)
    try:
        if os.write(fd, line) != len(line):
            raise Stop("the ledger line was not written whole")
        os.fsync(fd)
    except OSError as e:
        raise Stop(f"the ledger cannot be written: {e!r}") from None
    finally:
        os.close(fd)


def bound_of(model: str, prompt: str, max_tokens: int) -> float:
    """The most one attempt can cost: every byte of the prompt a token (a token of o200k covers at least one byte),
    64 tokens of message overhead, the whole output limit."""
    return cost(model, len(prompt.encode("utf-8")) + 64, 0, max_tokens)


def reserve(model: str, prompt: str, max_tokens: int) -> tuple:
    """(id, upper bound) of one HTTP attempt, on disk before it is sent. Reading the spend, checking the lines and
    writing the reservation happen under one lock shared by every worker. Raises Stop at the lines."""
    if LEDGER["stop_file"] and os.path.exists(LEDGER["stop_file"]):
        raise Stop("STOP file")
    bound = bound_of(model, prompt, max_tokens)
    with _Lock(LEDGER["path"] + ".reserve.lock"):
        now = spent()
        if now >= STOP_USD or now + bound > HARD_USD:
            raise Stop(f"spend {now:.4f} USD at the stop line")
        rid = uuid.uuid4().hex
        _append({"kind": "reserve", "id": rid, "usd": bound, "model": model, "t": round(time.time(), 1)})
    return rid, bound                               # spent() counts it from the file, like every other worker


def settle(rid: str, usd: float) -> None:
    _append({"kind": "settle", "id": rid, "usd": usd, "t": round(time.time(), 1)})
    USAGE["ledger_usd"] = USAGE.get("ledger_usd", 0.0) + usd


def keep(bound: float) -> None:
    """A reservation that stays open (maybe billed): the episode carries it in its cost."""
    USAGE["ledger_usd"] = USAGE.get("ledger_usd", 0.0) + bound
    USAGE["open_reservations"] = USAGE.get("open_reservations", 0) + 1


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


def backoff(attempt: int) -> float:
    """2, 4, 8 ... seconds, then a minute between attempts, with up to a second of jitter."""
    return min(60, 2 ** (attempt + 1)) + random.random()


def call_openai(body: dict, timeout: int = REQUEST_TIMEOUT_S) -> dict:
    """One answer. Every attempt is reserved first and has a REQUEST_TIMEOUT_S timeout. A passing failure (408, 409,
    429, 5xx, a timeout or a reset) is tried again after a growing wait, for TRANSIENT_ATTEMPTS attempts (about 40
    minutes), so a short outage does not end the game. An attempt that may have been billed (timeout, reset, 408 or
    5xx) keeps its reservation; 429 and other 4xx answers are settled at 0; a reply without token counters is settled
    at its reservation. Any other 4xx ends the game at once. The episode's cost is what the ledger was charged."""
    model, prompt, last = body["model"], body["messages"][0]["content"], None
    for attempt in range(TRANSIENT_ATTEMPTS):
        rid, bound = reserve(model, prompt, body["max_completion_tokens"])
        try:
            j = (fake_post if RUN["fake"] else post)(body, timeout)
        except urllib.error.HTTPError as e:
            msg = redact(e.read().decode("utf-8", "replace")[:300])
            last = f"HTTP {e.code}: {msg}"
            if e.code == 408 or e.code >= 500:
                keep(bound)                          # the provider may have done the work
            else:
                settle(rid, 0.0)                     # refused before any work: not billed
            if e.code not in (408, 409, 429, 500, 502, 503, 504):
                raise A.ServerError(last) from None
            wait = float(e.headers.get("retry-after") or 0) or backoff(attempt)
            time.sleep(min(wait, 120) + random.random())
            continue
        except (Stop, EpisodeTimeout):               # the stop line, or the game's own clock: never a retry
            raise
        except Exception as e:  # noqa: BLE001  timeouts and resets: maybe billed, the reservation stays open
            keep(bound)
            last = redact(repr(e))[:300]
            time.sleep(backoff(attempt))
            continue
        u = j.get("usage")
        if not u or "prompt_tokens" not in u or "completion_tokens" not in u:
            settle(rid, bound)
            USAGE["unmetered"] = USAGE.get("unmetered", 0) + 1
        else:
            settle(rid, cost(model, u["prompt_tokens"], (u.get("prompt_tokens_details") or {}).get("cached_tokens", 0),
                             u["completion_tokens"]))
        return j
    raise A.ServerError(f"OpenAI failed {TRANSIENT_ATTEMPTS} times: {last}")


def _write_answer(entry: dict) -> None:
    """Every answer goes to the attempt's file at once, so a killed worker loses none of what was paid for."""
    if RUN.get("answers_file"):
        with open(RUN["answers_file"], "a", encoding="utf-8") as f:
            f.write(json.dumps(entry) + "\n")


def chat(prompt: str, seed: int) -> tuple:
    """rule_agent.episode's model call: (text, tokens, empty retries, finish reason). Counts the usage of every call.
    At most 4 answers per step (3 retries of an empty answer), each with at most `max_tokens` output tokens."""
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
        entry = {"prompt_tokens": u.get("prompt_tokens"), "text": text, "finish": choice.get("finish_reason"),
                 **({"prompt": prompt} if RUN["keep_prompts"] else {})}
        ANSWERS.append(entry)
        _write_answer(entry)
        if text.strip():
            return text, u.get("prompt_tokens", 0) + u.get("completion_tokens", 0), empty, choice.get("finish_reason")
        empty += 1
        body["seed"] = seed + 7919 * (attempt + 1)
    return "", 0, empty, None


A.chat = chat


# --- episodes ------------------------------------------------------------------------------------------------------
_EPISODE = R.episode
MANIFEST: dict = {}


def stop_now() -> bool:
    return bool(LEDGER["stop_file"] and os.path.exists(LEDGER["stop_file"])) or spent() >= STOP_USD


def _on_alarm(signum, frame):
    if CLOCK["held"]:                                 # never in the middle of a ledger line: when the lock is let go
        CLOCK["rang"] = True
        return
    raise EpisodeTimeout(f"the game ran past {EPISODE_LIMIT_S} s")


def _watched(job: dict) -> dict:
    """The game with a clock: past EPISODE_LIMIT_S it ends as an error record of its own (played again in the next
    round), the worker and the other games go on."""
    if not hasattr(signal, "SIGALRM"):
        return _EPISODE(job)
    old = signal.signal(signal.SIGALRM, _on_alarm)
    CLOCK.update(held=0, rang=False)
    signal.alarm(EPISODE_LIMIT_S)
    try:
        return _EPISODE(job)
    finally:
        signal.alarm(0)
        signal.signal(signal.SIGALRM, old)
        CLOCK["rang"] = False


def episode(job: dict) -> dict:
    """rule_agent.episode with the usage, the cost, the repeat and the manifest in the record. Every attempt keeps its
    answers in its own file, written as they come, also when it fails. The cost is what the ledger was charged."""
    USAGE.clear()
    ANSWERS.clear()
    attempt = uuid.uuid4().hex[:12]
    head = {"unit": job["unit"], "arm": job["arm"], "seed": job["seed"], "repeat": job["repeat"], "attempt": attempt,
            "manifest_sha256": MANIFEST["sha256"]}
    RUN["answers_file"] = None
    try:
        if stop_now():
            return {**head, "error": "not started: stop line or STOP file", "stopped": True}
        if RUN["answers_dir"]:
            name = hashlib.sha256(f"{job['unit']}|{job['arm']}".encode()).hexdigest()[:16] + "-" + attempt
            RUN["answers_file"] = os.path.join(RUN["answers_dir"], name + ".jsonl")
            _write_answer({"head": head})
        rec = _watched(job)
        rec.update(head)
        u = dict(USAGE)
        if "error" in rec:
            rec["stopped"] = "Stop(" in rec["error"]
            rec["cost_usd"] = round(u.get("ledger_usd", 0.0), 6)
        else:
            n_steps = rec["metrics"]["steps"]
            rec["metrics"].update(usage=u, player=dict(PLAYER), program=PROGRAM, fake=RUN["fake"],
                                  runner_sha256=R.sha256(os.path.abspath(__file__)),
                                  cost_usd=round(u.get("ledger_usd", 0.0), 6),
                                  cost_tokens_usd=round(cost(PLAYER["model"], u.get("input", 0), u.get("cached", 0),
                                                             u.get("output", 0)), 6))
            if u.get("calls", 0) < n_steps:
                rec = {**head, "error": f"{u.get('calls', 0)} calls in {n_steps} steps",
                       "cost_usd": round(u.get("ledger_usd", 0.0), 6)}
        _write_answer({"end": True, "ok": "error" not in rec})
        return rec
    except Exception as e:  # noqa: BLE001  never let one game end the pool
        try:
            _write_answer({"end": True, "ok": False})
        except Exception:  # noqa: BLE001
            pass
        return {**head, "error": f"runner: {redact(repr(e))[:300]}", "cost_usd": round(USAGE.get("ledger_usd", 0.0), 6)}


def init_worker(data_root: str, manifest: dict, answers_dir: str, stop_file: str) -> None:
    global _READ_LOCK
    _READ_LOCK = threading.Lock()                    # a worker forked while another thread held it starts unlocked
    if hasattr(os, "nice"):
        os.nice(19 - os.nice(0))                       # lowest priority
    A.init(data_root, R.V6_BANK, None)
    bank()
    MANIFEST.clear()
    MANIFEST.update(manifest)
    PLAYER.update(manifest["player"])
    A.CFG.update(model=PLAYER["model"], temperature=PLAYER["temperature"], max_tokens=PLAYER["max_tokens"],
                 min_tokens=None, format_reminder=manifest["format_reminder"])
    R.CFG.update(mode="v6", t_star=manifest["primary_steps"], max_steps=manifest["max_steps"])
    LEDGER.update(path=manifest["ledger"], offset=0, reserved={}, settled=0.0, stop_file=stop_file)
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
    in a seeded random order. The runner finishes a repeat before it starts the next."""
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


def skeleton_jobs(tasks: list, repeats: int) -> list:
    """The extra arm: the same units as the main run (pp<repeat>~<task>), so its games pair with the main run's."""
    out = []
    for r in range(1, repeats + 1):
        order = list(tasks)
        random.Random(A._h(PROGRAM, "skeleton", "order", r)).shuffle(order)
        out += [{"unit": f"pp{r}~{t}", "task": t, "arm": "skeleton", "seed": SEED, "repeat": r} for t in order]
    return out


def key(j: dict) -> tuple:
    return j["unit"], j["arm"]


def read_jsonl(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def read_records_for_run(path: str) -> list:
    """The records, after setting aside a half-written last line (a killed run). A broken line before it stops."""
    if not os.path.exists(path):
        return []
    with open(path, "rb") as f:
        lines = f.read().split(b"\n")
    out = []
    for i, line in enumerate(lines):
        if not line.strip():
            continue
        try:
            out.append(json.loads(line))
        except ValueError:
            if any(x.strip() for x in lines[i + 1:]):
                sys.exit(f"broken record at line {i + 1} of {path}")
            with open(path + ".broken", "ab") as f:
                f.write(line + b"\n")
            with open(path, "wb") as f:
                f.write(b"".join(json.dumps(r).encode() + b"\n" for r in out))
            print(f"a half-written last record was set aside in {path}.broken", flush=True)
    return out


def manifest_sha(doc: dict) -> str:
    return hashlib.sha256(json.dumps({k: v for k, v in doc.items() if k != "sha256"}, sort_keys=True).encode()).hexdigest()


def check_player(model: str, temperature, reasoning_effort, max_tokens: int) -> None:
    """The plan's settings, nothing else: 2,048 output tokens per answer; temperature 0.7 for a model that takes one,
    or no temperature and reasoning effort `low` (the lowest above "none" the API accepts) for a reasoning model."""
    if model not in ALLOWED_PLAYERS:
        raise ValueError(f"{model} is not an allowed player: {ALLOWED_PLAYERS}")
    if max_tokens != 2048:
        raise ValueError("the plan fixes 2048 output tokens per answer")
    if (temperature, reasoning_effort) not in ((0.7, None), (None, "low")):
        raise ValueError("temperature 0.7 without reasoning effort, or no temperature with reasoning effort low")


def instrument_digests() -> dict:
    return {"runner_sha256": R.sha256(os.path.abspath(__file__)), "plan_sha256": R.sha256(PLAN),
            "analysis_sha256": R.sha256(os.path.join(HERE, "place_analysis.py")),
            "stale_blocks_sha256": R.sha256(os.path.join(HERE, "stale_blocks.py")),
            "rule_agent_sha256": R.sha256(os.path.join(HERE, "rule_agent.py")),
            "v6_agent_sha256": R.sha256(R.V6_AGENT), "bank_sha256": R.sha256(R.V6_BANK),
            "placebo_sha256": R.sha256(os.path.join(os.path.dirname(os.path.dirname(R.V6_AGENT)), "instrument",
                                                    "placebo.txt")),
            "games_sha256": R.sha256(GAMES), "table_sha256": R.sha256(TABLE)}


def game_files_sha(data_root: str, tasks) -> str:
    """One digest of the game files the jobs play (task and sha256 of its game.tw-pddl, sorted)."""
    h = hashlib.sha256()
    for t in sorted(set(tasks)):
        path = os.path.join(data_root, *t.split("/"), "game.tw-pddl")
        if not os.path.exists(path):
            raise ValueError(f"no game file for {t} under {data_root}")
        h.update(f"{t}\t{R.sha256(path)}\n".encode())
    return h.hexdigest()


def load_decision(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        d = json.load(f)
    body = {k: v for k, v in d.items() if k != "sha256"}
    if d.get("sha256") != hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest():
        raise ValueError(f"{path} was changed after it was made")
    return d


def make_manifest(games: str, model: str, temperature, reasoning_effort, max_tokens: int, repeats: int,
                  primary_steps: int, keep_prompts: bool, fake: bool, ledger: str, data_root: str,
                  decisions: list = (), main: dict = None) -> dict:
    """The pilot manifest takes the player from the command line (the plan's list, in order); the main manifest takes
    player, settings, primary limit and repeats only from the pilot decisions: the passing one, and a failing one for
    every candidate before it."""
    if games in ("unseen", "skeleton"):
        passing = [d for d in decisions if d["passes"]]
        if len(passing) != 1:
            raise ValueError("the main manifest needs exactly one passing pilot decision")
        d = passing[0]
        k = ALLOWED_PLAYERS.index(d["player"]["model"])
        failed = {x["player"]["model"] for x in decisions if not x["passes"]}
        if set(ALLOWED_PLAYERS[:k]) - failed:
            raise ValueError(f"no failing pilot decision for {sorted(set(ALLOWED_PLAYERS[:k]) - failed)}")
        if any(os.path.abspath(x["ledger"]) != os.path.abspath(ledger) for x in decisions):
            raise ValueError("a pilot decision was made on another ledger")
        model, temperature, reasoning_effort, max_tokens = (d["player"][x] for x in
                                                            ("model", "temperature", "reasoning_effort", "max_tokens"))
        primary_steps, repeats = d["primary_steps"], d["repeats"]
        if not os.path.exists(ledger):
            raise ValueError("the study ledger of the pilot is missing")
    check_player(model, temperature, reasoning_effort, max_tokens)
    if primary_steps not in (20, 50) or not 1 <= repeats <= 3:
        raise ValueError("primary steps 20 or 50, 1 to 3 repeats")
    if games == "pilot" and repeats != 1:
        raise ValueError("the pilot plays once")
    tasks = [g["task"] for g in unseen_games()]
    jobs = (pilot_jobs() if games == "pilot" else skeleton_jobs(tasks, repeats) if games == "skeleton"
            else jobs_for(tasks, repeats, "pp"))
    if games == "skeleton":
        if not main or main.get("games") != "unseen":
            raise ValueError("the skeleton manifest is made with the main run's manifest")
        for k, v in (("player", {"model": model, "temperature": temperature, "reasoning_effort": reasoning_effort,
                                 "max_tokens": max_tokens}), ("primary_steps", primary_steps), ("repeats", repeats),
                     ("pilot_decisions_sha256", sorted(x["sha256"] for x in decisions)),
                     ("ledger", os.path.abspath(ledger)), ("fake", fake)):
            if main.get(k) != v:
                raise ValueError(f"{k} differs from the main run's manifest")
    doc = {"program": PROGRAM, "games": games, "fake": fake, "keep_prompts": keep_prompts,
           "player": {"model": model, "temperature": temperature, "reasoning_effort": reasoning_effort,
                      "max_tokens": max_tokens},
           "format_reminder": True, "max_steps": MAX_STEPS, "primary_steps": primary_steps, "repeats": repeats,
           "jobs": jobs, "ledger": os.path.abspath(ledger),
           "pilot_decisions_sha256": sorted(x["sha256"] for x in decisions),
           "game_files_sha256": game_files_sha(data_root, [j["task"] for j in jobs]), **instrument_digests(),
           "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    if games == "skeleton":
        doc["main_manifest_sha256"] = main["sha256"]
        # everything the episodes depend on, besides the runner itself, as the main run had it (review r2, minor 1)
        for k in ("rule_agent_sha256", "stale_blocks_sha256", "bank_sha256", "v6_agent_sha256", "placebo_sha256",
                  "games_sha256", "table_sha256", "format_reminder", "max_steps", "keep_prompts"):
            if main.get(k) != doc.get(k):
                raise ValueError(f"{k} differs from the main run's manifest")
    doc["sha256"] = manifest_sha(doc)
    return doc


def load_manifest(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    if doc.get("sha256") != manifest_sha(doc):
        raise ValueError(f"{path} was changed after it was made")
    return doc


def check_manifest_files(doc: dict, data_root: str = None) -> None:
    """The instrument and the games the manifest was made with are the ones that run."""
    changed = [k for k, v in instrument_digests().items() if doc.get(k) != v]
    if data_root is not None and doc.get("game_files_sha256") != game_files_sha(data_root, [j["task"] for j in doc["jobs"]]):
        changed.append("game files")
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
            for arm in (EXTRA_ARMS if a.extra else ARMS):
                blk, sources, m = block(g["task"], g["goal"], arm)
                f.write(json.dumps({"task": g["task"], "arm": arm, "sources": sources, "block": blk, **m}) + "\n")
                n += 1
    print(f"{n} blocks -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def cmd_freeze(a) -> int:
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists: a manifest is never made twice")
    try:
        decisions = [load_decision(x) for x in a.from_pilot]
        doc = make_manifest(a.games, a.model, None if a.no_temperature else a.temperature, a.reasoning_effort,
                            a.max_tokens, a.repeats, a.primary_steps, a.keep_prompts or a.games == "pilot", a.fake,
                            a.ledger, a.data_root, decisions,
                            load_manifest(a.main_manifest) if a.main_manifest else None)
    except ValueError as e:
        sys.exit(f"no manifest: {e}")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=0)
    print(f"{len(doc['jobs'])} jobs, player {doc['player']}, primary {doc['primary_steps']} steps, "
          f"{doc['repeats']} repeats, ledger {doc['ledger']} -> {a.out}, manifest sha256 {doc['sha256']}")
    return 0


def main_jobs_open(doc: dict, main_manifest: str, main_records: str):
    """For the skeleton run: None when the main run (the manifest this one was made with) has a good record for every
    job, else what is missing."""
    if not main_manifest or not main_records:
        return "--main-manifest and --main-records are needed"
    try:
        main = load_manifest(main_manifest)
    except ValueError as e:
        return str(e)
    if main["sha256"] != doc.get("main_manifest_sha256"):
        return "another main manifest"
    ok = {key(r) for r in read_records_for_run(main_records)
          if "error" not in r and r.get("manifest_sha256") == main["sha256"]}
    left = sum(key(j) not in ok for j in main["jobs"])
    return f"{left} main jobs without a record" if left else None


def cmd_run(a) -> int:
    """0: every job has a record; 3: some ended with an error (run again to replay them); 5: stopped by money or STOP."""
    try:
        doc = load_manifest(a.manifest)
        check_manifest_files(doc, a.data_root)
    except ValueError as e:
        sys.exit(f"config error: {e}")
    if doc["games"] == "skeleton":
        open_jobs = main_jobs_open(doc, a.main_manifest, a.main_records)
        if open_jobs:
            sys.exit(f"the main run is not complete ({open_jobs}); the skeleton run starts after it")
    if doc["fake"] != a.out.endswith(".fake.jsonl"):
        sys.exit("a fake manifest writes only to *.fake.jsonl, a real one never")
    if not doc["fake"] and not os.environ.get("OPENAI_API_KEY"):
        sys.exit("OPENAI_API_KEY is not set")
    if not 1 <= a.workers <= MAX_WORKERS:
        sys.exit(f"at most {MAX_WORKERS} games at a time")
    lock = _Lock(doc["ledger"] + ".lock", wait=False)
    try:
        lock.__enter__()                              # one run of the study at a time, before the records are read
    except OSError:
        sys.exit("another run holds the study ledger")
    try:
        return _run_locked(a, doc)
    finally:
        lock.__exit__(None, None, None)


def _run_locked(a, doc: dict) -> int:
    old = read_records_for_run(a.out)
    if any(r.get("manifest_sha256") != doc["sha256"] for r in old):
        sys.exit(f"{a.out} holds records of another manifest; use a new file")
    done = {key(r) for r in old if "error" not in r}
    answers, stop_file = a.out + ".answers", a.out + ".STOP"
    os.makedirs(answers, exist_ok=True)
    init_worker(a.data_root, doc, answers, stop_file)
    todo = [j for j in doc["jobs"] if key(j) not in done][: a.limit]
    print(f"{len(todo)} of {len(doc['jobs'])} jobs to play; study spend {spent():.4f} USD, stop at {STOP_USD}", flush=True)
    if stop_now():
        print("stop line or STOP file: nothing started", flush=True)
        return 5
    n = err = 0
    stopped = False

    def feed(jobs):
        for j in jobs:                                # the parent stops handing out games at the stop line too
            if stop_now():
                return
            yield j

    def good():
        return {key(r) for r in read_jsonl(a.out) if "error" not in r}

    with open(a.out, "a", encoding="utf-8", newline="\n") as f:
        def write(rec):
            nonlocal n, err, stopped
            f.write(json.dumps(rec) + "\n")
            f.flush()
            n += 1
            err += "error" in rec
            stopped = stopped or bool(rec.get("stopped"))
            if n % 25 == 0:
                print(f"{n} played ({err} errors), study spend {spent():.4f} USD", flush=True)

        for rep in sorted({j["repeat"] for j in todo}):
            mine = [j for j in todo if j["repeat"] == rep]
            for rnd in range(1, ROUNDS + 1):
                _play(a, doc, answers, stop_file, feed(mine), write)
                ok = good()
                mine = [j for j in todo if j["repeat"] == rep and key(j) not in ok]
                if not mine or stop_now():
                    break
                print(f"repeat {rep}, round {rnd}: {len(mine)} games without a record are played again", flush=True)
            if mine or stop_now():
                # never start the next repeat while this one is incomplete
                print(f"repeat {rep}: {len(mine)} jobs without a record; the next repeat is not started", flush=True)
                stopped = stopped or stop_now()
                break
    ok = good()
    missing = sum(key(j) not in ok for j in todo)
    print(f"end: {n} played ({err} errors, {missing} games still without a record), study spend {spent():.4f} USD",
          flush=True)
    return 5 if stopped else 3 if missing else 0


_RUNNING = {"dir": None}                           # in a worker: where it says which game it plays


def _init_tracked(running_dir, *args) -> None:
    _RUNNING["dir"] = running_dir
    init_worker(*args)


def _tracked(job: dict) -> dict:
    """Says which game this worker starts: one small file per worker, replaced whole (no lock a killed worker could
    keep), then plays it."""
    path = os.path.join(_RUNNING["dir"], str(os.getpid()))
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump({"unit": job["unit"], "arm": job["arm"], "t": time.time()}, f)
    os.replace(path + ".tmp", path)
    return episode(job)


def _read_running(running_dir: str) -> dict:
    out = {}
    for name in os.listdir(running_dir):
        if name.isdigit():
            try:
                x = json.load(open(os.path.join(running_dir, name), encoding="utf-8"))
            except (OSError, ValueError):
                continue
            out[(x["unit"], x["arm"])] = (int(name), x["t"])
    return out


def _play(a, doc: dict, answers: str, stop_file: str, jobs, write) -> None:
    """One pool over the given games, each followed alone. Every worker says which game it starts. A game whose worker
    is gone without its result for LOST_GRACE_S (killed from outside) is handed out again at once; a game still running
    OVERDUE_S past its own clock (EPISODE_LIMIT_S, which normally ends it as an error record) has its worker killed and
    is handed out again. Only that worker and that game: the other games play on. A game lost LOST_TRIES times waits
    for the next round. At most twice as many games are handed out as there are workers."""
    running = os.path.join(answers, ".running")
    shutil.rmtree(running, ignore_errors=True)
    os.makedirs(running)
    pool = get_context("fork").Pool(a.workers, initializer=_init_tracked,
                                    initargs=(running, a.data_root, doc, answers, stop_file), maxtasksperchild=20)
    pending, started, gone, lost = {}, {}, {}, {}
    jobs = iter(jobs)
    written = set()

    def hand_out(j):
        pending[key(j)] = (j, pool.apply_async(_tracked, (j,)), time.time())

    try:
        while True:
            while len(pending) < 2 * a.workers:
                j = next(jobs, None)
                if j is None:
                    break
                hand_out(j)
            if not pending:
                return
            for k, (pid, t) in _read_running(running).items():
                # only a start after the game was handed out (not the note of a worker that lost it)
                if k in pending and t >= pending[k][2] and started.get(k, (0, 0))[1] < t:
                    started[k] = (pid, t)
                    gone.pop(k, None)
            for k, (j, res, _) in list(pending.items()):
                if not res.ready():
                    continue
                try:
                    rec = res.get()
                except Exception as e:  # noqa: BLE001
                    rec = {"unit": j["unit"], "arm": j["arm"], "seed": j["seed"], "repeat": j["repeat"],
                           "manifest_sha256": doc["sha256"], "error": f"pool: {redact(repr(e))[:300]}"}
                del pending[k]
                started.pop(k, None)
                gone.pop(k, None)
                if "error" not in rec and k in written:
                    print(f"a second result of {k[1]} {k[0][-40:]}: not written", flush=True)
                    continue
                written.add(k) if "error" not in rec else None
                write(rec)
            alive = {w.pid for w in getattr(pool, "_pool", []) if w.exitcode is None}
            now = time.time()
            for k, (pid, t) in list(started.items()):
                j, res, _ = pending[k]
                why = None
                if pid not in alive and not res.ready():
                    gone.setdefault(k, now)
                    if now - gone[k] > LOST_GRACE_S:
                        why = f"its worker {pid} is gone"
                elif now - t > EPISODE_LIMIT_S + OVERDUE_S and not res.ready():
                    try:
                        os.kill(pid, signal.SIGKILL)
                    except OSError:
                        pass
                    why = f"it ran {(now - t) / 60:.0f} min, its worker {pid} was killed"
                if why:
                    try:
                        os.remove(os.path.join(running, str(pid)))
                    except OSError:
                        pass
                    del pending[k]
                    started.pop(k)
                    gone.pop(k, None)
                    lost[k] = lost.get(k, 0) + 1
                    again = lost[k] < LOST_TRIES
                    print(f"lost game {k[1]} {k[0][-40:]}: {why}; "
                          f"{'handed out again' if again else 'left for the next round'}", flush=True)
                    if again:
                        hand_out(j)
            time.sleep(1)
    finally:
        pool.terminate()
        pool.join()


def cmd_status(a) -> int:
    doc = load_manifest(a.manifest)
    recs = read_jsonl(a.records)
    ok = {key(r): r for r in recs if "error" not in r and r.get("manifest_sha256") == doc["sha256"]}
    for r in range(1, doc["repeats"] + 1):
        mine = [j for j in doc["jobs"] if j["repeat"] == r]
        print(f"repeat {r}: {sum(key(j) in ok for j in mine)} of {len(mine)} played")
    LEDGER.update(path=doc.get("ledger") or a.ledger, offset=0, reserved={}, settled=0.0)
    print(f"error lines {sum('error' in r for r in recs)}; study spend {spent():.4f} USD "
          f"({len(LEDGER['reserved'])} open reservations)")
    return 0


def record_sha(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


def evidence_tail(actions: list, observations: list) -> str:
    """The `last:` part of rule_agent's evidence, rebuilt from a replay."""
    return " ; ".join(f"{a} -> {o[:60]}" for a, o in list(zip(actions, observations))[-4:])


def replay_one(rec: dict) -> dict:
    """The record's actions played again in the game. `same` needs the same win, win step, number of steps and the
    same last four observations as the record's evidence; the observations feed the mechanism measures."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task = rec["unit"].split("~", 1)[1]
    game = os.path.join(A.DATA_ROOT, *task.split("/"), "game.tw-pddl")
    env = textworld.gym.make(textworld.gym.register_game(game, textworld.EnvInfos(won=True, admissible_commands=True),
                                                         max_episode_steps=len(rec["actions"]) + 1,
                                                         wrappers=[AlfredDemangler(), AlfredInfos]))
    obs_log, valid = [], []
    won, won_step = False, None
    try:
        _obs, info = env.reset()
        for i, act in enumerate(rec["actions"]):
            valid.append(act in info["admissible_commands"])
            obs, _r, done, info = env.step(act)
            obs_log.append(" ".join(obs.split())[:200])
            if info["won"] and won_step is None:
                won, won_step = True, i + 1
            if done:
                break
    finally:
        env.close()
    m = rec["metrics"]
    tail = rec.get("evidence", "").split("| last: ", 1)[-1]
    checks = {"won": won == bool(m["won"]), "won_step": won_step == m["won_step"],
              "steps": len(obs_log) == len(rec["actions"]) == m["steps"],
              "evidence": bool(tail) and evidence_tail(rec["actions"], obs_log).startswith(tail)}
    return {"unit": rec["unit"], "arm": rec["arm"], "record_sha256": record_sha(rec), "same": all(checks.values()),
            "checks": checks, "won_step": won_step, "recorded": m["won_step"], "observations": obs_log, "valid": valid}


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
    print(f"replayed {len(out)}: {len(out) - len(bad)} the same, {len(bad)} differ"
          + "".join(f"\n  {x['unit'][-50:]} {x['arm']}: {x['checks']}" for x in bad[:10]))
    return 1 if bad else 0


CARRY_MAY_DIFFER = ("runner_sha256", "made_utc", "sha256")


def carry_records(old_doc: dict, old_records: list, new_doc: dict) -> list:
    """The records of a stopped run, for a new manifest that differs only in the runner's digest (a bookkeeping fix:
    same jobs, player, games, prompts and blocks). Each keeps the manifest and runner it was played with."""
    diff = sorted(k for k in set(old_doc) | set(new_doc) if k not in CARRY_MAY_DIFFER and old_doc.get(k) != new_doc.get(k))
    if diff:
        raise ValueError(f"the manifests differ in more than the runner: {diff}")
    out = []
    for r in old_records:
        if "error" in r:
            continue                                  # an error is played again, not carried
        if r.get("manifest_sha256") != old_doc["sha256"]:
            raise ValueError(f"a record of another manifest: {key(r)}")
        # the runner that played it is the old manifest's (checked when the run started); metrics.runner_sha256 is the
        # file on disk when the record was written, which can differ if the file was edited while the run went on
        # a record carried before keeps where it was played (the first manifest and runner), not the last stop
        r = dict(r, manifest_sha256=new_doc["sha256"],
                 carried=r.get("carried") or {"manifest_sha256": old_doc["sha256"],
                                              "runner_sha256": old_doc["runner_sha256"]})
        out.append(r)
    if len({key(r) for r in out}) != len(out):
        raise ValueError("two successes of one job")
    return out


def cmd_carry(a) -> int:
    if os.path.exists(a.out):
        sys.exit(f"{a.out} exists: records are carried once, into a new file")
    try:
        old, new = load_manifest(a.old_manifest), load_manifest(a.manifest)
        recs = carry_records(old, read_records_for_run(a.old_records), new)
    except ValueError as e:
        sys.exit(f"nothing carried: {e}")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        for r in recs:
            f.write(json.dumps(r) + "\n")
    src, dst = a.old_records + ".answers", a.out + ".answers"
    os.makedirs(dst, exist_ok=True)
    n = 0
    for name in os.listdir(src) if os.path.isdir(src) else ():
        shutil.copy2(os.path.join(src, name), os.path.join(dst, name))   # with its time: a watcher reads it
        n += 1
    print(f"{len(recs)} records carried from manifest {old['sha256'][:12]} to {new['sha256'][:12]} -> {a.out}; "
          f"{n} answer files copied", flush=True)
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="place_agent.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("blocks")
    s.add_argument("--out", required=True)
    s.add_argument("--extra", action="store_true", help="the skeleton blocks instead of the six arms")
    s = sub.add_parser("freeze")
    s.add_argument("--out", required=True)
    s.add_argument("--games", required=True, choices=("unseen", "pilot", "skeleton"))
    s.add_argument("--model", required=True)
    s.add_argument("--temperature", type=float, default=0.7)
    s.add_argument("--no-temperature", action="store_true", help="for models that take no temperature")
    s.add_argument("--reasoning-effort", default=None)
    s.add_argument("--max-tokens", type=int, default=2048)
    s.add_argument("--repeats", type=int, default=1)
    s.add_argument("--primary-steps", type=int, default=20)
    s.add_argument("--keep-prompts", action="store_true", help="also keep every prompt (always in the pilot)")
    s.add_argument("--fake", action="store_true", help="dry run without the API (records end in .fake.jsonl)")
    s.add_argument("--ledger", required=True, help="the one spend ledger of the whole study")
    s.add_argument("--data-root", required=True, help="the games, for the digest of their files")
    s.add_argument("--from-pilot", nargs="*", default=[], help="pilot decisions (place_analysis.py pilot --out)")
    s.add_argument("--main-manifest", default=None, help="for --games skeleton: the main run's manifest")
    s = sub.add_parser("run")
    s.add_argument("--manifest", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=4)
    s.add_argument("--limit", type=int, default=None, help="play only the first N jobs that are left (dry runs)")
    s.add_argument("--main-manifest", default=None, help="skeleton run: the main run's manifest")
    s.add_argument("--main-records", default=None, help="skeleton run: the main run's records (must be complete)")
    s = sub.add_parser("status")
    s.add_argument("--manifest", required=True)
    s.add_argument("--records", required=True)
    s.add_argument("--ledger", default=None, help="only for an old manifest without its ledger")
    s = sub.add_parser("replay")
    s.add_argument("--records", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=4)
    s = sub.add_parser("carry", help="records of a run stopped for a bookkeeping fix, into the new manifest's file")
    s.add_argument("--old-manifest", required=True)
    s.add_argument("--old-records", required=True)
    s.add_argument("--manifest", required=True)
    s.add_argument("--out", required=True)
    a = p.parse_args(argv)
    return {"blocks": cmd_blocks, "freeze": cmd_freeze, "run": cmd_run, "status": cmd_status,
            "replay": cmd_replay, "carry": cmd_carry}[a.cmd](a)


for _f in (episode, replay_one):
    _f.__module__ = __name__


if __name__ == "__main__":
    sys.exit(main())
