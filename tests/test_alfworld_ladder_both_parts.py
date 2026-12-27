"""CPU tests of "rule, places, or both" (tools/alfworld_ladder/rule_v2/BOTH_PARTS_PLAN.md): no GPU, no model, no ALFWorld.
The run is tested as a whole with an invented game and an invented model server."""
import collections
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
             "rule_derive", "guarded_run")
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
    assert set(B.code()) == {"both_parts_agent.py", "guarded_run.py"}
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
            assert abs(s["metrics"]["block_length_diff"]) <= code.MAX_LENGTH_DIFF
            assert s["sources"] == []


# --- the verdict ------------------------------------------------------------------------------------------------------
def record(job: dict, won, **metrics) -> dict:
    m = {"won": won is not None, "won_step": won, "steps": won or 50, "model": "m", "block_length_diff": 0.0, "truncated": 0,
         "temperature": 0.7, "max_tokens": 2048, "min_tokens": 8, "history_length": 50, "prompt": "v6", "t_star": 20,
         "max_steps": 50}
    return {"unit": job["unit"], "arm": job["arm"], "seed": 0, "solved": won is not None and won <= 20, "actions": [],
            "metrics": {**m, **metrics}}


def play(code, chance: dict, seed: int = 0) -> list:
    rng = random.Random(seed)
    return [record(j, 10 if rng.random() < chance[j["arm"]] else None) for j in code.B.jobs()]


@pytest.mark.parametrize("filler, rule, places, both, name", [
    (0.10, 0.35, 0.15, 0.75, "more"),
    (0.10, 0.40, 0.40, 0.40, "less"),
    (0.10, 0.10, 0.10, 0.10, "no help"),
    (0.70, 0.90, 0.90, 0.97, "no room"),
])
def test_invented_models_get_the_verdict_they_were_built_for(code, filler, rule, places, both, name):
    o = code.report(play(code, dict(zip(code.ARMS, (filler, rule, places, both)))))
    assert o["verdict"] == name
    assert o["sentence"].split(".")[0]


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


def test_the_verdict_table_has_no_gap(code):
    share = {"placebo": 0.1, "type_rule": 0.3, "places_only": 0.2, "rule_places": 0.5}
    helps = {"ci": [0.1, 0.3]}
    for ci, name in (([0.001, 0.2], "more"), ([-0.2, -0.001], "less"), ([-0.05, 0.079], "no large surplus"),
                     ([-0.05, 0.08], "open"), ([0.0, 0.079], "no large surplus"), ([-0.2, 0.0], "no large surplus")):
        assert code.verdict({"both - filler": helps, "surplus": {"ci": ci}}, share)[0] == name, ci
    assert code.verdict({"both - filler": {"ci": [0.0, 0.2]}, "surplus": {"ci": [0.1, 0.2]}}, share)[0] == "no help"
    for name in ("No help", "No room", "More", "Less", "No large surplus", "Open"):
        assert f"**{name}.**" in PLAN
    assert "below +8 points" in PLAN and code.SMALL == 0.08 and "above 90% of the games" in PLAN and code.ROOM == 0.90


def test_two_independent_links_give_a_surplus_in_points_but_not_in_chances(code):
    e = code.expected({"placebo": 0.1, "type_rule": 0.4, "places_only": 0.2, "rule_places": 0.8})
    assert math.isclose(e["sum"], 0.5) and math.isclose(e["chances"], 0.8) and 0.5 < e["odds"] < 0.8
    assert code.expected({"placebo": 0.0, "type_rule": 0.4, "places_only": 0.2})["odds"] is None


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
])
def test_no_verdict_from_spoiled_records(code, spoil, message):
    recs = play(code, dict.fromkeys(code.ARMS, 0.5))
    spoil(recs)
    with pytest.raises(ValueError, match=message):
        code.report(recs)


def test_the_power_table_of_the_plan(code):
    def phi(x):
        return 0.5 * (1 + math.erf(x / math.sqrt(2)))
    se, t = 3.6, code.t975(36)
    for surplus, power in re.findall(r"^\| \+([\d.]+) \| (0\.\d+) \|$", PLAN, re.M):
        assert abs(phi(float(surplus) / se - t) - float(power)) < 0.011, surplus
    assert 0.55 < phi(8 / se - t) < 0.65                                   # "in about 6 of 10 runs"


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
    down = False

    def log_message(self, *a):
        pass

    def answer(self, doc, status=200):
        body = json.dumps(doc).encode()
        self.send_response(status)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        self.answer({"version": "0"} if self.path == "/version" else {"data": [{"id": "fake", "max_model_len": 16384}]})

    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/tokenize":
            return self.answer({"count": len(body["prompt"].split())})
        if type(self).down:
            return self.answer({"error": "down"}, 400)
        prompt = body["messages"][0]["content"]
        knows = "Procedure (the steps" in prompt and "Places where the object" in prompt
        text = f"<think>x</think><action>{'win now' if knows else 'look'}</action>"
        return self.answer({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 1, "completion_tokens": 1}})


