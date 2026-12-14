"""CPU tests of the growing-bank study (tools/alfworld_ladder/growing_bank): no GPU, no ALFWorld, no model.

The end-to-end tests run the real runner, its worker processes and RULE-V2's game loop against a toy game (a stand-in
for the `textworld` and `alfworld` packages) and a local stand-in for the vLLM server whose answers depend only on the
prompt and the sampling seed. So two runs of a chunk must give the same games, whatever the order in which episodes
finish."""
import collections
import hashlib
import json
import os
import pathlib
import random
import re
import shutil
import sys
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
STUDY = ROOT / "tools" / "alfworld_ladder" / "growing_bank"
sys.path.insert(0, str(STUDY / "src"))
import growing_agent as G  # noqa: E402

A, R = G.A, G.R
KINDS = ("look_at_obj_in_light", "pick_and_place_simple", "pick_clean_then_place_in_recep",
         "pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep", "pick_two_obj_and_place")


# --- the published plan ----------------------------------------------------------------------------------------------
@pytest.fixture(scope="module")
def pool():
    return G.games()


def test_games_file(pool):
    stream, held = [g["task"] for g in pool["stream"]], [g["task"] for g in pool["heldout"]]
    assert held == R.units() and len(stream) == len({G.family(t) for t in stream}) == 1045
    assert set(R.build_tasks()) < set(stream)
    assert not {G.family(t) for t in stream} & {G.family(t) for t in held}
    assert all(t.startswith("train/") for t in stream + held)
    known = json.loads(pathlib.Path(
        R.LADDER, "v6", "data", "unit_goals.json").read_text(encoding="utf-8"))
    assert all(g["goal"] == known[g["task"]] for g in pool["heldout"])
    assert all(g["goal"] and g["holding"] and len(g["sha256"]) == 64 for g in pool["stream"] + pool["heldout"])


def test_plan_of_the_eight_chunks(pool):
    used, streams = collections.Counter(), []
    for c in range(1, G.CHUNKS + 1):
        p = G.plan(c, pool)
        assert len(p["stream"]) == len(set(p["stream"])) == 300 and len(set(p["heldout"])) == 120
        assert set(collections.Counter(map(A.ttype_of, p["stream"])).values()) == {50}
        assert set(collections.Counter(map(A.ttype_of, p["heldout"])).values()) == {20}
        used.update(p["heldout"])
        streams.append(tuple(p["stream"]))
    assert len(set(streams)) == G.CHUNKS and len(used) == 300 and set(used.values()) == {3, 4}
    digest = hashlib.sha256(json.dumps([G.plan(c, pool) for c in range(1, 9)]).encode()).hexdigest()
    assert digest == "677c3540b535c3bb6089681a65bc845ac4d2329102b97124f8e0f15432bf447c"         # the plan is part of the registration


def test_jobs_see_only_earlier_games(pool):
    jobs = G.jobs_of(3, pool)
    stream = G.plan(3, pool)["stream"]
    assert len(jobs) == G.N_JOBS == 780 and G.N_JOBS * G.CHUNKS == 6240
    for i, t in enumerate(stream):
        bank = jobs[("stream", "grow", t)]["bank"]
        assert (bank is None and i < 25) or (bank <= i and bank in G.ENDS)
    by = {c: {j["bank"] for k, j in jobs.items() if k[:2] == ("eval", c)} for c in G.EVAL_CONDS}
    assert by == {"none": {None}, "placebo": {None}, "grow@50": {50}, "grow@300": {300}}
    units = {j["unit"] for k, j in jobs.items() if k[0] == "eval"}
    assert len(units) == 120 and not units & {j["unit"] for k, j in jobs.items() if k[0] == "stream"}


def test_order_of_work(pool):
    jobs, stream = G.jobs_of(1, pool), G.plan(1, pool)["stream"]
    assert G.ready(jobs, {}, stream) == [("stream", "grow", t) for t in stream[:25]]
    done = {("stream", "grow", t): 1 for t in stream[:24]}
    assert G.ready(jobs, done, stream) == [("stream", "grow", stream[24])]
    done[("stream", "grow", stream[24])] = 1
    assert G.ready(jobs, done, stream) == [("stream", "grow", t) for t in stream[25:50]]
    done = {k: 1 for k in jobs if k[0] == "stream"}
    late = G.ready(jobs, done, stream)
    assert len(late) == 480 and len({k[1] for k in late[:20]}) == 4      # the conditions are mixed
    done.popitem()
    assert all(k[0] == "stream" for k in G.ready(jobs, done, stream))


