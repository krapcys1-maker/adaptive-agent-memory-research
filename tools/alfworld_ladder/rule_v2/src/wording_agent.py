"""Runner for the goal-wording test: ../WORDING_PLAN.md.

ALFWorld writes one and the same task in two ways: "clean some mug and put it in cabinet" (the action is named) and
"put a clean mug in cabinet" (the action has to be inferred). This runner plays every such game in BOTH wordings. Only
the goal line changes: the room, the win condition and the shown memory text stay the same.

It is `confirm_agent.py` (unchanged: same prompt, samplers, settings) on the 137 of its 285 games that need cleaning,
heating or cooling. Arms: `none`, `placebo`, `type_rule` (the padded card of RULE-V2, as in the valid_unseen run) and
`retrieved_task`. A unit is `gw<repeat><wording>~<game>`; the wording is `n` (named action) or `a` (adjective).

What is stricter here than in `confirm_agent.py`:

- `equiv` plays recorded actions of all 137 games in the raw game and in both wordings, before the first episode and
  without a model, and compares everything the agent would see. `card` and `run` refuse to start without its result;
- a fault of the changed goal line, the shown memory or the prompt is an INSTRUMENT error, not a failed try: the run
  stops, cannot be resumed, and the analysis gives no report;
- `replay` also rebuilds every prompt of the episode, and records when the object was taken, treated and put down.

    python wording_agent.py archive --records <confirm-v1 records of Qwen3-4B> --out archive.jsonl
    python wording_agent.py equiv --records archive.jsonl --data-root ... --tokenizer <model folder>/tokenizer.json \\
        --out equiv.json
    python wording_agent.py batch --out batch.jsonl
    python wording_agent.py card|run|status|replay ...                     # as in confirm_agent.py

Exit codes of `run`: those of relevance_agent.py, and 8 after an instrument error.
"""
from __future__ import annotations

import argparse
import collections
import functools
import hashlib
import http.client
import importlib.metadata
import importlib.util
import json
import os
import platform
import random
import re
import sys
import time
import urllib.error
from multiprocessing import get_context

HERE = os.path.dirname(os.path.abspath(__file__))
_spec = importlib.util.spec_from_file_location("wording_confirm_agent", os.path.join(HERE, "confirm_agent.py"))
C = importlib.util.module_from_spec(_spec)
_old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
_spec.loader.exec_module(C)
sys.dont_write_bytecode = _old
V, R, A = C.V, C.R, C.A

PROGRAM = "goal-wording-v1"
ARMS = ("none", "placebo", "type_rule", "retrieved_task")
WORDINGS = {"n": "named action", "a": "adjective"}
REPEATS, TEST, TEST_GAMES = 3, 9, 2                    # repeat 9: the technical test, thrown away, refused by the analysis
CONFIRM_SHA256 = "622e1182a43c80215861d99628abfa9714c55a6f8c5911cd28894d1319abd372"
MODELS, GAMES_SHA256 = C.MODELS, C.GAMES_SHA256
PROMPT_SETTINGS = {"history_length": 50, "k": 2, "obs_chars_in_memory": 240, "format_reminder": True}
FIXED = {**C.FIXED, "history_length": PROMPT_SETTINGS["history_length"]}
_SERVER = ["--host", "127.0.0.1", "--port", "8000", "--max-model-len", "16384"]
# how the server of the earlier run was started: one copy of the model on each of two RTX 3090
GPU, CARDS = "RTX 3090", 2
PARALLEL = {"Qwen/Qwen3-4B-Instruct-2507-FP8": 40, "Qwen/Qwen3.5-9B": 32}         # episodes at once
_ARGS = {"Qwen/Qwen3-4B-Instruct-2507-FP8": ("0.90", "64", []),
         "Qwen/Qwen3.5-9B": ("0.92", "32", ["--language-model-only", "--default-chat-template-kwargs",
                                            '{"enable_thinking": false}'])}


def server_args(model: str) -> list:
    memory, seqs, more = _ARGS[model]
    return ["--served-model-name", model, *_SERVER, "--gpu-memory-utilization", memory, "--data-parallel-size",
            str(CARDS), "--max-num-seqs", seqs, "--seed", "0", *more]


def check_server(server: dict, model: str) -> None:
    """The cards (one `nvidia-smi` line each) and the start of the server, as LADDER_SERVER_INFO gives them."""
    lines = server["gpu"].strip().splitlines()
    if len(lines) != CARDS or any(GPU not in x for x in lines):
        raise ValueError(f"the plan needs {CARDS} cards of the kind {GPU}, this machine has {lines}")
    if server["args"] != server_args(model):
        raise ValueError(f"the server must be started with {server_args(model)}, it has {server['args']}")