@pytest.fixture()
def lab(tmp_path, code):
    for name, text in STUBS.items():
        p = tmp_path / "stubs" / name
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")
    goals = {g["task"]: g["goal"] for g in code.B.games()}
    goals.update({t: g for t, g in json.loads(
        (RULE_V2.parent / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8")).items()
        if t in code.B.trial_tasks()})
    for t in code.B.units():
        p = tmp_path / "games" / t / "game.tw-pddl"
        p.parent.mkdir(parents=True)
        p.write_text(json.dumps({"goal": goals[t]}), encoding="utf-8")
    (tmp_path / "driver.py").write_text(DRIVER, encoding="utf-8")
    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    Model.down = False

    def run(*args, short=0, **env):
        e = {k: v for k, v in os.environ.items() if not k.startswith("LADDER_")}
        e.update(PYTHONPATH=str(tmp_path / "stubs"), PYTHONDONTWRITEBYTECODE="1", LADDER_MODEL="fake",
                 LADDER_VLLM=f"http://127.0.0.1:{server.server_port}", **env)
        return subprocess.run([sys.executable, str(tmp_path / "driver.py"), str(SRC), str(tmp_path / "games"), str(short),
                               *args], cwd=tmp_path, env=e, capture_output=True, text=True, timeout=240)
    yield run, tmp_path
    server.shutdown()


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the runner needs Linux")
def test_trial_and_run_from_start_to_end(lab):
    run, d = lab
    assert run("batch", "--trial", "--out", "trial.jsonl").returncode == 0
    go = ("run", "--batch", "trial.jsonl", "--out", "t.jsonl", "--data-root", "games", "--parallel", "4")
    r = run(*go)
    assert r.returncode == 0, r.stdout + r.stderr
    assert "20 of 20 plays recorded" in r.stdout and "trial: 5 of 20 plays won" in r.stdout, r.stdout
    recs = [json.loads(x) for x in (d / "t.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {(x["arm"], x["metrics"]["won_step"]) for x in recs} == {
        ("placebo", None), ("type_rule", None), ("places_only", None), ("rule_places", 1)}
    assert all(x["metrics"]["guarded_run"] for x in recs)
    assert "running 0" in run(*go).stdout                                  # nothing is played twice
    # another list cannot be added to the same file, and settings cannot be changed
    assert run("batch", "--out", "main.jsonl", short=8).returncode == 0
    r = run("run", "--batch", "main.jsonl", "--out", "t.jsonl", "--data-root", "games", short=8)
    assert r.returncode == 1 and "use a new file" in r.stderr
    r = run("run", "--batch", "main.jsonl", "--out", "m.jsonl", "--data-root", "games", short=8, LADDER_MIN_TOKENS="1")
    assert r.returncode == 1 and "the plan fixes" in r.stderr and not (d / "m.jsonl").exists()
    (d / "main.jsonl").write_text((d / "main.jsonl").read_text(encoding="utf-8").split("\n", 1)[1], encoding="utf-8")
    r = run("run", "--batch", "main.jsonl", "--out", "m.jsonl", "--data-root", "games", short=8)
    assert r.returncode == 1 and "is not a list" in r.stderr


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the runner needs Linux")
def test_a_dead_server_costs_no_game_and_every_play_can_be_replayed(lab):
    run, d = lab
    run("batch", "--trial", "--out", "trial.jsonl")
    go = ("run", "--batch", "trial.jsonl", "--out", "t.jsonl", "--data-root", "games", "--parallel", "4")
    Model.down = True
    r = run(*go)
    assert r.returncode == 6 and "0 of 20 plays recorded: start the same command again" in r.stdout, r.stdout + r.stderr
    assert "trial:" not in r.stdout and (d / "t.jsonl").read_text(encoding="utf-8") == ""
    assert len((d / "t.jsonl.errors.jsonl").read_text(encoding="utf-8").splitlines()) == 20
    Model.down = False
    assert run(*go).returncode == 0
    r = run("replay", "--records", "t.jsonl", "--data-root", "games")
    assert r.returncode == 0 and "20 of 20 plays give the same result" in r.stdout, r.stdout + r.stderr
    recs = [json.loads(x) for x in (d / "t.jsonl").read_text(encoding="utf-8").splitlines()]
    lost = next(x for x in recs if not x["metrics"]["won"])
    lost["metrics"].update(won=True, won_step=7)                           # a win that the game never gave
    (d / "t.jsonl").write_text("".join(json.dumps(x) + "\n" for x in recs), encoding="utf-8")
    r = run("replay", "--records", "t.jsonl", "--data-root", "games")
    assert r.returncode == 1 and "19 of 20 plays give the same result" in r.stdout


@pytest.mark.skipif(not hasattr(os, "fork"), reason="the runner needs Linux")
def test_other_game_files_are_refused(lab):
    run, d = lab
    run("batch", "--trial", "--out", "trial.jsonl")
    (d / "driver.py").write_text(DRIVER.replace("B.game_files(root)", "'0' * 64"), encoding="utf-8")
    r = run("run", "--batch", "trial.jsonl", "--out", "t.jsonl", "--data-root", "games")
    assert r.returncode == 1 and "not the ones of the plan" in r.stderr and not (d / "t.jsonl").exists()
