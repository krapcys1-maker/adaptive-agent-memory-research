"""A small ALFWorld check for a volunteer with an API key and no GPU: 40 games x 3 arms, one play each.
The guide is ../API_CELL.md. For Linux, macOS or WSL.

    python api_cell.py estimate --price-in 0.10 --price-out 0.40                     # no network, no key
    python api_cell.py prepare --dir my-cell --base-url https://host/v1 --model NAME \\
        --price-in 0.10 --price-out 0.40 --max-usd 3                                 # writes my-cell/card.json
    python api_cell.py run --dir my-cell --base-url https://host/v1 --key-env MY_KEY --data-root $ALFWORLD_DATA/json_2.1.1
    python api_cell.py check --dir my-cell --data-root $ALFWORLD_DATA/json_2.1.1     # CPU, no key: replays every game
    python api_cell.py summary --dir my-cell

Nothing here is a new experiment. The games are 40 of the 285 of ../CONFIRM_PLAN.md, the prompt, the game loop, the
filler and the two walkthroughs are those of that run, and the spend ledger, the retries and the worker pool are those
of place_agent.py. All of it is imported, not copied. What is new:

- the memory blocks are frozen in ../data/confirm_api_cell.json, so no tokenizer and no /tokenize endpoint is needed;
- any OpenAI-compatible chat endpoint, with the prices and the spending limit given by the volunteer;
- the first prompt of every episode is compared with the frozen digest of the 285-game run BEFORE it is sent, so
  another game archive or another prompt costs nothing.

Money: before every request an upper bound of its cost is reserved in ledger.jsonl (every byte of the prompt counted as
a token, and the whole output limit); the token counts of the answer settle it. No request is sent when what is spent,
what is reserved and the new bound together pass --max-usd. A request that may have been billed without an answer
(timeout, 5xx) stays counted at its bound.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import importlib.metadata
import importlib.util
import io
import json
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
from multiprocessing import get_context

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
REPO = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(HERE))))


def _load(name: str, file: str):
    """A private copy of a runner, so that the changes below stay in it."""
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, file))
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod                               # the worker pool finds functions by module name
    old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
    spec.loader.exec_module(mod)
    sys.dont_write_bytecode = old
    return mod


_before = sys.modules.get("confirm_relevance_agent")
C = _load("api_cell_confirm_agent", "confirm_agent.py")   # the 285 games, their pins and the check of the game files
if _before is not None:
    sys.modules["confirm_relevance_agent"] = _before      # leave another copy of that runner as it was
P = _load("api_cell_place_agent", "place_agent.py")       # the ledger, the retries, the pool, the replay
R, A = P.R, P.A                                           # the game loop and the V6 agent that this copy of P uses

PROGRAM = "api-cell-v1"
ARMS = ("none", "placebo", "retrieved_task")
PER_TYPE = 8                                              # games of each of the five task types
PREFIX = "api"                                            # units are api1~<game>: other sampling seeds than cf1~...
GAMES = os.path.join(DATA, "confirm_api_cell.json")
GAMES_SHA256 = "fa4a8871365f42565f573c07a972ee230606226a2630fb845c119f09c756275c"
CODE_SHA256 = {                                           # the imported runners; what they import is pinned by C
    "confirm_agent.py": "622e1182a43c80215861d99628abfa9714c55a6f8c5911cd28894d1319abd372",
    "place_agent.py": "e5a9db3928d1ede607d033f7dcf134189df395afdf3d937295c43a584f13b127"}
VERSIONS = {"alfworld": "0.4.2", "textworld": "1.7.0"}
T_STAR, MAX_STEPS = 20, 50
TEMPERATURE = 0.7
MAX_TOKENS = (2048, 4096, 8192)                           # the confirmation used 2048; more only for reasoning models
MAX_WORKERS = 8
REQUEST_TIMEOUT_S = 300
FAILS_IN_A_ROW = 5
FORK = hasattr(os, "fork")                                # without it, one game at a time in this process
EXTRA_KEYS = ("reasoning", "thinking", "enable_thinking", "chat_template_kwargs", "provider")
# published token counts per episode (prompt and answer together), for `estimate`
PACKAGES = {"Qwen3-4B": "data/lab/alfworld-confirm-285-qwen3-4b", "Qwen3.5-9B": "data/lab/alfworld-confirm-285-qwen35-9b",
            "Llama-3.1-8B": "data/contrib/confirm-llama31-8b-hoyant-su"}
ANSWER_TOKENS = 300                                       # tokens of one answer in those runs, see API_CELL.md

P.ARMS, P.PROGRAM, P.MAX_WORKERS = ARMS, PROGRAM, MAX_WORKERS
P.EPISODE_LIMIT_S = 5400                                  # a slow endpoint needs more than place_agent's half hour
P.TRANSIENT_ATTEMPTS = 12                                 # about 8 minutes of waiting for one answer


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def digest(obj) -> str:
    return sha(json.dumps(obj, sort_keys=True))


# --- the frozen games and blocks -----------------------------------------------------------------------------------
_CACHE: dict = {}


def draw_games() -> list:
    """The rule: of the 285 confirmation games, leave out the 7 whose object starts in two places (they can report a
    win that is none); then draw PER_TYPE games of every task type with a fixed seed. No result was used."""
    by = collections.defaultdict(list)
    for g in C.games():
        if not g["two_places"]:
            by[A.ttype_of(g["task"])].append(g["task"])
    return [t for ty in sorted(by) for t in sorted(random.Random(f"{PROGRAM}|{ty}").sample(sorted(by[ty]), PER_TYPE))]


def frozen() -> dict:
    if "frozen" not in _CACHE:
        if R.sha256(GAMES) != GAMES_SHA256:
            raise ValueError(f"{GAMES} differs from its pinned sha256")
        with open(GAMES, encoding="utf-8") as f:
            _CACHE["frozen"] = json.load(f)
        _CACHE["games"] = {g["task"]: g for g in _CACHE["frozen"]["games"]}
    return _CACHE["frozen"]


def game(task: str) -> dict:
    frozen()
    return _CACHE["games"][task]


def block(task: str, arm: str):
    """The memory text of one game and arm (None for `none`), as the 285-game run with Qwen3-4B showed it."""
    g = game(task)
    if arm == "none":
        return None
    if arm == "placebo":
        text = frozen()["placebo_blocks"][g["placebo_block"]]
    elif arm == "retrieved_task":
        if "bank" not in _CACHE:
            with open(R.V6_BANK, encoding="utf-8") as f:
                _CACHE["bank"] = {b["task"]: b for b in map(json.loads, f)}
        text = A.wrap([A.render(_CACHE["bank"][s]) for s in g["sources"]])
    else:
        raise ValueError(f"arm {arm} is not one of {ARMS}")
    if sha(text) != g["block_sha256"][arm]:
        raise ValueError(f"the {arm} block of {task} differs from the frozen one")
    return text


def jobs() -> list:
    """The games in a seeded random order, the three arms of a game next to each other in a seeded random order."""
    return P.jobs_for([g["task"] for g in frozen()["games"]], 1, PREFIX)


def code_digests() -> dict:
    """Every file that decides what is asked and how it is counted; a changed one is refused."""
    C.check_instrument()                                  # the bank, the filler, the V6 agent, rule_agent.py and more
    for name, want in CODE_SHA256.items():
        if R.sha256(os.path.join(HERE, name)) != want:
            raise ValueError(f"{name} differs from its pinned sha256")
    return {**C.V.PINS, **{"rule_v2/src/" + k: v for k, v in CODE_SHA256.items()},
            "rule_v2/src/api_cell.py": R.sha256(os.path.abspath(__file__))}


def block_digests() -> dict:
    out = {arm: digest([sha(block(g["task"], arm) or "") for g in frozen()["games"]]) for arm in ARMS}
    return {**out, "file": GAMES_SHA256}


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """rule_agent.select from the frozen file; it also says which first prompt must come next."""
    g = game(task)
    if goal != g["goal"]:
        raise RuntimeError(f"the goal of {task} is {goal!r}, not {g['goal']!r}")
    text = block(task, arm)
    STEP["want"] = g["step0_sha256"][arm]
    own, full = g["memory_tokens"][arm], g["memory_tokens"]["retrieved_task"]
    return {"block": text, "sources": g["sources"] if arm == "retrieved_task" else [], "suffix": R.suffix(text, mode),
            "memory_tokens": own, "metrics": {"block_sha256": None if text is None else sha(text), "matched_block_tokens":
            None if text is None else full, "block_length_diff": None if text is None else round(own / full - 1, 4)}}


def _no_tokenizer(_text):
    raise RuntimeError("the blocks are frozen: nothing here counts tokens")


# --- the endpoint --------------------------------------------------------------------------------------------------
STEP = {"want": None}
NET = {"base_url": None, "key": None, "max_tokens_field": "max_tokens", "seed": True, "extra": {}}
_REDACT = P.redact


def redact(text) -> str:
    text = str(text)
    return _REDACT(text.replace(NET["key"], "<key>") if NET["key"] else text)


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key to another address: it is an error instead."""

    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(_NoRedirect)