INFO_MAX_AGE_S = 3600                     # LADDER_SERVER_INFO has to be written again before every start
# 274 episodes of confirm-v1 with Qwen3-4B: the 137 games, repeat 1, without memory and with walkthroughs
ARCHIVE_SHA256, ARCHIVE_ARMS = "03fee67bb167831619bfd81ac9d49a607f7312fbf370e251b9abf8c6c985c6c2", ("none", "retrieved_task")
FROZEN_FILES = ("WORDING_PLAN.md", "src/wording_analysis.py", "src/confirm_analysis.py",
                "../../alfworld_cpu/failure_tags.py")                         # their digests: in the card
MAX_LENGTH_DIFF = 0.03                    # filler and card against the walkthroughs; below 0.01 in the earlier run
TASK_LINE = "Your task is to: "
VERB_TO_ADJECTIVE = {"clean": "clean", "heat": "hot", "cool": "cool"}
ADJECTIVE_TO_VERB = {v: k for k, v in VERB_TO_ADJECTIVE.items()}
_NAMED = re.compile(r"(clean|heat|cool) some ([a-z]+) and put it in ([a-z]+)")
_ADJECTIVE = re.compile(r"put a (clean|hot|cool) ([a-z]+) in ([a-z]+)")


def parse_goal(goal: str):
    """(wording, verb, object, destination) of a goal in one of the two wordings, else None."""
    m = _NAMED.fullmatch(goal)
    if m:
        return "n", m[1], m[2], m[3]
    m = _ADJECTIVE.fullmatch(goal)
    return ("a", ADJECTIVE_TO_VERB[m[1]], m[2], m[3]) if m else None


def goal_in(goal: str, wording: str) -> str:
    """The same goal in the asked wording."""
    p = parse_goal(goal)
    if p is None or wording not in WORDINGS:
        raise ValueError(f"no such wording: {goal!r} {wording!r}")
    _, verb, obj, dest = p
    return (f"{verb} some {obj} and put it in {dest}" if wording == "n" else
            f"put a {VERB_TO_ADJECTIVE[verb]} {obj} in {dest}")


_GAMES: dict = {}
_BANK_GOALS: dict = {}


def games() -> dict:
    """task -> entry of the frozen list, for the games with one of the two wordings."""
    if not _GAMES:
        _GAMES.update({g["task"]: g for g in C.games() if parse_goal(g["goal"])})
        if any(("_then_place_" in g["task"]) != (g["task"] in _GAMES) for g in C.games()):
            raise ValueError("the wordings do not cover exactly the clean, heat and cool games")
    return _GAMES


def goals_of_examples(task: str) -> list:
    """The goal lines inside the two shown walkthroughs."""
    if not _BANK_GOALS:
        for x in open(R.V6_BANK, encoding="utf-8"):
            if x.strip():
                b = json.loads(x)
                _BANK_GOALS[b["task"]] = A.goal_of(b["initial_observation"])
    row = V.load_table()[task, "retrieved_task"]
    return [_BANK_GOALS[row[k]] for k in ("source_1", "source_2")]


def wording_of_examples(task: str) -> str:
    """The wording of these goal lines: nn, aa, an, or other (another kind of goal)."""
    found = [parse_goal(g) for g in goals_of_examples(task)]
    return "".join(sorted(p[0] for p in found)) if all(found) else "other"


def same_goal_shown(task: str) -> str:
    """In which wording of the game a shown walkthrough states the very same sentence as the goal:
    "", "n", "a" or "na"."""
    own, shown = games()[task]["goal"], goals_of_examples(task)
    return "".join(w for w in WORDINGS if goal_in(own, w) in shown)


def units() -> list:
    return list(games())


def split(unit: str) -> tuple:
    m = re.fullmatch(r"gw([1239])([na])~(.+)", unit)
    if not m:
        raise ValueError(f"not a unit of this run: {unit}")
    return int(m[1]), m[2], m[3]


# --- what the memory text must be ---------------------------------------------------------------------------------------
class InstrumentError(RuntimeError):
    """The changed goal line, the shown memory or the prompt is not what the plan says. Never a failed try: the run
    stops (see `run_jobs`), and the analysis gives no report."""


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def load_instrument(data_root: str = "unused") -> None:
    """The bank, the card texts and the prompt settings, as a worker of `run` has them."""
    R.init_worker(data_root, None, FIXED["prompt"], FIXED["t_star"], FIXED["max_steps"])


def _filler(n: int) -> list:
    """`n` filler lines in the two halves of `placebo_items` and `padded_items` of the V6 runner."""
    lines = A._filler_lines()
    out = [lines[i % len(lines)] for i in range(n)]
    half = (len(out) + 1) // 2
    return ["\n".join(out[:half]), "\n".join(out[half:])]


@functools.lru_cache(maxsize=None)
def _filled(card: str | None) -> dict:
    """digest -> text of every block of filler alone (card None) or of filler followed by this card. How many lines a
    block has depends on the model's tokenizer; that there is nothing else in it does not."""
    out = {}
    for n in range(1 if card is None else 0, 400):
        items = _filler(n) if card is None else [x for x in _filler(n) if x] + [card]
        text = R.suffix(A.wrap(items), FIXED["prompt"])
        out[sha(text)] = text
    return out


