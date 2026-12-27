"""CPU tests of "rule, places, or both" (tools/alfworld_ladder/rule_v2/BOTH_PARTS_PLAN.md): no GPU, no model, no ALFWorld.
The run is tested as a whole with an invented game and an invented model server."""
import collections
import hashlib
import http.server
import importlib
import json
import math
import os
import pathlib
import random
import re
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
RULE_V2 = ROOT / "tools" / "alfworld_ladder" / "rule_v2"
SRC = RULE_V2 / "src"
PLAN = (RULE_V2 / "BOTH_PARTS_PLAN.md").read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def code():
    """Both modules in a private import, so that other test modules keep their own copies of the shared runners."""
    names = ("both_parts_analysis", "both_parts_agent", "places_agent", "place_lists", "rule_agent", "stale_blocks",
             "rule_derive", "guarded_run", "relevance_agent")
    before, path = {n: sys.modules.pop(n, None) for n in names}, list(sys.path)
    sys.path.insert(0, str(SRC))
    try:
        yield importlib.import_module("both_parts_analysis")
    finally:
        sys.path[:] = path
        for n in names:
            sys.modules.pop(n, None)
            if before[n] is not None:
                sys.modules[n] = before[n]


# --- the list of plays ------------------------------------------------------------------------------------------------
def test_games_are_new_and_as_the_plan_says(code):
    B = code.B
    games = B.games()
    tasks = {g["task"] for g in games}
    old = set(B.RULE_V2_UNITS())
    assert len(tasks) == 137 and not tasks & old
    assert not {t.split("/")[1] for t in tasks} & {t.split("/")[1] for t in old}, "not even a family is shared"
    kinds = collections.Counter(t.split("pick_")[1].split("_")[0] for t in tasks)
    assert kinds == {"clean": 65, "cool": 46, "heat": 26}
    assert "cleaning (65), cooling (46) or heating (26)" in PLAN
    assert len({code.room_of(t) for t in tasks}) == 37 and "in 37 rooms" in PLAN
    lists = B.P.lists()
    assert all(B.P.P.sentence(lists, B.P.target_of(t)) for t in tasks), "every object has a place list"
    assert len(code.groups(sorted(tasks))["place list right"]) == 112 and "is right in 112 games" in PLAN
    assert sum(g["two_places"] for g in games) == 7


def test_every_game_has_every_arm_three_times_and_the_trial_stays_outside(code):
    B = code.B
    jobs = B.jobs()
    assert len(jobs) == 1644 == len({(j["unit"], j["arm"]) for j in jobs}) and "**1,644 plays**" in PLAN
    n = collections.Counter((j["task"], j["arm"]) for j in jobs)
    assert set(n.values()) == {3} and len(n) == 137 * 4
    for i in range(0, len(jobs), 4):                                       # the four arms of a play stand together
        assert len({j["unit"] for j in jobs[i:i + 4]}) == 1 and {j["arm"] for j in jobs[i:i + 4]} == set(B.ARMS)
    first = collections.Counter(jobs[i]["arm"] for i in range(0, len(jobs), 4))
    assert set(first) == set(B.ARMS) and min(first.values()) > 70, first                                 # no arm always goes first
    trial = B.jobs(trial=True)
    assert len(trial) == 20 and not {j["task"] for j in trial} & {j["task"] for j in jobs}
    assert not {j["unit"] for j in trial} & {j["unit"] for j in jobs}


def test_the_code_is_the_pinned_one(code, monkeypatch):
    B = code.B
    assert set(B.code()) == {"both_parts_agent.py", "guarded_run.py", "relevance_agent.py"}
    monkeypatch.setitem(B.SOURCES, "places_agent.py", "0" * 64)
    with pytest.raises(ValueError, match="places_agent.py"):
        B.code()


