"""The run of PLAN.md with a model behind an API key, and the check of a finished file. Guide: RUN_IT.md.

  python with_a_key.py run OUT.jsonl --base-url https://host/v1 --model NAME --key-env NAME_OF_VARIABLE --price-in USD --price-out USD --max-usd USD [--games N]
  python with_a_key.py check OUT.jsonl

first_move.py stays as it is: this file only gives it another way to ask the model. Prices are per million tokens. Standard library only."""
import argparse
import importlib.util
import json
import sys
import threading
import time
import urllib.error
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    m = importlib.util.module_from_spec(spec)
    sys.modules[name] = m
    spec.loader.exec_module(m)
    return m


MOVE = load("dated_notes_first_move", HERE / "first_move.py")
CELL = load("dated_notes_api_cell", HERE.parent / "rule_v2/src/api_cell.py")     # the care for the key and the token counts
MODULE = MOVE.module
AGENT = MODULE("alfworld_v6_agent", MOVE.ROOT / "tools/alfworld_ladder/v6/src/agent.py")
EMPTY, TRIES, WAIT, TIMEOUT = 4, 8, 60, 300


class Purse:
    """Every request is written down at the most it can cost before it is sent, and corrected afterwards. So a run that is killed
    never forgets money, and a new start counts what was spent before."""

    def __init__(self, path, limit, price_in, price_out):
        self.path, self.limit, self.price, self.lock = path, limit, (price_in, price_out), threading.Lock()
        self.spent = sum(json.loads(x)["usd"] for x in path.read_text(encoding="utf-8").splitlines()) if path.exists() else 0.0

    def cost(self, tokens_in, tokens_out):
        return (tokens_in * self.price[0] + tokens_out * self.price[1]) / 1e6

    def add(self, usd):
        self.spent += usd
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps({"usd": usd}) + "\n")

    def reserve(self, usd):
        with self.lock:
            if self.spent + usd > self.limit:
                return False
            self.add(usd)
            return True

    def settle(self, usd):
        with self.lock:
            self.add(usd)


class Endpoint:
    """chat() gives back what the chat() of the V6 agent gives back. After `why` is set nothing is sent any more."""

    def __init__(self, agent, purse, base_url, key, model, max_tokens, field="max_tokens", seed=True, extra=None):
        self.agent, self.purse, self.url, self.model, self.max_tokens = agent, purse, base_url, model, max_tokens
        self.field, self.seed, self.extra, self.why, self.served = field, seed, extra or {}, None, set()
        CELL.NET["key"] = key                                    # strip_key() takes it out of every text

    def halt(self, why):
        self.why = self.why or CELL.strip_key(str(why))
        raise self.agent.ServerError(self.why)

    def send(self, prompt, seed):
        """One answer: (text, finish), or None when it is worth another try."""
        if self.why:
            raise self.agent.ServerError(self.why)
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": self.agent.CFG["temperature"], self.field: self.max_tokens, **self.extra}
        if self.seed:
            body["seed"] = seed
        most = self.purse.cost(len(prompt.encode("utf-8")) + 64, self.max_tokens)
        if not self.purse.reserve(most):
            self.halt("the spending limit")
        req = urllib.request.Request(self.url + "/chat/completions", method="POST", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + CELL.NET["key"], "User-Agent": "aamr-notes/1"})
        try:
            with (CELL.LOCAL_OPENER if CELL.is_local(self.url) else CELL.OPENER).open(req, timeout=TIMEOUT) as r:
                j = json.load(r)
        except urllib.error.HTTPError as e:
            said = CELL.strip_key(e.read().decode("utf-8", "replace"))
            if e.code < 500:
                self.purse.settle(-most)                         # refused, so not billed
            if CELL.refusal(e.code, said) or e.code in (400, 422):
                print(f"HTTP {e.code}, the endpoint says: {said[:300]}", flush=True)
                self.halt(f"HTTP {e.code}: {CELL.category(e.code, said)}")
            return None
        except (OSError, ValueError, CELL.http.client.HTTPException):
            return None                                          # perhaps billed: the full amount stays written down
        choice = (j.get("choices") or [None])[0] if isinstance(j, dict) else None
        if not isinstance(choice, dict) or j.get("error") or choice.get("error"):
            return None
        used = CELL.counters(j.get("usage"))
        if used:
            real = self.purse.cost(used["prompt_tokens"], used["completion_tokens"])
            self.purse.settle(real - most)
            if real > most * (1 + 1e-9):
                self.halt("an answer cost more than the request allows, so --max-usd cannot be kept with this endpoint")
        self.served.add(str(j.get("model") or "")[:100])
        text = (choice.get("message") or {}).get("content")
        return CELL.strip_key(text) if isinstance(text, str) else "", choice.get("finish_reason")

    def chat(self, prompt, seed):
        empty = failed = 0
        while empty < EMPTY:
            got = self.send(prompt, (seed + 7919 * empty) % 2**31)
            if got is None:
                failed += 1
                if failed >= TRIES:
                    raise self.agent.ServerError("no usable reply of the endpoint")
                time.sleep(min(WAIT, 2 ** failed))
            elif got[0].strip():
                return got[0], 0, empty, got[1]
            else:
                empty += 1
                if got[1] == "length":
                    self.halt("the model used its whole output limit and answered nothing: turn its reasoning off (--extra) or raise --max-tokens")
        return "", 0, empty, None                                # it ended its answer without a word, four times: that is its answer (PLAN.md)