def planned_text(task: str, arm: str) -> tuple:
    """(sources, {digest: text}): what `arm` may show for this game, rebuilt from the bank, the table of pairs, the
    card and the filler, without the code that chose it during the run."""
    if arm == "none":
        text = R.suffix(None, FIXED["prompt"])
        return [], {sha(text): text}
    if arm == "retrieved_task":
        row = V.load_table()[task, arm]
        sources, by_task = [row["source_1"], row["source_2"]], {b["task"]: b for b in A.BANK}
        text = R.suffix(A.wrap([A.render(by_task[x]) for x in sources]), FIXED["prompt"])
        return sources, {sha(text): text}
    return [], _filled(None if arm == "placebo" else R.STATE["rules"][A.ttype_of(task)]["text"])


# --- the changed goal line --------------------------------------------------------------------------------------------
class Reworded:
    """An ALFWorld game whose first observation states the goal in the asked wording. Both wordings pass through here,
    so the game's own wording is written by the same code. The goal may stand in that line and nowhere else, unless
    the agent itself wrote the sentence."""

    def __init__(self, env, own: str, shown: str):
        self.env, self.own, self.shown, self.said = env, own, shown, []

    def _clean(self, text: str, where: str) -> None:
        for g in {self.own, self.shown}:
            if g in text and not any(g in a for a in self.said):
                raise InstrumentError(f"the goal stands in {where}: {g!r}")
        if TASK_LINE in text:
            raise InstrumentError(f"the game repeated its goal line in {where}")

    def reset(self):
        self.said = []
        obs, info = self.env.reset()
        if A.goal_of(obs) != self.own or obs.count(TASK_LINE) != 1 or obs.count(self.own) != 1:
            raise InstrumentError(f"the goal line is not the one of the frozen list: {A.goal_of(obs)!r}")
        rest = obs.replace(TASK_LINE + self.own, "")
        obs = obs.replace(TASK_LINE + self.own, TASK_LINE + self.shown)
        if A.goal_of(obs) != self.shown:
            raise InstrumentError("the goal line was not replaced")
        self._clean(rest, "the first observation")
        self._clean("\n".join(info["admissible_commands"]), "the list of actions")
        return obs, info

    def step(self, action):
        self.said.append(action)
        obs, reward, done, info = self.env.step(action)
        self._clean(obs, "an observation")
        self._clean("\n".join(info["admissible_commands"]), "the list of actions")
        return obs, reward, done, info

    def close(self):
        self.env.close()


_NOW: dict = {}
_SELECT, _EPISODE, _CHAT = R.select, V.episode, A.chat
# the token counter asks the server; a missing file is not among these
_SERVER_FAULTS = (urllib.error.URLError, http.client.HTTPException, ConnectionError, TimeoutError, A.ServerError)
_PLANNED: dict = {}                       # game -> arm -> digest of the memory text that `equiv` built (check_equiv)


def instrument_part(f):
    """Whatever goes wrong while the goal, the memory or the prompt is built or checked is an instrument error."""
    @functools.wraps(f)
    def g(*args):
        try:
            return f(*args)
        except InstrumentError:
            raise
        except Exception as e:
            raise InstrumentError(f"{f.__name__}: {e!r}") from e
    return g


@instrument_part
def _checked(task: str, arm: str, sel: dict) -> dict:
    sources, texts = planned_text(task, arm)
    digest = sha(sel["suffix"])
    if sel["sources"] != sources or digest not in texts or (_PLANNED and _PLANNED[task][arm] != digest):
        raise InstrumentError(f"{arm} shows another text than planned")
    sel["metrics"]["suffix_sha256"] = digest
    return sel


def select(task: str, goal: str, arm: str, seed: int, mode: str) -> dict:
    """The memory is always chosen with the game's own goal line, so both wordings see the same text. (With the shown
    line, "heat" and "hot" would pick other walkthroughs.)"""
    if task != _NOW["task"] or goal != _NOW["shown"]:
        raise InstrumentError(f"the agent was given another goal: {goal!r}")
    try:
        sel = _SELECT(task, _NOW["own"], arm, seed, mode)
    except _SERVER_FAULTS:
        raise
    except Exception as e:
        raise InstrumentError(f"no memory text for {arm}: {e!r}") from e
    _NOW["suffix"] = _checked(task, arm, sel)["suffix"]
    return sel


def check_prompt(prompt: str, shown: str, other: str, suffix: str, said: list) -> int:
    """How often the shown goal stands in the step prompt before the memory text; the other wording must not."""
    if not prompt.endswith(suffix):
        raise InstrumentError("the prompt does not end with the memory text")
    head = prompt[: len(prompt) - len(suffix)]
    if TASK_LINE + shown not in head:
        raise InstrumentError("the prompt does not state the shown goal")
    if other in head and not any(other in a for a in said):
        raise InstrumentError("the prompt states the goal in the other wording")
    return head.count(TASK_LINE + shown)