def test_readings():
    assert G.interval([0.1] * 8)["ci95"] == pytest.approx([0.1, 0.1])
    iv = G.interval([0, 0.1, 0, 0.1, 0, 0.1, 0, 0.1])
    assert iv["mean"] == 0.05 and iv["ci95"] == pytest.approx([0.0053, 0.0947], abs=1e-4)   # 2.365 * 0.053452 / sqrt(8)

    def read(*x):
        return tuple(G.reading(*x).values())
    more, less = "the bank after 300 games helps more", "the bank after 300 games helps less"
    assert read(0.10, 0.06, 0.14) == (more, "worth it")
    assert read(0.04, 0.01, 0.07) == (more, "not worth it")
    assert read(0.05, 0.01, 0.09) == (more, "not settled")
    assert read(-0.1, -0.2, -0.01) == (less, "not worth it")
    assert read(0.0, -0.07, 0.07) == ("less than 8 points either way", "not worth it")
    assert read(0.04, -0.01, 0.09) == read(-0.04, -0.09, 0.01) == ("open", "not settled")
    # two intervals that end next to a limit: with the t quantile rounded to 2.365 both would read "open"
    iv = G.interval([x / 120 for x in (-7, -7, 10, 10, 14, 14, 14, 14)])
    assert iv["ci95"] == pytest.approx([0.00000234, 0.12916432], abs=1e-7) and read(iv["mean"], *iv["ci95"]) == (more, "not settled")
    iv = G.interval([x / 120 for x in (-12, -12, -9, -8, 7, 10, 11, 14)])
    assert iv["ci95"][1] == pytest.approx(0.07998883, abs=1e-7)
    assert read(iv["mean"], *iv["ci95"]) == ("less than 8 points either way", "not worth it")
    # a small but certain gain (one or two games of 120) is seen, and is not called worth 250 more games
    iv = G.interval([x / 120 for x in (1, 1, 1, 1, 2, 2, 2, 2)])
    assert iv["ci95"] == pytest.approx([0.0088, 0.0162], abs=1e-4) and read(iv["mean"], *iv["ci95"]) == (more, "not worth it")


def test_the_verdict_uses_exact_numbers():
    """Eight wins-differences whose interval starts at 0.00005. Rounded to four digits it would touch zero."""
    d = [(60 + x) / 120 - 60 / 120 for x in (14, 14, 8, 1, 14, -2, -3, 3)]
    iv = G.interval(d)
    assert 0 < iv["ci95"][0] < 0.0001 and G.rounded(iv)["ci95"][0] == pytest.approx(0.0001, abs=1e-4)
    assert G.reading(iv["mean"], *iv["ci95"])["difference"] == "the bank after 300 games helps more"


# --- toy world ----------------------------------------------------------------------------------------------------------
TOY_TEXTWORLD = '''
class EnvInfos:
    def __init__(self, **kw):
        self.kw = kw
'''
TOY_GYM = '''
import json, os
GAMES = {}
def register_game(path, infos, max_episode_steps, wrappers):
    GAMES[path] = max_episode_steps
    return path
class Env:
    def __init__(self, path, limit):
        self.g, self.limit = json.load(open(path)), limit
        crash = path + ".crash"
        if os.path.exists(crash):          # the process dies once on this game
            os.remove(crash)
            os._exit(9)
    def _info(self):
        g = self.g
        adm = [f"go to shelf {i}" for i in range(1, 6)] + ["help", "look"]
        if self.at == g["place"] and not self.has:
            adm.append(f"take {g['object']} 1 from shelf {g['place']}")
        if self.has:
            adm.append(f"move {g['object']} 1 to bin 1")
        return {"admissible_commands": sorted(adm), "won": self.won}
    def reset(self):
        self.at, self.has, self.won, self.n = 0, False, False, 0
        text = ("-= Welcome to TextWorld, ALFRED! =-\\n\\nYou are in the middle of a room. Looking quickly around you, "
                "you see a shelf 1, a shelf 2, a shelf 3, a shelf 4, a shelf 5, and a bin 1.\\n\\nYour task is to: "
                + self.g["goal"] + ".")
        return text, self._info()
    def step(self, a):
        self.n += 1
        ok = a in self._info()["admissible_commands"]
        obs = "Nothing happens."
        if ok and a.startswith("go to"):
            self.at = int(a.split()[-1])
            obs = f"You arrive at shelf {self.at}."
        elif ok and a.startswith("take"):
            self.has, obs = True, "You pick it up."
        elif ok and a.startswith("move"):
            self.won, obs = True, "You move it."
        return obs, 0, self.won or self.n >= self.limit, self._info()
    def close(self):
        pass
def make(path):
    return Env(path, GAMES[path])
'''
TOY_ALFRED = "class AlfredDemangler:\n    pass\nAlfredInfos = None\n"


