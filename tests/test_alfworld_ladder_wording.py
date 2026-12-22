"""The goal-wording test: the changed goal line, the fixed memory, the run, the replay and the analysis (invented games
and an invented model; no real game and no real model is started)."""
import collections
import hashlib
import importlib.util
import json
import os
import pathlib
import random
import re
import subprocess
import sys
import textwrap
import threading
import types
import urllib.error
from fractions import Fraction
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

RULE_V2 = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder" / "rule_v2"
ROOT = RULE_V2.parents[2]
SRC = RULE_V2 / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(f"tw_{name}", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


_before = sys.modules.get("confirm_relevance_agent")
S, W = load("wording_analysis"), load("wording_agent")
if _before is not None:
    sys.modules["confirm_relevance_agent"] = _before
NAMED = next(t for t, g in W.games().items() if g["goal"].startswith("heat some"))
ADJ = next(t for t, g in W.games().items() if g["goal"].startswith("put a hot"))
NINE = "Qwen/Qwen3.5-9B"
CARD_LINE = "NVIDIA GeForce RTX 3090, 24576 MiB, 595.71.05"


@pytest.fixture(autouse=True)
def few_draws(monkeypatch):
    monkeypatch.setattr(S, "BOOT_RUNS", 40)


# --- goals and jobs ---------------------------------------------------------------------------------------------------
def test_every_game_has_both_wordings_and_nothing_else_changes():
    assert len(W.units()) == 137
    for g in W.games().values():
        p = W.parse_goal(g["goal"])
        assert W.goal_in(g["goal"], p[0]) == g["goal"]
        both = [W.goal_in(g["goal"], w) for w in "na"]
        assert both[0] != both[1] and [W.parse_goal(x)[0] for x in both] == ["n", "a"]
        assert W.parse_goal(both[0])[1:] == W.parse_goal(both[1])[1:] == p[1:]
        kind = g["task"].split("/")[1].split("-")
        assert p[1] in kind[0] and p[2] == kind[1].lower() and p[3] == kind[3].lower()
    for bad in ("put a mug in cabinet", "clean some mug", "put a cold egg in fridge", "put a clean mug in cabinet."):
        with pytest.raises(ValueError):
            W.goal_in(bad, "n")


def test_jobs():
    jobs = W.jobs_for(W.units())
    W.check_jobs(jobs)
    assert len(jobs) == 137 * 8 * 3 == 3288
    for i in range(0, len(jobs), 8):
        cells = jobs[i:i + 8]
        assert len({j["task"] for j in cells}) == 1
        assert {(W.split(j["unit"])[1], j["arm"]) for j in cells} == set(S.CELLS)
    test = W.test_jobs()
    W.check_jobs(test)
    assert len(test) == 16 and not {j["unit"] for j in test} & {j["unit"] for j in jobs}
    for bad in (jobs + jobs[:1], jobs[:-1], jobs[8:], [jobs[1], jobs[0], *jobs[2:]], test[:-1], [],
                [{**jobs[0], "seed": 1}, *jobs[1:]]):
        with pytest.raises(ValueError):
            W.check_jobs(bad)


# --- an invented game that answers like ALFWorld ------------------------------------------------------------------------
GAME = '''
import re


class Game:
    """Won once the object was treated and put down, whatever the goal line says."""
    def __init__(self, goal, max_steps=50, fault=None):
        self.goal, self.max_steps, self.fault = goal, max_steps, fault
        m = re.fullmatch(r"(clean|heat|cool) some ([a-z]+) and put it in ([a-z]+)", goal)
        self.verb, self.obj, self.dest = m.groups() if m else (lambda v, o, d: (
            {"clean": "clean", "hot": "heat", "cool": "cool"}[v], o, d))(
            *re.fullmatch(r"put a (clean|hot|cool) ([a-z]+) in ([a-z]+)", goal).groups())

    def offered(self):
        o = [] if self.has else [f"take {self.obj} 1 from shelf 1"]
        o += [f"{self.verb} {self.obj} 1 with sinkbasin 1", f"move {self.obj} 1 to {self.dest} 1"] if self.has else []
        return o + ["look"] + ([self.goal] if self.fault == "goal in the actions" and self.n == 1 else [])

    def reset(self):
        self.has, self.treated, self.n = False, False, 0
        shown = "put a mug in cabinet" if self.fault == "another goal" else self.goal
        return (f"-= Welcome to TextWorld, ALFRED! =-\\n\\nYou are in a room with a shelf 1.\\n\\nYour task is to: {shown}.",
                {"won": False, "admissible_commands": self.offered()})

    def step(self, action):
        self.n += 1
        obs, won = "Nothing happens.", False
        if action in self.offered():
            if action.startswith("take"):
                self.has, obs = True, f"You pick up the {self.obj} 1 from the shelf 1."
            elif action.startswith(self.verb):
                self.treated, obs = True, f"You {self.verb} the {self.obj} 1 using the sinkbasin 1."
            elif action.startswith("move"):
                self.has, won, obs = False, self.treated, f"You move the {self.obj} 1 to the {self.dest} 1."
        if self.fault == "goal line again":
            obs += f" Your task is to: {self.goal}."
        if self.fault == "goal without its line" and self.n == 2:
            obs += f" Remember to {self.goal}."
        return obs, 0, won or self.n >= self.max_steps, {"won": won, "admissible_commands": self.offered()}

    def close(self):
        pass
'''
_game = types.ModuleType("invented_game")
exec(GAME, _game.__dict__)
Game = _game.Game


@pytest.fixture
def play(monkeypatch):
    """The real `episode` code with an invented game and model; gives the record and the prompts."""
    state = {"steps": 50}
    tw = types.ModuleType("textworld")
    tw.gym = types.ModuleType("textworld.gym")
    tw.EnvInfos = lambda **k: None

    def register(path, *a, max_episode_steps=50, **k):
        task = "/".join(pathlib.Path(path).parts[-4:-1])
        return f"{task}|{max_episode_steps}"

    def make(env_id):
        task, n = env_id.split("|")
        return Game(W.games()[task]["goal"], int(n), state.get("fault"))
    tw.gym.register_game, tw.gym.make = register, make
    env = types.ModuleType("alfworld.agents.environment.alfred_tw_env")
    env.AlfredDemangler = env.AlfredInfos = lambda *a: None
    for name, mod in {"textworld": tw, "textworld.gym": tw.gym, "alfworld": types.ModuleType("alfworld"),
                      "alfworld.agents": types.ModuleType("alfworld.agents"),
                      "alfworld.agents.environment": types.ModuleType("alfworld.agents.environment"),
                      "alfworld.agents.environment.alfred_tw_env": env}.items():
        monkeypatch.setitem(sys.modules, name, mod)
    prompts = []

    def answer(prompt, seed):
        prompts.append(prompt)
        plan = state["plan"]
        return f"<action>{plan[min(len(prompts), len(plan)) - 1]}</action>", 1, 0, "stop"
    monkeypatch.setattr(W, "_CHAT", answer)
    monkeypatch.setattr(W.A, "count_tokens", lambda text: len(text.split()))
    monkeypatch.setattr(W.V, "server_alive", lambda: True)
    W.V._STATES.update({g["task"]: {"target": g["target"], "holding": g["holding"]} for g in W.C.games()})
    W.load_instrument()

    def go(task, wording, arm, fault=None, plan=None):
        _, verb, obj, dest = W.parse_goal(W.games()[task]["goal"])
        state.update(fault=fault, plan=plan or [f"take {obj} 1 from shelf 1", f"{verb} {obj} 1 with sinkbasin 1",
                                                f"move {obj} 1 to {dest} 1"])
        prompts.clear()
        rec = W.V.episode({"unit": f"gw1{wording}~{task}", "task": task, "arm": arm, "seed": 0, "attempt": 1,
                           "runner": "r"})
        assert isinstance(tw.gym.make(f"{task}|5"), Game)            # the hook is taken off again
        state["fault"] = None
        return rec, list(prompts)
    return go


@pytest.mark.parametrize("task", [NAMED, ADJ])
@pytest.mark.parametrize("arm", W.ARMS)
def test_only_the_goal_line_differs_between_the_wordings(play, task, arm):
    own = W.games()[task]["goal"]
    out = {w: play(task, w, arm) for w in "na"}
    for w, (rec, prompts) in out.items():
        assert "error" not in rec, rec
        assert rec["metrics"]["won"] and rec["metrics"]["goal_shown"] == W.goal_in(own, w)
        assert len(prompts) == 3 and all(f"Your task is to: {W.goal_in(own, w)}" in p for p in prompts)
        assert [p.split("Here are some task")[0].count(W.goal_in(own, w)) for p in prompts] == [1, 2, 2]
        assert rec["metrics"]["goal_lines_in_last_prompt"] == 2
        assert W.goal_in(own, "a" if w == "n" else "n") not in prompts[1].split("Here are some task")[0]
    for a, b in zip(out["n"][1], out["a"][1]):
        # a walkthrough may hold the very same sentence, so only the game's own goal line is compared
        assert a != b and a.replace("Your task is to: " + W.goal_in(own, "n"), "#") == b.replace(
            "Your task is to: " + W.goal_in(own, "a"), "#")
    n, a = (out[w][0] for w in "na")
    assert n["memory_sources"] == a["memory_sources"] and n["metrics"]["suffix_sha256"] == a["metrics"]["suffix_sha256"]
    if arm == "retrieved_task":
        row = W.V.load_table()[task, arm]
        assert n["memory_sources"] == [row["source_1"], row["source_2"]]


def test_the_card_is_the_padded_one_of_the_unseen_run(play):
    unseen = (SRC / "unseen_agent.py").read_text(encoding="utf-8")
    assert '"type_rule"' in unseen and "type_rule_bare" not in unseen
    rec, prompts = play(ADJ, "a", "type_rule")
    assert "- heat O with microwave" in prompts[0] and "carries no information" in prompts[0]
    assert abs(rec["metrics"]["block_length_diff"]) < 0.05


def test_the_planned_memory_text_is_the_shown_one_in_every_game(play):
    for task in W.units():
        for arm in W.ARMS:
            W._NOW.clear()
            W._NOW.update(task=task, own=W.games()[task]["goal"], shown=W.goal_in(W.games()[task]["goal"], "a"))
            sel = W.select(task, W._NOW["shown"], arm, 0, "v6")           # raises if the texts differ
            assert W.planned_text(task, arm)[1][W.sha(sel["suffix"])] == sel["suffix"]


@pytest.mark.parametrize("fault", ["another goal", "goal line again", "goal without its line", "goal in the actions"])
@pytest.mark.parametrize("wording", "na")
def test_a_fault_of_the_goal_line_is_an_instrument_error(play, fault, wording):
    rec = play(NAMED, wording, "none", fault=fault)[0]
    assert rec["kind"] == "instrument" and "InstrumentError" in rec["error"] and "metrics" not in rec


def test_the_agent_may_write_the_goal_itself(play):
    own = W.games()[NAMED]["goal"]
    rec = play(NAMED, "a", "none", plan=[own] * 50)[0]                    # it says the sentence that it never saw
    assert "error" not in rec and rec["metrics"]["won"] is False and rec["metrics"]["steps"] == 50


def test_another_memory_text_or_prompt_is_an_instrument_error(play, monkeypatch):
    real = W._SELECT
    for change in (lambda s: {**s, "suffix": s["suffix"].replace("Retrieved Item 1", "Retrieved Item 2")},
                   lambda s: {**s, "sources": s["sources"][::-1]}):
        monkeypatch.setattr(W, "_SELECT", lambda *a, c=change: c(real(*a)))
        assert play(NAMED, "a", "retrieved_task")[0]["kind"] == "instrument"
    monkeypatch.setattr(W, "_SELECT", lambda *a: (_ for _ in ()).throw(KeyError("table")))
    assert play(NAMED, "a", "retrieved_task")[0]["kind"] == "instrument"
    monkeypatch.setattr(W, "_SELECT", lambda *a: (_ for _ in ()).throw(ConnectionError("tokenizer")))
    assert play(NAMED, "a", "retrieved_task")[0]["kind"] == "episode"     # the server, not the instrument
    monkeypatch.setattr(W, "_SELECT", lambda *a: (_ for _ in ()).throw(FileNotFoundError("the bank")))
    assert play(NAMED, "a", "retrieved_task")[0]["kind"] == "instrument"
    monkeypatch.setattr(W, "_SELECT", real)
    good = play(NAMED, "a", "placebo")[0]["metrics"]["suffix_sha256"]
    monkeypatch.setattr(W, "_PLANNED", {NAMED: {"placebo": good}})
    assert "metrics" in play(NAMED, "a", "placebo")[0]
    monkeypatch.setattr(W, "_PLANNED", {NAMED: {"placebo": next(d for d in W._filled(None) if d != good)}})
    assert play(NAMED, "a", "placebo")[0]["kind"] == "instrument"         # filler too, but not of the planned length
    monkeypatch.setattr(W, "_PLANNED", {})
    with pytest.raises(W.InstrumentError):
        W.check_prompt("Your task is to: g1. M", "g1", "g2", "N", [])
    with pytest.raises(W.InstrumentError):
        W.check_prompt("g2 Your task is to: g1. M", "g1", "g2", "M", ["look"])
    with pytest.raises(W.InstrumentError):
        W.check_prompt("Your task is to: g3. M", "g1", "g2", "M", [])


@pytest.mark.parametrize("part", ["planned_text", "check_prompt", "sha"])
def test_a_crash_while_the_prompt_is_built_is_an_instrument_error(play, monkeypatch, part):
    for error in (KeyError("x"), FileNotFoundError("bank")):
        monkeypatch.setattr(W, part, lambda *a, e=error: (_ for _ in ()).throw(e))
        assert play(NAMED, "a", "none")[0]["kind"] == "instrument"


def test_the_text_of_the_prompt_is_built_under_the_same_guard():
    assert "obs" in W.R.base_prompt(0, "g1", [], "obs", ["look"], "v6")
    with pytest.raises(W.InstrumentError):
        W.R.base_prompt(3, "g1", [None], "obs", ["look"], "v6")


def test_only_a_wrong_prompt_found_by_the_replay_closes_the_run(tmp_path, monkeypatch, capsys):
    rec, mark = tmp_path / "r.jsonl", tmp_path / "r.jsonl.INSTRUMENT"
    write(rec, [{"unit": "u", "arm": "none"}])
    a = types.SimpleNamespace(records=str(rec))

    def replay(code, **x):
        monkeypatch.setattr(W, "_REPLAY", lambda a: write(pathlib.Path(f"{rec}.replay.jsonl"),
                                                          [{"unit": "u", "arm": "none", **x}]) or code)
        return W.cmd_replay(a)
    assert replay(0, ok=True, prompts_ok=True) == 0 and replay(1, ok=False, prompts_ok=True) == 1

    def crash(a):
        raise MemoryError
    monkeypatch.setattr(W, "_REPLAY", crash)
    with pytest.raises(MemoryError):
        W.cmd_replay(a)
    assert not mark.exists() and W.instrument_error(str(rec)) is None
    assert replay(1, ok=True, prompts_ok=False) == 1
    assert mark.exists() and "other prompts" in W.instrument_error(str(rec))
    assert W.cmd_run(types.SimpleNamespace(out=str(rec))) == 8
    capsys.readouterr()


def test_a_prompt_that_the_server_refuses_has_its_own_kind(play, monkeypatch):
    refuse = urllib.error.HTTPError("u", 400, "Bad Request", None, None)
    monkeypatch.setattr(W, "_CHAT", lambda *a: (_ for _ in ()).throw(W.A.ServerError(f"failed 4 times: {refuse!r}")))
    assert play(NAMED, "a", "none")[0]["kind"] == "http_400"
    monkeypatch.setattr(W, "_CHAT", lambda *a: (_ for _ in ()).throw(W.A.ServerError("failed 4 times: refused")))
    assert play(NAMED, "a", "none")[0]["kind"] == "episode"


# --- replay -----------------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("arm", W.ARMS)
def test_replay_checks_the_result_the_end_and_every_prompt(play, arm):
    rec = play(ADJ, "n", arm)[0]
    good = W.replay_one(("unused", rec))
    assert good["ok"] and good["prompts_ok"] and good["target_pickup_step"] == 1
    assert good["stages"] == {"took_object": 1, "action_offered": 2, "action_tried": 2, "action_done": 2,
                              "put_down_without_seen_action": None, "put_down_after_seen_action": 3}

    def changed(**m):
        return {**rec, **{k: v for k, v in m.items() if k in rec},
                "metrics": {**rec["metrics"], **{k: v for k, v in m.items() if k not in rec}}}
    short = changed(actions=rec["actions"][:1], steps=1, won=False, won_step=None, solved=False)
    assert not W.replay_one(("unused", short))["ok"]                      # a loss that was cut off
    for bad in (changed(won=False), changed(solved=False), changed(won_step=2), changed(steps=4),
                changed(actions=[*rec["actions"], "look"], steps=4)):
        assert not W.replay_one(("unused", bad))["ok"]
    assert not W.replay_one(("unused", changed(prompts_sha256="0")))["prompts_ok"]
    assert not W.replay_one(("unused", changed(suffix_sha256="0")))["prompts_ok"]
    other = {**rec, "unit": rec["unit"].replace("gw1n", "gw1a")}
    assert not W.replay_one(("unused", other))["prompts_ok"]              # the other wording was sent


def test_stages_tell_a_try_from_the_action_and_an_untreated_object(play):
    _, verb, obj, dest = W.parse_goal(W.games()[ADJ]["goal"])
    plan = [f"{verb} {obj} 1 with sinkbasin 1", f"take {obj} 1 from shelf 1", f"move {obj} 1 to {dest} 1", "look"]
    back = W.replay_one(("unused", play(ADJ, "a", "none", plan=plan)[0]))
    assert back["ok"] and back["stages"] == {"took_object": 2, "action_offered": 3, "action_tried": 1,
                                             "action_done": None, "put_down_without_seen_action": 3,
                                             "put_down_after_seen_action": None}


def test_the_steps_are_read_from_the_real_texts_of_the_bank():
    """The recorded walkthroughs hold what ALFWorld really answers, also at the microwave, the fridge and the sink."""
    n, tools = collections.Counter(), set()
    for x in open(W.R.V6_BANK, encoding="utf-8"):
        b = json.loads(x)
        goal = W.A.goal_of(b["initial_observation"])
        if not W.parse_goal(goal):
            continue
        W.games()["a game of the bank"] = {"goal": goal}
        try:
            first, look = W.stages("a game of the bank")
            for i, step in enumerate(b["steps"], 1):
                kind = W.asked("a game of the bank", step["action"])
                if kind and step["observation"].strip() != "Nothing happens.":
                    n[kind, (W.seen("a game of the bank", step["observation"]) or [None])[0] == kind] += 1
                    tools.update(re.findall(r"using the ([a-z]+) ", step["observation"]))
                look(i, step["action"], [], step["observation"])
            n["won", bool(first["put_down_after_seen_action"])] += 1
        finally:
            del W.games()["a game of the bank"]
    assert {k[0] for k in n} == {"take", "action", "put", "won"} and tools == {"microwave", "fridge", "sinkbasin", "bathtubbasin"}
    assert all(right for k, right in n if k != "won") and n["action", True] == 180
    assert (n["won", True], n["won", False]) == (169, 11)                  # 11 are won by the action itself: see the plan


def test_equiv_finds_a_game_that_shows_more_than_the_goal_line(play, monkeypatch):
    recs = []
    for arm in W.ARCHIVE_ARMS:
        r = play(ADJ, W.parse_goal(W.games()[ADJ]["goal"])[0], arm)[0]    # the own wording is the raw text
        recs.append({**r, "unit": f"cf1~{ADJ}"})
    good = W.equiv_one(("unused", ADJ, recs))
    assert good["parser"] == {"take: read": 2, "action: read": 2, "put: read": 2, "wins": 2,
                              "wins with the object put down after a seen action": 2}
    assert set(good["texts"]) == set(W.ARMS) and good["texts"]["none"] == recs[0]["metrics"]["suffix_sha256"]
    assert good["problems"] == [] and good["episodes"] == 2 and len(good["goal_tokens_named_minus_adjective"]) == 4
    assert W.equiv_one(("unused", ADJ, [{**recs[0], "actions": recs[0]["actions"][:2]}]))["problems"]
    assert W.equiv_one(("unused", ADJ, [{**recs[0], "metrics": {**recs[0]["metrics"], "prompt_sha256_step0": "0"}}]))[
        "problems"]
    real = W.open_game

    def leaking(root, task, n):
        g = real(root, task, n)
        g.fault = "goal without its line"
        return g
    monkeypatch.setattr(W, "open_game", leaking)
    assert "InstrumentError" in W.equiv_one(("unused", ADJ, recs))["problems"][0]

    def one_more_action(root, task, n, made=[]):
        g = real(root, task, n)
        made.append(g)
        if len(made) == 2:                                                 # `help` never reaches the prompt
            offered = g.offered
            g.offered = lambda: [*offered(), "help"]
        return g
    monkeypatch.setattr(W, "open_game", one_more_action)
    assert "differ at the start" in W.equiv_one(("unused", ADJ, recs[:1]))["problems"][0]
    monkeypatch.setattr(W, "open_game", real)
    monkeypatch.setattr(W, "MAX_LENGTH_DIFF", 0)
    assert "length of" in W.equiv_one(("unused", ADJ, recs))["problems"][0]


# --- an instrument error ends the run ---------------------------------------------------------------------------------------
def test_an_instrument_error_stops_the_run_and_another_error_does_not(tmp_path):
    jobs = W.jobs_for(W.units())[:40]
    bad = {k: jobs[4][k] for k in ("unit", "arm", "seed")}

    def run(out, kind):
        def submit(job, callback):
            r = {k: job[k] for k in ("unit", "arm", "seed")}
            callback({**r, "error": "E", "kind": kind} if r == bad else {**r, "metrics": {}})
        return W.run_jobs(submit, jobs, str(out), 2, lambda: "STOP file" if pathlib.Path(f"{out}.STOP").exists() else None)
    written, errors, reason = run(tmp_path / "a", "instrument")
    assert reason == "STOP file" and written < 10 and errors >= 1
    assert "instrument error" in (tmp_path / "a.STOP").read_text() and W.instrument_error(str(tmp_path / "a"))
    assert (tmp_path / "a.INSTRUMENT").exists()
    written, _, reason = run(tmp_path / "b", "episode")
    assert reason is None and written > 30 and not (tmp_path / "b.STOP").exists()
    assert W.instrument_error(str(tmp_path / "b")) is None
    for lost in ("a.jsonl", "a.errors.jsonl", "a.STOP"):                   # a crash before the log was written
        (tmp_path / lost).unlink(missing_ok=True)
    assert W.cmd_run(types.SimpleNamespace(out=str(tmp_path / "a"))) == 8       # and it is never taken up again


def test_the_check_of_the_games_must_cover_this_run(monkeypatch):
    good = {"program": W.PROGRAM, "runner": "r", "ok": True, "problems": [], "archive_sha256": W.ARCHIVE_SHA256,
            "games": 137, "episodes": 274, "environment": W.environment(), "tokenizer_sha256": "t",
            "texts": {t: dict.fromkeys(W.ARMS, "x") for t in W.units()}}
    monkeypatch.setattr(W, "_PLANNED", {})
    assert W.check_equiv(good, "r")["ok"] and W._PLANNED == good["texts"]
    for bad in ({"texts": {}}, {"texts": {**good["texts"], ADJ: {}}}, {"runner": "x"}, {"ok": False}, {"games": 0},
                {"episodes": 0}, {"archive_sha256": "0"},
                {"environment": {**W.environment(), "host": "another"}}):
        with pytest.raises(ValueError):
            W.check_equiv({**good, **bad}, "r")


def test_the_card_needs_the_same_tokenizer_and_the_whole_list(tmp_path, monkeypatch):
    info, equiv, batch = (tmp_path / x for x in ("info.json", "equiv.json", "batch.jsonl"))
    equiv.write_text("{}")
    monkeypatch.setenv("LADDER_SERVER_INFO", str(info))
    monkeypatch.setenv("LADDER_EQUIV", str(equiv))
    monkeypatch.setitem(W.A.CFG, "model", NINE)
    monkeypatch.setattr(W, "_CARD", lambda a, runner: {"server": {}, "weights": {"root": "x"}})
    monkeypatch.setattr(W, "check_server", lambda *a: None)
    monkeypatch.setattr(W, "check_equiv", lambda doc, runner: {"tokenizer_sha256": "t"})
    for k, v in W.PROMPT_SETTINGS.items():
        monkeypatch.setitem(W.A.CFG, k, v)

    def card(files={"tokenizer.json": "t"}, jobs=None, parallel=32):
        info.write_text(json.dumps({"text_files": files} if files is not None else {}))
        write(batch, W.jobs_for(W.units()) if jobs is None else jobs)
        return W.make_card(types.SimpleNamespace(batch=str(batch), parallel=parallel), "r")
    assert card()["text_files_sha256"] == {"tokenizer.json": "t"} and card(jobs=W.test_jobs(), parallel=16)
    for bad in ({"files": {"tokenizer.json": "u"}}, {"files": {}}, {"files": None}, {"parallel": 16},
                {"jobs": W.jobs_for(W.units())[:-1]}):
        with pytest.raises(ValueError):
            card(**bad)


# --- analysis ---------------------------------------------------------------------------------------------------------
def card_of(model=NINE):
    W.load_instrument()
    runner = W.check_instrument()
    return {"program": W.PROGRAM, "settings": {"model": model}, "games_sha256": W.GAMES_SHA256, "runner": runner,
            "batch_sha256": hashlib.sha256(W.C.batch_text(W.jobs_for(W.units())).encode()).hexdigest(), "gpu": "g",
            "prompt_settings": dict(W.PROMPT_SETTINGS), "parallel": W.PARALLEL[model],
            "server": {"args": W.server_args(model), "gpu": f"{CARD_LINE}\n{CARD_LINE}"},
            "vllm_version": W.C.VLLM, "frozen_files": W.frozen_files(),
            "weights": {"sha256": W.MODELS[model]["sha256"], "revision": [W.MODELS[model]["revision"]]},
            "text_files_sha256": {"tokenizer.json": "t"},
            "equiv": {"ok": True, "archive_sha256": W.ARCHIVE_SHA256, "games": 137, "runner": runner,
                      "tokenizer_sha256": "t", "texts": {t: {x: next(iter(W.planned_text(t, x)[1])) for x in W.ARMS}
                                                         for t in W.units()}}}


def records(chance):
    """A full set of records; `chance(wording, arm, game number, repeat)` says whether the episode was won."""
    W.load_instrument()
    recs, replay, runner = [], [], W.check_instrument()
    index = {t: i for i, t in enumerate(W.units())}
    for j in W.jobs_for(W.units()):
        rep, w, t = W.split(j["unit"])
        own, won = W.games()[t]["goal"], bool(chance(w, j["arm"], index[t], rep))
        shown, n = W.goal_in(own, w), 30 if won else 50
        sources, texts = W.planned_text(t, j["arm"])
        r = {"unit": j["unit"], "arm": j["arm"], "seed": 0, "memory_sources": sources, "actions": ["look"] * n,
             "solved": False, "evidence": f"goal: {shown} | won: {won}",
             "metrics": {**W.FIXED, "model": NINE, "runner": runner, "stage": W.PROGRAM, "won": won, "steps": n,
                         "won_step": n if won else None, "wording": w, "goal_own": own, "goal_shown": shown,
                         "suffix_sha256": next(iter(texts)), "tokens": 1000, "untagged_not_truncated": 0,
                         "truncated": 0, "multi_action_answers": 1, "invalid_actions": 2,
                         "block_length_diff": None if j["arm"] == "none" else 0.04 if j["arm"] == "placebo" else 0.0}}
        recs.append(r)
        replay.append({"unit": j["unit"], "arm": j["arm"], "ok": True, "prompts_ok": True, "target_pickup_step": 5,
                       "stages": {**dict.fromkeys(W.STAGES), "took_object": 5, "put_down_without_seen_action": None if won else 9},
                       "record_sha256": W.C.record_digest(r)})
    return recs, card_of(), replay


def level(p, noise=7):
    """Wins at the given rates (in tenths), with a spread between games that differs from cell to cell."""
    cells = {c: i for i, c in enumerate(S.CELLS)}
    return lambda w, x, i, rep: (i * noise + rep * 3 + cells[w, x] * (i // 10)) % 10 < p.get((w, x), 5)


def said(out):
    """The sentences without the one with the numbers next to claim 2, which must be there."""
    text, numbers = out["what_we_write"].split(" Without memory ")
    assert len(re.findall(r"\d%", numbers)) == 4
    return text


def test_analysis_finds_a_planted_effect_with_the_right_sign_and_size():
    p = {("n", "none"): 6, ("a", "none"): 2, ("n", "placebo"): 6, ("a", "placebo"): 2, ("n", "type_rule"): 7,
         ("a", "type_rule"): 5, ("n", "retrieved_task"): 8, ("a", "retrieved_task"): 8}
    recs, card, replay = records(level(p))
    S.check_records(recs, card, replay)
    out = S.analyse(recs, replay)
    assert out["games"] == 137 and out["repeats_counted"] == [1, 2, 3]
    assert [c["verdict"] for c in out["claims"]] == [S.YES] * 5
    assert [c["diff"] for c in out["claims"]] == pytest.approx([0.4, 0.4, 0.6, 0.6, 0.4], abs=0.03)
    assert said(out).endswith(S.SAVES[S.YES] + " " + S.CONTENT[S.YES])
    m = out["share_of_wins"]["50 steps"]
    a, b = (m[f"{w}, none"] for w in ("named action", "adjective"))
    c, d = (1 - (1 - m[f"{w}, retrieved_task"]) / (1 - p) for w, p in (("named action", a), ("adjective", b)))
    numbers = [float(x) / 100 for x in re.findall(r"([\d.]+)%", out["what_we_write"])]
    assert numbers == pytest.approx([a, b, c, d], abs=0.002)
    assert a > .55 and b < .25 and out["how_to_read_the_card"] == S.CARD
    d = {(x["what"], x["steps"]): x["diff"] for x in out["described"]}
    assert len(d) == len(S.DESCRIBED) == 2 * (4 + 12 + 6)
    for what, want in (("retrieved_task - none, adjective", .6), ("retrieved_task - none, named action", .2),
                       ("retrieved_task - type_rule, adjective", .3), ("type_rule - none, adjective", .3),
                       ("named - adjective, type_rule", .2), ("(type_rule - none), adjective minus named", .2),
                       ("(placebo - none), adjective minus named", 0)):
        assert d[what, 50] == pytest.approx(want, abs=0.04), what
        assert d[what, 20] == 0                                            # every win came at step 30
    reached = out["share_of_all_episodes_that_reached"]
    assert reached["took_object"]["adjective, none"] == 1
    assert reached["put_down_without_seen_action"]["adjective, none"] == pytest.approx(0.8, abs=0.03)
    assert out["length_against_the_walkthroughs"] == {"placebo": {"largest": 0.04, "share_over_3_percent": 1.0},
                                                      "type_rule": {"largest": 0.0, "share_over_3_percent": 0.0}}
    assert out["process"]["adjective, none"]["invalid_actions_per_step"] == pytest.approx(2 / 46, abs=0.002)
    first = out["claims"][0]
    assert first["rooms"] == 37 and first["largest_room_share"] == round(10 / 137, 4)
    assert first["without_one_room"]["signs"] == [1] and first["games_left_out"] == 0


def test_analysis_reports_nothing_and_the_opposite_as_such():
    rng = random.Random(4)
    recs, _, replay = records(lambda *a: rng.random() < 0.5)
    out = S.analyse(recs, replay)
    assert [c["verdict"] for c in out["claims"]] == [S.OPEN, S.OPEN] + ["not tested"] * 3
    assert said(out) == S.DECISION[S.OPEN, S.OPEN]
    recs, _, replay = records(level({("n", "none"): 2, ("a", "none"): 7, ("n", "retrieved_task"): 7,
                                     ("a", "retrieved_task"): 7}))
    out = S.analyse(recs, replay)
    assert [c["verdict"] for c in out["claims"]] == [S.NO, S.NO] + ["not tested"] * 3
    assert said(out) == S.DECISION[S.NO, S.NO]


def test_the_claims_are_judged_at_the_level_of_the_plan():
    """97.5% for each claim. Four of 137 games in one direction are enough for a 95% interval and not for this one."""
    assert "so each interval has a 97.5% level" in (RULE_V2 / "WORDING_PLAN.md").read_text(encoding="utf-8")
    rooms = {S.F.room(t): t for t in W.units()}
    few = {W.units().index(t) for t in list(rooms.values())[:4]}
    recs, _, replay = records(lambda w, x, i, rep: i in few and (w, x) == ("n", "none"))
    tab = S.table(recs, S.won_within(50), [1, 2, 3])
    assert S.contrast(tab, S.CLAIMS[0][1], 0.05)["sign"] == 1
    assert [c["verdict"] for c in S.analyse(recs, replay)["claims"][:2]] == [S.OPEN, S.OPEN]
    recs, _, replay = records(level({("n", "none"): 6, ("a", "none"): 2, ("a", "placebo"): 2, ("a", "retrieved_task"): 8,
                                     ("n", "retrieved_task"): 8, ("n", "placebo"): 6}))
    tab = S.table(recs, S.won_within(50), [1, 2, 3])
    for c, (_, f, _, _) in zip(S.analyse(recs, replay)["claims"], S.CLAIMS + S.THEN, strict=True):
        assert c["ci"] == S.contrast(tab, f, 0.025)["ci"] != S.contrast(tab, f, 0.05)["ci"], c["claim"]


@pytest.mark.parametrize("p,sentences", [
    # memory harms in both wordings, less under the adjective: the example of the review
    ({("n", "none"): 7, ("a", "none"): 4, ("n", "retrieved_task"): 2, ("a", "retrieved_task"): 2}, S.SAVES[None]),
    # the filler does all that the walkthroughs do
    ({("n", "none"): 6, ("a", "none"): 1, ("n", "retrieved_task"): 6, ("a", "retrieved_task"): 5, ("n", "placebo"): 6,
      ("a", "placebo"): 5}, S.SAVES[S.YES] + " " + S.CONTENT[None]),
    # the walkthroughs beat the filler, but as much in both wordings
    ({("n", "none"): 6, ("a", "none"): 1, ("n", "retrieved_task"): 8, ("a", "retrieved_task"): 7, ("n", "placebo"): 5,
      ("a", "placebo"): 4}, S.SAVES[S.YES] + " " + S.CONTENT[None])])
def test_a_positive_difference_alone_does_not_say_that_memory_saves_games(p, sentences):
    recs, _, replay = records(level(p))
    out = S.analyse(recs, replay)
    assert [c["verdict"] for c in out["claims"][:2]] == [S.YES, S.YES]
    assert said(out) == S.DECISION[S.YES, S.YES] + " " + sentences


def test_the_decision_table_of_the_plan_is_the_one_in_the_code():
    plan = " ".join((RULE_V2 / "WORDING_PLAN.md").read_text(encoding="utf-8").split())
    assert len(set(S.DECISION.values())) == 9
    short = {S.YES: "confirmed", S.OPEN: "open", S.NO: "contradicted"}
    for (one, two), text in S.DECISION.items():
        assert f"| {short[one]} | {short[two]} | {text} |" in plan
    for text in (S.NO_VERDICT.format("1", "<reason>"), S.FEW_GAMES, S.FEW_ROOMS, S.NO_SPREAD, *S.SAVES.values(), *S.CONTENT.values(), S.CARD,
                 S.ROOM.format("<p>", "<p>", "<p>", "<p>")):
        assert text in plan
    assert S.reading([S.NONE, S.YES, None, None], (S.NO_SPREAD, None)) == S.NO_VERDICT.format(1, S.NO_SPREAD)
    assert S.reading([S.OPEN, S.OPEN, S.YES, S.YES]) == S.DECISION[S.OPEN, S.OPEN]


def drop(recs, lost):
    """`lost`: repeat -> how many games lose one of their eight cells in it, always other games."""
    order, out = list(W.units()), []
    gone, at = {}, 0
    for rep, n in lost.items():
        gone[rep] = set(order[at:at + n]) if at + n <= 137 else set(order[:n])
        at += n
    for r in recs:
        rep, w, t = W.split(r["unit"])
        if not (t in gone.get(rep, ()) and (w, r["arm"]) == ("a", "placebo")):
            out.append(r)
    return out


@pytest.fixture(scope="module")
def full():
    p = {("n", "none"): 6, ("a", "none"): 2, ("n", "placebo"): 6, ("a", "placebo"): 2, ("n", "retrieved_task"): 8,
         ("a", "retrieved_task"): 8}
    return records(level(p))


@pytest.mark.parametrize("lost,repeats,games", [
    ({}, [1, 2, 3], 137), ({3: 5}, [1, 2], 137), ({3: 4}, [1, 2, 3], 133), ({1: 37}, [2, 3], 137),
    ({1: 4, 2: 4, 3: 4}, [1, 2, 3], 125), ({1: 5, 2: 137, 3: 137}, [], 0), ({1: 4, 2: 137, 3: 137}, [1], 133),
    ({1: 37, 2: 137, 3: 137}, [], 0), ({1: 38, 2: 137, 3: 137}, [], 0)])
def test_a_repeat_counts_from_133_complete_games_and_there_may_be_none(full, lost, repeats, games):
    recs, _, replay = full
    out = S.analyse(drop(recs, lost), replay)
    assert (out["repeats_counted"], out["games"]) == (repeats, games)
    if repeats:
        assert out["claims"][0]["verdict"] == S.YES and out["claims"][0]["games_left_out"] == 137 - games
        for k, most in ((0, 1), (1, 2)):                                   # claim 2 can reach 2 per game
            total, gone = out["claims"][k]["diff"] * games, (137 - games) * most
            assert out["claims"][k]["mean_whatever_the_games_left_out_gave"] == pytest.approx(
                [(total - gone) / 137, (total + gone) / 137], abs=1e-3)
    else:
        assert {c["verdict"] for c in out["claims"]} == {S.NONE, "not tested"}
        assert out["what_we_write"] == " ".join(S.NO_VERDICT.format(i, S.FEW_GAMES) for i in (1, 2)) and "described" not in out
        assert set(out["share_of_wins"]["50 steps"].values()) == {None}       # no games is not 0%


def test_too_few_games_or_rooms_give_no_verdict():
    tab = {t: {c: Fraction(int(c == ("n", "none") and i % 3 > 0)) for c in S.CELLS} for i, t in enumerate(W.units())}
    f = S.CLAIMS[0][1]
    assert S.verdict(S.contrast(tab, f, S.ALPHA)) == S.YES
    assert S.verdict(S.contrast(dict(list(tab.items())[:124]), f, S.ALPHA)) == S.NONE
    few = {t: c for t, c in tab.items() if S.F.room(t) in {S.F.room(x) for x in list(tab)[:12]}}
    rooms = len({S.F.room(t) for t in few})
    assert rooms <= 12 and (S.contrast(few, f, 0.05)["ci"] is None) == (rooms < 11)
    one = {t: c for t, c in tab.items() if S.F.room(t) == S.F.room(NAMED)}
    assert S.contrast(one, f, 0.05)["ci"] is None and S.contrast(one, f, 0.05)["sign"] == 0
    assert S.contrast({}, f, 0.05)["ci"] is None


def test_equal_shares_from_different_fractions_count_as_equal():
    c = {("a", "retrieved_task"): Fraction(1), ("a", "none"): Fraction(2, 3), ("n", "retrieved_task"): Fraction(1, 3),
         ("n", "none"): Fraction(0)}
    assert (1 - 2 / 3) - (1 / 3 - 0) != 0 and S.extra_gain(c, "none") == 0
    out = S.contrast({t: c for t in W.units()}, lambda c: S.extra_gain(c, "none"), 0.05)
    assert out["better"] == out["worse"] == 0
    recs, _, _ = records(lambda w, x, i, rep: rep <= 2)
    assert set(S.table(recs, S.won_within(50), [1, 2, 3])[NAMED].values()) == {Fraction(2, 3)}


def test_the_earlier_gap_is_split_into_wording_and_games():
    """Named games win 8 of 10 as named and 5 as adjective; the harder adjective games 6 and 3."""
    own = {t: W.parse_goal(g["goal"])[0] for t, g in W.games().items()}
    share = {("n", "n"): 8, ("n", "a"): 5, ("a", "n"): 6, ("a", "a"): 3}
    tab = {t: {(w, x): Fraction(share[own[t], w], 10) for w, x in S.CELLS} for t in W.units()}
    out = S.boot(tab, S.split_of_the_gap(lambda c, w: c[w, "none"]), runs=200)
    assert {k: v["value"] for k, v in out.items()} == {"gap": -0.5, "wording": -0.3, "games": -0.2}
    assert out["gap"]["ci"] is None                                        # no spread between the games
    rng = random.Random(2)
    tab = {t: {c: Fraction(rng.randrange(4), 3) for c in S.CELLS} for t in W.units()}
    out = S.boot(tab, S.split_of_the_gap(lambda c, w: S.gain(c, w, "none")), runs=200)
    assert out["gap"]["value"] == pytest.approx(out["wording"]["value"] + out["games"]["value"], abs=2e-4)
    assert out["gap"]["ci"][0] < out["gap"]["value"] < out["gap"]["ci"][1]


def test_help_of_the_same_strength_gives_zero_on_the_scale_of_losses():
    p = {("n", "none"): .6, ("a", "none"): .1, ("n", "retrieved_task"): .8, ("a", "retrieved_task"): .55}
    tab = {t: {c: Fraction(str(p.get(c, .5))) for c in S.CELLS} for t in W.units()}
    out = {k: v["value"] for k, v in S.boot(tab, S.other_scales("none"), runs=50).items()}
    assert out["share of losses saved, adjective"] == out["share of losses saved, named action"] == 0.5
    assert out["share of losses saved, adjective minus named"] == 0
    assert out["log odds, adjective minus named"] == pytest.approx(1.417, abs=0.001)
    tab = {t: {c: Fraction(1) for c in S.CELLS} for t in W.units()}
    assert {v["value"] for v in S.boot(tab, S.other_scales("none"), runs=50).values()} == {None}


def test_the_groups_of_games():
    n = {k: sum(W.wording_of_examples(t) == k for t in W.units()) for k in ("nn", "aa", "an", "other")}
    assert n == {"nn": 38, "aa": 35, "an": 60, "other": 4}
    for t in W.units():
        goals = [W.goal_in(W.games()[t]["goal"], w) for w in "na"]
        assert W.same_goal_shown(t) == "".join(w for w, g in zip("na", goals) if g in W.goals_of_examples(t))
    size = {k: sum(map(f, W.units())) for k, f in S.groups().items()}
    assert (size["games written with the named action"], size["games written with the adjective"]) == (75, 62)
    assert [v for k, v in size.items() if k.startswith(("cleaning", "heating", "cooling"))] == [26, 65, 46]
    same = [v for k, v in size.items() if "goal" in k and "walkthrough" in k]
    assert len(same) == 4 and sum(same) == 137
    plan = (RULE_V2 / "WORDING_PLAN.md").read_text(encoding="utf-8")
    assert "| {} | {} | {} | {} |".format(*same) in plan


def test_the_limit_for_the_length_of_filler_and_card_is_the_one_of_the_plan():
    plan = " ".join((ROOT / "tools/alfworld_ladder/rule_v2/WORDING_PLAN.md").read_text(encoding="utf-8").split())
    assert "filler and card must be within 3% of the length of the walkthroughs" in plan and W.MAX_LENGTH_DIFF == 0.03


def test_the_tag_for_a_skipped_step_is_the_one_of_the_first_report():
    """Section 7 of the first report: 17, 20, 1 and 9 of 300 games of RULE-V2 on Qwen3-4B within 20 steps."""
    n = collections.Counter()
    for x in open(ROOT / "data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl", encoding="utf-8"):
        r = json.loads(x)
        r["metrics"]["goal_shown"] = re.search(r"goal:\s*(.*?)\s*\|", r["evidence"])[1]
        n[r["arm"]] += S.skipped_transform(20)(r)
    assert [n[x] for x in W.ARMS] == [17, 20, 1, 9]


def test_a_skipped_step_is_seen_in_both_wordings():
    for t in W.units():
        g = W.games()[t]["goal"]
        _, verb, obj, dest = W.parse_goal(g)
        put, do = f"move {obj} 1 to {dest} 1", f"{verb} {obj} 1 with sinkbasin 1"
        for w in "na":
            for actions, won_step, want in (([put], None, 1), ([put, do, put], None, 1), ([do, put], None, 0),
                                            ([do], None, 0), ([put, do, put], 3, 0), (["look"] * 20 + [put], None, 0)):
                r = {"actions": actions, "metrics": {"goal_shown": W.goal_in(g, w), "won_step": won_step}}
                assert S.skipped_transform(20)(r) == want, (g, w, actions)


def test_the_report_shows_the_skipped_steps(full):
    recs, _, replay = full
    bad = {t for i, t in enumerate(W.units()) if i % 2}
    changed = []
    for r in recs:
        _, w, t = W.split(r["unit"])
        if t in bad and w == "a" and r["arm"] == "none" and not r["metrics"]["won"]:
            _, _, obj, dest = W.parse_goal(W.games()[t]["goal"])
            r = {**r, "actions": [f"move {obj} 1 to {dest} 1", *r["actions"][1:]]}
        changed.append(r)
    out = S.analyse(changed, replay)["share_of_all_episodes_lost_after_a_skipped_transform"]["50 steps"]
    assert .3 < out["adjective, none"] < .5 and out["named action, none"] == 0
    assert out["named - adjective, none"]["sign"] == -1 and out["type_rule - none, adjective"]["sign"] == -1


# --- records that must not get a report ---------------------------------------------------------------------------------
SPOIL = {"memory": lambda r, m: m.update(suffix_sha256="0"),
         "filler of another length": lambda r, m: m.update(suffix_sha256=next(
             d for d in W._filled(None) if d != m["suffix_sha256"])),
         "memory of another arm": lambda r, m: m.update(suffix_sha256=W.sha(W.R.suffix(None, "v6"))),
         "sources": lambda r, m: r.update(memory_sources=[]),
         "goal": lambda r, m: r.update(evidence="goal: put a mug in shelf | won"),
         "wording": lambda r, m: m.update(wording="a" if m["wording"] == "n" else "n"),
         "history": lambda r, m: m.update(history_length=10),
         "won": lambda r, m: m.update(won=not m["won"]),
         "solved": lambda r, m: r.update(solved=not r["solved"]),
         "length": lambda r, m: m.update(steps=7),
         "test run": lambda r, m: r.update(unit="gw9" + r["unit"][3:])}


@pytest.mark.parametrize("spoil", [*SPOIL, "replay", "prompts", "missing replay", "twice", "same wrong memory everywhere",
                                   "same other length of filler everywhere"])
def test_a_spoiled_run_gets_no_report(full, spoil):
    recs, card, replay = list(full[0]), full[1], list(full[2])
    S.check_records(recs, card, replay)
    arm = "placebo" if "filler" in spoil else "retrieved_task"
    i = next(i for i, r in enumerate(recs) if r["arm"] == arm)
    chosen = [i]
    if spoil == "same wrong memory everywhere":
        task = W.split(recs[i]["unit"])[2]
        chosen = [k for k, r in enumerate(recs) if W.split(r["unit"])[2] == task and r["arm"] == "retrieved_task"]
        assert len(chosen) == 6
    elif spoil == "same other length of filler everywhere":                # filler too, but not what `equiv` noted
        chosen = [k for k, r in enumerate(recs) if r["arm"] == "placebo"]
        good = recs[i]["metrics"]["suffix_sha256"]
        other = next(d for d in W._filled(None) if d != good)
    for k in chosen:
        r = json.loads(json.dumps(recs[k]))
        if spoil in SPOIL:
            SPOIL[spoil](r, r["metrics"])
        elif "length" in spoil:
            r["metrics"]["suffix_sha256"] = other
        elif len(chosen) > 1:
            other = next(t for t in W.units() if W.planned_text(t, "retrieved_task")[0] != r["memory_sources"])
            r["memory_sources"], text = W.planned_text(other, "retrieved_task")
            r["metrics"]["suffix_sha256"] = next(iter(text))
        recs[k], replay[k] = r, {**replay[k], "unit": r["unit"], "record_sha256": W.C.record_digest(r)}
    if spoil == "replay":
        replay[i] = {**replay[i], "ok": False}
    elif spoil == "prompts":
        replay[i] = {**replay[i], "prompts_ok": False}
    elif spoil == "missing replay":
        replay.pop()
    elif spoil == "twice":
        recs.append(recs[1])
    with pytest.raises(ValueError):
        S.check_records(recs, card, replay)


def test_an_instrument_error_or_another_card_gets_no_report(full):
    recs, card, replay = full
    S.check_records(recs, card, replay, [{"kind": "episode", "error": "E"}])
    with pytest.raises(ValueError, match="instrument"):
        S.check_records(recs, card, replay, [{"kind": "episode", "error": "E"}, {"kind": "instrument", "error": "E"}])
    for bad in ({"server": {**card["server"], "args": W.server_args(NINE)[:-2]}}, {"parallel": 64},
                {"server": {**card["server"], "gpu": CARD_LINE}},
                {"server": {**card["server"], "gpu": "\n".join([CARD_LINE] * 4)}},
                {"server": {**card["server"], "gpu": f"{CARD_LINE}\n{CARD_LINE.replace('3090', '4090')}"}},
                {"vllm_version": "0.1"}, {"runner": "0"},
                {"prompt_settings": {**W.PROMPT_SETTINGS, "k": 3}}, {"batch_sha256": "0"}, {"games_sha256": "0"},
                {"weights": {**card["weights"], "sha256": {}}}, {"weights": {**card["weights"], "revision": ["x"]}},
                {"equiv": {**card["equiv"], "ok": False}}, {"equiv": {**card["equiv"], "games": 0}},
                {"text_files_sha256": {}}, {"text_files_sha256": {"tokenizer.json": "other"}},
                {"equiv": {**card["equiv"], "texts": {}}}):
        with pytest.raises(ValueError):
            S.check_card({**card, **bad})


@pytest.mark.parametrize("model", W.MODELS)
def test_the_server_is_started_as_in_the_earlier_run_with_a_copy_on_each_card(model):
    args = W.server_args(model)
    for flag, value in {**W.MODELS[model]["server_args"], "--data-parallel-size": "2"}.items():
        assert args.count(flag) == 1 and args[args.index(flag) + 1] == value
    S.check_card(card_of(model))


def test_the_next_model_depends_on_the_technical_check_and_never_on_wins(full):
    recs, card, replay = full
    good = S.technical(recs, card, replay, [])
    assert good["technically_correct"] and good["complete_games"] == 137
    flat = records(lambda w, x, i, rep: False)                             # not one win
    assert S.technical(*flat, []) == good
    assert S.analyse(flat[0], flat[2])["what_we_write"] == " ".join(S.NO_VERDICT.format(i, S.NO_SPREAD) for i in (1, 2))
    assert S.technical(recs, card, replay, [{"kind": "http_400"}] * 2)["errors_by_kind"] == {"http_400": 2}
    assert not S.technical(recs, card, replay, [{"kind": "instrument", "error": "E"}])["technically_correct"]
    assert not S.technical(recs, card, [{**replay[0], "ok": False}, *replay[1:]], [])["technically_correct"]
    few = drop(recs, {1: 5, 2: 5, 3: 5})
    keep = {(r["unit"], r["arm"]) for r in few}
    out = S.technical(few, card, [x for x in replay if (x["unit"], x["arm"]) in keep], [])
    assert out["problem"] is None and not out["technically_correct"]


def write(path, rows):
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")


def test_the_report_command(full, tmp_path, capsys):
    recs, card, replay = full
    rec, c = tmp_path / "r.jsonl", tmp_path / "card.json"

    def report(*more, card=card, recs=recs, errors=()):
        c.write_text(json.dumps(card), encoding="utf-8")
        pathlib.Path(f"{rec}.card").write_text(W.R.sha256(str(c)) + "\n", encoding="utf-8")
        write(rec, recs)
        keep = {(r["unit"], r["arm"]) for r in recs}
        write(pathlib.Path(f"{rec}.replay.jsonl"), [x for x in replay if (x["unit"], x["arm"]) in keep])
        write(pathlib.Path(f"{rec}.errors.jsonl"), errors)
        S.main(["report", "--records", str(rec), "--card", str(c), "--json", str(tmp_path / "o.json"), *more])
        return json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))
    out = report()
    assert out["changed_files"] is None and out["jobs"]["never_finished"] == 0
    with pytest.raises(SystemExit, match="never|neither played"):
        report(recs=recs[:-1])
    assert report("--stopped", "money", recs=recs[:-1])["stopped"] == "money"
    lost = [{**{k: recs[0][k] for k in ("unit", "arm", "seed")}, "kind": "episode", "error": "E"}] * 3
    assert report(recs=recs[1:], errors=lost)["jobs"]["given_up_after_3_errors"] == 1
    old = {**card, "frozen_files": {**card["frozen_files"], "WORDING_PLAN.md": "0"}}
    with pytest.raises(SystemExit, match="WORDING_PLAN"):
        report(card=old)
    assert report("--changed", "a mistake", card=old)["changed_files"]["why"] == "a mistake"
    with pytest.raises(SystemExit, match="instrument"):
        report(errors=[{**lost[0], "kind": "instrument"}])
    for command in (["technical"], ["report", "--json", str(tmp_path / "o.json")]):
        def again(command=command):
            return S.main([*command, "--records", str(rec), "--card", str(c)])
        report()
        assert again() == 0
        for spoil in ("{}.INSTRUMENT", "{}.card"):                         # a marker appears, the card is another
            report()
            pathlib.Path(spoil.format(rec)).write_text("0\n", encoding="utf-8")
            with pytest.raises(SystemExit, match="instrument|card"):
                again()
            pathlib.Path(f"{rec}.INSTRUMENT").unlink(missing_ok=True)
        report()
        pathlib.Path(f"{rec}.card").unlink()
        with pytest.raises(SystemExit):
            again()
        report("--changed", "a mistake", card=old)
        with pytest.raises(SystemExit, match="WORDING_PLAN"):
            again()
    capsys.readouterr()


def test_the_smallest_difference_that_is_found(monkeypatch):
    asked = []

    def fake(runs, seed, scenarios, repeats):
        (model, p), = scenarios
        asked.append((model, p))
        one, two = p[0] - p[1], (p[3] - p[1]) - (p[2] - p[0])
        return [{"claim 1": float(one >= .1149), "claim 2": float(two >= .1349)}]
    monkeypatch.setattr(S, "power", fake)
    got = {(x["model"], x["claim"]): x["smallest_points"] for x in S.smallest(1)}
    assert got == {(m, c): v for m in S.STARTS for c, v in (("claim 1", 12), ("claim 2", 14))}
    assert all(0 <= x <= 1 for _, p in asked for x in p)


def test_power_finds_large_effects_and_no_invented_ones():
    none, filler, large = S.power(runs=30, scenarios=[S.SCENARIOS[i] for i in (0, 4, 6)], repeats=(3,))
    assert filler["claim 3"] > 0.9 and filler["2, 3 and 4"] <= 0.1         # the filler does all of it
    assert none["claim 1"] <= 0.1 and none["claim 2"] <= 0.1 and none["covered, claim 1"] > 0.85
    assert large["2, 3 and 4"] > 0.9 and large["true"]["claim 1"] == 0.5


# --- the real commands with a process pool, an invented game and an invented model -----------------------------------------
DRIVER = '''
"""wording_agent.py as the main program, with other digests for the invented games and recorded episodes."""
import json, os, sys
path = sys.argv.pop(1)
sys.path.insert(0, os.path.dirname(path))
__file__ = path
exec(compile(open(path, encoding="utf-8").read().split('if __name__ == "__main__":')[0], path, "exec"), globals())
for k, v in json.load(open(os.environ["TEST_DIGESTS"])).items():
    setattr(C if k == "FILES_SHA256" else sys.modules["__main__"], k, v)
V.EPISODES_PER_WORKER = 3
if sys.argv[1] == "invent-archive":
    load_instrument()
    with open(sys.argv[3], "w") as f:
        for t in sorted(games()):
            for arm in ARCHIVE_ARMS:
                g = open_game(sys.argv[2], t, 50)
                obs, info = g.reset()
                p = R.base_prompt(0, g.goal, [], first_view(obs), info["admissible_commands"], "v6")
                p += next(iter(planned_text(t, arm)[1].values()))
                acts = [f"take {g.obj} 1 from shelf 1", f"{g.verb} {g.obj} 1 with sinkbasin 1", f"move {g.obj} 1 to {g.dest} 1"]
                f.write(json.dumps({"unit": f"cf1~{t}", "arm": arm, "actions": acts, "metrics": {
                    "prompt_sha256_step0": sha(p), "max_steps": 50, "prompt": "v6", "steps": 3, "won_step": 3}}) + "\\n")
    sys.exit(0)
sys.exit(main())
'''
FAKE_TEXTWORLD = '''
import json, os, pathlib
from invented_game import Game


def register_game(path, *a, max_episode_steps=50, **k):
    return json.dumps([path, max_episode_steps])


def make(env_id):
    path, n = json.loads(env_id)
    doc = json.load(open(path))
    crashes = pathlib.Path(path + ".crashes")
    if crashes.exists() and int(crashes.read_text()) > len(list(crashes.parent.glob("tried*"))):
        (crashes.parent / f"tried-{os.getpid()}-{os.urandom(4).hex()}").touch()
        raise RuntimeError("the game crashed")
    return Game(doc["goal"], n, doc.get("fault"))
'''


class Model(BaseHTTPRequestHandler):
    down = False

    def log_message(self, *a):
        pass

    def send(self, doc, code=200):
        body = json.dumps(doc).encode()
        self.send_response(500 if Model.down else code)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.send({"/version": {"version": "0.33.0"}, "/v1/models": {"data": [{"id": NINE, "root": NINE}]}}.get(self.path, {}))

    def do_POST(self):
        doc = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/tokenize":
            return self.send({"count": len(doc["prompt"].split())})
        offered = re.findall(r"'([^'\n]+)'", re.search(r"current situation are: \[(.*?)\]\.", doc["messages"][0]["content"],
                                                       re.S)[1])
        done = " using the sinkbasin 1." in doc["messages"][0]["content"].split("Here are some task")[0]
        act = next((x for x in offered if x.startswith("move" if done else ("clean", "heat", "cool"))), offered[0])
        self.send({"choices": [{"message": {"content": f"<action>{act}</action>"}, "finish_reason": "stop"}],
                   "usage": {"prompt_tokens": 1, "completion_tokens": 1}})


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the run needs fork (Linux)")
def test_the_whole_run_with_processes_errors_restarts_and_replay(tmp_path):
    lib, data = tmp_path / "lib", tmp_path / "data"
    for name, text in {"textworld/__init__.py": "def EnvInfos(**k): return None", "textworld/gym.py": FAKE_TEXTWORLD,
                       "alfworld/__init__.py": "", "alfworld/agents/__init__.py": "",
                       "alfworld/agents/environment/__init__.py": "", "invented_game.py": GAME,
                       "alfworld/agents/environment/alfred_tw_env.py": "AlfredDemangler = AlfredInfos = lambda *a: None",
                       "tokenizers.py": textwrap.dedent('''
                           class Tokenizer:
                               from_file = classmethod(lambda cls, p: cls())
                               def encode(self, text):
                                   self.ids = text.split()
                                   return self''')}.items():
        (lib / name).parent.mkdir(parents=True, exist_ok=True)
        (lib / name).write_text(text, encoding="utf-8")
    for g in W.C.games():
        p = data / g["task"]
        p.mkdir(parents=True)
        (p / "game.tw-pddl").write_text(json.dumps({"goal": g["goal"]}))
    server = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    info, digests, driver = tmp_path / "server.json", tmp_path / "digests.json", tmp_path / "driver.py"
    pins = W.MODELS[NINE]
    driver.write_text(DRIVER)
    info.write_text(json.dumps({"model": NINE, "revision": pins["revision"], "sha256": pins["sha256"], "gpu_id": "1",
                                "gpu": f"{CARD_LINE}\n{CARD_LINE}", "args": W.server_args(NINE), "versions": {},
                                "text_files": {"tokenizer.json": W.R.sha256(str(driver))}}))
    env = {**os.environ, "PYTHONPATH": str(lib), "LADDER_VLLM": f"http://127.0.0.1:{server.server_port}",
           "LADDER_MODEL": NINE, "LADDER_SERVER_INFO": str(info), "LADDER_EQUIV": str(tmp_path / "equiv.json"),
           "TEST_DIGESTS": str(digests), "PYTHONDONTWRITEBYTECODE": "1"}

    def cli(*argv, code=0):
        r = subprocess.run([sys.executable, str(driver), str(SRC / "wording_agent.py"), *map(str, argv)], env=env,
                           cwd=tmp_path, capture_output=True, text=True, timeout=300)
        assert r.returncode == code, (argv, r.returncode, r.stdout[-1500:], r.stderr[-1500:])
        return r.stdout + r.stderr

    def files_digest():
        h = hashlib.sha256()
        for t in W.C.units():
            h.update(W.R.sha256(str(data / t / "game.tw-pddl")).encode())
        return h.hexdigest()
    d = {"FILES_SHA256": files_digest(), "TEST_GAMES": 3}
    digests.write_text(json.dumps(d))
    cli("invent-archive", data, "archive.jsonl")
    cli("equiv", "--records", "archive.jsonl", "--data-root", data, "--tokenizer", driver, "--out", "equiv.json", code=1)
    d["ARCHIVE_SHA256"] = W.R.sha256(str(tmp_path / "archive.jsonl"))
    digests.write_text(json.dumps(d))
    cli("batch", "--out", "batch.jsonl", "--test")
    assert "Error" in cli("card", "--batch", "batch.jsonl", "--out", "card.json", "--parallel", 2, code=1)  # no check yet
    cli("equiv", "--records", "archive.jsonl", "--data-root", data, "--tokenizer", driver, "--out", "equiv.json")
    doc = json.loads((tmp_path / "equiv.json").read_text())
    assert doc["ok"] and (doc["games"], doc["episodes"]) == (137, 274)
    cli("card", "--batch", "batch.jsonl", "--out", "card.json", "--parallel", 2)

    jobs = [json.loads(x) for x in (tmp_path / "batch.jsonl").read_text().splitlines()]
    fine, twice, always = list(dict.fromkeys(j["task"] for j in jobs))
    (data / twice / "game.tw-pddl.crashes").write_text("2")
    (data / always / "game.tw-pddl.crashes").write_text("999")
    run = ("run", "--batch", "batch.jsonl", "--card", "card.json", "--data-root", data, "--out", "r.jsonl")
    assert "parallel differs" in cli(*run, "--parallel", 3, code=1)
    codes = []
    for _ in range(12):                                          # the loop that the plan asks for
        r = subprocess.run([sys.executable, str(driver), str(SRC / "wording_agent.py"), *map(str, run), "--parallel", "2"],
                           env=env, cwd=tmp_path, capture_output=True, text=True, timeout=300)
        codes.append(r.returncode)
        if r.returncode in (0, 7):
            break
        assert r.returncode in (3, 6), r.stdout + r.stderr
    assert codes[-1] == 7 and len(codes) > 2
    recs, errors = W.V.read_jsonl(str(tmp_path / "r.jsonl")), W.V.read_jsonl(str(tmp_path / "r.jsonl.errors.jsonl"))
    keys = [(r["unit"], r["arm"]) for r in recs]
    assert len(keys) == len(set(keys)) == 16
    assert {W.split(u)[2] for u, _ in keys} == {twice, fine}     # two crashes and a success give one record
    assert {(W.split(u)[1], x) for u, x in keys if W.split(u)[2] == fine} == set(S.CELLS)
    n = [sum(W.split(e["unit"])[2] == t for e in errors) for t in (twice, always)]
    assert n == [2, 24] and {e["kind"] for e in errors} == {"episode"}
    assert all(r["metrics"]["won"] and r["metrics"]["steps"] == 3 for r in recs)
    out = cli("replay", "--records", "r.jsonl", "--data-root", data, "--workers", 2)
    assert "16/16 episodes reproduce" in out and "16/16 episodes were sent the planned prompts" in out
    assert "nothing to replay" in cli("replay", "--records", "empty.jsonl", "--data-root", data, code=1)

    d["TEST_GAMES"] = 1                                          # a server that is gone uses up no try
    digests.write_text(json.dumps(d))
    cli("batch", "--out", "one.jsonl", "--test")
    one = [json.loads(x) for x in (tmp_path / "one.jsonl").read_text().splitlines()]
    assert {j["task"] for j in one} == {fine}
    cli("card", "--batch", "one.jsonl", "--out", "one.json", "--parallel", 2)
    again = ("run", "--batch", "one.jsonl", "--card", "one.json", "--data-root", data, "--parallel", 2)
    write(tmp_path / "s.jsonl.errors.jsonl", [])
    (tmp_path / "s.jsonl.card").write_text(W.R.sha256(str(tmp_path / "one.json")) + "\n")
    write(tmp_path / "s.jsonl.errors.jsonl", [{**{k: j[k] for k in ("unit", "arm", "seed")}, "error": "E",
                                               "kind": "infrastructure"} for j in one for _ in range(5)])
    cli(*again, "--out", "s.jsonl")
    assert len(W.V.read_jsonl(str(tmp_path / "s.jsonl"))) == 8

    (data / fine / "game.tw-pddl").write_text(json.dumps({"goal": W.games()[fine]["goal"], "fault": "goal without its line"}))
    d["FILES_SHA256"] = files_digest()
    digests.write_text(json.dumps(d))
    assert "INSTRUMENT ERROR" in cli(*again, "--out", "t.jsonl", code=8)
    before = len(W.V.read_jsonl(str(tmp_path / "t.jsonl.started.jsonl")))
    assert before < 8 and (tmp_path / "t.jsonl.STOP").exists()
    (tmp_path / "t.jsonl.STOP").unlink()
    cli(*again, "--out", "t.jsonl", code=8)                      # not even without the STOP file
    assert len(W.V.read_jsonl(str(tmp_path / "t.jsonl.started.jsonl"))) == before
    server.shutdown()