def halt(reason: str) -> None:
    """Stop the whole run, all workers, before the next request. The next `run` clears it."""
    path = P.LEDGER["stop_file"]
    if path and not os.path.exists(path):
        with open(path, "w", encoding="utf-8") as f:
            f.write("auto: " + redact(reason) + "\n")


def counters(u, text) -> dict | None:
    """The usage of one answer in clean integers, or None when it cannot be trusted (then the bound is charged).
    Some providers leave reasoning tokens out of completion_tokens and only count them in total_tokens."""
    def n(x):
        return x if isinstance(x, int) and x >= 0 else 0
    if not isinstance(u, dict) or n(u.get("prompt_tokens")) == 0:
        return None
    inp, out = n(u["prompt_tokens"]), n(u.get("completion_tokens"))
    out = max(out, n(u.get("total_tokens")) - inp)
    if out == 0 and text:
        return None
    return {"prompt_tokens": inp, "completion_tokens": out,
            "prompt_tokens_details": {"cached_tokens": min(inp, n((u.get("prompt_tokens_details") or {}).get("cached_tokens")))},
            "completion_tokens_details": {
                "reasoning_tokens": n((u.get("completion_tokens_details") or {}).get("reasoning_tokens"))}}


def post(body: dict, _timeout: int) -> dict:
    """One request. place_agent.call_openai has reserved its bound, and settles or keeps it by what happens here."""
    send = dict(body)
    limit = send.pop("max_completion_tokens")
    send[NET["max_tokens_field"]] = limit
    if not NET["seed"]:
        send.pop("seed", None)
    send.update(NET["extra"])
    req = urllib.request.Request(NET["base_url"] + "/chat/completions", method="POST", data=json.dumps(send).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + NET["key"],
                                          "User-Agent": "aamr-api-cell/1"})

    def fail(code: int, text: str, retry_after=None):
        text = redact(text)                               # before anything cuts it, so no part of a key is left
        if code in (401, 402, 403, 404) or 300 <= code < 400:
            halt(f"HTTP {code} from the endpoint: {text[:300]}")
        try:
            headers = {"retry-after": str(max(0.0, float(retry_after)))}
        except (TypeError, ValueError):                   # no such header, or a date
            headers = {}
        raise urllib.error.HTTPError(NET["base_url"], code, "refused", headers, io.BytesIO(text.encode()))

    try:
        with OPENER.open(req, timeout=REQUEST_TIMEOUT_S) as r:
            j = json.load(r)
    except urllib.error.HTTPError as e:
        fail(e.code, e.read().decode("utf-8", "replace"), e.headers.get("retry-after"))
    if not isinstance(j, dict) or not j.get("choices"):   # an error sent with status 200
        err = j.get("error") if isinstance(j, dict) else None
        code = err.get("code") if isinstance(err, dict) else None
        fail(code if isinstance(code, int) and 400 <= code < 600 else 502, json.dumps(err or j))
    choice = j["choices"][0]
    text = (choice.get("message") or {}).get("content")
    text = text.replace(NET["key"], "<key>") if isinstance(text, str) else ""
    usage = counters(j.get("usage"), text)
    if usage:
        paid = P.cost(body["model"], usage["prompt_tokens"], usage["prompt_tokens_details"]["cached_tokens"],
                      usage["completion_tokens"])
        if paid > P.bound_of(body["model"], body["messages"][0]["content"], limit) * (1 + 1e-9):
            halt("one answer was billed above its upper bound (more tokens than the request allows), so --max-usd "
                 "cannot be guaranteed with this endpoint")
    seen = P.USAGE.setdefault("served_models", [])
    if j.get("model") and str(j["model"]) not in seen:
        seen.append(str(j["model"]))
    return {"usage": usage, "choices": [{"message": {"content": text}, "finish_reason": choice.get("finish_reason")}]}