class Model(BaseHTTPRequestHandler):
    """Plays at random, but deterministically for a (prompt, seed). A shown run helps it to use the right shelf."""
    START = {"empty": None, "always": False, "seeds": None, "probe": ("OK", "stop"), "root": None,
             "vllm": "toy", "context": 16384, "then": None}
    state = dict(START)
    wbufsize = -1                                              # one packet per answer

    def log_message(self, *a):
        pass

    def reply(self, body, code=200):
        data = json.dumps(body).encode()
        self.send_response(code)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        self.reply({"version": Model.state["vllm"]} if self.path == "/version"
                   else {"data": [{"id": G.MODEL, "max_model_len": Model.state["context"], "root": Model.state["root"] or G.MODEL}]})

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/tokenize":
            return self.reply({"count": len(q["prompt"].split())})
        prompt = q["messages"][0]["content"]
        if "admissible" not in prompt:                         # the question whether thinking mode is off
            text, finish = Model.state["probe"]
            return self.reply({"choices": [{"message": {"content": text}, "finish_reason": finish}]})
        rng = random.Random(f"{prompt}|{q['seed']}")
        time.sleep(random.random() * 0.004)                    # episodes finish in a different order in every run
        now = prompt.split("Your admissible actions of the current situation are: [")[1].split("].")[0]
        acts = re.findall(r"'([^']+)'", now)
        best = [x for x in acts if x.startswith(("take", "move"))]
        text = f"<think>t</think><action>{rng.choice(best if best and rng.random() < .02 else acts)}</action>"
        if rng.random() < .05:
            text = "<action>look</action>" + text
        # one model call of the chosen game, with the seeds of its four attempts, gets nothing back
        if Model.state["empty"] and Model.state["empty"] in prompt:
            first = Model.state["seeds"] or [q["seed"] + i * 7919 for i in range(4)]
            Model.state["seeds"] = first
            text = "" if q["seed"] in first or Model.state["always"] else text
        if Model.state["then"]:                                # the server breaks off one answer and comes back changed
            Model.state.update(Model.state["then"], then=None)
            return self.reply({"choices": [{"message": {"content": "server error"}, "finish_reason": "error"}],
                               "usage": {"prompt_tokens": 1, "completion_tokens": 1}})
        self.reply({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": len(prompt.split()), "completion_tokens": 3}})


SERVE = f"""python -m vllm.entrypoints.openai.api_server --model {G.MODEL} \\
  --revision {G.REGISTERED["revision"]} --dtype bfloat16 \\
  --default-chat-template-kwargs '{{"enable_thinking": false}}'
"""


@pytest.fixture()
def toy(tmp_path, monkeypatch):
    pkg = tmp_path / "pkg"
    for name, text in {"textworld/__init__.py": TOY_TEXTWORLD, "textworld/gym.py": TOY_GYM, "alfworld/__init__.py": "",
                       "alfworld/agents/__init__.py": "", "alfworld/agents/environment/__init__.py": "",
                       "alfworld/agents/environment/alfred_tw_env.py": TOY_ALFRED}.items():
        (pkg / name).parent.mkdir(parents=True, exist_ok=True)
        (pkg / name).write_text(text, encoding="utf-8")
    monkeypatch.syspath_prepend(str(pkg))
    for name in [m for m in sys.modules if m.split(".")[0] in ("textworld", "alfworld")]:
        monkeypatch.delitem(sys.modules, name)
    rng, toys, root = random.Random(1), {"stream": [], "heldout": []}, tmp_path / "games"
    for part, n in (("stream", 2), ("heldout", 2)):
        for kind in KINDS:
            for i in range(n):
                obj = f"{part[0]}{kind[5:9].strip('_')}thing{'abcd'[i]}"
                task = f"train/{kind}-{obj}-None-Bin-{i + 1}/trial_{part}"
                raw = json.dumps({"object": obj, "goal": f"put {obj} in bin", "place": rng.randint(1, 5)}).encode()
                (root / task).mkdir(parents=True)
                (root / task / "game.tw-pddl").write_bytes(raw)
                toys[part].append({"task": task, "goal": f"put {obj} in bin", "holding": ["shelf"],
                                   "sha256": hashlib.sha256(raw).hexdigest()})
    for name, value in {"ROUNDS": (3, 3, 6), "ENDS": (3, 6, 12), "N_STREAM": 12, "STREAM_PER_TYPE": 2,
                        "HELDOUT_PER_TYPE": 1, "N_HELDOUT": 6, "games": lambda: toys,
                        "EVAL_CONDS": ("none", "placebo", "grow@6", "grow@12"),
                        "PRIMARY": ("grow@12", "grow@6"), "SECONDARY": (("grow@12", "none"),),
                        "versions": lambda: {"alfworld": "0.4.2", "textworld": "1.7.0"}}.items():
        monkeypatch.setattr(G, name, value)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}"
    monkeypatch.setitem(A.CFG, "base_url", url)
    monkeypatch.setitem(A.CFG, "model", G.MODEL)
    monkeypatch.setenv("LADDER_VLLM", url)                     # the worker processes read these
    monkeypatch.setenv("LADDER_MODEL", G.MODEL)
    monkeypatch.setenv("LADDER_EPISODE_TIMEOUT", "0")          # a limit left over from other work must not count
    Model.state.update(Model.START)
    (tmp_path / "serve.sh").write_text(SERVE)
    yield {"root": root, "tmp": tmp_path, "games": toys}
    srv.shutdown()
    srv.server_close()


def run(toy, name, parallel=4):
    return G.main(["run", "--chunk", "1", "--out", str(toy["tmp"] / name), "--data-root", str(toy["root"]),
                   "--parallel", str(parallel), "--server-command", str(toy["tmp"] / "serve.sh")])


def content(folder):
    out = {}
    for k, r in G.read_records(str(folder)).items():
        for x in ("seconds", "attempt"):
            r["metrics"].pop(x)
        out[k] = r
    return out


def rows(folder, name):
    return [json.loads(x) for x in (folder / f"{name}.jsonl").read_text(encoding="utf-8").splitlines()]


def rewrite(folder, records):
    (folder / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in records), encoding="utf-8")