@instrument_part
def _note_prompt(prompt: str) -> None:
    _NOW["mentions"] = check_prompt(prompt, _NOW["shown"], _NOW["other"], _NOW["suffix"], _NOW["env"].said)
    _NOW["prompts"].update(sha(prompt).encode())


def chat(prompt: str, seed: int) -> tuple:
    _note_prompt(prompt)
    return _CHAT(prompt, seed)


def _play(job: dict) -> dict:
    import textworld.gym
    _, wording, task = split(job["unit"])
    own = games()[task]["goal"]
    _NOW.clear()
    _NOW.update(task=task, own=own, shown=goal_in(own, wording), other=goal_in(own, "a" if wording == "n" else "n"),
                prompts=hashlib.sha256(), mentions=0)
    make = textworld.gym.make

    def reworded(env_id):
        _NOW["env"] = Reworded(make(env_id), own, _NOW["shown"])
        return _NOW["env"]
    textworld.gym.make = reworded
    try:
        rec = _EPISODE(job)
    finally:
        textworld.gym.make = make
    if "error" not in rec:
        rec["metrics"].update(wording=wording, goal_shown=_NOW["shown"], goal_own=own,
                              goal_lines_in_last_prompt=_NOW["mentions"], prompts_sha256=_NOW["prompts"].hexdigest())
    elif rec["error"].startswith("InstrumentError("):
        rec["kind"] = "instrument"
    elif "HTTPError 400" in rec["error"]:                            # the server refused the prompt, e.g. too long
        rec["kind"] = "http_400"
    return rec


def episode(job: dict) -> dict:
    """A fault outside the game loop is always one of this code, so it counts as an instrument error too. (The earlier
    runner would play such a job again without end.)"""
    try:
        return _play(job)
    except Exception as e:  # noqa: BLE001
        return {**{k: job[k] for k in ("unit", "arm", "seed")}, "error": repr(e)[:300], "kind": "instrument"}


def mark_instrument_error(out: str, what: str) -> None:
    """Written at once and never removed by this code: `run`, `technical` and `report` refuse as long as it exists."""
    with open(out + ".INSTRUMENT", "a", encoding="utf-8") as f:
        f.write(what + "\n")
        f.flush()
        os.fsync(f.fileno())


def instrument_error(out: str) -> str | None:
    """The first instrument error of a run, from its marker or from its log."""
    if os.path.exists(out + ".INSTRUMENT"):
        return open(out + ".INSTRUMENT", encoding="utf-8").readline().strip() or "marked, without a reason"
    return next((e["error"] for e in V.read_jsonl(out + ".errors.jsonl") if e.get("kind") == "instrument"), None)


_RUN_JOBS = V.run_jobs


def run_jobs(submit, todo: list, out: str, parallel: int, *more) -> tuple:
    """The unchanged loop; the first instrument error writes <out>.STOP, so no new episode starts."""
    def watched(job, callback):
        def seen(r):
            if r.get("kind") == "instrument":
                mark_instrument_error(out, f"{r['unit']} {r['arm']}: {r['error']}")
                with open(out + ".STOP", "a", encoding="utf-8") as f:
                    f.write(f"instrument error in {r['unit']} {r['arm']}: {r['error']}\n")
            callback(r)
        submit(job, seen)
    return _RUN_JOBS(watched, todo, out, parallel, *more)


# --- jobs -------------------------------------------------------------------------------------------------------------
def jobs_for(tasks: list, arms: list = ARMS, repeats=range(1, REPEATS + 1)) -> list:
    """Repeat by repeat; in each, the games in a new random order and the eight cells of a game next to each other in
    random order, so a run that ends early still holds complete games in random order."""
    out = []
    for r in repeats:
        rng = random.Random(A._h(PROGRAM, "order", r))
        order = list(tasks)
        rng.shuffle(order)
        for t in order:
            cells = [(w, x) for w in WORDINGS for x in arms]
            rng.shuffle(cells)
            out += [{"unit": f"gw{r}{w}~{t}", "task": t, "arm": x, "seed": 0} for w, x in cells]
    return out


def test_jobs() -> list:
    """The technical test: the first games of the order as repeat 9, never part of the result."""
    return jobs_for(units(), repeats=(TEST,))[: TEST_GAMES * len(WORDINGS) * len(ARMS)]


def check_jobs(jobs: list) -> None:
    """Only the whole list of the plan or the whole technical test, in their order."""
    if jobs not in (jobs_for(units()), test_jobs()):
        raise ValueError("the batch is neither the whole list of the plan nor the technical test: write it again")


_CHECK, _CARD = V.check_instrument, V.make_card


