"""A small ALFWorld check for a volunteer with an API key and no GPU: 40 games x 3 arms, one play each.
The guide is ../API_CELL.md. For Linux or WSL (macOS is untested).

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
- the first prompt of every episode is compared with the frozen digest of the 285-game run BEFORE it is sent;
- every episode is tried once per `run`: only the volunteer's next `run` plays a failed one again.

Money: before every request an upper bound of its cost is reserved in ledger.jsonl (every byte of the prompt counted as
a token, and the whole output limit); the token counts of the answer settle it. When what is spent, what is reserved
and the new bound together pass --max-usd, the request is not sent and the whole run stops. A request that may have
been billed without a usable answer (timeout, 5xx, an error, token counts that do not add up) stays counted at its
bound. All input tokens are counted at the one input price, cached ones too.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import http.client
import importlib.metadata
import importlib.util
import io
import json
import math
import os
import random
import re
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import uuid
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
FAILS_IN_A_ROW = 5                                        # counted in the parent process, for all workers together
FORK = hasattr(os, "fork")                                # without it, one game at a time in this process
EXTRA_KEYS = ("reasoning", "thinking", "enable_thinking", "chat_template_kwargs", "provider")
EFFORTS = ("none", "minimal", "low", "medium", "high")
TOKEN_FIELDS = ("max_tokens", "max_completion_tokens")
FINISH = ("stop", "length", "content_filter", "tool_calls", "function_call", "error")
# published token counts per episode (prompt and answer together), for `estimate`
PACKAGES = {"Qwen3-4B": "data/lab/alfworld-confirm-285-qwen3-4b", "Qwen3.5-9B": "data/lab/alfworld-confirm-285-qwen35-9b",
            "Llama-3.1-8B": "data/contrib/confirm-llama31-8b-hoyant-su"}
ANSWER_TOKENS = 300                                       # tokens of one answer in those runs, see API_CELL.md

P.ARMS, P.PROGRAM, P.MAX_WORKERS = ARMS, PROGRAM, MAX_WORKERS
P.EPISODE_LIMIT_S = 5400                                  # a slow endpoint needs more than place_agent's half hour
P.TRANSIENT_ATTEMPTS = 12                                 # about 8 minutes of waiting for one answer
P.LOST_TRIES = 1                                          # a game whose worker died waits for the next `run`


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


def strip_key(text: str) -> str:
    """Without the key, also when its characters are JSON-escaped or URL-encoded."""
    if not NET["key"]:
        return text
    return re.sub("".join(rf"(?:\\*{re.escape(c)}|\\+u(?i:{ord(c):04x})|%(?i:{ord(c):02x}))" for c in NET["key"]), "<key>", text)


def redact(text) -> str:
    return _REDACT(strip_key(str(text)))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """A redirect would carry the key to another address: it is an error instead."""

    def redirect_request(self, *a, **k):
        return None


OPENER = urllib.request.build_opener(_NoRedirect)
LOCAL_OPENER = urllib.request.build_opener(_NoRedirect, urllib.request.ProxyHandler({}))    # http, so never by a proxy


def is_local(url: str) -> bool:
    return urllib.parse.urlsplit(url).hostname in ("localhost", "127.0.0.1", "::1")


def halt(reason: str, kind: str = "auto") -> None:
    """Stop the whole run, all workers, before the next request: `reserve` looks for this file. The next `run` clears
    it; after a stop at the spending limit (kind "limit") only with a higher limit."""
    try:
        with open(P.LEDGER["stop_file"], "x", encoding="utf-8") as f:
            f.write(f"{kind}: {redact(reason)}\n")
    except FileExistsError:
        pass


def bound_of(model: str, prompt: str, max_tokens: int) -> float:
    """The most one request can cost: every byte of the prompt a token, 64 more for the message, the whole output."""
    return P.cost(model, len(prompt.encode("utf-8")) + 64, 0, max_tokens)


def reserve(model: str, prompt: str, max_tokens: int) -> tuple:
    """place_agent.reserve with the stop looked up under the lock, and a refusal that stops every worker: otherwise a
    shorter prompt of another game would still be bought."""
    bound = bound_of(model, prompt, max_tokens)
    with P._Lock(P.LEDGER["path"] + ".reserve.lock"):
        if os.path.exists(P.LEDGER["stop_file"]):
            raise P.Stop("STOP file")
        total = P.spent() + bound
        if not total <= P.HARD_USD:                       # also when it is not a number
            halt(repr(P.HARD_USD), "limit")
            raise P.Stop("the spending limit")
        rid = uuid.uuid4().hex
        P._append({"kind": "reserve", "id": rid, "usd": bound, "try": os.path.basename(P.RUN["answers_file"]),
                   "t": round(time.time(), 1)})
    return rid, bound


def counters(u) -> dict | None:
    """The usage of one answer, or None when anything in it is missing or does not add up: then the full bound is
    charged. Some providers count reasoning tokens in total_tokens only."""
    if not isinstance(u, dict):
        return None
    inp, out, total = u.get("prompt_tokens"), u.get("completion_tokens"), u.get("total_tokens")
    more = u.get("prompt_tokens_details") or {}, u.get("completion_tokens_details") or {}
    if not all(isinstance(x, dict) for x in more):
        return None
    cached, reasoning = more[0].get("cached_tokens") or 0, more[1].get("reasoning_tokens") or 0
    if any(type(x) is not int or not 0 <= x < 10 ** 9 for x in (inp, out, cached, reasoning,
                                                                 0 if total is None else total)):
        return None
    if total is not None:
        if total < inp + out:
            return None
        out = total - inp
    if inp == 0 or out == 0 or reasoning > out or cached > inp:
        return None
    return {"prompt_tokens": inp, "completion_tokens": out, "prompt_tokens_details": {"cached_tokens": cached},
            "completion_tokens_details": {"reasoning_tokens": reasoning}}


def refusal(code, text: str) -> bool:
    """An answer that no second try can change: the key, the credit, the address or the model."""
    return code in (401, 402, 403, 404) or 300 <= code < 400 or "insufficient_quota" in text or "invalid_api_key" in text


def category(code: int, text: str) -> str:
    """Our words for an error of the endpoint. Records and STOP files hold these and the code, never its own message."""
    if code == 402 or "insufficient_quota" in text:
        return "no credit or quota left"
    if code == 401 or "invalid_api_key" in text:
        return "the key was refused"
    return {403: "access refused", 404: "no such address or model", 408: "timeout", 429: "too many requests"}.get(
        code, "a redirect, not followed" if code < 400 else "server error" if code >= 500 else "the request was refused")


def post(body: dict, _timeout: int) -> dict:
    """One request. place_agent.call_openai has reserved its bound, and settles or keeps it by what happens here: an
    HTTP error below 500 costs nothing, everything else without good token counts stays charged at the bound."""
    send = dict(body)
    limit = send.pop("max_completion_tokens")
    send[NET["max_tokens_field"]] = limit
    if not NET["seed"]:
        send.pop("seed", None)
    if set(NET["extra"]) - set(EXTRA_KEYS):
        raise P.Stop("extra request fields")              # the card check refuses them earlier
    send.update(NET["extra"])
    req = urllib.request.Request(NET["base_url"] + "/chat/completions", method="POST", data=json.dumps(send).encode(),
                                 headers={"Content-Type": "application/json", "Authorization": "Bearer " + NET["key"],
                                          "User-Agent": "aamr-api-cell/1"})

    def fail(code: int, text: str, retry_after=None):
        try:
            headers = {"retry-after": str(max(0.0, float(retry_after)))}
        except (TypeError, ValueError):                   # no such header, or a date
            headers = {}
        raise urllib.error.HTTPError(NET["base_url"], code, "refused", headers, io.BytesIO(text.encode()))

    def tell(code: int, message: str) -> str:
        print(f"HTTP {code}, message of the endpoint (shown here only): {message[:300]}", flush=True)
        return category(code, message)

    try:
        with (LOCAL_OPENER if is_local(NET["base_url"]) else OPENER).open(req, timeout=REQUEST_TIMEOUT_S) as r:
            j = json.load(r)
    except urllib.error.HTTPError as e:
        text = redact(e.read().decode("utf-8", "replace"))    # before anything cuts it, so no part of a key is left
        why = tell(e.code, text)
        if refusal(e.code, text):
            halt(f"HTTP {e.code} from the endpoint: {why}")
        fail(e.code, why, e.headers.get("retry-after"))
    except (OSError, ValueError, http.client.HTTPException) as e:         # their texts can quote the reply
        raise ConnectionError(f"no usable reply ({type(getattr(e, 'reason', e)).__name__})") from None
    choices = j.get("choices") if isinstance(j, dict) else None
    choice = choices[0] if isinstance(choices, list) and choices and isinstance(choices[0], dict) else {}
    err = (j.get("error") if isinstance(j, dict) else None) or choice.get("error")
    if err or not choice or choice.get("finish_reason") == "error":       # an error sent with status 200, maybe billed
        text = redact(json.dumps(err or "no usable answer"))
        code = err.get("code") if isinstance(err, dict) else None
        code = int(code) if str(code).isdigit() and len(str(code)) == 3 else 502
        why = f"error {code} sent with status 200: {tell(code, text)}"
        if refusal(code, text) or code in (400, 422):
            halt(f"{why}, from the endpoint")
        fail(502, why)
    text = (choice.get("message") or {}).get("content")
    text = strip_key(text) if isinstance(text, str) else ""
    usage = counters(j.get("usage"))
    if usage and P.cost(body["model"], usage["prompt_tokens"], 0, usage["completion_tokens"]) > \
            bound_of(body["model"], body["messages"][0]["content"], limit) * (1 + 1e-9):
        halt("one answer was billed above its upper bound (more tokens than the request allows), so --max-usd "
             "cannot be guaranteed with this endpoint")
    seen, name = P.USAGE.setdefault("served_models", []), redact(j.get("model") or "")[:100]
    if name and name not in seen:
        seen.append(name)
    finish = choice.get("finish_reason")
    return {"usage": usage, "choices": [{"message": {"content": text}, "finish_reason":
                                         finish if finish is None or finish in FINISH else "other"}]}


_PLACE_CHAT = P.chat


def chat(prompt: str, seed: int) -> tuple:
    """place_agent.chat after the check of the first prompt. Four empty answers are an error, never a lost game."""
    want, STEP["want"] = STEP["want"], None
    if want and sha(prompt) != want:
        halt("the first prompt of a game differs from the one of the 285-game run: another game archive or other "
             f"versions of alfworld and textworld (needed: {VERSIONS}). Nothing was sent for this game")
        raise P.Stop("first prompt differs")
    text, used, empty, finish = _PLACE_CHAT(prompt, seed)
    if not text.strip():
        raise A.ServerError(f"no text in {empty} answers: the model may spend its whole output limit on reasoning "
                            "(turn reasoning off or raise --max-tokens in a new cell)")
    return text, used, empty, finish


_PLACE_EPISODE, _PLACE_INIT = P.episode, P.init_worker


def episode(job: dict) -> dict:
    """place_agent.episode, with this program's marks and the digest of the stored answers."""
    STEP["want"] = None
    rec = _PLACE_EPISODE(job)
    if "error" not in rec:
        rec["metrics"].update(stage=PROGRAM, api_cell_sha256=R.sha256(os.path.abspath(__file__)),
                              answers_sha256=R.sha256(P.RUN["answers_file"]))
    return rec