_PLACE_CHAT = P.chat


def chat(prompt: str, seed: int) -> tuple:
    """place_agent.chat after the check of the first prompt. Four empty answers are an error, never a lost game."""
    want, STEP["want"] = STEP["want"], None
    if want and sha(prompt) != want:
        halt("the first prompt differs from the one of the 285-game run: another game archive or other versions of "
             f"alfworld and textworld (needed: {VERSIONS}). Nothing was sent")
        raise P.Stop("first prompt differs")
    text, used, empty, finish = _PLACE_CHAT(prompt, seed)
    if not text.strip():
        raise A.ServerError(f"no text in {empty} answers: the model may spend its whole output limit on reasoning "
                            "(turn reasoning off or raise --max-tokens in a new cell)")
    return text, used, empty, finish


_PLACE_EPISODE, _PLACE_INIT, _PLACE_PLAY = P.episode, P.init_worker, P._play


def _tail(path: str) -> list:
    out = []
    if os.path.exists(path):
        with open(path, encoding="utf-8") as f:
            for x in f:
                try:
                    out.append("error" in json.loads(x))
                except ValueError:                        # a line another process is writing now
                    pass
    return out


def episode(job: dict) -> dict:
    """place_agent.episode, with this program's marks. A failed game before the first good one, or FAILS_IN_A_ROW
    failed games, stop the run: a wrong setting must not use up the money."""
    STEP["want"] = None
    rec = _PLACE_EPISODE(job)
    if "error" not in rec:
        rec["metrics"].update(stage=PROGRAM, api_cell_sha256=R.sha256(os.path.abspath(__file__)))
    elif not rec.get("stopped"):
        errors = _tail(P.LEDGER["stop_file"][: -len(".STOP")])
        if all(errors) or (len(errors) >= FAILS_IN_A_ROW - 1 and all(errors[1 - FAILS_IN_A_ROW:])):
            halt("games fail: " + rec["error"])
    return rec


def init_worker(*args) -> None:
    _PLACE_INIT(*args)
    A.count_tokens = P.count_tokens = _no_tokenizer


def play(a, doc, answers, stop_file, todo, write) -> None:
    """The pool of place_agent.py, or one game at a time in this process."""
    if FORK:
        return _PLACE_PLAY(a, doc, answers, stop_file, todo, write)
    for j in todo:
        write(P.episode(j))


# place_agent.py and rule_agent.py look these up when they run, in this private copy only
R.select, A.chat = select, chat
P.redact, P.post, P.episode, P.init_worker, P._play = redact, post, episode, init_worker, play


