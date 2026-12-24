"""The run of PLAN.md with a model behind an API key, and the check of a finished file. Guide: RUN_IT.md.

  python with_a_key.py run OUT.jsonl --base-url https://host/v1 --model NAME --key-env NAME_OF_VARIABLE --price-in USD --price-out USD --max-usd USD [--games N for a trial]
  python with_a_key.py check OUT.jsonl

first_move.py stays as it is: this file only gives it another way to ask the model. Prices are per million tokens. Standard library only."""
import argparse
import hashlib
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
MODULE, MEND = MOVE.module, MOVE.mend_end
AGENT = MODULE("alfworld_v6_agent", MOVE.ROOT / "tools/alfworld_ladder/v6/src/agent.py")
EMPTY, TRIES, WAIT, TIMEOUT = 4, 8, 60, 300
NOT_BILLED = (400, 401, 402, 403, 404, 405, 413, 415, 422, 429)     # refused before any work; 408 and the like may be billed


class Purse:
    """Every request is written down at the most it can cost before it is sent, and corrected afterwards. So a run that is killed
    never forgets money. OUT.jsonl.spent is read only after first_move.py has locked OUT.jsonl, and the run refuses to go on when it is missing."""

    def __init__(self, path, limit, price_in, price_out):
        self.path, self.limit, self.price, self.lock = path, limit, (price_in, price_out), threading.Lock()
        self.spent, self.answers, self.served = 0.0, 0, None

    def open(self, out):
        saved = sum(len(r["answers"]) for r in MOVE.read(out)[0])
        for x in map(json.loads, self.path.read_text(encoding="utf-8").splitlines() if self.path.exists() else []):
            self.spent, self.answers, self.served = self.spent + x.get("usd", 0), self.answers + x.get("answer", 0), x.get("served", self.served)
        if saved > self.answers:
            raise SystemExit(f"{self.path.name} is missing or older than {out.name}, so what was spent is not known. Put it back, or start a new file.")

    def cost(self, tokens_in, tokens_out):
        return (tokens_in * self.price[0] + tokens_out * self.price[1]) / 1e6

    def write(self, **line):
        self.spent += line.get("usd", 0)
        with self.path.open("a", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(line) + "\n")

    def reserve(self, usd):
        with self.lock:
            if not self.spent + usd <= self.limit:
                return False
            self.write(usd=usd)
            return True

    def settle(self, **line):
        with self.lock:
            self.write(**line)

    def same_model(self, name):
        if not name:                                             # some endpoints do not say which model answered
            return True
        with self.lock:
            if self.served is None:
                self.served = name
                self.write(served=name)
            return self.served == name


class Endpoint:
    """chat() gives back what the chat() of the V6 agent gives back. After `why` is set nothing is sent any more."""

    def __init__(self, purse, base_url, key, model, max_tokens, field="max_tokens", seed=True, extra=None):
        self.purse, self.url, self.model, self.max_tokens = purse, base_url, model, max_tokens
        self.field, self.seed, self.extra, self.why = field, seed, extra or {}, None
        CELL.NET["key"] = key                                    # redact() takes it out of every text

    def halt(self, why):
        self.why = self.why or CELL.redact(why)
        raise AGENT.ServerError(self.why)

    def send(self, prompt, seed):
        """One answer of the model: (text, finish), or None when it is worth another try. An error is never an answer."""
        if self.why:
            raise AGENT.ServerError(self.why)
        body = {"model": self.model, "messages": [{"role": "user", "content": prompt}], "temperature": 0.7, self.field: self.max_tokens, **self.extra}
        if self.seed:
            body["seed"] = seed
        most = self.purse.cost(len(prompt.encode("utf-8")) + len(json.dumps(self.extra)) + 64, self.max_tokens)
        if not self.purse.reserve(most):
            self.halt("the spending limit")
        req = urllib.request.Request(self.url + "/chat/completions", method="POST", data=json.dumps(body).encode(),
                                     headers={"Content-Type": "application/json", "Authorization": "Bearer " + CELL.NET["key"], "User-Agent": "aamr-notes/1"})
        try:
            with (CELL.LOCAL_OPENER if CELL.is_local(self.url) else CELL.OPENER).open(req, timeout=TIMEOUT) as r:
                j = json.load(r)
        except urllib.error.HTTPError as e:
            said = CELL.redact(e.read().decode("utf-8", "replace"))
            if e.code in NOT_BILLED:
                self.purse.settle(usd=-most)
            if CELL.refusal(e.code, said) or e.code in (400, 422):
                print(f"HTTP {e.code}, the endpoint says: {said[:300]}", flush=True)
                self.halt(f"HTTP {e.code}: {CELL.category(e.code, said)}")
            return None
        except (OSError, ValueError, CELL.http.client.HTTPException):
            return None                                          # perhaps billed: the full amount stays written down
        if not isinstance(j, dict) or j.get("error"):
            return None
        used = CELL.counters(j.get("usage"))                     # without good counts the full amount stays, too
        real = self.purse.cost(used["prompt_tokens"], used["completion_tokens"]) if used else most
        self.purse.settle(usd=real - most, answer=1)
        if real > most * (1 + 1e-9):
            self.halt("an answer cost more than the request allows, so --max-usd cannot be kept with this endpoint")
        choice = j["choices"][0] if isinstance(j.get("choices"), list) and j["choices"] else None
        message = choice.get("message") if isinstance(choice, dict) else None
        if not isinstance(message, dict) or "content" not in message:
            self.halt("the endpoint answers in a form this program does not know")
        text, finish = message["content"], choice.get("finish_reason")
        if isinstance(text, list) and all(isinstance(x, dict) and x.get("type") == "text" and isinstance(x.get("text"), str) for x in text):
            text = "".join(x["text"] for x in text)
        if text is not None and not isinstance(text, str):
            self.halt("the endpoint answers in a form this program does not know")
        if finish == "content_filter":
            self.halt("a filter of the provider blocked an answer; asking again until one passes would change the result")
        if finish not in ("stop", "length") or choice.get("error"):
            return None                                          # broken off or an error: not an answer of the model
        if not (text or "").strip() and isinstance(message.get("refusal"), str):
            text = message["refusal"]                            # the model said no: that is its answer, and it stays in the file
        if not self.purse.same_model(CELL.redact(str(j.get("model") or ""))):
            self.halt("the endpoint now names another model than before; one file holds the plays of one model")
        return CELL.strip_key(text or ""), finish

    def chat(self, prompt, seed):
        empty = failed = 0
        while empty < EMPTY:
            got = self.send(prompt, (seed + 7919 * empty) % 2**31)
            if got is None:
                failed += 1
                if failed >= TRIES:
                    raise AGENT.ServerError("no usable reply of the endpoint")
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


