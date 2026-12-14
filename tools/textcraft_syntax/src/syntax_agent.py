r"""Do remembered wins beat one sentence and two invented examples? See ../PLAN.md for the question and the one test.

    python syntax_agent.py show    --recipes DIR --chunk 1                # read the four prompts of one game, no server
    python syntax_agent.py tune    --recipes DIR --out runs/tune --server-command serve.sh
    python syntax_agent.py run     --recipes DIR --out runs/chunk-3 --server-command serve.sh --chunk 3 \
                                   --tune-result runs/tune          # the 9B model only: the folder, or a link to the post
    python syntax_agent.py check   --recipes DIR runs/chunk-3             # CPU: replays every game
    python syntax_agent.py summary --recipes DIR runs/chunk-3             # one chunk, with the cause of every lost game
    python syntax_agent.py decide  --recipes DIR runs/chunk-*             # checks all 8 chunks, then the one test

One chunk = 127 games, each played once under four conditions = 508 episodes. Prompts, retrieval, answer parser and
sampling are those of TEXTCRAFT-LOOP-V1. A server failure or an empty answer ends an episode as an error. It is written
to errors.jsonl and the episode is played again from the start. It is never a step and never a lost game.
"""
from __future__ import annotations

import argparse
import collections
import functools
import gzip
import hashlib
import json
import math
import os
import re
import shlex
import sys
import threading
import time
import urllib.parse
import urllib.request
import zlib
from concurrent.futures import FIRST_COMPLETED, ThreadPoolExecutor, wait
from pathlib import Path

HERE = Path(__file__).resolve().parent
PACKAGE = HERE.parents[1] / "experience_memory"
sys.path[:0] = [str(HERE), str(PACKAGE)]
import experience_memory as em  # noqa: E402
import textcraft as T  # noqa: E402

PROGRAM = "textcraft-syntax-v1"
CONDS = ("none", "placebo", "syntax_hint", "experience_memory")
PRIMARY, CONTROL = ("experience_memory", "syntax_hint"), ("syntax_hint", "placebo")
MEMORY_WORKS = ("experience_memory", "placebo")
PAIRS = (PRIMARY, CONTROL, MEMORY_WORKS, ("syntax_hint", "none"), ("experience_memory", "none"), ("placebo", "none"))
CHUNKS, PARTS, N_TUNING, TUNING_REPEATS = 8, 4, 40, 2
MARGIN = 0.05                        # a lead of memory below this is not worth building a memory for (PLAN.md)
BAND = (0.15, 0.85)                  # games solved without help: outside, the games are too hard or too easy
FORMAT_GAP, CUT_GAP = 3, 3           # in steps per 100, between memory and hint
LENGTH_GAP, LENGTH_SLACK = 0.03, 12  # a block may be 3% or 12 tokens off its length
MAX_STEPS, K, MAX_TRIES, MIN_CONTEXT = 50, 2, 5, 16384
SAMPLING = {"temperature": 0.7, "max_tokens": 2048, "min_tokens": 8}
REQUEST_TIMEOUT = 1800               # seconds. Long answers are usually lost games, so this only catches a hang
# The two registered models. Each gives its own answer. The two sets are never pooled.
MODELS = {"Qwen/Qwen3.5-9B": {"revision": "c202236235762e1c871ad0ccb60c8ee5ba337b9a", "precision": "bfloat16",
                              "thinking": "off"},
          "Qwen/Qwen3-4B-Instruct-2507-FP8": {"revision": "8591804019c8b22094c3b5b4454e0edc05dffc98",
                                              "precision": None, "thinking": None}}
TUNE_FIRST = ("Qwen/Qwen3.5-9B",)     # nobody has tried it on these games, so a chunk needs the result of `tune`
FREE = ("chunk", "vllm", "max_model_len", "server_command", "tune_result")        # may differ between chunks
FILES = [HERE / "syntax_agent.py", HERE / "textcraft.py"] + sorted((PACKAGE / "experience_memory").glob("*.py"))


# --- the hint: one sentence and two invented examples ----------------------------------------------------------------
HINT = ("Rule: the number after craft must be a full batch of the recipe or a multiple of it, even if you need only one; "
        "copy names exactly, with spaces, and get one kind of raw item at a time.")
# Invented items. No word of them is part of an item name of the game, and no real recipe has the same numbers
# (5 from 3, 2 from 5, 7 from 4). tests/test_textcraft_syntax.py checks both.
EXAMPLES = (
    em.Trajectory(
        item_id="invented/1", goal="craft blick tove", task_type="invented", family_id="invented:1",
        initial_observation="Crafting commands:\ncraft 5 blick tove using 3 dax",
        steps=(em.Step("get 3 dax", "Got 3 dax"),
               em.Step("craft 5 blick tove using 3 dax", "Crafted 5 minecraft:blick_tove"))),
    em.Trajectory(
        item_id="invented/2", goal="craft wug", task_type="invented", family_id="invented:2",
        initial_observation="Crafting commands:\ncraft 7 wug using 4 mup\ncraft 2 mup using 5 lorp",
        steps=(em.Step("get 10 lorp", "Got 10 lorp"), em.Step("craft 4 mup using 10 lorp", "Crafted 4 minecraft:mup"),
               em.Step("craft 7 wug using 4 mup", "Crafted 7 minecraft:wug"))))
INVENTED_WORDS = ("blick", "tove", "dax", "wug", "mup", "lorp")
INVENTED = re.compile(rf"(?<![a-z])({'|'.join(INVENTED_WORDS)})(?![a-z])", re.I)