# --- the four texts ---------------------------------------------------------------------------------------------------
def test_the_arms_differ_only_in_the_rule_and_the_sentence(code, monkeypatch):
    B = code.B
    monkeypatch.setattr(B.A, "count_tokens", lambda text: len(text.split()))
    B.A.init("unused", B.R.V6_BANK, None)
    B.R.load_rules()
    filler = set(B.A._filler_lines())
    for g in random.Random(1).sample(B.games(), 25):
        text = {a: B.P.select(g["task"], g["goal"], a, 0, "v6") for a in B.ARMS}
        rule = B.R.STATE["rules"][B.A.ttype_of(g["task"])]["text"]
        sentence = B.P.P.sentence(B.P.lists(), g["target"])
        shown = {"placebo": "", "type_rule": rule, "places_only": sentence, "rule_places": rule + "\n" + sentence}
        for a, s in text.items():
            lines = [x for x in s["block"].split("\n") if x and not re.fullmatch(r"Retrieved Item \d+:", x)]
            assert "\n".join(x for x in lines if x not in filler) == shown[a], (a, g["task"])
            assert abs(s["metrics"]["block_length_diff"]) <= B.MAX_LENGTH_DIFF
            assert s["sources"] == []


# --- the verdict ------------------------------------------------------------------------------------------------------
GUARDED = hashlib.sha256((RULE_V2.parent / "guarded_run.py").read_bytes()).hexdigest()[:12]


def record(job: dict, won, **metrics) -> dict:
    m = {"won": won is not None, "won_step": won, "steps": won or 50, "model": "m", "block_length_diff": 0.0, "truncated": 0,
         "temperature": 0.7, "max_tokens": 2048, "min_tokens": 8, "history_length": 50, "prompt": "v6", "t_star": 20,
         "max_steps": 50, "guarded_run": GUARDED}
    return {"unit": job["unit"], "arm": job["arm"], "seed": 0, "solved": won is not None and won <= 20,
            "actions": ["look"] * (won or 50),
            "metrics": {**m, **metrics}}


def play(code, chance: dict, seed: int = 0) -> list:
    rng = random.Random(seed)
    return [record(j, 10 if rng.random() < chance[j["arm"]] else None) for j in code.B.jobs()]


@pytest.mark.parametrize("filler, rule, places, both, name, help_, room, better", [
    (0.10, 0.35, 0.15, 0.75, "more", True, True, True),
    (0.10, 0.40, 0.40, 0.40, "less", True, True, False),
    (0.20, 0.40, 0.40, 0.20, "less", False, True, False),                  # two good hints that cancel out
    (0.20, 0.75, 0.75, 0.80, "less", True, False, False),                  # above 90%: said, but the verdict stays
    (0.65, 0.75, 0.75, 0.76, "less", True, True, False),                   # a strong model does not count for the prediction
    (0.10, 0.70, 0.02, 0.75, "more", True, True, False),                   # a surplus, yet the rule alone does as well
])
def test_invented_models_get_the_verdict_they_were_built_for(code, filler, rule, places, both, name, help_, room, better):
    o = code.report(play(code, dict(zip(code.ARMS, (filler, rule, places, both)))))
    assert o["verdict"] == name
    assert o["notes"] == {"both_help": help_, "room": room, "counts_for_the_prediction": help_ and room and filler < 0.4,
                          "both_beat_each_single": better}
    assert f"VERDICT (surplus within 20 steps): {name}." in code.text(o)


def test_the_surplus_is_the_one_of_the_plan(code):
    recs = play(code, {"placebo": 0.1, "type_rule": 0.4, "places_only": 0.2, "rule_places": 0.7})
    share = {a: sum(r["metrics"]["won"] for r in recs if r["arm"] == a) / 411 for a in code.ARMS}
    want = share["rule_places"] - share["type_rule"] - share["places_only"] + share["placebo"]
    assert math.isclose(code.report(recs)["within 20"]["contrasts"]["surplus"]["diff"], want)


def test_a_win_after_step_20_counts_only_at_50(code):
    jobs = code.B.jobs()
    recs = [record(j, 21 if j["arm"] == "rule_places" else None) for j in jobs]
    o = code.report(recs)
    assert o["within 20"]["won"]["rule_places"] == 0 and math.isclose(o["within 50"]["won"]["rule_places"], 1)
    recs = [record(j, 20 if j["arm"] == "rule_places" else None) for j in jobs]
    assert math.isclose(code.report(recs)["within 20"]["won"]["rule_places"], 1)


def test_the_surplus_at_20_minus_50_is_paired(code):
    recs = [record(j, (15 if j["unit"][2] == "1" else 30) if j["arm"] == "rule_places" else None) for j in code.B.jobs()]
    late = code.report(recs)["surplus_20_minus_50"]
    assert math.isclose(late["diff"], 1 / 3 - 1) and late["ci"][1] - late["ci"][0] < 1e-9


