"""TextCraft API agent: one batch of (unit, arm, seed) jobs -> one JSONL of results, against the Anthropic Messages API.

The episode, the environment, the arms, the blocks, the prompt parity checks, the parser and every format counter
are those of TEXTCRAFT-M5-EM7: this module calls ``textcraft_m5.agent.episode`` (the package copied byte for byte
from ``<lab>/lab-textcraft-m5``) and replaces only

- the model call: Claude Haiku 5.5 through ``anthropic_client`` (spend cap, spend file, model check, retries) instead
  of the local vLLM server. No model server is started or called; there is no GPU use;
- the token counter: the local Qwen3 tokenizer (``tokenizer.py``) instead of vLLM ``/tokenize``. The arms' blocks are
  therefore the same as EM7's (placebo token-matched in Qwen tokens; ``metrics.memory_tokens`` in Qwen tokens);
- the record metadata (``metrics.model``, sampling) and API counters (``metrics.api_*``).

Sampling differences against EM7 (forced by the API, documented in README.md): no temperature is sent (Haiku 5.5
rejects non-default values, so the API default applies, EM7 had 0.7), no ``min_tokens``, no seed (not
bit-reproducible); native adaptive thinking, effort medium; max_tokens 2048 (thinking + answer, as EM7's 2048 covered
Qwen's written reasoning + answer), 50 steps, history 50, k = 2 as EM7. As in EM7 an empty answer is asked again (at
most 4 answers per step, ``empty_retries``); ``finish_reason`` "length" = ``stop_reason`` "max_tokens" (counter
``truncated``).

Prompt edit (fix 2026-12-08, the ONLY difference from EM7's prompt): EM7's instruction line asking for the reasoning
"enclosed within <think> </think> tags" (in the action instruction and in the memory wrapper, identical in every arm)
is replaced by ``API_PROMPT_EDIT`` before the call: the model reasons in its native thinking and the reply carries
the action. Asking Claude Haiku 5.5 to write its reasoning into the reply was declined by the API's safety classifier
(pilot 7.12: 96% ``stop_reason: refusal``). Everything else of the prompt (task, history, observation, memory block,
format reminder, the ``<action>`` contract and the B127 parser) is EM7's byte for byte; the package and instrument
parity checks still run on EM7's prompt before the edit. A refusal's partial text is discarded and the step is asked
again like an empty answer (counted in ``empty_retries`` and ``api_refusals``, category in ``api_refusal_categories``).

    python -m textcraft_api.agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl --data-dir data \
        --recipes <TextCraft dir> --measured-units instrument/measured_units.json [--pilot] [--parallel 8]

Environment (lab contract, see ``anthropic_client``): ANTHROPIC_API_KEY, AAMR_API_MODEL, AAMR_USD_CAP_BATCH,
AAMR_SPEND_FILE. The spend file is created before anything else. Exit codes: 0 batch done; 2 bad configuration or
job (no call made); 3 the batch cap stopped the batch (unfinished jobs have no record: the lab retries them in a
later batch); 4 contract halt (other model, cost above reservation, request refused by the API); errors of single
episodes are not records (the lab retries them).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import threading
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

from textcraft_m5 import agent as m5

from . import anthropic_client as ac
from . import tokenizer

MODEL = "claude-haiku-5-5"
MAX_ANSWERS = 4                      # as EM7's local-model client: an empty answer is asked again, at most 4 answers per step
DEFAULT_PARALLEL = 8
EXIT_CONFIG, EXIT_CAP, EXIT_HALT = 2, 3, 4

# The one prompt edit against EM7 (see the module docstring): (EM7 line, line sent to the API).
API_PROMPT_EDIT = (
    "You should first reason step-by-step about the current situation. This reasoning process MUST be enclosed within "
    "<think> </think> tags.\n",
    "You should first reason step-by-step about the current situation, before you reply. Your reply itself only needs "
    "the chosen action.\n")
PROMPT_EDIT_ID = "native-thinking-v1"


def api_prompt(prompt: str) -> str:
    """EM7's prompt with its reasoning-format line replaced (exactly one occurrence, else ValueError: the episode is
    an error, never a result with an unedited prompt)."""
    old, new = API_PROMPT_EDIT
    if prompt.count(old) != 1:
        raise ValueError(f"EM7 reasoning-format line found {prompt.count(old)} times in the prompt (expected 1)")
    return prompt.replace(old, new)


def configure(cfg: dict = m5.CFG) -> dict:
    """Record metadata of this instrument in the EM7 episode configuration (only in this process)."""
    cfg.update(model=MODEL, base_url=None, temperature=None, min_tokens=None, max_tokens=ac.MAX_TOKENS)
    return cfg


class Meter:
    """API counters of one episode."""

    def __init__(self) -> None:
        self.answers = self.attempts = self.http_429 = self.tin = self.tout = 0
        self.usd = 0.0
        self.step0: int | None = None
        self.stops: Counter = Counter()
        self.refusal_categories: Counter = Counter()
        self.models: set[str] = set()

    def add(self, a: ac.Answer) -> None:
        self.answers += 1
        self.attempts += a.attempts
        self.http_429 += a.http_429
        self.tin += a.input_tokens
        self.tout += a.output_tokens
        self.usd += a.usd
        self.stops[str(a.stop_reason)] += 1
        if a.stop_reason == "refusal":
            self.refusal_categories[str(a.refusal_category or "unknown")] += 1
        self.models.add(a.model)
        if self.step0 is None:
            self.step0 = a.input_tokens

    def metrics(self) -> dict:
        return {"api_model": ",".join(sorted(self.models)) or None, "api_answers": self.answers,
                "api_attempts": self.attempts, "api_http_429": self.http_429, "api_input_tokens": self.tin,
                "api_output_tokens": self.tout, "api_usd": round(self.usd, 6), "api_step0_input_tokens": self.step0,
                "api_stop_reasons": dict(sorted(self.stops.items())), "api_refusals": self.stops.get("refusal", 0),
                "api_refusal_categories": dict(sorted(self.refusal_categories.items())),
                "thinking": ac.THINKING["type"], "effort": ac.EFFORT, "prompt_edit": PROMPT_EDIT_ID,
                "seed_used": False,
                "sampling": "API default (no temperature/top_p/top_k sent)",
                "count_tokenizer": f"qwen3-local {tokenizer.TOKENIZER_SHA256[:12]}"}


def make_chat(client: ac.Client, meter: Meter):
    """The ``chat(prompt, seed)`` of the EM7 episode: (text, tokens, empty_retries, finish_reason). The prompt sent is
    ``api_prompt(prompt)``; the request seed of EM7 is not sent (the API has none). An empty answer or a refusal
    (its partial text discarded) is asked again, at most MAX_ANSWERS answers per step."""
    def chat(prompt: str, _seed: int):
        sent = api_prompt(prompt)
        empty = 0
        for _ in range(MAX_ANSWERS):
            a = client.ask(sent)              # BudgetStop / ContractHalt / TransientError -> episode error
            meter.add(a)
            if a.stop_reason != "refusal" and a.text.strip():
                finish = "length" if a.stop_reason == "max_tokens" else a.stop_reason
                return a.text, a.input_tokens + a.output_tokens, empty, finish
            empty += 1
        return "", 0, empty, None
    return chat


def episode(job: dict, ctx: m5.Context, client: ac.Client) -> dict:
    """One EM7 episode on the API -> one record (EM7 fields + ``metrics.api_*``) or ``{"error": ...}``."""
    meter = Meter()
    rec = m5.episode(job, ctx, chat=make_chat(client, meter))
    if "error" in rec:
        rec["error"] = client.spend.scrub(str(rec["error"]))
        return rec
    if rec.get("metrics", {}).get("scripted"):
        return rec
    rec["metrics"] = m5.fit_metrics({**rec["metrics"], **meter.metrics()})
    return rec


def _touch_spend(environ) -> None:
    """Create the spend file before anything else (the lab charges the whole batch cap if it is missing)."""
    p = environ.get(ac.SPEND_ENV, "")
    if p and Path(p).is_absolute():
        Path(p).parent.mkdir(parents=True, exist_ok=True)
        Path(p).open("a", encoding="utf-8").close()


def main(argv: list[str] | None = None, environ=None) -> int:
    environ = os.environ if environ is None else environ
    _touch_spend(environ)
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--model", required=True, help=f"must equal AAMR_API_MODEL; this instrument: {MODEL}")
    ap.add_argument("--batch", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--data-dir", required=True)
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--measured-units")
    ap.add_argument("--pilot", action="store_true", help="pilot mode: pilot units, arm none only")
    ap.add_argument("--parallel", type=int, default=int(environ.get("TEXTCRAFT_PARALLEL") or DEFAULT_PARALLEL))
    a = ap.parse_args(argv)
    key = environ.get(ac.KEY_ENV, "")

    def say(msg: str, err: bool = False) -> None:
        print(msg.replace(key, "<key>") if key else msg, file=sys.stderr if err else sys.stdout, flush=True)

    if a.model != MODEL:
        say(f"config error: --model {a.model!r} is not this instrument's model {MODEL!r}", True)
        return EXIT_CONFIG
    if not (a.measured_units or a.pilot):
        say("config error: --measured-units (or --pilot) is required", True)
        return EXIT_CONFIG
    try:
        client = ac.from_env(a.model, environ)
    except ac.ConfigError as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    configure()
    try:
        ctx = m5.load_context(a.data_dir, a.recipes, tokenizer.count_tokens,
                              measured_units=None if a.pilot else a.measured_units, pilot_mode=a.pilot)
        jobs = [json.loads(x) for x in open(a.batch, encoding="utf-8") if x.strip()]
        for j in jobs:
            m5.check_job({**j, "unit": m5.lab_task(j.get("unit"))}, ctx)
    except (ValueError, OSError, RuntimeError) as e:
        say(f"config error: {e}", True)
        return EXIT_CONFIG
    ok = errors = 0
    lock = threading.Lock()
    with ThreadPoolExecutor(max(1, a.parallel)) as pool, open(a.out, "a", encoding="utf-8") as f:
        # written as each episode ends: a killed batch leaves every finished result for salvage (as EM7)
        for fut in as_completed([pool.submit(episode, j, ctx, client) for j in jobs]):
            r = fut.result()
            with lock:
                if "error" in r:
                    errors += 1
                    say(f"episode error {json.dumps(r)}", True)
                    continue
                f.write(json.dumps(r) + "\n")
                f.flush()
                os.fsync(f.fileno())
                ok += 1
    sp = client.spend
    say(json.dumps({"records": ok, "errors": errors, "spent_usd": round(sp.spent, 6), "cap_usd": sp.cap,
                    "spend_lines": sp.lines, "halted": sp.halted}))
    if sp.halted:
        return EXIT_CAP if sp.halted.startswith("batch cap") else EXIT_HALT
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