def init_worker(*args) -> None:
    _PLACE_INIT(*args)
    A.count_tokens = P.count_tokens = _no_tokenizer


# place_agent.py and rule_agent.py look these up when they run, in this private copy only
R.select, A.chat = select, chat
P.redact, P.post, P.reserve, P.bound_of = redact, post, reserve, bound_of
P.episode, P.init_worker = episode, init_worker


# --- the card ------------------------------------------------------------------------------------------------------
def clean_url(url: str) -> str:
    u = urllib.parse.urlsplit(url.strip())
    if u.scheme != "https" and not (u.scheme == "http" and is_local(url)) or not u.hostname:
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


def finite(x, above: bool = False) -> bool:
    return type(x) in (int, float) and math.isfinite(x) and (x > 0 if above else x >= 0)


def fixed_values() -> dict:
    return {"program": PROGRAM, "prompt": "v6", "format_reminder": True, "max_steps": MAX_STEPS, "primary_steps": T_STAR,
            "repeats": 1, "arms": list(ARMS), "games": len(frozen()["games"]), "jobs_sha256": digest(jobs()),
            "code_sha256": code_digests(), "blocks_sha256": block_digests(), "keep_prompts": False, "fake": False}


def validate_card(card: dict) -> None:
    """The one check of a card, when it is written and every time it is read: a card with a new digest can come from
    somebody else, and its fields go into a request that the reader pays for."""
    def fields(x, names):
        return isinstance(x, dict) and set(x) == set(names)
    now = fixed_values()
    bad = [k for k, v in now.items() if card.get(k) != v]
    if not fields(card, [*now, "endpoint_host", "base_url_sha256", "player", "request", "usd_per_million", "max_usd",
                         "versions", "made_utc", "sha256"]):
        bad.append("fields")
    p, q, usd = card.get("player"), card.get("request"), card.get("usd_per_million")
    if not (fields(p, ("model", "temperature", "reasoning_effort", "max_tokens"))
            and isinstance(p["model"], str) and re.fullmatch(r"[!-~]{1,200}", p["model"])
            and p["temperature"] in (None, TEMPERATURE) and p["reasoning_effort"] in (None, *EFFORTS)
            and type(p["max_tokens"]) is int and p["max_tokens"] in MAX_TOKENS):
        bad.append("player")
    if not (fields(q, ("max_tokens_field", "seed", "extra")) and q["max_tokens_field"] in TOKEN_FIELDS
            and type(q["seed"]) is bool and isinstance(q["extra"], dict) and not set(q["extra"]) - set(EXTRA_KEYS)):
        bad.append(f"request (--extra takes only {', '.join(EXTRA_KEYS)})")
    if not (fields(usd, ("input", "output")) and all(finite(x) for x in usd.values()) and sum(usd.values()) > 0):
        bad.append("usd_per_million")
    if not finite(card.get("max_usd"), above=True):
        bad.append("max_usd")
    if not (fields(card.get("versions"), VERSIONS) and all(x is None or isinstance(x, str) for x in card["versions"].values())
            and all(isinstance(card.get(k), str) for k in ("endpoint_host", "base_url_sha256", "made_utc"))):
        bad.append("versions, host or date")
    try:
        json.dumps(card, allow_nan=False)
    except ValueError:
        bad.append("a number that is not finite")
    if bad:
        raise ValueError(f"the card is not one this program can run: {bad}. A cell needs the code it was prepared with")