def test_the_verdict_table_has_no_gap(code):
    for ci, name in (([0.001, 0.2], "more"), ([-0.2, -0.001], "less"), ([-0.05, 0.079], "no large surplus"),
                     ([-0.05, 0.08], "open"), ([0.0, 0.079], "no large surplus"), ([-0.2, 0.0], "no large surplus")):
        assert code.verdict(ci)[0] == name, ci
    for name in ("More", "Less", "No large surplus", "Open"):
        assert f"**{name}.**" in PLAN
    assert "below +8 points" in PLAN and code.SMALL == 0.08 and "above 90% of the games" in PLAN and code.ROOM == 0.90


def test_two_independent_links_give_a_surplus_in_points_but_not_in_chances(code):
    e = code.expected({"placebo": 0.1, "type_rule": 0.4, "places_only": 0.2, "rule_places": 0.8})
    assert math.isclose(e["sum"], 0.5) and math.isclose(e["chances"], 0.8) and 0.5 < e["odds"] < 0.8
    assert code.expected({"placebo": 0.0, "type_rule": 0.4, "places_only": 0.2})["odds"] is None
    assert code.expected({"placebo": 0.1, "type_rule": 0.5, "places_only": 0.3})["chances"] is None   # 150%
    assert code.expected({"placebo": 0.1, "type_rule": 0.4, "places_only": 0.0})["chances"] == 0


def test_the_interval_is_cr1_with_t(code):
    """Twelve rooms of unequal size; the expected numbers come from numpy and scipy, not from this code."""
    tasks = [f"train/pick_cool_then_place_in_recep-Pan-None-Shelf-{room}/trial_{k}" for room in range(1, 13) for k in range(room)]
    score = {a: dict.fromkeys(tasks, 0.0) for a in code.ARMS}
    for t in tasks:
        room, k = int(code.room_of(t)) - 1, int(t.rsplit("_", 1)[1])
        score["rule_places"][t] = ((room * 7 + k * 3) % 4) / 3
    c = code.contrast(score, code.SURPLUS, tasks)
    assert c["games"] == 78 and c["rooms"] == 12 and abs(c["diff"] - 0.4871795) < 1e-7
    assert abs(c["ci"][0] - 0.4379832) < 2e-5 and abs(c["ci"][1] - 0.5363758) < 2e-5
    assert abs(code.t975(36) - 2.028094) < 1e-4


def test_rooms_are_grouped(code):
    """Forty copies of the same room are no evidence of forty rooms."""
    tasks = [g["task"] for g in code.B.games()]
    score = {a: {t: 0.0 for t in tasks} for a in code.ARMS}
    rng, by_room = random.Random(3), {}
    for t in tasks:
        score["rule_places"][t] = by_room.setdefault(code.room_of(t), float(rng.random() < 0.5))
    ci = code.contrast(score, code.SURPLUS, tasks)["ci"]
    p = code.mean(score, "rule_places", tasks)
    alone = 2 * 1.96 * math.sqrt(p * (1 - p) / len(tasks))
    assert ci[1] - ci[0] > 1.5 * alone


@pytest.mark.parametrize("spoil, message", [
    (lambda r: r.pop(), "1 plays are missing"),
    (lambda r: r.append(r[0]), "1 appear twice"),
    (lambda r: r[0].update(unit="bp9~x"), "1 are not in the plan"),
    (lambda r: r[0]["metrics"].update(model="another"), "records come from"),
    (lambda r: r[0]["metrics"].update(temperature=0.0), "was played with"),
    (lambda r: r[0]["metrics"].update(prompt="hard"), "was played with"),
    (lambda r: r[0]["metrics"].update(block_length_diff=0.05), "another length"),
    (lambda r: r[0]["metrics"].update(won=True, won_step=None), "contradicts itself"),
    (lambda r: r[0]["metrics"].update(won=True, won_step=51, steps=51), "contradicts itself"),
    (lambda r: next(x for x in r if not x["solved"])["metrics"].update(won=True, won_step=7), "contradicts itself"),
    (lambda r: next(x for x in r if not x["solved"]).update(actions=["look"]), "contradicts itself"),
    (lambda r: next(x for x in r if x["solved"]).update(solved=False), "contradicts itself"),
    (lambda r: r[0].update(seed=1), "1 plays are missing"),
    (lambda r: r[0]["metrics"].pop("guarded_run"), "without this guarded_run"),
])
def test_no_verdict_from_spoiled_records(code, spoil, message):
    recs = play(code, dict.fromkeys(code.ARMS, 0.5))
    spoil(recs)
    with pytest.raises(ValueError, match=message):
        code.report(recs)