def short(x, depth=0):
    """--extra may switch things on and off; it may not carry texts into the request."""
    if isinstance(x, dict):
        return depth < 3 and all(short(v, depth + 1) for v in x.values())
    return short_list(x, depth) if isinstance(x, list) else x is None or isinstance(x, (bool, int, float)) or isinstance(x, str) and len(x) <= 60


def short_list(x, depth):
    return len(x) <= 8 and all(isinstance(v, str) and short(v, depth) for v in x)


def cmd_run(a):
    url, key, extra = CELL.clean_url(a.base_url), CELL.read_key(a.key_env), json.loads(a.extra)
    if not isinstance(extra, dict) or set(extra) - set(CELL.EXTRA_KEYS) or not short(extra) or len(a.extra) > 400:
        raise SystemExit(f"--extra takes a short JSON object with switches, only {', '.join(CELL.EXTRA_KEYS)}")
    settings = {"model": a.model, "endpoint": CELL.urllib.parse.urlsplit(url).hostname, "temperature": 0.7, "max_tokens": a.max_tokens, "min_tokens": None,
                "format_reminder": True, "seeds": "note-order", "seed_sent": not a.no_seed, "extra": extra,
                "limit_field": a.max_tokens_field, "address_sha256": hashlib.sha256(url.encode()).hexdigest()}
    if key in json.dumps([settings, a.base_url, str(a.out)], ensure_ascii=False):
        raise SystemExit("your key is in one of the options, and the options are saved with every play: take it out")
    agent = use(None, settings)
    if agent.CFG["temperature"] != 0.7 or not agent.CFG["format_reminder"]:
        raise SystemExit("unset the LADDER_ variables: this run uses temperature 0.7 and the format reminder")
    purse = Purse(a.out.with_name(a.out.name + ".spent"), a.max_usd, a.price_in, a.price_out)
    end = Endpoint(purse, url, key, a.model, a.max_tokens, a.max_tokens_field, not a.no_seed, extra)
    agent.chat, MOVE.AT_ONCE = end.chat, a.workers
    MOVE.mend_end = lambda out: (MEND(out), purse.open(out))     # run() calls this right after it has locked the file
    code = MOVE.run(a.out, a.games or len(list(MOVE.jobs())))
    print(f"spent at most {purse.spent:.4f} USD of {a.max_usd}; model named by the endpoint: {purse.served or 'none'}" + (f"; STOPPED: {end.why}" if end.why else ""))
    return code


def possible(x):
    """An answer as both programs can save it: a text after at most three empty ones, or four empty ones."""
    if type(x["empty_before"]) is not int or not isinstance(x["text"], str):
        return False
    return 0 <= x["empty_before"] < EMPTY and x["finish"] in ("stop", "length") if x["text"].strip() else x["text"] == "" and x["empty_before"] == EMPTY and x["finish"] is None


def as_planned(s):
    return s.get("temperature") == 0.7 and s.get("format_reminder") is True and s.get("seeds") == "note-order" and bool(s.get("model")) and type(s.get("max_tokens")) is int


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
        if not as_planned(row["settings"]):
            bad.append(f"not the settings of the plan: {k}")
        if again != row or not all(map(possible, row["answers"])):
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
    r.add_argument("--games", type=int, help="a trial with the first N games, one repeat; without it the whole plan")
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
        missing = len(list(MOVE.jobs())) - len(rows)
        print("\n".join(bad[:20] + [f"{len(rows)} plays, {len(bad)} problems, {missing} of the plan missing: " + ("NOT GOOD" if bad or not rows else "good so far, NOT COMPLETE" if missing else "good and complete")]))
        return 1 if bad or not rows else 3 if missing else 0
    if not (a.price_in > 0 and a.price_out > 0 and 0 < a.max_usd < float("inf") and 1 <= a.workers <= 16 and (a.games is None or 1 <= a.games <= 180) and 0 < a.max_tokens <= 8192):
        raise SystemExit("prices and --max-usd must be above 0, --workers 1 to 16, --games 1 to 180, --max-tokens up to 8192")
    return cmd_run(a)


if __name__ == "__main__":
    sys.exit(main())