def banks(folder):
    return {p.name: p.read_bytes() for p in sorted((folder / "banks").iterdir())}


def test_a_stopped_run_gives_the_same_banks_and_games(toy):
    """The whole chunk at once, and the same chunk stopped in the middle of a record and continued with another number
    of parallel episodes, with a worker that dies and a game whose first answers are empty."""
    assert run(toy, "a") == 0
    a, root = toy["tmp"] / "a", str(toy["root"])
    recs = content(a)
    assert len(recs) == 12 + 6 * 4 and G.check(str(a), root, 2) == []
    assert set(banks(a)) == {"grow-003.jsonl", "grow-006.jsonl", "grow-012.jsonl"}
    grown = [json.loads(x)["task"] for x in banks(a)["grow-012.jsonl"].decode().splitlines()]
    stream = G.plan(1)["stream"]
    assert 2 < len(grown) < 12 and grown == [t for t in stream if recs[("stream", "grow", t)]["metrics"]["won"]]
    assert sum(r["metrics"]["multi_action_answers"] for r in recs.values()) > 0
    assert {(k[0], r["metrics"]["max_steps"]) for k, r in recs.items()} == {("stream", 50), ("eval", 20)}
    assert max(r["metrics"]["steps"] for k, r in recs.items() if k[0] == "eval") == 20
    shown = [r["metrics"]["shown_steps"] for r in recs.values() if len(r["memory_sources"]) == 2]
    assert shown and all(len(x) == 2 and all(x) for x in shown)
    cfg = json.loads((a / "run.json").read_text())
    assert {k: cfg[k] for k in G.REGISTERED} == G.REGISTERED and cfg["server_command"] == SERVE

    b = toy["tmp"] / "b"
    b.mkdir()
    shutil.copy(a / "run.json", b / "run.json")
    lines = (a / "records.jsonl").read_bytes().split(b"\n")
    (b / "records.jsonl").write_bytes(b"\n".join(lines[:17]) + b"\n" + lines[17][:200])
    starts = (a / "starts.jsonl").read_bytes().split(b"\n")        # 4 in parallel: 3 more were running at that moment
    (b / "starts.jsonl").write_bytes(b"\n".join(starts[:20]) + b"\n" + starts[20][:9])
    waiting = next(k for k in G.ready(G.jobs_of(1), G.read_records(str(b)), stream))
    (toy["root"] / waiting[2] / "game.tw-pddl.crash").write_text("")
    (toy["tmp"] / "serve.sh").write_text(SERVE + "# less memory\n")                  # allowed, and written down
    assert run(toy, "b", parallel=2) == 0
    assert content(b) == recs and banks(b) == banks(a) and G.check(str(b), root, 2) == []
    assert (b / "records.torn.jsonl").read_bytes() == lines[17][:200] + b"\n"
    died = [e for e in rows(b, "errors") if e["error"] == "the worker process died"]
    assert len(died) == 1 and died[0]["key"][2] == waiting[2] and died[0]["kind"] == "failed"
    sessions = rows(b, "sessions")
    assert sessions[0]["server_command"].endswith("# less memory\n") and sessions[1]["episodes"] == len(recs) - 17
    n = G.summarize(G.load_chunk(str(b)))["repeats"]
    assert sum(x["interrupted"] for x in n.values()) == 3 and sum(x["failed"] for x in n.values()) >= 1
    again = G.read_records(str(b))
    assert sum(r["metrics"]["attempt"] - 1 for r in again.values()) >= 4

    # the check sees a changed result, a changed bank and a changed choice of runs
    good = rows(b, "records")
    bad = json.loads(json.dumps(good))
    early = next(r for r in bad if r["cond"] == "grow" and r["metrics"]["won"] and r["position"] <= 3)
    early["metrics"].update(won=False, won_step=None)
    early["solved"] = False
    early.pop("trajectory")
    rewrite(b, bad)
    assert any("not the bank that the records give" in x for x in G.check(str(b)))
    with pytest.raises(ValueError, match="does not match the bank"):
        run(toy, "b")
    rewrite(b, good + good[:1])
    with pytest.raises(ValueError, match="two records"):
        G.read_records(str(b))

    # ... a lost game that was cut short, with and without the games at hand
    cut = json.loads(json.dumps(good))
    lost = next(r for r in cut if r["phase"] == "eval" and not r["metrics"]["won"])
    assert G.replay((root, lost)) is None
    lost["actions"] = lost["actions"][:1]
    lost["metrics"]["steps"] = 1
    assert "was not over after 1 steps" in G.replay((root, lost))
    rewrite(b, cut)
    assert any("1 steps, but a game ends" in x for x in G.check(str(b)))
    # ... an episode that was played with other settings than run.json says
    odd = json.loads(json.dumps(good))
    odd[-1]["metrics"].update(temperature=0.0, prompt="hard")
    rewrite(b, odd)
    assert [x.split(": ", 1)[1] for x in G.check(str(b))] == ["played with another prompt, temperature than run.json says"]
    # ... a missing episode, one that was started more often than it says, and another time limit
    rewrite(b, good[:-1])
    assert "1 of 36 episodes are missing" in G.check(str(b))
    rewrite(b, good)
    G.append(str(b / "starts.jsonl"), {"key": [good[0][x] for x in ("phase", "cond", "task")]})
    assert any("was recorded, but starts.jsonl has" in x for x in G.check(str(b)))
    (a / "run.json").write_text(json.dumps({**cfg, "episode_timeout_s": 1800}))
    assert G.check(str(a)) == ["run.json: episode_timeout_s is 1800, not 21600"]

    # a run never continues under other settings
    (a / "run.json").write_text(json.dumps({**cfg, "max_tokens": 5}))
    with pytest.raises(SystemExit, match="max_tokens"):
        run(toy, "a")