def check_instrument() -> str:
    """The pins of confirm_agent.py and the digest of both runners together."""
    if R.sha256(os.path.join(HERE, "confirm_agent.py")) != CONFIRM_SHA256:
        raise ValueError("confirm_agent.py differs from its pinned sha256")
    return hashlib.sha256((_CHECK() + R.sha256(os.path.abspath(__file__))).encode()).hexdigest()[:12]


def environment() -> dict:
    """Which machine and which game code: the check of the games holds for these only."""
    def version(name):
        try:
            return importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            return None
    return {"host": platform.node(), "python": platform.python_version(),
            **{x: version(x) for x in ("alfworld", "textworld")}}


def frozen_files() -> dict:
    return {f: R.sha256(os.path.join(os.path.dirname(HERE), *f.split("/"))) for f in FROZEN_FILES}


def check_equiv(doc: dict, runner: str) -> dict:
    """The result of `equiv` that a run may rest on; what of it goes into the card."""
    want = {"program": PROGRAM, "runner": runner, "ok": True, "problems": [], "archive_sha256": ARCHIVE_SHA256,
            "games": len(games()), "episodes": len(games()) * len(ARCHIVE_ARMS), "environment": environment()}
    texts = doc.get("texts") or {}
    wrong = {k: doc.get(k) for k, v in want.items() if doc.get(k) != v}
    if wrong:
        raise ValueError(f"the check of the games (`equiv`) does not cover this run: {str(wrong)[:300]}")
    if set(texts) != set(games()) or any(set(x) != set(ARMS) for x in texts.values()):
        raise ValueError("`equiv` did not note the memory text of every game and condition")
    _PLANNED.update(texts)
    return {**want, "texts": texts, "tokenizer_sha256": doc["tokenizer_sha256"]}


def make_card(a, runner: str) -> dict:
    """The card of confirm_agent.py, and what else decides the prompts and the answers. `run` compares all of it."""
    path, model = os.environ.get("LADDER_SERVER_INFO"), A.CFG["model"]
    if not path or time.time() - os.path.getmtime(path) > INFO_MAX_AGE_S:
        raise ValueError("write LADDER_SERVER_INFO again from the live server before every start")
    now = {k: A.CFG[k] for k in PROMPT_SETTINGS}
    if now != PROMPT_SETTINGS:
        raise ValueError(f"the plan fixes {PROMPT_SETTINGS}, this run has {now}")
    if not os.environ.get("LADDER_EQUIV"):
        raise ValueError("LADDER_EQUIV must name the file that `equiv` wrote on this machine")
    card = _CARD(a, runner)
    check_server(card["server"], model)
    jobs = V.read_jsonl(a.batch)
    check_jobs(jobs)
    if a.parallel != PARALLEL[model] and jobs != test_jobs():
        raise ValueError(f"the plan fixes --parallel {PARALLEL[model]}")
    equiv = check_equiv(json.load(open(os.environ["LADDER_EQUIV"], encoding="utf-8")), runner)
    files = json.load(open(path, encoding="utf-8")).get("text_files") or {}      # from the folder the server loaded
    if files.get("tokenizer.json") != equiv["tokenizer_sha256"]:
        raise ValueError("the server uses another tokenizer than `equiv` did, or LADDER_SERVER_INFO does not name it")
    return {**card, "wording_agent_sha256": R.sha256(os.path.abspath(__file__)), "prompt_settings": now,
            "frozen_files": frozen_files(), "equiv": equiv, "text_files_sha256": files}


def check_card(a, runner: str) -> None:
    _CHECK_CARD(a, runner)
    card, now = json.load(open(a.card, encoding="utf-8")), make_card(a, runner)
    for k in ("parallel", "prompt_settings", "wording_agent_sha256", "frozen_files", "equiv", "text_files_sha256"):
        if card.get(k) != now[k]:
            raise ValueError(f"{k} differs from {a.card}: it has {card.get(k)}, now {now[k]}")


def cmd_run(a) -> int:
    def broken():
        bad = instrument_error(a.out)
        if bad:
            print(f"INSTRUMENT ERROR, the first: {bad}\n"
                  "This run is over. Repair the code, check it again with `equiv`, and start a new run.", flush=True)
        return bool(bad)
    if broken():
        return 8
    code = _RUN(a)
    return 8 if broken() else code


# --- replay without a model -------------------------------------------------------------------------------------------
def open_game(root: str, task: str, max_steps: int):
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    return textworld.gym.make(textworld.gym.register_game(
        os.path.join(root, *task.split("/"), "game.tw-pddl"), textworld.EnvInfos(won=True, admissible_commands=True),
        max_episode_steps=max_steps, wrappers=[AlfredDemangler(), AlfredInfos]))


def first_view(obs: str) -> str:
    """The first observation as `rule_agent.episode` puts it into the prompt."""
    tail = obs.split("\n\n", 1)[-1]
    return tail if "Your task is to" in tail else obs