def use(chat, settings):
    """Gives first_move.py the V6 agent with another chat() and says in every play how the model was asked."""
    AGENT.chat, MOVE.settings = chat, lambda a: settings
    MOVE.module = lambda name, path: AGENT if name == "alfworld_v6_agent" else MODULE(name, path)
    return AGENT


def cmd_run(a):
    url, key, extra = CELL.clean_url(a.base_url), CELL.read_key(a.key_env), json.loads(a.extra)
    if not isinstance(extra, dict) or set(extra) - set(CELL.EXTRA_KEYS):
        raise SystemExit(f"--extra takes a JSON object with only {', '.join(CELL.EXTRA_KEYS)}")
    agent = use(None, {"model": a.model, "endpoint": CELL.urllib.parse.urlsplit(url).hostname, "temperature": 0.7, "max_tokens": a.max_tokens, "min_tokens": None,
                       "format_reminder": True, "seeds": "note-order", "seed_sent": not a.no_seed, "extra": extra})
    if agent.CFG["temperature"] != 0.7 or not agent.CFG["format_reminder"]:
        raise SystemExit("unset the LADDER_ variables: this run uses temperature 0.7 and the format reminder")
    purse = Purse(a.out.with_name(a.out.name + ".spent"), a.max_usd, a.price_in, a.price_out)
    end = Endpoint(agent, purse, url, key, a.model, a.max_tokens, a.max_tokens_field, not a.no_seed, extra)
    agent.chat, MOVE.AT_ONCE = end.chat, a.workers
    code = MOVE.run(a.out, a.games)
    print(f"spent at most {purse.spent:.4f} USD of {a.max_usd}; model named by the endpoint: {', '.join(sorted(end.served)) or 'none'}" + (f"; STOPPED: {end.why}" if end.why else ""))
    return code


def check(out):
    """Plays every play again from its saved answers. Shows that the counts follow from the answers, not which model gave them."""
    rows, done = MOVE.read(out)
    plan = {(g["task"], v, r): (g, n) for g, n, v, r in MOVE.jobs()}
    bad = [f"not in the plan: {k}" for k in done if k not in plan]
    for row in rows:
        k = row["task"], row["version"], row["repeat"]
        if k not in plan:
            continue
        saved = {x["seed"]: x for x in row["answers"]}
        agent = use(lambda prompt, seed: (saved[seed]["text"], 0, saved[seed]["empty_before"], saved[seed]["finish"]), row["settings"])
        try:
            again = MOVE.play(agent, *plan[k], row["version"], row["repeat"])
        except (KeyError, agent.ServerError, RuntimeError) as e:
            again = repr(e)
        if again != row:
            bad.append(f"does not follow from its answers: {k}")
    return rows, bad


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    s = p.add_subparsers(dest="cmd", required=True)
    r = s.add_parser("run")
    r.add_argument("out", type=Path)
    for name in ("base-url", "model", "key-env"):
        r.add_argument("--" + name, required=True)
    for name in ("price-in", "price-out", "max-usd"):
        r.add_argument("--" + name, required=True, type=float)
    r.add_argument("--games", type=int, default=180)
    r.add_argument("--workers", type=int, default=4)
    r.add_argument("--max-tokens", type=int, default=2048)
    r.add_argument("--max-tokens-field", choices=CELL.TOKEN_FIELDS, default=CELL.TOKEN_FIELDS[0])
    r.add_argument("--no-seed", action="store_true", help="for an endpoint that refuses `seed`")
    r.add_argument("--extra", default="{}", help="JSON with more request fields, for example to turn reasoning off")
    c = s.add_parser("check")
    c.add_argument("out", type=Path)
    a = p.parse_args(argv)
    if a.cmd == "check":
        rows, bad = check(a.out)
        print("\n".join(bad[:20] + [f"{len(rows)} plays, {len(bad)} problems, {len(list(MOVE.jobs())) - len(rows)} of the plan missing"]))
        return 1 if bad or not rows else 0
    if not (a.price_in > 0 and a.price_out > 0 and 0 < a.max_usd < float("inf") and 1 <= a.workers <= 16 and 1 <= a.games <= 180 and 0 < a.max_tokens <= 8192):
        raise SystemExit("prices and --max-usd must be above 0, --workers 1 to 16, --games 1 to 180, --max-tokens up to 8192")
    return cmd_run(a)


if __name__ == "__main__":
    sys.exit(main())