def first_goal(toy):
    task = G.plan(1)["stream"][0]
    return task, next(g["goal"] for g in toy["games"]["stream"] if g["task"] == task)


def test_an_empty_answer_is_played_again_not_lost(toy):
    task, Model.state["empty"] = first_goal(toy)
    assert run(toy, "c") == 0
    c = toy["tmp"] / "c"
    errors = [e for e in rows(c, "errors") if "EmptyAnswer" in e["error"]]
    assert len(errors) == 1 and errors[0]["key"][2] == task
    recs = G.read_records(str(c))
    assert len(recs) == 36 and all(r["actions"] and len(r["actions"]) == r["metrics"]["steps"] for r in recs.values())
    key = tuple(errors[0]["key"])
    assert G.read_history(str(c))["empty"][key] == 1 and recs[key]["metrics"]["empty_repeats"] == 1


def test_the_number_of_tries_survives_a_new_start(toy, capsys):
    """Four earlier failures of the same game leave one more try. Failures of a dead server do not count."""
    task, Model.state["empty"] = first_goal(toy)
    Model.state["always"] = True
    d, key = toy["tmp"] / "d", ["stream", "grow", task]
    d.mkdir()
    (d / "run.json").write_text(json.dumps(G.settings(1, G.server(), SERVE)))
    for kind in ["failed"] * 4 + ["server_down"] * 9:
        G.append(str(d / "starts.jsonl"), {"key": key})
        G.append(str(d / "errors.jsonl"), {"key": key, "kind": kind, "error": "x"})
    assert run(toy, "d") == 3 and "cannot be completed" in capsys.readouterr().out
    assert sum(x["key"] == key for x in rows(d, "starts")) == 14
    n = len(rows(d, "starts"))
    assert run(toy, "d") == 3 and len(rows(d, "starts")) == n            # no new tries by starting it once more