# "after its action": the game had reported the action for this very object earlier. Whether the object is still in that
# state, or was from the start, the text does not tell.
STAGES = ("took_object", "action_offered", "action_tried", "action_done", "put_down_without_seen_action",
          "put_down_after_seen_action")
KINDS = ("take", "action", "put")


def seen(task: str, obs: str) -> tuple | None:
    """What the game reports about an object of the goal's kind: (one of KINDS, its number), or None."""
    _, verb, obj, dest = parse_goal(games()[task]["goal"])
    o = " ".join(obs.lower().split())
    for kind, pattern in zip(KINDS, (rf"you pick up the {obj} (\d+)", rf"you {verb} the {obj} (\d+)",
                                     rf"you (?:move|put) the {obj} (\d+) (?:to|in|on|in/on) the {dest} \d+")):
        m = re.search(pattern, o)
        if m:
            return kind, m[1]
    return None


def asked(task: str, action: str) -> str | None:
    """Which of KINDS this action asks for, with an object and a place of the goal's kind; None for any other."""
    _, verb, obj, dest = parse_goal(games()[task]["goal"])
    for kind, pattern in zip(KINDS, (rf"take {obj} \d+ from .+", rf"{verb} {obj} \d+ with .+",
                                     rf"(?:move|put) {obj} \d+ (?:to|in|on|in/on) {dest} \d+")):
        if re.fullmatch(pattern, action.lower().strip()):
            return kind
    return None


def stages(task: str) -> tuple:
    """(steps, look): `look(step, action, offered, observation)` notes the first step at which each of STAGES was
    reached, read from the game's answers, not from the agent's words."""
    first, treated = dict.fromkeys(STAGES), set()

    def look(n, action, offered, obs):
        def note(k):
            first[k] = first[k] or n
        if any(asked(task, x) == "action" for x in offered):
            note("action_offered")
        if asked(task, action) == "action":
            note("action_tried")
        kind, number = seen(task, obs) or (None, None)
        if kind == "take":
            note("took_object")
        elif kind == "action":
            treated.add(number)
            note("action_done")
        elif kind == "put":
            note("put_down_after_seen_action" if number in treated else "put_down_without_seen_action")
    return first, look


def replay_one(job: tuple) -> dict:
    """Play the recorded actions again. `ok`: the same win, winning step and length, and the game was really over;
    `prompts_ok`: every prompt, rebuilt from the game and the planned memory text, is the one that was sent."""
    root, r = job
    m, (_, wording, task) = r["metrics"], split(r["unit"])
    own = games()[task]["goal"]
    shown = goal_in(own, wording)
    suffix = planned_text(task, r["arm"])[1].get(m["suffix_sha256"])
    env = Reworded(open_game(root, task, m["max_steps"]), own, shown)
    first, look = stages(task)
    won_step, done, n, hist, prompts = None, False, 0, [], hashlib.sha256()
    try:
        obs, info = env.reset()
        cur = first_view(obs)
        for act in r["actions"]:
            if done:
                break
            offered = info["admissible_commands"]
            prompts.update(sha(R.base_prompt(n, shown, hist, cur, offered, m["prompt"]) + (suffix or "")).encode())
            hist.append((cur, act))
            cur, _r, done, info = env.step(act)
            n += 1
            look(n, act, offered, cur)
            if info["won"] and won_step is None:
                won_step = n
    except InstrumentError as e:
        return {"unit": r["unit"], "arm": r["arm"], "ok": False, "prompts_ok": False, "problem": repr(e)[:300]}
    finally:
        env.close()
    ok = (n == m["steps"] == len(r["actions"]) and (done or n == m["max_steps"]) and won_step == m["won_step"]
          and m["won"] == (won_step is not None)
          and r["solved"] == (won_step is not None and won_step <= m["t_star"]))
    return {"unit": r["unit"], "arm": r["arm"], "ok": ok, "target_pickup_step": first["took_object"], "stages": first,
            "prompts_ok": suffix is not None and prompts.hexdigest() == m["prompts_sha256"]}