# --- the card ------------------------------------------------------------------------------------------------------
def clean_url(url: str) -> str:
    u = urllib.parse.urlsplit(url.strip())
    local = u.hostname in ("localhost", "127.0.0.1", "::1")
    if u.scheme != "https" and not (u.scheme == "http" and local) or not u.hostname:
        raise ValueError("--base-url must start with https:// (http:// only for a server on this computer)")
    if u.username or u.password or u.query or u.fragment:
        raise ValueError("--base-url must hold no user name, key or query")
    return url.strip().rstrip("/").removesuffix("/chat/completions").rstrip("/")


def read_key(name: str) -> str:
    """The key, only from the environment. No message repeats what was typed: it could be the key itself."""
    if not re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", name or "") or not os.environ.get(name):
        raise ValueError("--key-env takes the NAME of an environment variable that holds the key; it is not set")
    key = os.environ[name].strip()
    if len(key) < 4 or not re.fullmatch(r"[!-~]+", key):
        raise ValueError("the key in that environment variable is too short or holds spaces or other characters")
    return key


def versions() -> dict:
    out = {}
    for name in VERSIONS:
        try:
            out[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            out[name] = None
    return out


def make_card(a) -> dict:
    url = clean_url(a.base_url)
    extra = json.loads(a.extra) if a.extra else {}
    if not isinstance(extra, dict) or set(extra) - set(EXTRA_KEYS):
        raise ValueError(f"--extra takes a JSON object with these keys only: {EXTRA_KEYS}")
    cached = a.price_in if a.price_cached is None else a.price_cached
    if min(a.price_in, a.price_out, cached) < 0 or not a.price_in + a.price_out > 0 or not 0 < a.max_usd < float("inf"):
        raise ValueError("prices in USD per million tokens and --max-usd must be above 0")
    card = {"program": PROGRAM, "endpoint_host": urllib.parse.urlsplit(url).netloc, "base_url_sha256": sha(url),
            "player": {"model": a.model, "temperature": None if a.no_temperature else TEMPERATURE,
                       "reasoning_effort": a.reasoning_effort, "max_tokens": a.max_tokens},
            "request": {"max_tokens_field": a.max_tokens_field, "seed": not a.no_seed, "extra": extra},
            "prompt": "v6", "format_reminder": True, "max_steps": MAX_STEPS, "primary_steps": T_STAR, "repeats": 1,
            "arms": list(ARMS), "games": len(frozen()["games"]), "jobs_sha256": digest(jobs()),
            "usd_per_million": {"input": a.price_in, "cached_input": cached, "output": a.price_out},
            "max_usd": a.max_usd, "code_sha256": code_digests(), "blocks_sha256": block_digests(),
            "versions": versions(), "keep_prompts": False, "fake": False,
            "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    card["sha256"] = P.manifest_sha(card)
    return card


def load_card(folder: str) -> dict:
    """The card, unchanged since `prepare` and made with the code and blocks that are here now."""
    card = P.load_manifest(os.path.join(folder, "card.json"))
    if card.get("program") != PROGRAM:
        raise ValueError("this card is of another program")
    now = {"code_sha256": code_digests(), "blocks_sha256": block_digests(), "jobs_sha256": digest(jobs()),
           "arms": list(ARMS), "games": len(frozen()["games"]), "prompt": "v6", "format_reminder": True,
           "max_steps": MAX_STEPS, "primary_steps": T_STAR, "repeats": 1, "fake": False}
    changed = [k for k, v in now.items() if card.get(k) != v]
    if changed:
        raise ValueError(f"changed since the card was made: {changed}; use the repository version of the card")
    return card


def records_path(folder: str) -> str:
    return os.path.join(folder, "records.jsonl")


# --- estimate ------------------------------------------------------------------------------------------------------
def published(repo: str = REPO) -> dict:
    """{model: (tokens, answers)} of one play of the 40 games in the three arms, the mean of the three published
    repeats; and "all games last 50 steps": the longest case, from the published 50-step episodes of each arm."""
    mine, out, longest = {g["task"] for g in frozen()["games"]}, {}, 0.0
    for name, folder in PACKAGES.items():
        with open(os.path.join(repo, *folder.split("/"), "per_episode.csv"), encoding="utf-8", newline="") as f:
            rows = [r for r in csv.DictReader(f) if r["arm"] in ARMS]
        got = [r for r in rows if r["task"] in mine]
        if len(got) != len(mine) * len(ARMS) * 3:
            raise ValueError(f"{folder}: {len(got)} episodes of the 40 games, not {len(mine) * len(ARMS) * 3}")
        out[name] = (sum(int(r["tokens"]) for r in got) / 3, sum(int(r["steps"]) for r in got) / 3)
        full = collections.defaultdict(list)
        for r in rows:
            if int(r["steps"]) == MAX_STEPS:
                full[r["arm"]].append(int(r["tokens"]))
        longest = max(longest, sum(len(mine) * sum(v) / len(v) for v in full.values()))
    return {**out, "every game lasts 50 steps": (longest, float(len(mine) * len(ARMS) * MAX_STEPS))}


def estimate(price_in: float, price_out: float, answer_tokens: int = ANSWER_TOKENS, seconds: float = 4.0,
             workers: int = 4) -> list:
    out = []
    for name, (tokens, answers) in published().items():
        inp, gen = tokens - answers * ANSWER_TOKENS, answers * answer_tokens
        out.append({"as": name, "answers": round(answers), "input_tokens": round(inp), "output_tokens": round(gen),
                    "usd": (inp * price_in + gen * price_out) / 1e6, "hours": answers * seconds / workers / 3600})
    return out


def print_estimate(rows: list, a) -> None:
    print("One play of 40 games in 3 arms (120 episodes), if your model played like:")
    for r in rows:
        print(f"  {r['as']:<26}{r['answers']:>6} answers, {r['input_tokens'] / 1e6:6.2f}M input x {a.price_in} + "
              f"{r['output_tokens'] / 1e6:5.2f}M output x {a.price_out} = {r['usd']:8.2f} USD")
    print(f"Input: the published token counts of these 40 games minus {ANSWER_TOKENS} per answer. Output: "
          f"{a.answer_tokens} tokens per answer (--answer-tokens). A reasoning model can write many times more.")


def cmd_estimate(a) -> int:
    rows = estimate(a.price_in, a.price_out, a.answer_tokens, a.seconds_per_answer, a.workers)
    print_estimate(rows, a)
    h = [r["hours"] for r in rows]
    print(f"Time: answers x {a.seconds_per_answer} s / {a.workers} games at a time = {min(h):.1f} to {max(h):.1f} hours; "
          "the seconds per answer are a guess, not a measurement (--seconds-per-answer).")
    return 0


# --- prepare and run -----------------------------------------------------------------------------------------------
def cmd_prepare(a) -> int:
    path = os.path.join(a.dir, "card.json")
    if os.path.exists(path):
        raise ValueError(f"{path} exists: one folder holds one cell")
    card = make_card(a)
    a.answer_tokens = ANSWER_TOKENS
    rows = estimate(a.price_in, a.price_out)
    os.makedirs(a.dir, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="\n") as f:
        json.dump(card, f, indent=1)
    print_estimate(rows, a)
    if a.max_usd < max(r["usd"] for r in rows[:-1]):
        print("Your --max-usd is below part of this estimate: the run may stop before it is complete.")
    if card["versions"] != VERSIONS:
        print(f"Installed here: {card['versions']}; the games need {VERSIONS}.")
    print(f"card -> {path}. No request was sent.")
    return 0


def cmd_run(a) -> int:
    """0: all 120 episodes have a record; 6: some are still to be played (run again); 5: stopped by the spending limit,
    a STOP file or a failing endpoint."""
    card = load_card(a.dir)
    url, NET["key"] = clean_url(a.base_url), read_key(a.key_env)
    if sha(url) != card["base_url_sha256"]:
        raise ValueError(f"the card is for another address at {card['endpoint_host']}: one cell has one endpoint")
    if not 1 <= a.workers <= MAX_WORKERS:
        raise ValueError(f"--workers must be 1 to {MAX_WORKERS}")
    if os.environ.get("LADDER_EPISODE_TIMEOUT"):
        raise ValueError("unset LADDER_EPISODE_TIMEOUT: a short limit would remove long, mostly lost games")
    cap = card["max_usd"] if a.max_usd is None else a.max_usd
    if not 0 < cap < float("inf"):
        raise ValueError("--max-usd must be above 0")
    C.check_files(a.data_root)                            # the 285 game files of the plan, before any request
    usd, model = card["usd_per_million"], card["player"]["model"]
    P.PRICES = {model: (usd["input"], usd["cached_input"], usd["output"])}
    P.STOP_USD = P.HARD_USD = cap
    NET.update(base_url=url, **card["request"])
    a.out, ledger = records_path(a.dir), os.path.abspath(os.path.join(a.dir, "ledger.jsonl"))
    if os.path.exists(a.out) and not os.path.exists(ledger):
        raise ValueError(f"{ledger} is missing: without it the money already spent is not counted")
    doc, stop = {**card, "jobs": jobs(), "ledger": ledger}, a.out + ".STOP"
    lock = P._Lock(ledger + ".lock", wait=False)
    try:
        lock.__enter__()
    except OSError:
        raise ValueError("another run is using this folder") from None
    try:
        if os.path.exists(stop) and _stop_reason(stop):
            os.remove(stop)                               # made by an earlier run, not by the user
        code = P._run_locked(a, doc)
        spent = P.spent()
    finally:
        lock.__exit__(None, None, None)
    done = sum("error" not in r for r in P.read_jsonl(a.out))
    print(f"{done} of {len(doc['jobs'])} episodes have a record; {spent:.4f} of {cap} USD used (requests without an "
          "answer are counted at their upper bound)")
    if done == len(doc["jobs"]):
        print("complete: now run `check`, then `summary`")
        return 0
    if done:
        print(f"at this rate all {len(doc['jobs'])} episodes cost about {spent / done * len(doc['jobs']):.2f} USD")
    if os.path.exists(stop):
        print("stopped: " + (_stop_reason(stop) or f"{stop} exists; delete it to go on"))
    elif code == 5:
        print("stopped at the spending limit: `run` with a higher --max-usd goes on from here")
    return 5 if code == 5 else 6


def _stop_reason(path: str) -> str:
    with open(path, encoding="utf-8") as f:
        text = f.read().strip()
    return text[len("auto: "):] if text.startswith("auto: ") else ""


# --- check ---------------------------------------------------------------------------------------------------------
def problems_of(card: dict, recs: list) -> tuple:
    """({(unit, arm): record}, problems) from the records alone: completeness, no duplicates, settings, blocks."""
    want, good, bad = {P.key(j): j for j in jobs()}, {}, []
    p = card["player"]
    fixed = {"prompt": card["prompt"], "temperature": p["temperature"], "max_tokens": p["max_tokens"],
             "max_steps": MAX_STEPS, "t_star": T_STAR, "history_length": 50, "model": p["model"], "player": p,
             "program": PROGRAM, "stage": PROGRAM, "fake": False, "min_tokens": None,
             "api_cell_sha256": card["code_sha256"]["rule_v2/src/api_cell.py"],
             "runner_sha256": CODE_SHA256["place_agent.py"]}
    for r in recs:
        k = (r.get("unit"), r.get("arm"))
        name = f"{k[1]} {str(k[0])[-45:]}"
        if k not in want:
            bad.append(f"{name}: not a job of this cell")
            continue
        if r.get("manifest_sha256") != card["sha256"]:
            bad.append(f"{name}: made with another card")
        if "error" in r:
            continue
        if k in good:
            bad.append(f"{name}: two records of one episode")
            continue
        good[k], m, g = r, r["metrics"], game(want[k]["task"])
        wrong = [x for x, v in fixed.items() if m.get(x) != v]
        text = block(g["task"], r["arm"])
        for x, got, v in (("first prompt", m.get("prompt_sha256_step0"), g["step0_sha256"][r["arm"]]),
                          ("block", m.get("block_sha256"), None if text is None else sha(text)),
                          ("walkthroughs", r["memory_sources"], g["sources"] if r["arm"] == "retrieved_task" else []),
                          ("solved", r["solved"], bool(m["won"]) and m["won_step"] <= T_STAR),
                          ("steps", m["steps"], len(r["actions"])),
                          ("one paid answer per step", (m.get("usage") or {}).get("calls", 0) >= m["steps"], True)):
            if got != v:
                wrong.append(x)
        if wrong:
            bad.append(f"{name}: {', '.join(wrong)} not as fixed")
    missing = len(want) - len(good)
    if missing:
        bad.append(f"{missing} of {len(want)} episodes have no record")
    return good, bad


def replay_one(rec: dict) -> dict:
    """place_agent.replay_one, and as many refused actions as the record says."""
    try:
        x = P.replay_one(rec)
    except Exception as e:  # noqa: BLE001  one broken record must not hide the others
        return {"unit": rec["unit"], "arm": rec["arm"], "record_sha256": P.record_sha(rec), "same": False,
                "checks": {"error": repr(e)[:200]}}
    x["checks"]["invalid_actions"] = sum(not v for v in x["valid"]) == rec["metrics"]["invalid_actions"]
    x["same"] = all(x["checks"].values())
    return x


def replay_all(recs: list, data_root: str, workers: int) -> list:
    if not FORK:
        P._init_replay(data_root)
        return [replay_one(r) for r in recs]
    # TextWorld keeps about 35 MB per loaded game until its process ends, so a worker is replaced after 10
    with get_context("fork").Pool(workers, initializer=P._init_replay, initargs=(data_root,), maxtasksperchild=10) as p:
        return p.map(replay_one, recs, chunksize=1)


def cmd_check(a) -> int:
    card = load_card(a.dir)
    C.check_files(a.data_root)
    path = records_path(a.dir)
    good, bad = problems_of(card, P.read_jsonl(path))
    done = replay_all(list(good.values()), a.data_root, a.workers)
    bad += [f"{x['arm']} {x['unit'][-45:]}: the replay differs ({[k for k, v in x['checks'].items() if v is not True]})"
            for x in done if not x["same"]]
    served = sorted({s for r in good.values() for s in r["metrics"]["usage"].get("served_models", [])})
    out = {"card_sha256": card["sha256"], "records_sha256": R.sha256(path) if os.path.exists(path) else None,
           "episodes": len(good), "replayed_the_same": sum(x["same"] for x in done), "ok": not bad, "problems": bad,
           "served_models": served, "unmetered_answers": sum(r["metrics"]["usage"].get("unmetered", 0) for r in good.values())}
    with open(os.path.join(a.dir, "check.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print(f"{len(good)} of {len(jobs())} episodes, {out['replayed_the_same']} replayed with the same result; the endpoint "
          f"named the model {served}")
    for x in bad[:20]:
        print("  problem: " + x)
    print("check passed" if not bad else f"check FAILED: {len(bad)} problems, all in check.json")
    return 1 if bad else 0


# --- summary -------------------------------------------------------------------------------------------------------
def summarize(card: dict, good: dict) -> tuple:
    """(summary, rows of the per-game table). Only games with all three arms count."""
    by = collections.defaultdict(dict)
    for (unit, arm), r in good.items():
        by[unit.split("~", 1)[1]][arm] = r["metrics"]
    order = [g["task"] for g in frozen()["games"]]
    full = [t for t in order if set(by[t]) == set(ARMS)]

    def won(t, arm, limit):
        s = by[t][arm]["won_step"]
        return int(s is not None and s <= limit)

    out = {"program": PROGRAM, "card_sha256": card["sha256"], "model": card["player"]["model"],
           "endpoint_host": card["endpoint_host"], "games_counted": len(full), "games_planned": len(order), "arms": {},
           "same_game_pairs": {}}
    for arm in ARMS:
        ms = [by[t][arm] for t in full]
        out["arms"][arm] = {**{f"won_within_{n}": sum(won(t, arm, n) for t in full) for n in (T_STAR, MAX_STEPS)},
                            "answers": sum(m["steps"] for m in ms), "invalid_actions": sum(m["invalid_actions"] for m in ms),
                            "truncated": sum(m["truncated"] for m in ms),
                            "input_tokens": sum(m["usage"].get("input", 0) for m in ms),
                            "output_tokens": sum(m["usage"].get("output", 0) for m in ms),
                            "usd": round(sum(m["cost_usd"] for m in ms), 4)}
    for x, y in (("retrieved_task", "none"), ("retrieved_task", "placebo"), ("placebo", "none")):
        for n in (T_STAR, MAX_STEPS):
            d = [won(t, x, n) - won(t, y, n) for t in full]
            out["same_game_pairs"][f"{x} vs {y}, {n} steps"] = {"only_first_won": d.count(1), "only_second_won": d.count(-1)}
    rows = [{"task": t, "type": A.ttype_of(t), **{f"{arm}_won_step": by[t][arm]["won_step"] or "" for arm in ARMS},
             **{f"{arm}_steps": by[t][arm]["steps"] for arm in ARMS}} for t in full]
    return out, rows


def cmd_summary(a) -> int:
    card = load_card(a.dir)
    good, bad = problems_of(card, P.read_jsonl(records_path(a.dir)))
    if bad and not a.partial:
        for x in bad[:10]:
            print("  problem: " + x)
        raise ValueError("no summary of an incomplete or changed cell (--partial shows the games played in all arms)")
    out, rows = summarize(card, good)
    try:
        with open(os.path.join(a.dir, "check.json"), encoding="utf-8") as f:
            ck = json.load(f)
        out["checked"] = bool(ck["ok"] and ck["records_sha256"] == R.sha256(records_path(a.dir))
                              and ck["card_sha256"] == card["sha256"])
    except (OSError, ValueError, KeyError):
        out["checked"] = False
    n = out["games_counted"]
    print(f"{out['model']} at {out['endpoint_host']}: {n} of {out['games_planned']} games"
          + ("" if n == out["games_planned"] else " (INCOMPLETE, not a result)")
          + ("" if out["checked"] else "; NOT CHECKED, run `check` first"))
    print(f"\n| Arm | Won within {T_STAR} steps | Won within {MAX_STEPS} steps | Answers | USD |\n|---|---:|---:|---:|---:|")
    for arm, x in out["arms"].items():
        print(f"| `{arm}` | {x[f'won_within_{T_STAR}']} of {n} | {x[f'won_within_{MAX_STEPS}']} of {n} | {x['answers']} | "
              f"{x['usd']:.2f} |")
    print("\n| Same games | Only the first won | Only the second won |\n|---|---:|---:|")
    for k, x in out["same_game_pairs"].items():
        print(f"| {k} | {x['only_first_won']} | {x['only_second_won']} |")
    print("\nStep of the win, - for a game not won in 50 steps:\n\n| Game | " + " | ".join(f"`{x}`" for x in ARMS)
          + " |\n|---|" + "---:|" * len(ARMS))
    for r in rows:
        print(f"| {r['task'].split('/')[1]} | " + " | ".join(str(r[f'{x}_won_step'] or '-') for x in ARMS) + " |")
    print(f"\n{n} games are a small check. They cannot confirm or refute the 285-game result.")
    with open(os.path.join(a.dir, "summary.json"), "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    if rows:
        with open(os.path.join(a.dir, "per_game.csv"), "w", encoding="utf-8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
            w.writeheader()
            w.writerows(rows)
    return 0


# --- how the frozen file was made (maintainers) --------------------------------------------------------------------
def first_view(task: str, data_root: str) -> tuple:
    """(observation, goal, actions) of a game before the first step, as rule_agent.episode sees them."""
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    path = os.path.join(data_root, *task.split("/"), "game.tw-pddl")
    env = textworld.gym.make(textworld.gym.register_game(path, textworld.EnvInfos(won=True, admissible_commands=True),
                                                         max_episode_steps=MAX_STEPS,
                                                         wrappers=[AlfredDemangler(), AlfredInfos]))
    obs, info = env.reset()
    env.close()
    tail = obs.split("\n\n", 1)[-1]
    return tail if "Your task is to" in tail else obs, A.goal_of(obs), info["admissible_commands"]


def cmd_freeze(a) -> int:
    """The blocks with the tokenizer of the Qwen3-4B run, and the digest of every first prompt. Every game is opened,
    none is played."""
    from tokenizers import Tokenizer
    tok = Tokenizer.from_file(a.tokenizer)
    A.count_tokens = lambda text: len(tok.encode(text).ids)
    C.check_files(a.data_root)
    A.init(a.data_root, R.V6_BANK, None)
    goals, games, texts = {g["task"]: g["goal"] for g in C.games()}, [], []
    for task in draw_games():
        cur, goal, adm = first_view(task, a.data_root)
        if goal != goals[task]:
            raise ValueError(f"{task}: another goal")
        g = {"task": task, "goal": goal, "sources": [], "placebo_block": None, "block_sha256": {}, "memory_tokens": {},
             "step0_sha256": {}}
        for arm in ARMS:
            A.BLOCK_INFO.clear()
            text, sources = A.choose_memory(task, goal, arm, 0, A.BANK)
            sfx = R.suffix(text, "v6")
            if arm == "retrieved_task":
                g["sources"] = sources
            if arm == "placebo":
                if text not in texts:
                    texts.append(text)
                g["placebo_block"] = texts.index(text)
            if text is not None:
                g["block_sha256"][arm] = sha(text)
            g["memory_tokens"][arm] = 0 if text is None else A.count_tokens(sfx)
            g["step0_sha256"][arm] = sha(R.base_prompt(0, goal, [], cur, adm, "v6") + sfx)
        games.append(g)
    doc = {"program": PROGRAM, "rule": "of the 285 games of confirm_games.json without two_places: "
           f"{PER_TYPE} of each task type, random.Random('{PROGRAM}|<type>').sample(sorted games, {PER_TYPE})",
           "source_games_sha256": C.GAMES_SHA256, "tokenizer": "Qwen/Qwen3-4B-Instruct-2507-FP8",
           "tokenizer_sha256": R.sha256(a.tokenizer), "games": games, "placebo_blocks": texts}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1)
        f.write("\n")
    print(f"{len(games)} games, {len(texts)} filler blocks -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(prog="api_cell.py", description="40 ALFWorld games with a model behind an API")
    sub = ap.add_subparsers(dest="cmd", required=True)

    def prices(s):
        s.add_argument("--price-in", type=float, required=True, help="USD per million input tokens")
        s.add_argument("--price-out", type=float, required=True, help="USD per million output tokens")

    s = sub.add_parser("estimate", help="expected cost; no network, no key")
    prices(s)
    s.add_argument("--answer-tokens", type=int, default=ANSWER_TOKENS, help="output tokens your model writes per answer")
    s.add_argument("--seconds-per-answer", type=float, default=4.0)
    s.add_argument("--workers", type=int, default=4)
    s.set_defaults(f=cmd_estimate)
    s = sub.add_parser("prepare", help="write card.json; no network, no key")
    s.add_argument("--dir", required=True, help="a new folder for this cell")
    s.add_argument("--base-url", required=True, help="the part before /chat/completions, for example https://host/v1")
    s.add_argument("--model", required=True)
    prices(s)
    s.add_argument("--price-cached", type=float, help="USD per million cached input tokens (default: the input price)")
    s.add_argument("--max-usd", type=float, required=True, help="no request may take the spend above this")
    s.add_argument("--max-tokens", type=int, choices=MAX_TOKENS, default=MAX_TOKENS[0], help="output limit of one answer")
    s.add_argument("--max-tokens-field", choices=("max_tokens", "max_completion_tokens"), default="max_tokens")
    s.add_argument("--no-temperature", action="store_true", help="for a model that takes no temperature")
    s.add_argument("--no-seed", action="store_true", help="for an endpoint that refuses `seed`")
    s.add_argument("--reasoning-effort", choices=("none", "minimal", "low", "medium", "high"))
    s.add_argument("--extra", help=f"JSON with more request fields, only {', '.join(EXTRA_KEYS)}")
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("run", help="play; the same command goes on after a stop")
    s.add_argument("--dir", required=True)
    s.add_argument("--base-url", required=True)
    s.add_argument("--key-env", required=True, help="NAME of the environment variable that holds the key")
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
    s.add_argument("--workers", type=int, default=4, help="games at a time")
    s.add_argument("--limit", type=int, help="play at most N episodes now")
    s.add_argument("--max-usd", type=float, help="another limit than the one on the card, for all spend of this folder")
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("check", help="completeness, settings and a replay of every game; CPU, no key")
    s.add_argument("--dir", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=2)
    s.set_defaults(f=cmd_check)
    s = sub.add_parser("summary", help="wins per arm and the table of games")
    s.add_argument("--dir", required=True)
    s.add_argument("--partial", action="store_true", help="also for a cell that is not complete")
    s.set_defaults(f=cmd_summary)
    s = sub.add_parser("freeze", help="maintainers: how data/confirm_api_cell.json was made")
    s.add_argument("--tokenizer", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--out", required=True)
    s.set_defaults(f=cmd_freeze)
    a = ap.parse_args(argv)
    try:
        return a.f(a)
    except (ValueError, OSError) as e:
        sys.exit("error: " + redact(e))


if __name__ == "__main__":
    sys.exit(main())