def test_no_verdict_without_the_card_and_the_replay_of_these_records(code, tmp_path):
    B, path = code.B, tmp_path / "r.jsonl"
    recs = play(code, dict.fromkeys(code.ARMS, 0.5))
    card = {"setup": "A", "program": B.PROGRAM, "model": "m", "game_files_sha256": B.GAME_FILES_SHA256, "settings": {**B.SETTINGS, **B.FIXED}}
    for r in recs:
        r["metrics"]["card_sha256"] = B.digest(card)

    def files(card=card, replay=recs, same=True):
        path.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
        (tmp_path / "r.jsonl.card.json").write_text(json.dumps(card), encoding="utf-8")
        (tmp_path / "r.jsonl.replay.jsonl").write_text(
            "".join(json.dumps({"same": same, "record_sha256": B.digest(r)}) + "\n" for r in replay), encoding="utf-8")
        code.main([str(path), "--json", str(tmp_path / "o.json")])
    files()
    assert json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["plays"] == 1644
    with pytest.raises(SystemExit, match="choose another name"):
        code.main([str(path), "--json", str(path)])
    for bad, message in (({"card": {**card, "model": "another"}}, "belongs to another run"),
                         ({"card": {**card, "setup": "B"}}, "not all made under this card"), ({"same": False}, "another result"),
                         ({"replay": recs[:-1]}, "play these records again"), ({"replay": recs[::-1]}, "play these records again")):
        with pytest.raises(SystemExit, match=message):
            files(**bad)
    (tmp_path / "r.jsonl.replay.jsonl").unlink()
    with pytest.raises(SystemExit, match="play these records again"):
        code.main([str(path)])


def test_the_power_table_of_the_plan(code):
    def phi(x):
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))
    se, t = 3.64 * math.sqrt(151 / 137), code.t975(36)                      # 151 old games, 137 here
    rows = re.findall(r"^\| \+([\d.]+) \| (0\.\d+) \|$", PLAN, re.M)
    assert [x for x, _ in rows] == ["5", "8", "10", "13.5"]
    for surplus, power in rows:
        assert abs(phi(float(surplus) / se - t) - float(power)) < 0.011, surplus
    assert 0.5 < phi(8 / se - t) < 0.55 and "in about 5 of 10 runs" in PLAN


# --- the whole run, with an invented game and model -------------------------------------------------------------------
STUBS = {
    "textworld/__init__.py": "import time\ntime.sleep = lambda s: None      # no waiting after a failed call\nclass EnvInfos:\n    def __init__(self, **k): pass\n",
    "textworld/gym.py": '''
import json
class Env:
    """The object is on the shelf. Only `win now` wins; the model says it when it saw what it needs."""
    def __init__(self, path): self.path = path
    def info(self): return {"won": self.won, "admissible_commands": ["look", "win now"]}
    def reset(self):
        self.won, self.n = False, 0
        goal = json.load(open(self.path))["goal"]
        return f"-= Welcome to TextWorld, ALFRED! =-\\n\\nYou are in a room.\\n\\nYour task is to: {goal}", self.info()
    def step(self, action):
        self.n += 1
        self.won = action == "win now"
        return "You see nothing special.", 0, self.won or self.n >= 50, self.info()
    def close(self): pass
def register_game(path, infos, max_episode_steps, wrappers):
    assert max_episode_steps == 50
    return path
def make(path): return Env(path)
''',
    "alfworld/__init__.py": "", "alfworld/agents/__init__.py": "", "alfworld/agents/environment/__init__.py": "",
    "alfworld/agents/environment/alfred_tw_env.py": "class AlfredDemangler: pass\nclass AlfredInfos: pass\n",
}
DRIVER = """
import json, os, sys
sys.path.insert(0, sys.argv.pop(1))
import both_parts_agent as B
root, short = sys.argv.pop(1), int(sys.argv.pop(1))
B.GAME_FILES_SHA256 = B.game_files(root)
if short:                                   # a short list instead of 1,644 plays
    full = B.jobs
    B.jobs = lambda trial=False: full(trial) if trial else full()[:short]
sys.exit(B.main(sys.argv[1:]))
"""


