"""Anthropic Messages API client of the TextCraft API instrument: batch spend cap, spend file, model check, retries.

Contract with the lab (coordinator card API-1, ``aamr_coord/autolab/api_measure.py``), read from the environment of
the batch command only:

- ``ANTHROPIC_API_KEY``  the key; sent only in the ``x-api-key`` header, never printed, logged or written to a file
  (every message this module produces passes through :func:`Spend.scrub`);
- ``AAMR_API_MODEL``     the only model allowed; it must equal the instrument's ``--model`` (pinned by the envelope);
- ``AAMR_USD_CAP_BATCH`` the USD cap of this batch (decimal string). Before EVERY HTTP attempt the worst-case cost of
  that attempt is reserved; an attempt whose reservation would take spent + open reservations above the cap is never
  sent (:class:`BudgetStop`), and from then on no further call of the batch is made;
- ``AAMR_SPEND_FILE``    absolute path of a JSONL file that is created at start (also when no call is made) and gets
  one line per HTTP attempt: ``{"usd", "input_tokens", "output_tokens", "model", ...}``.

Cost of an attempt (what the spend line says):
- a response with ``usage``: the Claude Haiku 5.5 rate card (USD per million tokens 0.10 in / 0.50 out when the prompt
  has at most 100 000 tokens, 0.50 / 2.50 above; cache reads 0.1x and cache writes 1.25x the input rate; this
  instrument sends no cache_control), ``model`` = the model the response names;
- 400/401/403/404/413/429 (rejected before generation): 0 USD, ``model`` = the requested model;
- any other failure (5xx, 529, timeout, broken connection, unreadable body): the full worst-case reservation, because
  the call may have been billed (conservative), ``model`` = the requested model.

Worst-case reservation of an attempt: input tokens <= UTF-8 bytes of the request body + 256 (a byte-level BPE token
covers at least one byte; 256 covers the message framing), priced at the long-prompt rate card if that bound exceeds
100 000 tokens, plus ``max_tokens`` output tokens. A response whose cost exceeds its reservation, or that names
another model than ``AAMR_API_MODEL``, halts the batch (:class:`ContractHalt`); its spend line is written as it is
(with the model the response names), so the coordinator halts the program too.

Retries: 429 (``retry-after`` honoured, else exponential), 408/409, 5xx/529, timeouts and connection errors are retried
with exponential backoff (2, 4, ... s, at most 60 s), at most ``MAX_ATTEMPTS`` per answer; every attempt is reserved,
checked against the cap and written to the spend file. A 429 pauses every thread of the batch (shared pause). Other
4xx are not retried and halt the batch (a broken request or key would fail every call).

No sampling parameter is sent: Claude Haiku 5.5 rejects non-default ``temperature``/``top_p``/``top_k`` (400), so the
API default applies and runs are not bit-reproducible (there is no seed). Thinking is the model's native ADAPTIVE
thinking (``{"type": "adaptive"}``, display omitted: the thinking text is never returned, its tokens are billed as
output and count toward ``max_tokens``), effort pinned to ``medium`` (the model's default). The answer read is the
visible ``text`` blocks only.

Fix 2026-12-08 (pilot 7.12 NO-GO, 2797/2918 answers ``stop_reason: refusal``): with ``{"type": "disabled"}`` the EM7
instruction "reason step-by-step ... MUST be enclosed within <think> </think> tags" asks the model to write its
reasoning into the response text, which Haiku 5.5's safety classifiers decline (documented category
``reasoning_extraction``; the 7.12 client did not record the category; pattern: 1741 refusals before any output, 913
right after the model wrote ``<think>`` or ``<``, 48 inside plain written-out reasoning; only 121 answers ended normally). The reasoning now happens in native thinking and the agent replaces that one instruction line (``agent.API_PROMPT_EDIT``). ``stop_details.category``
of every refusal is now recorded (``Answer.refusal_category``, spend line ``refusal_category``).

Standard library only (urllib), as the instrument's earlier local-model client.
"""
from __future__ import annotations

import http.client
import json
import math
import os
import socket
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

API_URL = "https://api.anthropic.com"
API_VERSION = "2023-06-01"
BASE_ENV = "TEXTCRAFT_API_BASE"        # tests only: a local fake server (http://127.0.0.1:<port>); nothing else allowed
KEY_ENV, MODEL_ENV, CAP_ENV, SPEND_ENV = "ANTHROPIC_API_KEY", "AAMR_API_MODEL", "AAMR_USD_CAP_BATCH", "AAMR_SPEND_FILE"