def test_an_answer_that_the_server_broke_off_is_no_step(toy):
    Model.state["then"] = {"vllm": "toy"}                      # it comes back as it was
    assert run(toy, "f") == 0
    errors = [e for e in rows(toy["tmp"] / "f", "errors") if "finish_reason error" in e["error"]]
    assert len(errors) == 1 and errors[0]["kind"] == "failed"
    recs = G.read_records(str(toy["tmp"] / "f"))
    assert len(recs) == 36 and not any("None" in r["actions"] for r in recs.values())


@pytest.mark.parametrize("change, why", [({"vllm": "toy 2"}, "vllm toy 2 instead of toy"), ({"context": 8192}, "16384 or more"),
                                         ({"context": 32768}, "max_model_len 32768 instead of 16384"),
                                         ({"probe": ("Thinking", "length")}, "thinking mode")])
def test_a_server_that_comes_back_changed_stops_the_run(toy, capsys, change, why):
    Model.state["then"] = change
    assert run(toy, "g") == 3
    out = capsys.readouterr().out
    assert why in out and "The same command continues the run" in out
    assert len(G.read_records(str(toy["tmp"] / "g"))) < 36
    Model.state.update(Model.START)
    assert run(toy, "g") == 0                                  # with the old server it goes on


def test_old_files_without_run_json_are_refused(toy):
    h = toy["tmp"] / "h"
    for name in ("records.jsonl", "starts.jsonl", "errors.jsonl", "banks"):
        h.mkdir()
        (h / name).mkdir() if name == "banks" else (h / name).write_text("")
        with pytest.raises(SystemExit, match=f"holds {name} but no run.json"):
            run(toy, "h")
        assert not (h / "run.json").exists()
        shutil.rmtree(h)


def test_a_server_failure_is_an_error_not_a_loss(toy, monkeypatch):
    G.init_worker(str(toy["root"]))
    assert os.environ["LADDER_EPISODE_TIMEOUT"] == "21600"
    monkeypatch.setattr(A.time, "sleep", lambda s: None)
    job = next(iter(G.jobs_of(1).values()))
    assert G.play(job)["metrics"]["steps"] > 0
    monkeypatch.setitem(A.CFG, "base_url", "http://127.0.0.1:9")
    r = G.play(job)
    assert set(r) == {"error", "key"} and "model server failed" in r["error"]


def test_a_wrong_setup_is_refused(toy, monkeypatch):
    for probe in (("OK", "length"), ("", "stop"), ("<think>", "stop"), ("broken", "stop"), ("not OK", "stop"), ("token", "stop")):
        Model.state["probe"] = probe
        with pytest.raises(SystemExit, match="thinking mode"):
            run(toy, "e")
    for probe in (("OK", "stop"), (" \n\nOK.\n", "stop")):
        Model.state["probe"] = probe
        assert G.answers_directly()
    Model.state.update(Model.START, root="/models/copy")
    with pytest.raises(SystemExit, match="--revision counts"):
        run(toy, "e")
    Model.state.update(Model.START)
    for old, new, what in ((G.REGISTERED["revision"], "main", "revision is main"), ("--dtype bfloat16", "", "precision is None"),
                           ("--dtype", "--quantization fp8 --dtype", "precision is fp8"), ("false", "true", "thinking is None")):
        (toy["tmp"] / "serve.sh").write_text(SERVE.replace(old, new))
        with pytest.raises(SystemExit, match=what):
            run(toy, "e")
    (toy["tmp"] / "serve.sh").write_text(SERVE)
    with monkeypatch.context() as m:
        m.setattr(G, "versions", lambda: {"alfworld": "0.4.2", "textworld": "1.6.2"})
        with pytest.raises(SystemExit, match="textworld is 1.6.2"):
            run(toy, "e")
    assert not (toy["tmp"] / "e").exists()
    task = G.plan(1)["heldout"][0]
    (toy["root"] / task / "game.tw-pddl").write_text("{}")
    with pytest.raises(SystemExit, match="reference archive"):
        run(toy, "e")