def replay_all(a) -> int:
    """The replay of relevance_agent.py with one episode at a time per worker: a game leaves 35 MB behind, and there
    each worker takes four at once before it is replaced."""
    with get_context("fork").Pool(a.workers, maxtasksperchild=V.EPISODES_PER_WORKER) as p:
        res = p.map(replay_one, [(a.data_root, r) for r in V.read_jsonl(a.records)], chunksize=1)
    with open(a.records + ".replay.jsonl", "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(x) + "\n" for x in res)
    good = sum(x["ok"] for x in res)
    print(f"{good}/{len(res)} episodes reproduce won, won_step and steps")
    return 0 if good == len(res) else 1


def cmd_replay(a) -> int:
    recs = V.read_jsonl(a.records)
    if not recs:
        sys.exit(f"nothing to replay in {a.records}")
    load_instrument()
    code = _REPLAY(a)
    bad = [x for x in V.read_jsonl(a.records + ".replay.jsonl") if not x["prompts_ok"]]
    wrong = len(bad)
    if bad:
        mark_instrument_error(a.records, f"replay: {wrong} episodes were sent other prompts than planned, the first: "
                                         f"{bad[0]['unit']} {bad[0]['arm']} {bad[0].get('problem', '')}")
    print(f"{len(recs) - wrong}/{len(recs)} episodes were sent the planned prompts")
    return 1 if wrong else code


# --- before the run: is only the goal line different? -------------------------------------------------------------------
def archive_text(recs: list) -> str:
    """The recorded episodes that `equiv` plays: repeat 1 of every game, without memory and with walkthroughs."""
    by = {(r["unit"], r["arm"]): r for r in recs}
    return "".join(json.dumps(by[f"cf1~{t}", x], sort_keys=True) + "\n" for t in sorted(games()) for x in ARCHIVE_ARMS)


def cmd_archive(a) -> int:
    text = archive_text(V.read_jsonl(a.records))
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{text.count(chr(10))} episodes -> {a.out}, sha256 {sha(text)}")
    return 0 if sha(text) == ARCHIVE_SHA256 else 1


def equiv_one(job: tuple) -> dict:
    """One game: the memory text of every arm in both wordings, then recorded actions step by step in the raw game and
    in both wordings. Apart from the goal line all three must show the same."""
    root, task, recs = job
    own, problems = games()[task]["goal"], []
    lengths, tokens, parser = {}, [], collections.Counter()

    def check(right, what):
        if not right:
            problems.append(f"{task}: {what}")
    texts = {}
    for arm in ARMS:
        for w in WORDINGS:
            _NOW.clear()
            _NOW.update(task=task, own=own, shown=goal_in(own, w))
            sel = select(task, _NOW["shown"], arm, 0, FIXED["prompt"])
            check(texts.setdefault(arm, sel["suffix"]) == sel["suffix"], f"{arm} differs between the wordings")
            lengths[arm] = sel["metrics"]["block_length_diff"]
        check(abs(lengths[arm] or 0) <= MAX_LENGTH_DIFF, f"the length of {arm} differs by {lengths[arm]}")
    for r in recs:
        m = r["metrics"]
        envs = {"raw": open_game(root, task, m["max_steps"])}
        goal = {"raw": own, **{w: goal_in(own, w) for w in WORDINGS}}
        envs.update({w: Reworded(open_game(root, task, m["max_steps"]), own, goal[w]) for w in WORDINGS})

        def plain(k, text):                                         # the only difference that is allowed
            return text.replace(TASK_LINE + goal[k], TASK_LINE + "#")
        try:
            view = {k: e.reset() for k, e in envs.items()}
            check(view["raw"][0] == view[parse_goal(own)[0]][0], "the own wording is not the raw text")
            check(len({(plain(k, v[0]), tuple(v[1]["admissible_commands"])) for k, v in view.items()}) == 1,
                  "the games differ at the start")
            first, look = stages(task)
            cur, info = {k: first_view(v[0]) for k, v in view.items()}, {k: v[1] for k, v in view.items()}
            hist, won_step, done, n = {k: [] for k in envs}, None, {"raw": False}, 0
            for act in r["actions"]:
                p = {k: R.base_prompt(n, goal[k], hist[k], cur[k], info[k]["admissible_commands"], m["prompt"])
                     + texts[r["arm"]] for k in envs}
                if n == 0:
                    check(sha(p["raw"]) == m["prompt_sha256_step0"], "the raw game gives another prompt than in the archive")
                check(len({plain(k, x) for k, x in p.items()}) == 1, f"the prompts differ at step {n + 1}")
                for w in WORDINGS:
                    check_prompt(p[w], goal[w], goal["a" if w == "n" else "n"], texts[r["arm"]], envs[w].said)
                if n in (0, len(r["actions"]) - 1):
                    tokens.append(A.count_tokens(p["n"]) - A.count_tokens(p["a"]))
                kind, offered = asked(task, act), info["raw"]["admissible_commands"]
                out = {k: e.step(act) for k, e in envs.items()}
                n += 1
                look(n, act, offered, out["raw"][0])
                if kind and act in offered:                         # how well the steps on the way are read
                    parser[f"{kind}: {'read' if (seen(task, out['raw'][0]) or [''])[0] == kind else 'not read'}"] += 1
                same = {(o[0], bool(o[2]), bool(o[3]["won"]), tuple(o[3]["admissible_commands"])) for o in out.values()}
                check(len(same) == 1, f"the games differ after step {n}")
                for k, o in out.items():
                    hist[k].append((cur[k], act))
                    cur[k], done[k], info[k] = o[0], o[2], o[3]
                if info["raw"]["won"] and won_step is None:
                    won_step = n
                if done["raw"]:
                    break
            check(won_step == m["won_step"] and n == m["steps"] == len(r["actions"]) and
                  (done["raw"] or n == m["max_steps"]), "the archived episode does not replay to the same result")
            if won_step:
                parser["wins"] += 1
                parser["wins with the object put down after a seen action"] += bool(first["put_down_after_seen_action"])
        except InstrumentError as e:
            check(False, repr(e))
        finally:
            for e in envs.values():
                e.close()
    return {"task": task, "episodes": len(recs), "problems": problems[:5], "lengths": lengths,
            "texts": {x: sha(t) for x, t in texts.items()}, "parser": dict(parser),
            "goal_tokens_named_minus_adjective": tokens}


def cmd_equiv(a) -> int:
    from tokenizers import Tokenizer
    if R.sha256(a.records) != ARCHIVE_SHA256:
        sys.exit("the recorded episodes are not those of the plan")
    runner = check_instrument()
    C.check_files(a.data_root)
    tok = Tokenizer.from_file(a.tokenizer)
    A.count_tokens = lambda text: len(tok.encode(text).ids)
    load_instrument(a.data_root)
    V._STATES.update({g["task"]: {"target": g["target"], "holding": g["holding"]} for g in C.games()})
    by = collections.defaultdict(list)
    for r in V.read_jsonl(a.records):
        by[r["unit"].split("~", 1)[1]].append(r)
    with get_context("fork").Pool(a.workers, maxtasksperchild=3) as p:          # six games are opened per task
        res = p.map(equiv_one, [(a.data_root, t, by[t]) for t in units()], chunksize=1)
    problems = [x for r in res for x in r["problems"]]
    out = {"program": PROGRAM, "runner": runner, "ok": not problems, "problems": problems[:50],
           "archive_sha256": R.sha256(a.records), "games": len(res), "episodes": sum(r["episodes"] for r in res),
           "environment": environment(), "tokenizer_sha256": R.sha256(a.tokenizer),
           "texts": {r["task"]: r["texts"] for r in res},
           "actions_on_the_object_read_from_the_text": dict(sorted(sum((collections.Counter(r["parser"]) for r in res),
                                                                       collections.Counter()).items())),
           "largest_length_difference": {x: max(abs(r["lengths"][x]) for r in res) for x in ("placebo", "type_rule")},
           "prompt_tokens_named_minus_adjective": dict(sorted(collections.Counter(
               x for r in res for x in r["goal_tokens_named_minus_adjective"]).items()))}
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, indent=1)
    print(json.dumps({k: v for k, v in out.items() if k != "texts"}, indent=1))
    return 0 if out["ok"] else 1