MAX_TOKENS = 2048                      # as TEXTCRAFT-M5-EM7
THINKING = {"type": "adaptive"}   # 2026-12-08: was "disabled" (reasoning_extraction refusals)
EFFORT = "medium"
MAX_ATTEMPTS = 6                       # HTTP attempts per answer (transport retries)
TIMEOUT_S = 180
BACKOFF_CAP_S = 60.0
FRAMING_TOKENS = 256

# USD per token (Claude Haiku 5.5 rate card; long-prompt card above LONG_PROMPT_TOKENS prompt tokens)
LONG_PROMPT_TOKENS = 100_000
RATES = {"short": (0.10e-6, 0.50e-6), "long": (0.50e-6, 2.50e-6)}
NO_CHARGE = frozenset({400, 401, 403, 404, 413, 429})
RETRY_STATUS = frozenset({408, 409, 429})


class ConfigError(RuntimeError):
    """The batch environment does not satisfy the contract: no call is made."""


class BudgetStop(RuntimeError):
    """The next attempt would exceed the batch cap (or the batch was halted): the call is not sent."""


class ContractHalt(RuntimeError):
    """A response broke the contract (other model, cost above its reservation) or the API refused the request
    for good (4xx): the batch stops."""


class TransientError(RuntimeError):
    """An answer could not be obtained within MAX_ATTEMPTS attempts: the episode is an error (the lab retries it)."""


def price(usage: dict) -> float:
    """USD of one response from its ``usage`` (raises ValueError on a malformed usage)."""
    fresh = usage.get("input_tokens")
    out = usage.get("output_tokens")
    cw = usage.get("cache_creation_input_tokens") or 0
    cr = usage.get("cache_read_input_tokens") or 0
    if not all(type(x) is int and x >= 0 for x in (fresh, out, cw, cr)):
        raise ValueError(f"malformed usage {usage!r}"[:200])
    rin, rout = RATES["long" if fresh + cw + cr > LONG_PROMPT_TOKENS else "short"]
    return fresh * rin + cw * rin * 1.25 + cr * rin * 0.1 + out * rout


def worst_case(body_bytes: int, max_tokens: int) -> float:
    """Upper bound of the USD of one attempt with a request body of ``body_bytes`` bytes."""
    tin = body_bytes + FRAMING_TOKENS
    rin, rout = RATES["long" if tin > LONG_PROMPT_TOKENS else "short"]
    return tin * rin + max_tokens * rout


def _check_base(url: str) -> str:
    """Only the Anthropic API or a local test server may receive the key."""
    u = urlsplit(url)
    if url.rstrip("/") == API_URL:
        return API_URL
    if u.scheme == "http" and u.hostname in ("127.0.0.1", "localhost") and not u.path.strip("/"):
        return url.rstrip("/")
    raise ConfigError(f"{BASE_ENV} must be {API_URL} or http://127.0.0.1:<port> (local test server)")


class _NoRedirect(HTTPRedirectHandler):
    """A 3xx is an error (HTTPError), never followed: the key header is not sent to another location."""

    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