def make_card(a) -> dict:
    url = clean_url(a.base_url)
    card = {**fixed_values(), "endpoint_host": urllib.parse.urlsplit(url).netloc, "base_url_sha256": sha(url),
            "player": {"model": a.model, "temperature": None if a.no_temperature else TEMPERATURE,
                       "reasoning_effort": a.reasoning_effort, "max_tokens": a.max_tokens},
            "request": {"max_tokens_field": a.max_tokens_field, "seed": not a.no_seed,
                        "extra": json.loads(a.extra) if a.extra else {}},
            "usd_per_million": {"input": a.price_in, "output": a.price_out}, "max_usd": a.max_usd,
            "versions": versions(), "made_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())}
    card["sha256"] = P.manifest_sha(card)
    validate_card(card)
    return card


def load_card(folder: str) -> dict:
    card = P.load_manifest(os.path.join(folder, "card.json"))
    validate_card(card)
    return card


def differences(card: dict) -> list:
    """The settings of this cell that are not those of the 285-game run."""
    p, q = card["player"], card["request"]
    return [text for on, text in (
        (p["temperature"] is None, "no temperature sent"), (not q["seed"], "no seed sent"),
        (p["max_tokens"] != MAX_TOKENS[0], f"output limit {p['max_tokens']} tokens, not {MAX_TOKENS[0]}"),
        (p["reasoning_effort"] is not None, f"reasoning effort {p['reasoning_effort']}"),
        (bool(q["extra"]), f"extra request fields {json.dumps(q['extra'])}")) if on]


def records_path(folder: str) -> str:
    return os.path.join(folder, "records.jsonl")


# --- estimate ------------------------------------------------------------------------------------------------------
def published(repo: str = REPO) -> dict:
    """{model: (tokens, answers)} of one play of the 40 games in the three arms, the mean of the three published
    repeats; and a scenario in which every episode is as long as the mean published 50-step episode of its arm, over all
    285 games, for the model with the most tokens."""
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
    return {**out, "if every game took 50 steps": (longest, float(len(mine) * len(ARMS) * MAX_STEPS))}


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
        print(f"  {r['as']:<28}{r['answers']:>6} answers, {r['input_tokens'] / 1e6:6.2f}M input x {a.price_in} + "
              f"{r['output_tokens'] / 1e6:5.2f}M output x {a.price_out} = {r['usd']:8.2f} USD")
    print(f"Input: the published token counts of these 40 games minus {ANSWER_TOKENS} per answer. Output: "
          f"{a.answer_tokens} tokens per answer (--answer-tokens). A reasoning model can write many times more.")
    print("The 50-step line: a scenario from the 50-step games among all 285 games, not an upper limit.")


def cmd_estimate(a) -> int:
    if not (finite(a.price_in) and finite(a.price_out) and finite(a.seconds_per_answer)):
        raise ValueError("prices and seconds must be numbers from 0")
    rows = estimate(a.price_in, a.price_out, a.answer_tokens, a.seconds_per_answer, a.workers)
    print_estimate(rows, a)
    h = [r["hours"] for r in rows]
    print(f"Time: answers x {a.seconds_per_answer} s / {a.workers} games at a time = {min(h):.1f} to {max(h):.1f} hours; "
          "the seconds per answer are a guess, not a measurement (--seconds-per-answer).")
    return 0


# --- prepare and run -----------------------------------------------------------------------------------------------
def write_json(path: str, doc) -> None:
    """The whole file or none of it."""
    with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
        json.dump(doc, f, indent=1, allow_nan=False)
    os.replace(path + ".tmp", path)


def cmd_prepare(a) -> int:
    path, ledger = os.path.join(a.dir, "card.json"), os.path.join(a.dir, "ledger.jsonl")
    if os.path.exists(path) or os.path.exists(ledger):
        raise ValueError(f"{path} or ledger.jsonl exists: one folder holds one cell")
    card = make_card(a)
    a.answer_tokens = ANSWER_TOKENS
    rows = estimate(a.price_in, a.price_out)
    os.makedirs(a.dir, exist_ok=True)
    with open(ledger, "x", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps({"kind": "card", "sha256": card["sha256"]}) + "\n")
    write_json(path, card)
    print_estimate(rows, a)
    if a.max_usd < max(r["usd"] for r in rows[:-1]):
        print("Your --max-usd is below part of this estimate: the run may stop before it is complete.")
    if card["versions"] != VERSIONS:
        print(f"Installed here: {card['versions']}; the games need {VERSIONS}.")
    print(f"card -> {path}. No request was sent.")
    return 0


def read_ledger(path: str, card: dict) -> tuple:
    """(the spend, {try: [requests, USD]}) of a ledger of this card. A try is named by its answer file. A line that is cut off, foreign, or not a finite amount is an error."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    if lines.pop():
        raise ValueError("the ledger ends in the middle of a line")
    try:
        head, *rows = [json.loads(x) for x in lines]
        if head != {"kind": "card", "sha256": card["sha256"]}:
            raise ValueError
        reserved, settled, still_open, tries = {}, {}, {}, collections.defaultdict(lambda: [0, 0.0])
        for x in rows:
            if not finite(x["usd"]) or not isinstance(x["id"], str):
                raise ValueError
            if x["kind"] == "reserve" and x["id"] not in reserved:
                reserved[x["id"]], still_open[x["id"]] = x["try"], x["usd"]
            elif x["kind"] == "settle" and x["id"] in still_open:
                settled[x["id"]] = x["usd"]
                del still_open[x["id"]]
            else:
                raise ValueError
        for i, name in reserved.items():
            tries[name][0] += 1
            tries[name][1] += settled.get(i, still_open.get(i, 0.0))
    except (ValueError, KeyError, TypeError):
        raise ValueError(f"the ledger {path} is damaged or belongs to another card: the money already spent is not "
                         "known, so nothing more is bought") from None
    return {"usd": sum(settled.values()) + sum(still_open.values()), "requests": len(reserved),
            "never_settled_usd": sum(still_open.values())}, tries


def cost_of(rec: dict) -> float:
    return rec["metrics"]["cost_usd"] if "error" not in rec else rec.get("cost_usd", 0.0)


def answers_name(rec: dict) -> str:
    return sha(f"{rec['unit']}|{rec['arm']}")[:16] + f"-{rec.get('attempt')}.jsonl"


def stored_tries(folder: str) -> dict:
    """{answer file: (answers in it, whether the game was finished)}. A last line cut off by a crash does not count."""
    out = {}
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".jsonl"):
            with open(os.path.join(folder, name), "rb") as f:
                rows = [json.loads(x) for x in f.read().split(b"\n")[:-1]]
            out[name] = sum("text" in x for x in rows), any(x.get("ok") is True for x in rows)
    return out


def unrecorded(tries: dict, good: dict) -> list:
    """Finished games without a finished record: such a game must not be played again."""
    return [f"{x}: this game was finished, but records.jsonl has no finished record of it" for x in
            sorted({k for k, (_n, ok) in tries.items() if ok} - {answers_name(r) for r in good.values()})]


def open_ledger(path: str, card: dict, recs: list, stored: dict) -> None:
    """Before any request: the ledger that `prepare` made must cover what the records cost, and every stored answer."""
    if not os.path.exists(path):
        raise ValueError(f"the ledger {path} is missing: the money already spent is not known")
    with open(path, "rb+") as f:                          # a line cut off by a crash: its reservation stays counted
        data = f.read()
        if data and not data.endswith(b"\n"):
            f.truncate(data.rfind(b"\n") + 1)
    spend, tries = read_ledger(path, card)
    have, need = spend["usd"], sum(map(cost_of, recs))
    if have < need - 1e-6 * (len(recs) + 1):              # the records round to a millionth
        raise ValueError(f"the ledger {path} holds {have:.4f} USD, the records cost {need:.4f}: it is not the whole "
                         "ledger of this folder")
    if any(n > tries[name][0] for name, (n, _ok) in stored.items()):
        raise ValueError(f"the ledger {path} has no reservation for some stored answers: it is not the whole ledger of "
                         "this folder")


def play(a, doc: dict, todo: list) -> None:
    """Every job once. The parent process counts the failures of all workers: a failed game before the first good one,
    or FAILS_IN_A_ROW failed games, stop the run, because a wrong setting must not use up the money."""
    answers, stop = a.out + ".answers", a.out + ".STOP"
    os.makedirs(answers, exist_ok=True)
    P.init_worker(a.data_root, doc, answers, stop)
    good, row = a.recorded, 0

    def feed():
        for j in todo:
            if P.stop_now():
                return
            yield j

    with open(a.out, "a", encoding="utf-8", newline="\n") as f:
        def write(rec):
            nonlocal good, row
            if rec.get("error", "").startswith("not started"):
                return                                    # handed out before the stop, never begun
            f.write(json.dumps(rec, allow_nan=False) + "\n")
            f.flush()
            if "error" not in rec:
                good, row = good + 1, 0
            elif not rec.get("stopped"):
                row += 1
                if not good or row >= FAILS_IN_A_ROW:
                    halt("games fail: " + rec["error"])
            if (good + row) % 10 == 0:
                print(f"{good} episodes recorded, {P.spent():.4f} USD used", flush=True)

        if FORK:
            P._play(a, doc, answers, stop, feed(), write)
        else:
            for j in feed():
                write(P.episode(j))


def cmd_run(a) -> int:
    """0: all 120 episodes have a record; 6: some are still to be played (run again); 5: stopped by the spending limit,
    a STOP file or a failing endpoint."""
    card = load_card(a.dir)
    url, NET["key"] = clean_url(a.base_url), read_key(a.key_env)
    if NET["key"] in json.dumps(card):
        raise ValueError("the key is written in card.json: delete that folder and prepare a new one")
    if sha(url) != card["base_url_sha256"]:
        raise ValueError(f"the card is for another address at {card['endpoint_host']}: one cell has one endpoint")
    if a.workers > MAX_WORKERS:
        raise ValueError(f"--workers must be 1 to {MAX_WORKERS}")
    if os.environ.get("LADDER_EPISODE_TIMEOUT"):
        raise ValueError("unset LADDER_EPISODE_TIMEOUT: a short limit would remove long, mostly lost games")
    cap = card["max_usd"] if a.max_usd is None else a.max_usd
    if not finite(cap, above=True):
        raise ValueError("--max-usd must be above 0")
    C.check_files(a.data_root)                            # the 285 game files of the plan, before any request
    usd, model = card["usd_per_million"], card["player"]["model"]
    P.PRICES = {model: (usd["input"], usd["input"], usd["output"])}
    P.STOP_USD = P.HARD_USD = cap
    NET.update(base_url=url, **card["request"])
    a.out, ledger = records_path(a.dir), os.path.abspath(os.path.join(a.dir, "ledger.jsonl"))
    doc, stop = {**card, "jobs": jobs(), "ledger": ledger}, a.out + ".STOP"
    lock = P._Lock(ledger + ".lock", wait=False)
    try:
        lock.__enter__()
    except OSError:
        raise ValueError("another run is using this folder") from None
    try:
        recs = P.read_records_for_run(a.out)
        done, _failed, bad = problems_of(card, list(enumerate(recs, 1)))
        if bad:
            raise ValueError(f"{a.out} is not as this program wrote it: {'; '.join(bad[:5])}")
        stored = stored_tries(a.out + ".answers")
        open_ledger(ledger, card, recs, stored)
        lost = unrecorded(stored, done)
        if lost:
            raise ValueError(f"{'; '.join(lost)}. Nothing more is bought in this folder")
        if recs:
            with open(a.out, "rb+") as f:                 # without its last newline the next record would join the line
                if not f.read().endswith(b"\n"):
                    f.write(b"\n")
        if os.path.exists(stop):
            kind, reason = stop_reason(stop)
            if kind == "limit" and cap <= float(reason):
                raise ValueError(f"this folder stopped at its limit of {reason} USD: go on with a higher --max-usd")
            if kind:
                os.remove(stop)                           # made by an earlier run, not by the user
        todo = [j for j in doc["jobs"] if P.key(j) not in done][: a.limit]
        a.recorded = len(done)
        print(f"{model} at {card['endpoint_host']}: {len(todo)} episodes to play now; {usd['input']} and {usd['output']} "
              f"USD per million input and output tokens; limit {cap} USD", flush=True)
        play(a, doc, todo)
        spent = read_ledger(ledger, card)[0]["usd"]
    finally:
        lock.__exit__(None, None, None)
    n, total = sum("error" not in r for r in P.read_jsonl(a.out)), len(doc["jobs"])
    print(f"{n} of {total} episodes have a record; {spent:.4f} of {cap} USD used (requests without usable token counts "
          "are counted at their upper bound)")
    if n == total:
        print("complete: now run `check`, then `summary`")
        return 0
    if n:
        print(f"at this rate all {total} episodes cost about {spent / n * total:.2f} USD")
    if not os.path.exists(stop):
        return 6
    kind, reason = stop_reason(stop)
    print("stopped: " + (f"the next request could pass the limit of {reason} USD; `run` with a higher --max-usd goes on "
                         "from here" if kind == "limit" else reason if kind else f"{stop} exists; delete it to go on"))
    return 5


def stop_reason(path: str) -> tuple:
    """("limit", the limit), ("auto", why) or (None, "") for a file the user made."""
    with open(path, encoding="utf-8") as f:
        kind, _, reason = f.read().strip().partition(": ")
    return (kind, reason) if kind in ("limit", "auto") else (None, "")


# --- check ---------------------------------------------------------------------------------------------------------
def shape(r) -> str | None:
    """What is wrong with the form of a record, or None. A failed try holds an error and no result; a finished episode
    holds a result and no error."""
    def count(x, low=0):
        return type(x) is int and x >= low
    if not isinstance(r, dict) or not all(isinstance(r.get(k), str) for k in ("unit", "arm", "manifest_sha256")):
        return "not a record"
    if type(r.get("seed")) is not int or r["seed"] != P.SEED or type(r.get("repeat")) is not int or r["repeat"] != 1:
        return "another seed or repeat"
    attempt = r.get("attempt", "0" * 12 if "error" in r else None)            # none if its worker died
    if not isinstance(attempt, str) or not re.fullmatch(r"[0-9a-f]{12}", attempt):
        return "no attempt id"
    if "error" in r:
        if set(r) & {"metrics", "actions", "solved", "evidence", "memory_sources"}:
            return "an error with a result"
        return None if isinstance(r["error"], str) and finite(r.get("cost_usd", 0.0)) else "a damaged error"
    m = r.get("metrics")
    u = m.get("usage") if isinstance(m, dict) else None
    if not (isinstance(u, dict) and type(r.get("solved")) is bool and isinstance(r.get("evidence"), str)
            and isinstance(r.get("memory_sources"), list) and isinstance(r.get("actions"), list)
            and all(isinstance(x, str) for x in r["actions"]) and type(m.get("won")) is bool
            and all(count(m.get(k)) for k in ("steps", "invalid_actions", "truncated", "empty_retries"))
            and all(count(u.get(k, 0)) for k in ("input", "output", "unmetered")) and count(u.get("calls"), 1)
            and isinstance(u.get("served_models"), list) and all(isinstance(x, str) for x in u["served_models"])
            and finite(m.get("cost_usd")) and isinstance(m.get("answers_sha256"), str)):
        return "a missing or wrong field"
    if not 1 <= m["steps"] <= MAX_STEPS or m["steps"] != len(r["actions"]):
        return "steps"
    if m.get("won_step") != (m["steps"] if m["won"] else None) or type(m.get("won_step")) is bool:
        return "won_step"
    return None


def problems_of(card: dict, numbered: list) -> tuple:
    """({(unit, arm): record}, failed tries, problems) from the records alone. `numbered`: (line, record) pairs."""
    want, good, failed, bad, tries = {P.key(j): j for j in jobs()}, {}, [], [], set()
    p = card["player"]
    fixed = {"prompt": card["prompt"], "temperature": p["temperature"], "max_tokens": p["max_tokens"],
             "max_steps": MAX_STEPS, "t_star": T_STAR, "history_length": 50, "model": p["model"], "player": p,
             "program": PROGRAM, "stage": PROGRAM, "fake": False, "min_tokens": None,
             "api_cell_sha256": card["code_sha256"]["rule_v2/src/api_cell.py"],
             "runner_sha256": CODE_SHA256["place_agent.py"]}
    for line, r in numbered:
        wrong = shape(r)
        if wrong:
            bad.append(f"line {line}: {wrong}")
            continue
        k = P.key(r)
        name = f"line {line}: {k[1]} {k[0][-45:]}"
        if k not in want:
            bad.append(f"{name}: not a job of this cell")
            continue
        if r["manifest_sha256"] != card["sha256"]:
            bad.append(f"{name}: made with another card")
        if r.get("attempt") in tries:
            bad.append(f"{name}: an attempt id used twice")
        tries.add(r.get("attempt", line))
        if "error" in r:
            failed.append(r)
            continue
        if k in good:
            bad.append(f"{name}: two records of one episode")
            continue
        good[k], m, g = r, r["metrics"], game(want[k]["task"])
        differs = [x for x, v in fixed.items() if m.get(x) != v]
        text = block(g["task"], r["arm"])
        for x, got, v in (("first prompt", m.get("prompt_sha256_step0"), g["step0_sha256"][r["arm"]]),
                          ("block", m.get("block_sha256"), None if text is None else sha(text)),
                          ("walkthroughs", r["memory_sources"], g["sources"] if r["arm"] == "retrieved_task" else []),
                          ("solved", r["solved"], m["won"] and m["steps"] <= T_STAR),
                          ("one paid answer per step", m["usage"]["calls"] == m["steps"] + m["empty_retries"], True)):
            if got != v:
                differs.append(x)
        if differs:
            bad.append(f"{name}: {', '.join(differs)} not as fixed")
    return good, failed, bad


def read_records(path: str) -> tuple:
    """(digest of the bytes that were read, (line, record) pairs, problems)."""
    with open(path, "rb") as f:
        data = f.read()
    out, bad = [], []
    for i, x in enumerate(data.split(b"\n"), 1):
        if x.strip():
            try:
                out.append((i, json.loads(x)))
            except ValueError:
                bad.append(f"line {i}: not JSON")
    return hashlib.sha256(data).hexdigest(), out, bad


def stored_answers(folder: str, rec: dict) -> list:
    """The texts the game was played with, from the file the run wrote as the answers came."""
    with open(os.path.join(folder, answers_name(rec)), "rb") as f:
        data = f.read()
    if hashlib.sha256(data).hexdigest() != rec["metrics"]["answers_sha256"]:
        raise ValueError("the stored answers were changed")
    texts = [x["text"] for x in map(json.loads, data.splitlines()) if "text" in x]
    if len(texts) != rec["metrics"]["usage"]["calls"]:
        raise ValueError("another number of stored answers")
    return [x for x in texts if x.strip()]                # an empty answer was asked again


def replay_one(job: tuple) -> dict:
    """The recorded actions played again under the 50-step limit. The game must end with the last action and not before
    it; the win, the refused actions, the first prompt and the last observations must be those of the record. With the
    stored answers, every action must also be the one that this program reads from the answer of its step."""
    rec, texts = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task, actions, m = rec["unit"].split("~", 1)[1], rec["actions"], rec["metrics"]
    env, checks = None, {}
    try:
        path = os.path.join(A.DATA_ROOT, *task.split("/"), "game.tw-pddl")
        env = textworld.gym.make(textworld.gym.register_game(
            path, textworld.EnvInfos(won=True, admissible_commands=True), max_episode_steps=MAX_STEPS,
            wrappers=[AlfredDemangler(), AlfredInfos]))
        obs, info = env.reset()
        tail = obs.split("\n\n", 1)[-1]
        first = R.base_prompt(0, A.goal_of(obs), [], tail if "Your task is to" in tail else obs,
                              info["admissible_commands"], "v6") + R.suffix(block(task, rec["arm"]), "v6")
        seen, refused, won_step, done, same = [], 0, None, False, texts is None or len(texts) == len(actions)
        for i, act in enumerate(actions):
            if done:
                break
            allowed = info["admissible_commands"]
            refused += act not in allowed
            same = same and (texts is None or A.parse_action(texts[i], allowed)[0] == act)
            obs, _r, done, info = env.step(act)
            seen.append(" ".join(obs.split()))
            if info["won"] and won_step is None:
                won_step = i + 1
        last = rec["evidence"].split("| last: ", 1)[-1]
        checks = {"won_step": won_step == m["won_step"], "steps": len(seen) == len(actions),
                  "game over": bool(done) or len(seen) == MAX_STEPS, "refused actions": refused == m["invalid_actions"],
                  "first prompt": sha(first) == m["prompt_sha256_step0"],
                  "observations": bool(last) and P.evidence_tail(actions, seen).startswith(last),
                  "actions from the stored answers": same}
    except Exception as e:  # noqa: BLE001  one broken record must not hide the others
        checks = {repr(e)[:200]: False}
    finally:
        if env is not None:
            env.close()
    return {"unit": rec["unit"], "arm": rec["arm"], "wrong": [k for k, v in checks.items() if not v]}


def replay_all(todo: list, data_root: str, workers: int) -> list:
    if not FORK:
        P._init_replay(data_root)
        return [replay_one(x) for x in todo]
    # TextWorld keeps about 35 MB per loaded game until its process ends, so a worker is replaced after 10
    with get_context("fork").Pool(workers, initializer=P._init_replay, initargs=(data_root,), maxtasksperchild=10) as p:
        return p.map(replay_one, todo, chunksize=1)


def cmd_check(a) -> int:
    card = load_card(a.dir)
    path, report, folder = records_path(a.dir), os.path.join(a.dir, "check.json"), records_path(a.dir) + ".answers"
    if os.path.exists(report):
        os.remove(report)
    C.check_files(a.data_root)
    digest_read, numbered, bad = read_records(path)
    good, failed, more = problems_of(card, numbered)
    bad += more
    if len(good) < len(jobs()):
        bad.append(f"{len(jobs()) - len(good)} of {len(jobs())} episodes have no record")
    local, todo = os.path.isdir(folder), []
    for (unit, arm), r in good.items():
        texts = None
        if local:
            try:
                texts = stored_answers(folder, r)
            except (OSError, ValueError, KeyError, TypeError, AttributeError) as e:
                bad.append(f"{arm} {unit[-45:]}: no matching stored answers ({type(e).__name__})")
        todo.append((r, texts))
    done = replay_all(todo, a.data_root, a.workers)
    bad += [f"{x['arm']} {x['unit'][-45:]}: the replay differs ({', '.join(x['wrong'])})" for x in done if x["wrong"]]
    if read_records(path)[0] != digest_read:
        bad.append("records.jsonl changed during the check")
    begun = None
    if local:
        stored = stored_tries(folder)
        bad += unrecorded(stored, good)
        begun = len(set(stored) - {answers_name(r) for r in [*good.values(), *failed]})    # tries that were cut off
    ledger = os.path.join(a.dir, "ledger.jsonl")
    if os.path.exists(ledger):
        tries = read_ledger(ledger, card)[1]
        bad += [f"{r['arm']} {r['unit'][-45:]}: the recorded cost is not the one in the ledger" for r in good.values()
                if abs(cost_of(r) - tries[answers_name(r)][1]) > 2e-6]
    served = sorted({s for r in good.values() for s in r["metrics"]["usage"]["served_models"]})
    write_json(report, {"card_sha256": card["sha256"], "records_sha256": digest_read, "episodes": len(good),
                        "replayed_the_same": sum(not x["wrong"] for x in done), "answers_checked": local,
                        "failed_tries": len(failed), "tries_without_record": begun, "ok": not bad, "problems": bad,
                        "served_models": served})
    print(f"{len(good)} of {len(jobs())} episodes, {sum(not x['wrong'] for x in done)} replayed with the same result; "
          f"{len(failed)} failed tries; the endpoint named the model {served}")
    print("every action was read again from the stored answers" if local else
          "the stored answers are not here: this replay cannot show that the actions are the model's")
    for x in bad[:20]:
        print("  problem: " + x)
    print("check passed" if not bad else f"check FAILED: {len(bad)} problems, all in check.json")
    return 1 if bad else 0


# --- summary -------------------------------------------------------------------------------------------------------
def summarize(card: dict, good: dict, failed: list = (), ledger: dict = None) -> tuple:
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
           "endpoint_host": card["endpoint_host"], "differs_from_the_285_game_run": differences(card),
           "games_counted": len(full), "games_planned": len(order), "arms": {}, "same_game_pairs": {}, "spend": ledger}
    for arm in ARMS:
        ms, lost = [by[t][arm] for t in full], [r for r in failed if r["arm"] == arm]
        out["arms"][arm] = {**{f"won_within_{n}": sum(won(t, arm, n) for t in full) for n in (T_STAR, MAX_STEPS)},
                            "steps": sum(m["steps"] for m in ms), "answers": sum(m["usage"]["calls"] for m in ms),
                            "empty_answers": sum(m["empty_retries"] for m in ms),
                            "invalid_actions": sum(m["invalid_actions"] for m in ms),
                            "truncated": sum(m["truncated"] for m in ms),
                            "input_tokens": sum(m["usage"].get("input", 0) for m in ms),
                            "output_tokens": sum(m["usage"].get("output", 0) for m in ms),
                            "usd": round(sum(m["cost_usd"] for m in ms), 6), "failed_tries": len(lost),
                            "failed_usd": round(sum(map(cost_of, lost)), 6)}
    for x, y in (("retrieved_task", "none"), ("retrieved_task", "placebo"), ("placebo", "none")):
        for n in (T_STAR, MAX_STEPS):
            d = [won(t, x, n) - won(t, y, n) for t in full]
            out["same_game_pairs"][f"{x} vs {y}, {n} steps"] = {"only_first_won": d.count(1), "only_second_won": d.count(-1)}
    rows = [{"task": t, "type": A.ttype_of(t), **{f"{arm}_won_step": by[t][arm]["won_step"] or "" for arm in ARMS},
             **{f"{arm}_steps": by[t][arm]["steps"] for arm in ARMS}} for t in full]
    return out, rows


def cmd_summary(a) -> int:
    card = load_card(a.dir)
    digest_read, numbered, bad = read_records(records_path(a.dir))
    good, failed, more = problems_of(card, numbered)
    bad += more
    if bad or len(good) < len(jobs()) and not a.partial:
        for x in bad[:10]:
            print("  problem: " + x)
        raise ValueError("no summary of a changed or incomplete cell (--partial: of an incomplete one, the games played "
                         "in all arms)")
    ledger = os.path.join(a.dir, "ledger.jsonl")
    out, rows = summarize(card, good, failed, read_ledger(ledger, card)[0] if os.path.exists(ledger) else None)
    try:
        with open(os.path.join(a.dir, "check.json"), encoding="utf-8") as f:
            ck = json.load(f)
        out["checked"] = ck["ok"] is True and ck["records_sha256"] == digest_read and ck["card_sha256"] == card["sha256"]
        out["answers_checked"] = out["checked"] and ck["answers_checked"] is True
    except (OSError, ValueError, KeyError, TypeError):
        out["checked"] = out["answers_checked"] = False
    n = out["games_counted"]
    print(f"{out['model']} at {out['endpoint_host']}: {n} of {out['games_planned']} games"
          + ("" if n == out["games_planned"] else " (INCOMPLETE, not a result)")
          + ("" if out["checked"] else "; NOT CHECKED, run `check` first"))
    print("Settings that differ from the 285-game run: " + ("; ".join(out["differs_from_the_285_game_run"]) or "none"))
    print(f"\n| Arm | Won within {T_STAR} steps | Won within {MAX_STEPS} steps | Steps | Answers | USD | Failed tries | "
          "USD of failed tries |\n|---|" + "---:|" * 7)
    for arm, x in out["arms"].items():
        print(f"| `{arm}` | {x[f'won_within_{T_STAR}']} of {n} | {x[f'won_within_{MAX_STEPS}']} of {n} | {x['steps']} | "
              f"{x['answers']} | {x['usd']:.2f} | {x['failed_tries']} | {x['failed_usd']:.2f} |")
    if out["spend"]:
        print(f"\nAll requests: {out['spend']['requests']}, {out['spend']['usd']:.2f} USD, of which "
              f"{out['spend']['never_settled_usd']:.2f} for requests that were never settled (timeout, server error, "
              "interrupted), at their upper bound")
    print("\n| Same games | Only the first won | Only the second won |\n|---|---:|---:|")
    for k, x in out["same_game_pairs"].items():
        print(f"| {k} | {x['only_first_won']} | {x['only_second_won']} |")
    print("\nStep of the win, - for a game not won in 50 steps:\n\n| Game | " + " | ".join(f"`{x}`" for x in ARMS)
          + " |\n|---|" + "---:|" * len(ARMS))
    for r in rows:
        print(f"| {r['task'].split('/')[1]} | " + " | ".join(str(r[f'{x}_won_step'] or '-') for x in ARMS) + " |")
    print("\nThis is a small check. It cannot confirm or refute the 285-game result.")
    write_json(os.path.join(a.dir, "summary.json"), out)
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

    def positive(text):
        if int(text) < 1:
            raise argparse.ArgumentTypeError("must be 1 or more")
        return int(text)

    def prices(s):
        s.add_argument("--price-in", type=float, required=True, help="USD per million input tokens, the highest price that can apply")
        s.add_argument("--price-out", type=float, required=True, help="USD per million output tokens")

    s = sub.add_parser("estimate", help="expected cost; no network, no key")
    prices(s)
    s.add_argument("--answer-tokens", type=positive, default=ANSWER_TOKENS, help="output tokens your model writes per answer")
    s.add_argument("--seconds-per-answer", type=float, default=4.0)
    s.add_argument("--workers", type=positive, default=4)
    s.set_defaults(f=cmd_estimate)
    s = sub.add_parser("prepare", help="write card.json; no network, no key")
    s.add_argument("--dir", required=True, help="a new folder for this cell")
    s.add_argument("--base-url", required=True, help="the part before /chat/completions, for example https://host/v1")
    s.add_argument("--model", required=True)
    prices(s)
    s.add_argument("--max-usd", type=float, required=True, help="no request may take the spend above this")
    s.add_argument("--max-tokens", type=int, choices=MAX_TOKENS, default=MAX_TOKENS[0], help="output limit of one answer")
    s.add_argument("--max-tokens-field", choices=TOKEN_FIELDS, default=TOKEN_FIELDS[0])
    s.add_argument("--no-temperature", action="store_true", help="for a model that takes no temperature")
    s.add_argument("--no-seed", action="store_true", help="for an endpoint that refuses `seed`")
    s.add_argument("--reasoning-effort", choices=EFFORTS)
    s.add_argument("--extra", help=f"JSON with more request fields, only {', '.join(EXTRA_KEYS)}")
    s.set_defaults(f=cmd_prepare)
    s = sub.add_parser("run", help="play; the same command goes on after a stop")
    s.add_argument("--dir", required=True)
    s.add_argument("--base-url", required=True)
    s.add_argument("--key-env", required=True, help="NAME of the environment variable that holds the key")
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder alfworld-download created")
    s.add_argument("--workers", type=positive, default=4, help="games at a time")
    s.add_argument("--limit", type=positive, help="play at most N episodes now")
    s.add_argument("--max-usd", type=float, help="another limit than the one on the card, for all spend of this folder")
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("check", help="completeness, settings and a replay of every game; CPU, no key")
    s.add_argument("--dir", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=positive, default=2)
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