class Model(http.server.BaseHTTPRequestHandler):
    down, wins, template, slow = False, True, [1, 2], 0.0

    def log_message(self, *a):
        pass

    def answer(self, doc, status=200):
        body = json.dumps(doc).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer({"version": "0"} if self.path == "/version" else
                    {"data": [{"id": "fake", "max_model_len": 16384, "root": "company/fake"}]})

    def do_POST(self):
        body, cls = json.loads(self.rfile.read(int(self.headers["Content-Length"]))), type(self)
        if self.path == "/tokenize":
            return self.answer({"tokens": cls.template} if "messages" in body else {"count": len(body["prompt"].split())})
        if cls.down:
            return self.answer({"error": "down"}, 400)
        threading.Event().wait(cls.slow)
        prompt = body["messages"][0]["content"]
        knows = cls.wins and "Procedure (the steps" in prompt and "Places where the object" in prompt
        text = f"<think>x</think><action>{'win now' if knows else 'look'}</action>"
        return self.answer({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 1, "completion_tokens": 1}})


@pytest.fixture()
def lab(tmp_path, code):
    for name, text in STUBS.items():
        p = tmp_path / "stubs" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    known = json.loads(pathlib.Path(code.B.TRIAL_GOALS).read_text(encoding="utf-8"))
    goals = {**{g["task"]: g["goal"] for g in code.B.games()}, **{t: known[t] for t in code.B.trial_tasks()}}
    for t in code.B.units():
        p = tmp_path / "games" / t / "game.tw-pddl"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({"goal": goals[t]}), encoding="utf-8")
    (tmp_path / "driver.py").write_text(DRIVER, encoding="utf-8")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Model.down, Model.wins, Model.template, Model.slow = False, True, [1, 2], 0.0

    def start(*args, short=8, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("LADDER_")}
        e.update(PYTHONPATH=str(tmp_path / "stubs"), PYTHONDONTWRITEBYTECODE="1", LADDER_MODEL="fake",
                 LADDER_VLLM=f"http://127.0.0.1:{server.server_port}", **env)
        return subprocess.Popen([sys.executable, str(tmp_path / "driver.py"), str(SRC), str(tmp_path / "games"), str(short),
                                 *args], cwd=tmp_path, env=e, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)

    def run(*args, code=0, **k):
        p = start(*args, **k)
        out = p.communicate(timeout=240)[0]
        assert p.returncode == code, out
        return out
    run("batch", "--trial", "--out", "trial.jsonl")
    run("batch", "--out", "main.jsonl")
    yield run, start, tmp_path
    server.shutdown()


def go(batch, out, *more, setup="fake @ 1"):
    return ("run", "--batch", batch, "--out", out, "--data-root", "games", "--parallel", "4", "--setup", setup, *more)


def lines(path) -> list:
    return [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()]


linux = pytest.mark.skipif(not hasattr(os, "fork"), reason="the runner needs Linux")