# --- the decision over chunks ---------------------------------------------------------------------------------------------
def fake_chunk(pool, c, rates, bad=(), **cfg):
    """A complete chunk where each held-out condition wins a given number of its 120 games."""
    recs, p = {}, G.plan(c, pool)
    place = {t: i for i, t in enumerate(p["heldout"])}
    for k, j in G.jobs_of(c, pool).items():
        ok = k[0] == "stream" or place[k[2]] < rates.get(k[1], 60)
        m = {"won": ok, "won_step": 9 if ok else None, "steps": 9 if ok else 20, "untagged_not_truncated": 0,
             "truncated": 0, "invalid_actions": 0, "memory_tokens": 841, "matched_block_tokens": 833, "multi_action_answers": 0,
             "empty_retries": 0, "bank_size": 5, "shown_same_type": 2}
        recs[k] = {"phase": k[0], "cond": k[1], "task": k[2], "metrics": m, "solved": ok, "actions": ["look"] * 9,
                   "memory_sources": p["stream"][:2] if "@" in k[1] else [],
                   "trajectory": {"steps": [{"action": "look"}] * 9}}
    starts = collections.Counter(list(recs))
    return {"cfg": {**G.REGISTERED, "chunk": c, "vllm": "x", "max_model_len": 16384, **cfg}, "records": recs,
            "history": {"starts": starts, "failed": {}, "server_down": {}, "empty": {}}, "bad": list(bad)}


@pytest.fixture()
def eight(pool, monkeypatch):
    monkeypatch.setattr(G, "games", lambda: pool)
    plans = {c: G.plan(c, pool) for c in range(1, 9)}
    monkeypatch.setattr(G, "plan", lambda c, p=None: plans[c])

    def make(new, old):
        return [fake_chunk(pool, c, {"grow@300": new(c), "grow@50": old}) for c in range(1, 9)]
    return make


def test_decide(eight):
    up = eight(lambda c: 66 + c % 2, 55)
    d = G.decide(up)
    assert d["reading"] == {"difference": "the bank after 300 games helps more", "collecting_from_50_to_300": "worth it"}
    assert d["problems"] == [] and d["primary"]["mean"] == pytest.approx(11.5 / 120) and len(d["primary"]["per_chunk"]) == 8
    assert d["changed_games"] == {"grow@300": 92} and d["won_by_same_solution"] == {"grow@300": 532, "grow@50": 440}
    flat = G.decide(eight(lambda c: 60 + c % 3 - 1, 60))
    assert flat["reading"]["difference"] == "less than 8 points either way"

    def refused(chunks, why):
        d = G.decide(chunks)
        assert d["reading"] == "no registered answer" and any(why in x for x in d["problems"]), d["problems"]
        return d
    # no answer from a part of the chunks, another model, other or mixed settings, or an incomplete chunk
    assert refused(up[:5], "needed 1-8")["primary"]
    refused([{**c, "cfg": {**c["cfg"], "model": "other"}} for c in up], "not the registered model")
    refused([{**c, "cfg": {**c["cfg"], "revision": "main"}} for c in up], "revision is main")
    refused(up[:7] + [{**up[7], "cfg": {**up[7]["cfg"], "max_tokens": 9}}], "different settings")
    last = dict(list(up[7]["records"].items())[:-1])
    assert refused(up[:7] + [{**up[7], "records": last}], "chunk 8 is incomplete")["chunks_used"] == list(range(1, 8))
    # nor from a chunk that failed the check or was not played again
    assert refused(up[:7] + [{**up[7], "bad": ["x"]}], "chunk 8 failed the check")["chunks_used"] == list(range(1, 8))
    refused(up[:7] + [{**up[7], "bad": None}], "chunk 8 was not replayed")