# confirm_agent.py, relevance_agent.py and rule_agent.py look these up when they run, in this private copy only
_REPLAY, _RUN, _CHECK_CARD = V.cmd_replay, V.cmd_run, V.check_card
R.select, A.chat, R.base_prompt = select, chat, instrument_part(R.base_prompt)
V.PROGRAM, V.ALL_ARMS, V.episode, V.run_jobs = PROGRAM, ARMS, episode, run_jobs
V.check_jobs, V.check_instrument, V.make_card, V.check_card = check_jobs, check_instrument, make_card, check_card
C._REPLAY = replay_all                    # confirm_agent.py calls it and adds the digests of the records
V.replay_one, V.cmd_replay, V.cmd_run = replay_one, cmd_replay, cmd_run


def cmd_batch(a) -> int:
    jobs = test_jobs() if a.test else jobs_for(units())
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(C.batch_text(jobs))
    print(f"{len(jobs)} jobs -> {a.out}, sha256 {R.sha256(a.out)}")
    return 0


def main(argv=None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and argv[0] in ("pool", "states", "blocks"):
        sys.exit("the list of games and the shown pairs are those of confirm_agent.py")
    if argv and argv[0] == "batch":
        ap = argparse.ArgumentParser(description="the same game in two wordings of its goal")
        s = ap.add_subparsers(dest="cmd", required=True).add_parser("batch")
        s.add_argument("--out", required=True)
        s.add_argument("--test", action="store_true", help="the technical test, never part of the result")
        return cmd_batch(ap.parse_args(argv))
    if argv and argv[0] in ("archive", "equiv"):
        ap = argparse.ArgumentParser(description="recorded episodes in both wordings, without a model")
        sub = ap.add_subparsers(dest="cmd", required=True)
        s = sub.add_parser("archive")
        s.set_defaults(f=cmd_archive)
        e = sub.add_parser("equiv")
        e.add_argument("--data-root", required=True)
        e.add_argument("--tokenizer", required=True, help="tokenizer.json of the model that will play")
        e.add_argument("--workers", type=int, default=4)
        e.set_defaults(f=cmd_equiv)
        for x in (s, e):
            x.add_argument("--records", required=True)
            x.add_argument("--out", required=True)
        a = ap.parse_args(argv)
        return a.f(a)
    return C.main(argv)


if __name__ == "__main__":
    sys.exit(main())