def filler(n: int) -> tuple:
    """n filler lines in two parts, the first part one line longer if n is odd."""
    lines = [em.DEFAULT_FILLER[i % len(em.DEFAULT_FILLER)] for i in range(n)]
    return lines[: (n + 1) // 2], lines[(n + 1) // 2:]


def placebo_text(n: int) -> str:
    return em.get_formatter().wrap(["\n".join(part) for part in filler(n)])


def hint_text(n: int) -> str:
    """The sentence and example 1, then example 2, each followed by its half of n filler lines."""
    fmt, (a, b) = em.get_formatter(), filler(n)
    return fmt.wrap(["\n".join([HINT, fmt.render_item(EXAMPLES[0]), *a]), "\n".join([fmt.render_item(EXAMPLES[1]), *b])])


def off_length(have: int, want: int) -> bool:
    return abs(have - want) > max(LENGTH_GAP * want, LENGTH_SLACK)


def fill(make, target: int, count) -> int:
    """The number of filler lines that brings the block closest to `target` tokens."""
    best = None
    for n in range(400):
        c = count(make(n))
        if best is None or abs(c - target) <= best[0]:
            best = (abs(c - target), n)
        if c >= target:
            return best[1]
    raise ValueError("the filler does not reach the length of the memory block")


# --- the plan of a chunk ---------------------------------------------------------------------------------------------
_OUTPUT = re.compile(r"^craft \d+ (.+?) using ")


def shows_recipe_of(entry: em.Trajectory, target: str) -> bool:
    """The stored run lists or uses the recipe of `target`, in any of its lines, also in those cut from the prompt."""
    lines = entry.initial_observation.split("\n") + [s.action for s in entry.steps]
    return any((m := _OUTPUT.match(x)) and m.group(1) == target for x in lines)


class Study:
    """Which games are for tuning, for the memory and for the measurement."""

    def __init__(self, world: T.World) -> None:
        self.world = world
        targets = [i for i in world.recipes if world.depth[i] <= T.MAX_DEPTH]
        order = sorted(targets, key=lambda t: (T.stable_hash(T.TASK_SALT, t, "split"), t))
        self.tuning = order[:N_TUNING]           # the pilot games of the earlier studies, never measured there
        self.rest = sorted(order[N_TUNING:], key=lambda t: (world.depth[t], T.stable_hash(PROGRAM, t), t))

    @functools.lru_cache(maxsize=None)
    def task(self, target: str) -> T.Task:
        return T.make_task(self.world, target)

    def measured(self, chunk: int) -> list:
        """Every fourth game. Chunks 1-4 use each game once, chunks 5-8 use each game a second time."""
        return self.rest[(chunk - 1) % PARTS::PARTS]

    def sources(self, chunk: int) -> list:
        """The memory of a chunk comes from the half of the games that this chunk does not measure."""
        return self.rest[chunk % 2::2]

    @functools.lru_cache(maxsize=None)
    def entry(self, target: str) -> em.Trajectory:
        task = self.task(target)
        env, steps = T.Env(self.world, task), []
        for a in T.expert_actions(self.world, target):
            steps.append(em.Step(a, env.step(a)[0]))
        return em.Trajectory(item_id=task.unit, goal=task.goal, task_type=f"depth{task.depth}",
                             family_id=f"target:{target}", steps=tuple(steps), initial_observation=task.commands_text,
                             success=env.won and len(steps) <= MAX_STEPS, metadata={"target": target})

    def memory(self, chunk: int, target: str) -> em.MemoryBlock:
        """Two runs with the most similar goals, as in LOOP-V1. A run that shows the recipe of the target is left out."""
        entries = [e for t in self.sources(chunk) if not shows_recipe_of(e := self.entry(t), target)]
        bank = em.ExperienceBank(entries, held_out_families=[f"target:{t}" for t in self.measured(chunk)])
        task = self.task(target)
        return em.ExperienceMemory(bank, k=K).for_task(task.goal, query_id=task.unit, query_family=f"target:{target}",
                                                       seed=chunk).block

    def block(self, chunk: int, cond: str, target: str, count) -> dict:
        """The text that a condition adds to the prompt. All blocks of a game are about as long as its memory block."""
        if cond == "none":
            return {"text": "", "sources": [], "filler": 0, "tokens": 0, "target_tokens": 0}
        shown = self.memory(chunk, target)
        want = count(shown.text)
        if cond == "experience_memory":
            return {"text": shown.text, "sources": list(shown.item_ids), "filler": 0, "tokens": want,
                    "target_tokens": want}
        make = placebo_text if cond == "placebo" else hint_text
        n = fill(make, want, count)
        have = count(make(n))
        if off_length(have, want):
            raise ValueError(f"{cond} block of {target}: {have} tokens instead of {want}")
        return {"text": make(n), "sources": [], "filler": n, "tokens": have, "target_tokens": want}

    def jobs(self, chunk: int) -> list:
        """The keys (condition, target, repeat) of a chunk, in one mixed order, so no condition is played earlier.
        Chunk 0 is the tuning run: 40 other games without help, twice."""
        keys = ([("none", t, r) for t in self.tuning for r in range(TUNING_REPEATS)] if chunk == 0 else
                [(c, t, 0) for t in self.measured(chunk) for c in CONDS])
        return sorted(keys, key=lambda k: T.stable_hash(PROGRAM, "order", chunk, *k))


# --- prompt and answer, as in TEXTCRAFT-LOOP-V1 ----------------------------------------------------------------------
COMMANDS_LINE = ("Your admissible actions are commands of these forms: 'get <count> <item>' (raw items only), "
                 "'craft <count> <item> using <count> <ingredient>, <count> <ingredient>' (a crafting command, or a "
                 "whole multiple of one) and 'inventory'.\n")
FIRST = """
You are an expert agent playing TextCraft, a text game in which you craft Minecraft items.
Your current observation is: {now}
""" + COMMANDS_LINE
LATER = """
You are an expert agent playing TextCraft, a text game in which you craft Minecraft items. Your task is to: {goal}
Prior to this step, you have already taken {n} step(s). Below are the most recent {n} observations and the corresponding actions you took: {history}
You are now at step {step} and your current observation is: {now}
""" + COMMANDS_LINE
_WORD = r"\s{0,8}(?:action|acci[oóòöôό]n)\s{0,8}"
ANY_TAG = re.compile(rf"<{_WORD}>(.*?)<\s{{0,8}}/{_WORD}>", re.S | re.I)
STRICT_TAG = re.compile(r"<action>(.*?)</action>", re.S)


def prompt(task: T.Task, history: list, now: str, block: str) -> str:
    if history:
        text = "\n".join(f"[Observation {i + 1}: '{o}', Action {i + 1}: '{a}']" for i, (o, a) in enumerate(history))
        base = LATER.format(goal=task.goal, n=len(history), history=text, step=len(history) + 1, now=now)
    else:
        base = FIRST.format(now=now)
    return base + em.prompt_suffix(em.MemoryBlock(text=block, item_ids=(), formatter="") if block else None)


def parse_action(text: str) -> str:
    """The last action in the answer, or "None"."""
    found = ANY_TAG.findall(text)
    return (found[-1].strip().strip("'\"").strip() if found else "") or "None"


# --- the server ------------------------------------------------------------------------------------------------------
class EmptyAnswer(RuntimeError):
    """The model returned nothing."""


class Stopped(RuntimeError):
    """The runner is stopping."""


class Server:
    def __init__(self, url: str, model: str) -> None:
        self.url, self.model = url.rstrip("/"), model

    def ask(self, path: str, body: dict | None = None, timeout: float = 30) -> dict:
        req = urllib.request.Request(self.url + path, data=json.dumps(body).encode() if body else None,
                                     headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return json.load(r)

    def info(self) -> dict | None:
        """What the server says about itself, or None if it does not answer."""
        try:
            models = {m["id"]: m for m in self.ask("/v1/models")["data"]}
            here = models.get(self.model, {})
            return {"vllm": self.ask("/version").get("version"), "models": sorted(models), "root": here.get("root"),
                    "max_model_len": here.get("max_model_len")}
        except Exception:  # noqa: BLE001  not reachable
            return None

    def problem(self, info: dict) -> str | None:
        """Why the runner must not use this server, or None."""
        if self.model not in info["models"]:
            return f"the server offers {info['models']}, not {self.model} (see --model)"
        if info["root"] != self.model:
            return f"the server loaded {info['root']}. Start it with --model {self.model}, so that --revision counts"
        if (info["max_model_len"] or 0) < MIN_CONTEXT:
            return f"start vLLM with --max-model-len {MIN_CONTEXT} or more"
        c = self.ask("/v1/chat/completions", {"model": self.model, "temperature": 0, "max_tokens": 32, "messages": [
            {"role": "user", "content": "Reply with the single word OK."}]}, 300)["choices"][0]
        if c["finish_reason"] != "stop" or (c["message"]["content"] or "").strip().removesuffix(".") != "OK":
            return ("the server does not answer a simple question with OK. Is the model's thinking mode on? Start it "
                    "with --default-chat-template-kwargs '{\"enable_thinking\": false}'")
        return None

    @functools.lru_cache(maxsize=200_000)
    def count(self, text: str) -> int:
        return int(self.ask("/tokenize", {"model": self.model, "prompt": text}, 300)["count"])

    def chat(self, text: str, seed: int) -> dict:
        """One answer. A request that fails is sent again with the same seed, three times in all."""
        for attempt in range(3):
            try:
                j = self.ask("/v1/chat/completions", {"model": self.model, "seed": seed, **SAMPLING, "messages": [
                    {"role": "user", "content": text}]}, REQUEST_TIMEOUT)
                break
            except OSError:
                if attempt == 2:
                    raise
                time.sleep(2 + 5 * attempt)
        c, use = j["choices"][0], j["usage"]
        out = {"text": c["message"]["content"] or "", "finish": c["finish_reason"], "id": j.get("id"),
               "prompt_tokens": use["prompt_tokens"], "answer_tokens": use["completion_tokens"]}
        # "length" = the answer used up its 2,048 tokens. That is the agent's own doing and a step like any other, counted
        # in `cut_off`. Any other reason than "stop" means that the server broke off: not an answer of the model.
        if out["finish"] not in ("stop", "length"):
            raise RuntimeError(f"an answer ended with finish_reason {out['finish']}")
        if not out["text"].strip():
            raise EmptyAnswer("empty answer")
        return out


# --- one episode -----------------------------------------------------------------------------------------------------
def play(study: Study, server, chunk: int, key: tuple, empties: int = 0, attempt: int = 1, stop=None) -> tuple:
    """(record, answers). Raises on any server failure, so a broken episode is never a result."""
    cond, target, repeat = key
    t0, task = time.time(), study.task(target)
    block = study.block(chunk, cond, target, server.count)
    env, now, history, verdicts, answers = T.Env(study.world, task), task.observation, [], [], []
    while not env.won and len(history) < MAX_STEPS:
        if stop is not None and stop.is_set():
            raise Stopped("stopped")
        seed = (T.stable_hash(PROGRAM, chunk, *key, len(history)) + 104729 * empties) % 2 ** 31
        a = server.chat(prompt(task, history, now, block["text"]), seed)
        answers.append(a)
        action = parse_action(a["text"])
        history.append((now, action))
        now, verdict = env.step(action)
        verdicts.append(verdict)
    record = {"program": PROGRAM, "chunk": chunk, "cond": cond, "target": target, "repeat": repeat,
              "solved": env.won, "steps": len(history), "actions": [a for _o, a in history],
              "depth": task.depth, "memory_sources": block["sources"], "filler_lines": block["filler"],
              "block_tokens": block["tokens"], "target_tokens": block["target_tokens"],
              "block_sha256": hashlib.sha256(block["text"].encode()).hexdigest(),
              "refused": sum(v != "ok" for v in verdicts),
              "cut_off": sum(a["finish"] == "length" for a in answers),
              "untagged_not_cut_off": sum(a["finish"] != "length" and not STRICT_TAG.search(a["text"]) for a in answers),
              "prompt_tokens": sum(a["prompt_tokens"] for a in answers),
              "answer_tokens": sum(a["answer_tokens"] for a in answers),
              "attempt": attempt, "empty_repeats": empties, "seconds": round(time.time() - t0, 1)}
    return record, answers


# --- files of a chunk ------------------------------------------------------------------------------------------------
def read_rows(folder: Path, name: str, repair: bool = False) -> list:
    """The complete lines of a file. With `repair`, a last line torn by a crash is cut off."""
    path = folder / f"{name}.jsonl"
    if not path.exists():
        return []
    raw = path.read_bytes()
    good = raw[: raw.rfind(b"\n") + 1]
    if good != raw and repair:
        with open(path, "r+b") as f:
            f.truncate(len(good))
    return [json.loads(x) for x in good.decode("utf-8").split("\n")[:-1]]


def read_records(folder: Path, repair: bool = False) -> dict:
    rows = read_rows(folder, "records", repair)
    out = {(r["cond"], r["target"], r["repeat"]): r for r in rows}
    if len(out) != len(rows):
        raise SystemExit(f"{folder}/records.jsonl holds an episode twice")
    return out


def repair_answers(path: Path, records: dict) -> None:
    """Cut off a last entry of answers.jsonl.gz torn by a crash. Every entry is a gzip member of its own. Damage in the
    middle stops the run and changes nothing. Says which finished episodes have no stored answers."""
    raw, good, kept = path.read_bytes() if path.exists() else b"", 0, set()
    while good < len(raw):
        member = zlib.decompressobj(wbits=31)
        try:
            row = member.decompress(raw[good:])
        except zlib.error as e:
            raise SystemExit(f"{path} is damaged at byte {good} ({e}). Nothing was changed. Ask in the issue") from None
        if not member.eof:
            break
        row = json.loads(row)
        kept.add((*row["key"], row["attempt"]))
        good = len(raw) - len(member.unused_data)
    if good < len(raw):
        print(f"cutting {len(raw) - good} bytes of an unfinished entry from {path.name}", file=sys.stderr, flush=True)
        with open(path, "r+b") as f:
            f.truncate(good)
    if lost := [k for k, r in records.items() if (*k, r["attempt"]) not in kept]:
        print(f"note: no stored answers for {len(lost)} finished episodes, the first is {lost[0]}. The results are "
              "complete. Please mention it when you hand the chunk in", file=sys.stderr, flush=True)


def append(path: Path, row: dict) -> None:
    line = (json.dumps(row) + "\n").encode()
    with open(path, "ab") as f:
        f.write(gzip.compress(line) if path.suffix == ".gz" else line)
        f.flush()
        os.fsync(f.fileno())


def lock(folder: Path):
    """One runner per folder. The operating system releases the lock when the process ends, also after a crash."""
    f = open(folder / "run.lock", "a+")
    try:
        if os.name == "nt":
            import msvcrt
            f.seek(0)
            msvcrt.locking(f.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(f, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError:
        f.close()
        raise SystemExit(f"another runner is working in {folder}")
    return f


def utc() -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())


# --- settings --------------------------------------------------------------------------------------------------------
FLAGS = ("model", "revision", "quantization", "dtype", "default-chat-template-kwargs", "max-model-len")


def flag_values(command: str, name: str) -> list:
    """Every value that the server command gives for a flag, read like the shell does: without comments and quotes.
    vLLM also takes _ for -."""
    try:
        words = shlex.split(re.sub(r"\\\r?\n", " ", command), comments=True)
    except ValueError as e:
        raise SystemExit(f"cannot read the server command: {e}") from None
    out = []
    for i, word in enumerate(words):
        flag, has_value, value = word.partition("=")
        if flag.replace("_", "-") == f"--{name}" or (name == "quantization" and flag == "-q"):
            out.append(value if has_value else words[i + 1] if i + 1 < len(words) else "")
    return out


def server_flags(command: str) -> dict:
    """What the command that started vLLM says about the weights. The server itself does not report these."""
    def flag(name):
        return next(iter(flag_values(command, name)), None)
    thinking = set(re.findall(r'"enable_thinking"\s*:\s*(\w+)', " ".join(flag_values(command, "default-chat-template-kwargs"))))
    return {"revision": flag("revision"), "precision": flag("quantization") or flag("dtype"),
            "thinking": "off" if thinking == {"false"} else None}


@functools.lru_cache(maxsize=None)
def files_sha256() -> tuple:
    """Digests with Unix line ends, so that a Windows checkout gives the same ones."""
    return tuple((f.name if f.parent == HERE else f"experience_memory/{f.name}",
                  hashlib.sha256(f.read_bytes().replace(b"\r\n", b"\n")).hexdigest()) for f in FILES)


def settings(chunk: int, model: str, info: dict, command: str) -> dict:
    return {"program": PROGRAM, "chunk": chunk, "model": model, **server_flags(command), **SAMPLING,
            "max_steps": MAX_STEPS, "k": K, "world_sha256": T.WORLD_SHA256, "files_sha256": dict(files_sha256()),
            "vllm": info["vllm"], "max_model_len": info["max_model_len"], "server_command": command}


def deviations(cfg: dict) -> list:
    """Settings of a run.json that are not those of the plan."""
    want = {**SAMPLING, "program": PROGRAM, "max_steps": MAX_STEPS, "k": K, "world_sha256": T.WORLD_SHA256,
            **MODELS.get(cfg["model"], {})}
    out = [f"{k} is {cfg.get(k)}, not {v}" for k, v in want.items() if cfg.get(k) != v]
    out += [f"{name} is another version" for name, sha in files_sha256() if cfg["files_sha256"].get(name) != sha]
    out += [f"the server command gives --{f} more than once" for f in FLAGS
            if len(flag_values(cfg.get("server_command", ""), f)) > 1]
    if (cfg.get("max_model_len") or 0) < MIN_CONTEXT:
        out.append(f"max_model_len is {cfg.get('max_model_len')}, less than {MIN_CONTEXT}")
    out += [f"{k} is not what the stored server command says" for k, v in
            server_flags(cfg.get("server_command", "")).items() if cfg.get(k) != v]
    if cfg["model"] in TUNE_FIRST and cfg["chunk"] and not good_tune(cfg.get("tune_result") or ""):
        out.append("this model needs --tune-result: the folder of a good `tune` run, or the link to its posted result")
    return out + ([] if cfg.get("revision") else ["the server command names no --revision"])


def good_tune(text: str) -> bool:
    """A link with a host, or a share of solved games inside the band."""
    if m := re.fullmatch(r"(\d+) of (\d+) tuning games solved", text):
        games = N_TUNING * TUNING_REPEATS
        return int(m[2]) == games and BAND[0] <= int(m[1]) / games <= BAND[1]
    url = urllib.parse.urlsplit(text)
    return url.scheme == "https" and "." in (url.hostname or "") and len(url.path) > 1


def tune_result(study: Study, model: str, where: str) -> str:
    """What run.json says about the tuning run. A folder is replayed and its share is checked, a link is only noted."""
    if where.startswith("https://"):
        return where
    if not (Path(where) / "run.json").exists():
        raise SystemExit(f"--tune-result {where} is neither the folder of a `tune` run nor a https:// link")
    cfg, records, bad = check(study, Path(where))
    if cfg["model"] != model or cfg["chunk"] != 0 or bad:
        raise SystemExit(f"{where} is not a complete `tune` run of {model}: " + "; ".join(bad[:5]))
    won = sum(r["solved"] for r in records.values())
    if not BAND[0] <= won / len(records) <= BAND[1]:
        raise SystemExit(f"{won} of {len(records)} tuning games solved, outside {BAND[0]}-{BAND[1]}: start no chunk")
    return f"{won} of {len(records)} tuning games solved"


# --- run -------------------------------------------------------------------------------------------------------------
def wait_for_server(server: Server, cfg: dict, minutes: int = 30) -> str | None:
    """After a failure: wait until the server answers and check that it is still the same. Returns why the run cannot go
    on, or None."""
    end = time.time() + 60 * minutes
    while time.time() < end:
        info = server.info()
        try:
            if info:
                changed = [f"{k} {info[k]} instead of {cfg[k]}" for k in ("vllm", "max_model_len") if info[k] != cfg[k]]
                return server.problem(info) or ("the server came back with " + ", ".join(changed) if changed else None)
        except OSError:
            pass
        print("the server does not answer, waiting", file=sys.stderr, flush=True)
        time.sleep(10)
    return "the server is down"


def gpu() -> str | None:
    import subprocess
    try:
        return subprocess.run(["nvidia-smi", "--query-gpu=name,memory.total,driver_version", "--format=csv,noheader"],
                              capture_output=True, text=True, timeout=20).stdout.strip() or None
    except Exception:  # noqa: BLE001  no nvidia-smi
        return None


def cmd_run(a) -> int:
    chunk = 0 if a.command == "tune" else a.chunk
    study, server, out = Study(T.load_world(a.recipes)), Server(a.server, a.model), Path(a.out)
    info = server.info()
    if info is None:
        raise SystemExit(f"no vLLM server at {a.server} (see --server)")
    if problem := server.problem(info):
        raise SystemExit(problem)
    cfg = settings(chunk, a.model, info, Path(a.server_command).read_text(encoding="utf-8"))
    if chunk and a.tune_result:
        cfg["tune_result"] = tune_result(study, a.model, a.tune_result)
    if bad := deviations(cfg):
        raise SystemExit("not the settings of the plan: " + "; ".join(bad))
    if a.model not in MODELS:
        print(f"note: {a.model} is not one of the two registered models. Its chunks are a separate set.")
    out.mkdir(parents=True, exist_ok=True)
    held = lock(out)
    try:
        return run_chunk(a, chunk, study, server, cfg, out)
    finally:
        held.close()


def run_chunk(a, chunk: int, study: Study, server: Server, cfg: dict, out: Path) -> int:
    path = out / "run.json"
    if path.exists():
        old = json.loads(path.read_text(encoding="utf-8"))
        if diff := [k for k in cfg if cfg[k] != old.get(k) and k not in ("server_command", "tune_result")]:
            raise SystemExit(f"{out} was started with other settings: {diff}")
    elif (out / "records.jsonl").exists():
        raise SystemExit(f"{out} holds records but no run.json. Put run.json back, or start in a new folder")
    else:
        path.write_text(json.dumps(cfg, indent=1), encoding="utf-8", newline="\n")
    jobs, records = study.jobs(chunk), read_records(out, repair=True)
    if set(records) - set(jobs):
        raise SystemExit(f"{out}/records.jsonl holds episodes of another chunk")
    starts = collections.Counter(tuple(x["key"]) for x in read_rows(out, "starts", repair=True))
    errors = read_rows(out, "errors", repair=True)
    failed = collections.Counter(tuple(x["key"]) for x in errors if x["kind"] == "failed")
    empties = collections.Counter(tuple(x["key"]) for x in errors if x["error"].startswith("EmptyAnswer"))
    read_rows(out, "sessions", repair=True)
    repair_answers(out / "answers.jsonl.gz", records)
    print(f"{len(records)} of {len(jobs)} episodes done", flush=True)
    print("building the memory blocks", flush=True)           # a block that cannot get its length stops the run here
    for c, cond, target in ([(c, "syntax_hint", t) for c in range(1, PARTS + 1) for t in study.measured(c)]
                            if chunk == 0 else [(chunk, cond, t) for cond, t, _ in jobs]):
        study.block(c, cond, target, server.count)
    append(out / "sessions.jsonl", {"start": utc(), "parallel": a.parallel, "gpu": gpu(),
                                    "server_command": cfg["server_command"]})
    t0, n0, stop, why, running = time.time(), len(records), threading.Event(), None, {}
    pool = ThreadPoolExecutor(a.parallel)
    try:
        while True:
            busy = set(running.values())
            todo = [] if why else [k for k in jobs if k not in records and k not in busy and failed[k] < MAX_TRIES]
            for key in todo[: a.parallel - len(running)]:
                starts[key] += 1
                append(out / "starts.jsonl", {"key": key, "time": utc()})
                running[pool.submit(play, study, server, chunk, key, empties[key], starts[key], stop)] = key
            if not running:
                break
            broken = False
            for f in wait(running, return_when=FIRST_COMPLETED).done:
                key = running.pop(f)
                try:
                    record, answers = f.result()
                except Exception as e:  # noqa: BLE001  played again, never counted
                    kind = "failed" if server.info() else "server_down"
                    append(out / "errors.jsonl", {"key": key, "kind": kind, "error": repr(e)[:300], "time": utc()})
                    print("this episode will be played again:", repr(e)[:200], file=sys.stderr, flush=True)
                    failed[key] += kind == "failed"
                    empties[key] += isinstance(e, EmptyAnswer)
                    broken = True
                    continue
                append(out / "answers.jsonl.gz", {"key": key, "attempt": record["attempt"], "answers": answers})
                append(out / "records.jsonl", record)
                records[key] = record
                if len(records) % 20 == 0:
                    rate = (len(records) - n0) / (time.time() - t0) * 3600
                    print(f"{len(records)}/{len(jobs)} episodes, {rate:.0f} per hour", flush=True)
            if broken and not why:
                why = wait_for_server(server, cfg)
    except KeyboardInterrupt:
        why = "stopped by you"
        print("stopping after the current answers", file=sys.stderr, flush=True)
    finally:
        stop.set()
        pool.shutdown(wait=True, cancel_futures=True)
        append(out / "sessions.jsonl", {"end": utc(), "hours": round((time.time() - t0) / 3600, 2),
                                        "episodes": len(records) - n0})
    if len(records) < len(jobs):
        print(f"stopped at {len(records)} of {len(jobs)} episodes. " +
              (f"{why}. The same command continues the run." if why else
               f"The missing ones failed {MAX_TRIES} times. Hand the chunk in as it is and write in the issue."))
        return 3
    if chunk == 0:
        return print_tuning(records)
    print(f"chunk {chunk} is complete. Now run check and summary.")
    return 0


def print_tuning(records: dict) -> int:
    p = sum(r["solved"] for r in records.values()) / len(records)
    ok = BAND[0] <= p <= BAND[1]
    print(f"Without help this model solves {p:.2f} of the tuning games. " +
          ("Go on with a chunk." if ok else f"That is outside {BAND[0]}-{BAND[1]}: these games are too "
           f"{'easy' if p > BAND[1] else 'hard'} for it. Do not start a chunk with this model. Post the number."))
    return 0 if ok else 4


# --- results ---------------------------------------------------------------------------------------------------------
def spelling(name: str) -> str:
    """Two names with the same key differ only in underscores, `minecraft:` or a plural s."""
    return re.sub(r"s\b", "", name.lower().replace("minecraft:", "").replace("_", " ")).strip()


def causes(world: T.World, r: dict) -> collections.Counter:
    """How often each kind of useless step happened in a game."""
    env, out = T.Env(world, T.make_task(world, r["target"])), collections.Counter()
    known = {spelling(i) for i in world.depth}
    for action in r["actions"]:
        _obs, verdict = env.step(action)
        low = " ".join(action.lower().split())
        if verdict == "ok":
            out["looked at the inventory"] += low == "inventory"
        elif action == "None":
            out["no command in the answer"] += 1
        elif low.startswith("get") and "," in low:
            out["several items in one get"] += 1
        elif verdict == "no_item":
            item = T._GET.match(low).group(2)
            out["tried to get an item that must be crafted" if item in world.recipes else
                "wrong spelling of a name" if spelling(item) in known else "an item that does not exist"] += 1
        elif verdict == "recipe":
            m = T._CRAFT.match(low)
            mine = {spelling(p.strip().partition(" ")[2]) for p in m.group(3).split(",")}
            same = [x for x in world.recipes.values() if spelling(x.output) == spelling(m.group(2))]
            right = any({spelling(i) for i, _n in x.ingredients} == mine for x in same)
            out["wrong spelling of a name" if right else "an invented or other recipe"] += 1
        else:
            out[{"amount": "right recipe, wrong amount", "missing": "right recipe, ingredients missing",
                 "form": "other command"}[verdict]] += 1
    return +out


def early_craft(world: T.World, r: dict) -> bool:
    """An accepted craft command within the first five steps."""
    env = T.Env(world, T.make_task(world, r["target"]))
    return any([env.step(a)[1] == "ok" and a.lower().startswith("craft") for a in r["actions"][:5]])


def per_step(rs: list, field: str) -> float:
    return sum(r[field] for r in rs) / max(1, sum(r["steps"] for r in rs))


def differ_by_more(a: list, b: list, field: str, per_100: int) -> bool:
    """Whether the shares per step differ by more than per_100 / 100. In whole numbers, so 3 is not above 3."""
    (x, n), (y, m) = ((sum(r[field] for r in rs), sum(r["steps"] for r in rs)) for rs in (a, b))
    return 100 * abs(x * m - y * n) > per_100 * n * m


def cut_offs(records: list) -> dict:
    """The share of answers that used up their 2,048 tokens, per condition, and the differences."""
    by = {c: [r for r in records if r["cond"] == c] for c in CONDS}
    share = {c: per_step(rs, "cut_off") for c, rs in by.items() if rs}
    return {**share, **{f"{x} - {y}": share[x] - share[y] for x, y in PAIRS if x in share and y in share}}


def shows_needed_step(study: Study, r: dict) -> bool:
    """A shown run crafts an intermediate item that this game needs."""
    need = {i for i in study.world.parts_of(r["target"]) if i in study.world.recipes}
    made = {m.group(1) for u in r["memory_sources"] for s in study.entry(u.split("/")[1].replace("_", " ")).steps
            if (m := _OUTPUT.match(s.action))}
    return bool(need & made)


def describe(study: Study, records: list) -> dict:
    """What happened, per condition. Descriptive: the answer comes from decide()."""
    w, by = study.world, {c: [r for r in records if r["cond"] == c] for c in CONDS}
    helped = {(r["chunk"], r["target"]): shows_needed_step(study, r) for r in by["experience_memory"]}

    def solved(rs, keep=lambda r: True) -> str:
        rs = [r for r in rs if keep(r)]
        return f"{sum(r['solved'] for r in rs)}/{len(rs)}"
    out = {}
    for c, rs in by.items():
        if not rs:
            continue
        lost = [causes(w, r) for r in rs if not r["solved"]]
        out[c] = {
            "solved": solved(rs),
            "solved_by_crafting_stages": {d: solved(rs, lambda r: r["depth"] == d) for d in sorted({r["depth"] for r in rs})},
            "solved_if_target_comes_in_batches": solved(rs, lambda r: w.recipes[r["target"]].count > 1),
            "solved_if_target_comes_single": solved(rs, lambda r: w.recipes[r["target"]].count == 1),
            "solved_if_memory_shows_a_needed_step": solved(rs, lambda r: helped.get((r["chunk"], r["target"])) is True),
            "solved_if_memory_shows_none": solved(rs, lambda r: helped.get((r["chunk"], r["target"])) is False),
            "accepted_craft_in_first_five_steps": sum(early_craft(w, r) for r in rs),
            "lost_by_main_cause": dict(collections.Counter(max(sorted(x), key=x.get) if x else "only accepted steps"
                                                           for x in lost).most_common()),
            "commands_with_invented_items": sum(bool(INVENTED.search(a)) for r in rs for a in r["actions"]),
            "refused_per_step": per_step(rs, "refused"), "cut_off_per_step": per_step(rs, "cut_off"),
            "untagged_not_cut_off_per_step": per_step(rs, "untagged_not_cut_off"),
            "mean_steps": sum(r["steps"] for r in rs) / len(rs)}
    return out


def rounded(x):
    """For printing only. Every verdict is taken from the exact numbers."""
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rounded(v) for v in x]
    return round(x, 4) if isinstance(x, float) else x


def interval(diffs: list) -> dict:
    """Mean difference and 95% interval. `diffs` = [(group, difference)]. Games of one group (the same raw materials, so
    also the two plays of one game) count as dependent."""
    n, mean = len(diffs), sum(d for _g, d in diffs) / len(diffs)
    sums = collections.defaultdict(float)
    for g, d in diffs:
        sums[g] += d - mean
    df, z = len(sums) - 1, 1.959964
    t = z + (z ** 3 + z) / (4 * df)                      # the t quantile, good to three digits from 20 groups on
    half = t * math.sqrt((df + 1) / df * sum(s * s for s in sums.values())) / n
    return {"mean": mean, "ci95": [mean - half, mean + half], "games": n, "groups": df + 1,
            "won_only_by_first": sum(d > 0 for _g, d in diffs), "won_only_by_second": sum(d < 0 for _g, d in diffs)}


def reading(mean: float, lo: float, hi: float) -> tuple:
    """(answer, decision, the addition it recommends): the table of PLAN.md, for experience_memory - syntax_hint."""
    if hi < MARGIN:
        return ("the hint is enough: memory leads by less than 5 points" + (" and is even behind" if hi < 0 else ""),
                "build no memory for this environment, write the rule into the prompt", "syntax_hint")
    if lo > 0 and mean >= MARGIN:
        return "memory beats this hint", "keep the memory, test next which content helps", "experience_memory"
    if lo > 0:
        return ("memory adds something, its size is not settled",
                "the hint is the default, build no memory for this gain", "syntax_hint")
    return "not settled", "report the interval and change nothing, no extra chunks", None


CUT_NOTE = (". NOTE: the shares of cut-off answers differ by more than 0.03 per step between memory and hint. A part of the "
            "difference may come from the cut-offs. It must not be explained by content or by the form of commands")


def decide(study: Study, chunks: list) -> dict:
    """`chunks` = [(run.json, records, problems found by check)]. Without eight good chunks of one registered model there
    are numbers and no answer. Chunks of different models or versions of the files are not put together at all."""
    cfgs = [cfg for cfg, _r, _b in chunks]
    for field, what in (("model", "models"), ("files_sha256", "versions of the runner's files")):
        if any(c.get(field) != cfgs[0].get(field) for c in cfgs):
            raise SystemExit(f"these chunks were run with different {what}, so they are not put together")
    problems = [f"chunk {cfg['chunk']} failed the check ({len(bad)} problems)" for cfg, _r, bad in chunks if bad]
    if sorted(c["chunk"] for c in cfgs) != list(range(1, CHUNKS + 1)):
        problems.append(f"chunks {sorted(c['chunk'] for c in cfgs)}, needed 1-{CHUNKS} once each")
    if len({json.dumps({k: v for k, v in c.items() if k not in FREE}, sort_keys=True) for c in cfgs}) != 1:
        problems.append("the chunks were run with different settings")
    if any(c["model"] not in MODELS for c in cfgs):
        problems.append(f"not a registered model ({', '.join(MODELS)})")
    records = [r for _c, rs, _b in chunks for r in rs.values()]
    won = {(r["chunk"], r["target"], r["cond"]): r["solved"] for r in records}

    def diffs(x: str, y: str) -> list:
        return [(study.world.materials(t), won[c, t, x] - won[c, t, y])
                for c, t, cond in sorted(won) if cond == x and (c, t, y) in won]
    found = {f"{x} - {y}": diffs(x, y) for x, y in PAIRS}
    out = {"program": PROGRAM, "model": cfgs[0]["model"], "chunks": sorted(c["chunk"] for c in cfgs),
           "differences": {name: interval(d) for name, d in found.items() if len({g for g, _d in d}) > 1}}
    main, control, works = (out["differences"].get(" - ".join(p)) for p in (PRIMARY, CONTROL, MEMORY_WORKS))
    by = {c: [r for r in records if r["cond"] == c] for c in CONDS}
    if differ_by_more(by[PRIMARY[0]], by[PRIMARY[1]], "untagged_not_cut_off", FORMAT_GAP):
        problems.append(f"the two compared conditions differ in answer format by more than {FORMAT_GAP} per 100 steps")
    base = sum(r["solved"] for r in by["none"]) / max(1, len(by["none"]))
    if not BAND[0] <= base <= BAND[1]:
        problems.append(f"without help {base:.2f} of the games are solved, outside {BAND[0]}-{BAND[1]}")
    if works and works["ci95"][0] <= 0:
        problems.append("memory is not shown to beat the filler here, so there is no gain to explain")
    out["problems"] = problems
    out["cut_off_per_step"] = cut_offs(records)
    out["answer"] = "no registered answer"
    if main and control and not problems:
        out["answer"], out["decision"], chosen = reading(main["mean"], *main["ci95"])
        if chosen and out["differences"][f"{chosen} - none"]["ci95"][1] < 0:
            out["decision"] = f"{chosen} is not recommended: the agent solves fewer games with it than without help"
        if differ_by_more(by[PRIMARY[0]], by[PRIMARY[1]], "cut_off", CUT_GAP):
            out["answer"] += CUT_NOTE
        out["control"] = "the hint " + ("beats" if control["ci95"][0] > 0 else "is not shown to beat") + " the filler"
    out["description"] = describe(study, records)
    return out


# --- check (CPU) -----------------------------------------------------------------------------------------------------
def check(study: Study, folder: Path) -> tuple:
    """(run.json, records, problems). Replays every game and builds every memory block again. No GPU and no tokenizer:
    the recorded number of filler lines is used, and the token counts themselves are taken on trust."""
    cfg, records = json.loads((folder / "run.json").read_text(encoding="utf-8")), read_records(folder)
    jobs, starts = study.jobs(cfg["chunk"]), collections.Counter(tuple(x["key"]) for x in read_rows(folder, "starts"))
    bad = [f"run.json: {x}" for x in deviations(cfg)]
    if missing := set(jobs) - set(records):
        bad.append(f"{len(missing)} of {len(jobs)} episodes are missing")
    lengths = collections.defaultdict(set)
    for key, r in records.items():
        if key not in set(jobs):
            bad.append(f"{key} is not in chunk {cfg['chunk']}")
            continue
        cond, target, _repeat = key
        env, refused, n = T.Env(study.world, study.task(target)), 0, 0
        for action in r["actions"]:
            if env.won:
                break
            refused, n = refused + (env.step(action)[1] != "ok"), n + 1
        if (env.won, n, refused) != (r["solved"], r["steps"], r["refused"]) or n != len(r["actions"]):
            bad.append(f"{key}: the replay gives won={env.won} after {n} steps with {refused} refused")
        elif not env.won and n != MAX_STEPS:
            bad.append(f"{key}: a lost game ends after {MAX_STEPS} steps, not {n}")
        if not 1 <= r["steps"] <= MAX_STEPS:
            bad.append(f"{key}: {r['steps']} steps, allowed are 1 to {MAX_STEPS}")
        counts = [r["cut_off"], r["untagged_not_cut_off"]]
        if any(type(x) is not int or x < 0 for x in counts) or sum(counts) > r["steps"]:
            bad.append(f"{key}: {counts} answers without a command in {r['steps']} steps")
        if r["program"] != PROGRAM or r["chunk"] != cfg["chunk"] or r["depth"] != study.world.depth[target]:
            bad.append(f"{key}: the labels do not fit the chunk")
        if r["attempt"] != starts[key]:
            bad.append(f"{key}: start {r['attempt']} was recorded, but starts.jsonl has {starts[key]}")
        text, sources = "", []
        if cond == "experience_memory":
            shown = study.memory(cfg["chunk"], target)
            text, sources = shown.text, list(shown.item_ids)
        elif cond != "none":
            text = (placebo_text if cond == "placebo" else hint_text)(r["filler_lines"])
        if hashlib.sha256(text.encode()).hexdigest() != r["block_sha256"] or sources != r["memory_sources"]:
            bad.append(f"{key}: the shown block is not the one of the plan")
        if off_length(r["block_tokens"], r["target_tokens"]):
            bad.append(f"{key}: the block has {r['block_tokens']} tokens instead of {r['target_tokens']}")
        if cond != "none":
            lengths[target].add(r["target_tokens"])
    bad += [f"{t}: the blocks of one game were matched to different lengths" for t, v in lengths.items() if len(v) > 1]
    return cfg, records, bad


def cmd_check(a) -> int:
    study, total = Study(T.load_world(a.recipes)), 0
    for f in a.folders:
        _cfg, records, bad = check(study, Path(f))
        print(f"{f}: {len(records)} episodes, {len(bad)} problems", *bad[:20], sep="\n  ")
        total += len(bad)
    return 1 if total else 0


def cmd_summary(a) -> int:
    study, folder = Study(T.load_world(a.recipes)), Path(a.folders[0])
    records, errors = read_records(folder), read_rows(folder, "errors")
    out = {"episodes": len(records), "conditions": describe(study, list(records.values())),
           "cut_off_per_step": cut_offs(list(records.values())),
           "failed_starts": dict(collections.Counter(f"{x['key'][0]}: {x['kind']}" for x in errors)),
           "interrupted_starts": len(read_rows(folder, "starts")) - len(errors) - len(records),
           "lost_games": [{"cond": c, "target": t, "useless_steps": dict(causes(study.world, r).most_common())}
                          for (c, t, _), r in sorted(records.items()) if not r["solved"]]}
    (folder / "summary.json").write_text(json.dumps(rounded(out), indent=1), encoding="utf-8", newline="\n")
    print(json.dumps(rounded({**out, "lost_games": f"{len(out['lost_games'])} games, listed in summary.json"}), indent=1))
    return 0


def cmd_decide(a) -> int:
    study = Study(T.load_world(a.recipes))
    print(json.dumps(rounded(decide(study, [check(study, Path(f)) for f in a.folders])), indent=1))
    return 0


def cmd_show(a) -> int:
    study = Study(T.load_world(a.recipes))
    games = study.measured(a.chunk)
    target = a.target or games[len(games) // 2]
    if target not in games:
        raise SystemExit(f"{target!r} is not measured in chunk {a.chunk}")
    for cond in CONDS:              # four characters count as one token here. A run asks the model's own tokenizer
        block = study.block(a.chunk, cond, target, lambda text: len(text) // 4)
        print(f"{'=' * 30} {cond} {'=' * 30}",
              prompt(study.task(target), [], study.task(target).observation, block["text"]), sep="\n")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    sub = p.add_subparsers(dest="command", required=True)
    for name, f in (("show", cmd_show), ("tune", cmd_run), ("run", cmd_run), ("check", cmd_check),
                    ("summary", cmd_summary), ("decide", cmd_decide)):
        s = sub.add_parser(name)
        s.set_defaults(f=f)
        s.add_argument("--recipes", required=True, help="the data/minecraft folder that holds recipes/ and tags/")
        if name in ("show", "run"):
            s.add_argument("--chunk", type=int, required=True, choices=range(1, CHUNKS + 1))
        if name == "show":
            s.add_argument("--target", help="a game of the chunk, for example 'oak stairs'")
        if name in ("tune", "run"):
            s.add_argument("--out", required=True)
            s.add_argument("--server-command", required=True, help="the file with the command that started vLLM")
            s.add_argument("--server", default="http://127.0.0.1:8001")
            s.add_argument("--model", default="Qwen/Qwen3.5-9B")
            s.add_argument("--parallel", type=int, default=24)
        if name == "run":
            s.add_argument("--tune-result", help="needed for Qwen3.5-9B: the folder of the `tune` run, or a https:// link "
                           "to its posted result")
        if name in ("check", "summary", "decide"):
            s.add_argument("folders", nargs=1 if name == "summary" else "+")
    a = p.parse_args(argv)
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