def test_decide_compares_like_with_like(eight):
    """Answer format and block length of the two compared banks."""
    def broken(where, **metrics):
        up = eight(lambda c: 66 + c % 2, 55)
        for c in up:
            for k, r in c["records"].items():
                if k[:2] == ("eval", "grow@300") and where(c, k, r):
                    r["metrics"].update(metrics)
        return up
    d = G.decide(broken(lambda *x: True, untagged_not_truncated=2))
    assert d["reading"] == "no registered answer" and "answer format" in d["problems"][0]
    d = G.decide(broken(lambda *x: True, truncated=2))                    # cut-off answers are reported, not a reason to stop
    assert d["problems"] == [] and d["checks"]["truncated_gap_per_step"] > 0.1
    one = eight(lambda c: 0, 0)[2]["records"]
    task = next(k[2] for k in one if k[:2] == ("eval", "grow@300"))
    d = G.decide(broken(lambda c, k, r: c["cfg"]["chunk"] == 3 and k[2] == task, matched_block_tokens=None))
    assert d["reading"] == "no registered answer" and d["problems"] == ["1 compared games without two shown runs of measured length"]
    up = eight(lambda c: 66 + c % 2, 55)
    up[0]["records"][("eval", "grow@50", G.plan(1)["heldout"][0])]["memory_sources"].pop()
    assert G.decide(up)["checks"]["blocks_not_measured"] >= 1
    # 858 of 833 tokens are 3.0012% too many, which RULE-V2 stores as 0.03; 857 are within the limit
    d = G.decide(broken(lambda c, k, r: c["cfg"]["chunk"] == 3 and k[2] == task, memory_tokens=858, block_length_diff=0.03))
    assert d["reading"] == "no registered answer" and "off its length" in d["problems"][0]
    assert d["checks"]["block_length_diff_max_abs"] == pytest.approx(25 / 833)
    assert G.decide(broken(lambda *x: True, memory_tokens=857))["problems"] == []
    assert "off its length" in G.decide(broken(lambda *x: True, memory_tokens=790))["problems"][0]


def test_decide_does_not_round_first(eight):
    wins = dict(zip(range(1, 9), (14, 14, 8, 1, 14, -2, -3, 3)))
    d = G.decide(eight(lambda c: 60 + wins[c], 60))
    assert 0 < d["primary"]["ci95"][0] < 0.0001
    assert d["reading"] == {"difference": "the bank after 300 games helps more", "collecting_from_50_to_300": "not settled"}


def test_list_of_changed_games(eight):
    c = eight(lambda c: 61, 60)[0]
    (g,) = G.changed_games(c["records"])
    p = G.plan(1)
    assert g["task"] == p["heldout"][60] and g["won_with"] == "grow@300" and g["won_by_same_solution"]
    own = G.family(g["task"]).split("-")
    for x in g["shown"]["grow@50"]:
        run = G.family(x["run"]).split("-")
        assert ("type" in x["same"]) == (run[0] == own[0]) and ("destination" in x["same"]) == (run[3] == own[3])
    c["records"][("eval", "grow@300", g["task"])]["actions"] = ["look"] * 8 + ["help"]
    assert not G.changed_games(c["records"])[0]["won_by_same_solution"]


# --- the forecast ---------------------------------------------------------------------------------------------------------
def test_forecast_parts(pool):
    import forecast as F
    assert F.solve([[1.0, 0.0], [1.0, 1.0], [1.0, 2.0]], [1.0, 3.0, 5.0]) == pytest.approx([1.0, 2.0])
    assert F.power(0.0, n_sim=2000)["less than 8 points"] > 0.75 and F.power(0.08, n_sim=2000)["helps more"] > 0.85
    assert F.power(0.0, n_sim=2000, bank_sd=0.05)["less than 8 points"] < 0.65
    # the shortcut for choosing runs agrees with the V6 rule
    A.init("unused", R.V6_BANK, None)
    bank = [{**F.entry(b["task"], b["goal"], []), "words": A.words(b["goal"])} for b in A.BANK]
    for game in pool["heldout"][::30]:
        assert [e["task"] for e in F.pick(game, bank, 0)] == A.choose_memory(game["task"], game["goal"], "retrieved_task", 0, A.BANK)[1]