class Spend:
    """The batch spend file and cap: reservations before each attempt, one JSONL line per attempt (fsync)."""

    def __init__(self, path: str | Path, cap_usd: float, model: str, secret: str = "") -> None:
        self.path = Path(path)
        self.cap = float(cap_usd)
        self.model = model
        self.secret = secret
        self.lock = threading.Lock()
        self.spent = 0.0
        self.open: dict[int, float] = {}
        self.n = 0
        self.lines = 0
        self.halted: str | None = None
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.open("a", encoding="utf-8").close()       # the file exists even if no call is ever made
        for ln in self.path.read_text(encoding="utf-8").splitlines():   # defensive: a reused file counts in full
            if ln.strip():
                try:
                    val = float(json.loads(ln)["usd"])      # a line without a finite usd is not ours: fail closed
                    if not math.isfinite(val):
                        raise ValueError("non-finite usd")
                    self.spent += max(val, 0.0)
                except (ValueError, TypeError, AttributeError, KeyError):
                    self.spent = max(self.spent, self.cap)   # unreadable line: no room left (never lowers spent)
                self.lines += 1

    def scrub(self, text: str) -> str:
        return text.replace(self.secret, "<key>") if self.secret else text

    def reserve(self, usd: float) -> int:
        with self.lock:
            if self.halted:
                raise BudgetStop(f"batch halted: {self.halted}")
            if self.spent + sum(self.open.values()) + usd > self.cap + 1e-12:
                self.halted = (f"batch cap {self.cap:.6f} USD reached (spent {self.spent:.6f}, open "
                               f"{sum(self.open.values()):.6f}, next attempt up to {usd:.6f})")
                raise BudgetStop(self.halted)
            self.n += 1
            self.open[self.n] = usd
            return self.n

    def settle(self, rid: int, usd: float, input_tokens: int, output_tokens: int, model: str,
               halt_reason: str | None = None, **extra) -> None:
        """Write the attempt's line and release its reservation; ``halt_reason`` halts the batch in the same locked
        step (no other thread can reserve in between)."""
        line = {"usd": round(float(usd), 9), "input_tokens": int(input_tokens), "output_tokens": int(output_tokens),
                "model": str(model), **extra}
        data = self.scrub(json.dumps(line, sort_keys=True)) + "\n"
        with self.lock:
            if halt_reason and self.halted is None:      # halt first: an I/O error below must not leave it open
                self.halted = self.scrub(halt_reason)[:300]
            self.open.pop(rid, None)
            self.spent += float(usd)
            with open(self.path, "a", encoding="utf-8", newline="\n") as fh:
                fh.write(data)
                fh.flush()
                os.fsync(fh.fileno())
            self.lines += 1


@dataclass
class Answer:
    text: str
    stop_reason: str | None
    input_tokens: int
    output_tokens: int
    usd: float
    model: str
    attempts: int
    http_429: int
    refusal_category: str | None = None      # stop_details.category of a refusal (None otherwise / not given)