@linux
def test_trial_then_run_then_replay(lab):
    run, _, d = lab
    assert "play the trial first" in run(*go("main.jsonl", "m.jsonl"), code=1)
    out = run(*go("trial.jsonl", "t.jsonl"))
    assert "20 of 20 plays recorded" in out and "trial: 5 of 20 plays won" in out and "passed: go on" in out, out
    recs = lines(d / "t.jsonl")
    assert {(x["arm"], x["metrics"]["won_step"]) for x in recs} == {
        ("placebo", None), ("type_rule", None), ("places_only", None), ("rule_places", 1)}
    assert all(x["metrics"]["guarded_run"] for x in recs)
    main = go("main.jsonl", "m.jsonl", "--trial", "t.jsonl")
    assert "8 of 8 plays recorded" in run(*main)
    # cut the last line, as a power failure does: only that play is played again
    text = (d / "m.jsonl").read_text(encoding="utf-8")
    (d / "m.jsonl").write_text(text[:-40], encoding="utf-8")
    assert "7 recorded, running 1" in run(*main)
    (d / "m.jsonl").write_text((d / "m.jsonl").read_text(encoding="utf-8")[:-1], encoding="utf-8")   # only the newline
    assert "8 recorded, running 0" in run(*main) and len(lines(d / "m.jsonl")) == 8
    # another server, setup, list, setting or file is refused
    assert "another setup" in run(*go("main.jsonl", "m.jsonl", "--trial", "t.jsonl", setup="fake @ 2"), code=1)
    Model.template = [3]
    assert "another chat_format_sha256" in run(*main, code=1)
    Model.template = [1, 2]
    assert "the plan fixes" in run(*main, code=1, LADDER_MIN_TOKENS="1")
    assert "another batch_sha256" in run(*go("main.jsonl", "t.jsonl", "--trial", "t.jsonl"), code=1)
    (d / "short.jsonl").write_text((d / "main.jsonl").read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    assert "is not a list" in run(*go("short.jsonl", "x.jsonl", "--trial", "t.jsonl"), code=1)
    (d / "notes.txt").write_text("my notes", encoding="utf-8")            # a foreign file is refused and stays whole
    assert "exist without their card" in run(*go("main.jsonl", "notes.txt", "--trial", "t.jsonl"), code=1)
    assert "holds something else" in run("batch", "--out", "notes.txt", code=1)
    assert (d / "notes.txt").read_text(encoding="utf-8") == "my notes"
    # replay: a win that never happened and a lost game that was cut short are both found
    assert "20 of 20 plays give the same result" in run("replay", "--records", "t.jsonl", "--data-root", "games")
    assert [x["record_sha256"] for x in lines(d / "t.jsonl.replay.jsonl")]
    lost = [x for x in recs if not x["metrics"]["won"]]
    lost[0]["metrics"].update(won=True, won_step=7)
    lost[1]["actions"] = ["look"]
    lost[1]["metrics"]["steps"] = 1
    (d / "bad.jsonl").write_text("".join(json.dumps(x) + "\n" for x in recs), encoding="utf-8")
    assert "18 of 20 plays give the same result" in run("replay", "--records", "bad.jsonl", "--data-root", "games", code=1)


@linux
def test_a_model_that_fails_the_trial_cannot_start_the_full_run(lab):
    run, _, d = lab
    assert "passed" in run(*go("trial.jsonl", "good.jsonl", setup="model A"))
    Model.wins = False
    assert "NOT PASSED" in run(*go("trial.jsonl", "t.jsonl"), code=7)
    main = go("main.jsonl", "m.jsonl", "--trial", "t.jsonl")
    assert "fewer than 2 wins" in run(*main, code=1)
    (d / "t.jsonl").write_bytes((d / "good.jsonl").read_bytes())            # the passed trial of another model
    assert "another run than its card" in run(*main, code=1)


@linux
def test_a_dead_server_costs_no_game(lab):
    run, _, d = lab
    Model.down = True
    out = run(*go("trial.jsonl", "t.jsonl"), code=6)
    assert "0 of 20 plays recorded" in out and "start the same command again" in out and "trial:" not in out
    assert (d / "t.jsonl").read_text(encoding="utf-8") == "" and lines(d / "t.jsonl.errors.jsonl")
    Model.down = False
    assert "20 of 20 plays recorded" in run(*go("trial.jsonl", "t.jsonl"))


@linux
def test_two_runs_cannot_write_one_file(lab):
    run, start, d = lab
    Model.slow = 0.05
    first = start(*go("trial.jsonl", "t.jsonl"))
    for _ in range(1200):
        if first.poll() is not None or (d / "t.jsonl").exists():
            break
        threading.Event().wait(0.1)
    assert "another process is writing" in run(*go("trial.jsonl", "t.jsonl"), code=1)
    out = first.communicate(timeout=240)[0]
    assert first.returncode == 0 and len(lines(d / "t.jsonl")) == 20, out


@linux
def test_other_game_files_and_unequal_texts_are_refused(lab):
    run, _, d = lab
    driver = (d / "driver.py").read_text(encoding="utf-8")
    (d / "driver.py").write_text(driver.replace("B.game_files(root)", "'0' * 64"), encoding="utf-8")
    assert "not the ones of the plan" in run(*go("trial.jsonl", "t.jsonl"), code=1)
    (d / "driver.py").write_text(driver.replace("sys.exit(B.main", "B.MAX_LENGTH_DIFF = 0.0\nsys.exit(B.main"), encoding="utf-8")
    assert "please report it" in run(*go("trial.jsonl", "t.jsonl"), code=1) and not (d / "t.jsonl").exists()