@dataclass
class Client:
    """One client per batch (thread-safe). ``post`` and ``sleep`` are replaceable for tests."""
    spend: Spend
    key: str = field(repr=False)
    model: str
    base_url: str = API_URL
    max_tokens: int = MAX_TOKENS
    sleep: Callable[[float], None] | None = None   # None = time.sleep (looked up at call time)
    _pause_until: float = field(default=0.0, repr=False)
    _plock: threading.Lock = field(default_factory=threading.Lock, repr=False)

    def body(self, prompt: str) -> bytes:
        return json.dumps({"model": self.model, "max_tokens": self.max_tokens, "thinking": THINKING,
                           "output_config": {"effort": EFFORT},
                           "messages": [{"role": "user", "content": prompt}]}).encode("utf-8")

    def _post(self, data: bytes) -> tuple[int, dict, dict]:
        req = Request(self.base_url + "/v1/messages", data=data, method="POST",
                      headers={"x-api-key": self.key, "anthropic-version": API_VERSION,
                               "content-type": "application/json"})
        with build_opener(ProxyHandler({}), _NoRedirect()).open(req, timeout=TIMEOUT_S) as r:
            return r.status, {k.lower(): v for k, v in r.headers.items()}, json.loads(r.read().decode("utf-8"))

    def _sleep(self, seconds: float) -> None:
        (self.sleep or time.sleep)(seconds)

    def _wait_pause(self) -> None:
        """Wait out the batch-wide pause set by a 429 (once; a new 429 sets a new pause)."""
        with self._plock:
            d = self._pause_until - time.monotonic()
        if d > 0:
            self._sleep(min(d, BACKOFF_CAP_S))

    def _pause(self, seconds: float) -> None:
        with self._plock:
            self._pause_until = max(self._pause_until, time.monotonic() + seconds)

    def ask(self, prompt: str) -> Answer:
        """One answer (several HTTP attempts at most). Raises BudgetStop, ContractHalt or TransientError. Every
        reserved attempt is settled exactly once; a contract violation halts the batch in the same locked step as
        its spend line, so no other thread can reserve after it."""
        data = self.body(prompt)
        reserve = worst_case(len(data), self.max_tokens)
        n429, last = 0, ""
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._wait_pause()
            rid = self.spend.reserve(reserve)
            settled = False
            try:
                status, headers, reply, err = None, {}, None, None
                try:
                    status, headers, reply = self._post(data)
                except HTTPError as e:
                    status, headers = e.code, {str(k).lower(): v for k, v in (e.headers or {}).items()}
                    try:
                        j = json.loads(e.read().decode("utf-8"))
                        err = f"HTTP {status} {j.get('error', {}).get('type')}: {j.get('error', {}).get('message')}"
                    except Exception:  # noqa: BLE001 - body is optional
                        err = f"HTTP {status}"
                except (URLError, socket.timeout, TimeoutError, ConnectionError, OSError, ValueError,
                        http.client.HTTPException) as e:
                    err = f"{type(e).__name__}"       # may have been billed: charged the reservation below
                usage = reply.get("usage") if isinstance(reply, dict) else None
                if err is None and isinstance(usage, dict):
                    try:
                        usd = price(usage)
                    except ValueError as e:
                        settled = True
                        self.spend.settle(rid, reserve, 0, 0, self.model, http_status=status, kind="bad_usage",
                                          halt_reason=str(e))
                        raise ContractHalt(self.spend.scrub(str(e)))
                    got = str(reply.get("model"))
                    tin = usage["input_tokens"] + (usage.get("cache_creation_input_tokens") or 0) + \
                        (usage.get("cache_read_input_tokens") or 0)
                    bad = (f"response model {got!r} is not {self.model!r}" if got != self.model else
                           f"response cost {usd:.6f} USD above its reservation {reserve:.6f}"
                           if usd > reserve + 1e-12 else None)
                    sd = reply.get("stop_details")
                    category = None
                    if reply.get("stop_reason") == "refusal":
                        category = str(sd.get("category"))[:40] if isinstance(sd, dict) and sd.get("category") else                             "unknown"
                    settled = True
                    self.spend.settle(rid, usd, tin, usage["output_tokens"], got, http_status=status,
                                      stop_reason=reply.get("stop_reason"), kind="response", halt_reason=bad,
                                      **({"refusal_category": category} if category else {}))
                    if bad:
                        raise ContractHalt(bad)
                    text = "".join(b.get("text", "") for b in reply.get("content") or []
                                   if isinstance(b, dict) and b.get("type") == "text")
                    return Answer(text, reply.get("stop_reason"), tin, usage["output_tokens"], usd, got, attempt,
                                  n429, category)
                if err is None:
                    err = "response without usage"
                last = self.spend.scrub(err)[:200]
                fatal = status is not None and status < 500 and status not in RETRY_STATUS
                settled = True
                self.spend.settle(rid, 0.0 if status in NO_CHARGE else reserve, 0, 0, self.model,
                                  http_status=status, kind="failed_attempt", halt_reason=last if fatal else None)
                if fatal:
                    raise ContractHalt(f"request refused: {last}")
            finally:
                if not settled:            # any unexpected exception: the attempt may have been billed
                    self.spend.settle(rid, reserve, 0, 0, self.model, kind="unhandled_error")
            delay = min(BACKOFF_CAP_S, 2.0 ** attempt)
            if status == 429:
                n429 += 1
                ra = str(headers.get("retry-after") or "").strip()
                if ra.replace(".", "", 1).isdigit():
                    delay = min(BACKOFF_CAP_S, max(float(ra), 0.0))
                self._pause(delay)
            elif attempt < MAX_ATTEMPTS:
                self._sleep(delay)
        raise TransientError(f"no answer after {MAX_ATTEMPTS} attempts: {last}")


def from_env(expected_model: str, environ=None) -> Client:
    """The batch client from the lab's environment. The spend file is created FIRST (also when the rest of the
    environment is wrong), then every other input is checked (ConfigError, no call made)."""
    env = os.environ if environ is None else environ
    spend_path = env.get(SPEND_ENV, "")
    if not spend_path or not Path(spend_path).is_absolute():
        raise ConfigError(f"{SPEND_ENV} must be an absolute path")
    key = env.get(KEY_ENV, "")
    try:
        cap = float(env.get(CAP_ENV, ""))
    except ValueError:
        cap = float("nan")
    spend = Spend(spend_path, cap if cap == cap and cap >= 0 else 0.0, expected_model, secret=key)
    if not key:
        raise ConfigError(f"{KEY_ENV} missing")
    if not (cap == cap and 0 < cap < float("inf")):
        raise ConfigError(f"{CAP_ENV} must be a finite number > 0")
    model = env.get(MODEL_ENV, "")
    if model != expected_model:
        raise ConfigError(f"{MODEL_ENV} {model!r} differs from the instrument model {expected_model!r}")
    base = _check_base(env.get(BASE_ENV) or API_URL)
    return Client(spend=spend, key=key, model=model, base_url=base)
