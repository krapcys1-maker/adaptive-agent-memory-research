"""CPU tests of the growing-bank study (tools/alfworld_ladder/growing_bank): no GPU, no ALFWorld, no model.

The end-to-end tests run the real runner, its worker processes and RULE-V2's game loop against a toy game (a stand-in
for the `textworld` and `alfworld` packages) and a local stand-in for the vLLM server whose answers depend only on the
prompt and the sampling seed. So two runs of a chunk must give the same games, whatever the order in which episodes
finish."""
import collections
import hashlib
import json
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
    assert len(jobs) == G.N_JOBS == 1320
    for i, t in enumerate(stream):
        assert jobs[("stream", "none", t)]["bank"] is None
        bank = jobs[("stream", "grow", t)]["bank"]
        assert (bank is None and i < 25) or (bank[0] == "grow" and bank[1] <= i and bank[1] in G.ENDS)
    by = {c: {j["bank"] for k, j in jobs.items() if k[:2] == ("eval", c)} for c in G.EVAL_CONDS}
    assert by == {"none": {None}, "placebo": {None}, "grow@50": {("grow", 50)}, "grow@150": {("grow", 150)},
                  "grow@300": {("grow", 300)}, "nomem@300": {("nomem", 300)}}


def test_order_of_work(pool):
    jobs, stream = G.jobs_of(1, pool), G.plan(1, pool)["stream"]
    first = G.ready(jobs, {}, stream)
    assert first[:25] == [("stream", "grow", t) for t in stream[:25]] and first[25][1] == "none"
    done = {("stream", "grow", t): 1 for t in stream[:24]}
    assert G.ready(jobs, done, stream)[:2] == [("stream", "grow", stream[24]), ("stream", "none", stream[0])]
    done[("stream", "grow", stream[24])] = 1
    assert [k for k in G.ready(jobs, done, stream) if k[1] == "grow"] == [("stream", "grow", t) for t in stream[25:50]]
    done = {k: 1 for k in jobs if k[0] == "stream"}
    late = G.ready(jobs, done, stream)
    assert len(late) == 720 and len({k[1] for k in late[:30]}) == 6      # the conditions are mixed
    done.popitem()
    assert all(k[0] == "stream" for k in G.ready(jobs, done, stream))


def test_readings():
    assert G.interval([0.1] * 8)["ci95"] == [0.1, 0.1]
    iv = G.interval([0, 0.1, 0, 0.1, 0, 0.1, 0, 0.1])
    assert iv["mean"] == 0.05 and iv["ci95"] == [0.0053, 0.0947]          # 2.365 * 0.053452 / sqrt(8) = 0.0447
    assert G.reading(0.01, 0.2) == "keeps learning" and G.reading(0.01, 0.07).endswith("less than 8 points")
    assert G.reading(-0.2, -0.01) == "gets worse" and G.reading(-0.07, 0.07).startswith("levels off")
    assert G.reading(-0.01, 0.09) == G.reading(-0.09, 0.01) == "open"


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
    state = {"empty": None, "seeds": None, "probe": "stop"}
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
        self.reply({"version": "toy"} if self.path == "/version"
                   else {"data": [{"id": G.MODEL, "max_model_len": 16384}]})

    def do_POST(self):
        q = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path == "/tokenize":
            return self.reply({"count": len(q["prompt"].split())})
        prompt = q["messages"][0]["content"]
        if "admissible" not in prompt:                         # the question whether thinking mode is off
            return self.reply({"choices": [{"message": {"content": "OK"}, "finish_reason": Model.state["probe"]}]})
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
            text = "" if q["seed"] in first else text
        self.reply({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                    "usage": {"prompt_tokens": len(prompt.split()), "completion_tokens": 3}})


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
                        "EVAL_CONDS": ("none", "placebo", "grow@6", "grow@12", "nomem@12"),
                        "PRIMARY": ("grow@12", "grow@6"), "SECONDARY": (("grow@12", "none"),)}.items():
        monkeypatch.setattr(G, name, value)
    srv = ThreadingHTTPServer(("127.0.0.1", 0), Model)
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    url = f"http://127.0.0.1:{srv.server_port}"
    monkeypatch.setitem(A.CFG, "base_url", url)
    monkeypatch.setitem(A.CFG, "model", G.MODEL)
    monkeypatch.setenv("LADDER_VLLM", url)                     # the worker processes read these
    monkeypatch.setenv("LADDER_MODEL", G.MODEL)
    Model.state.update(empty=None, seeds=None, probe="stop")
    yield {"root": root, "tmp": tmp_path, "games": toys}
    srv.shutdown()
    srv.server_close()


def run(toy, name, parallel=4):
    return G.main(["run", "--chunk", "1", "--out", str(toy["tmp"] / name), "--data-root", str(toy["root"]),
                   "--parallel", str(parallel)])


def content(folder):
    out = {}
    for k, r in G.read_records(str(folder)).items():
        r["metrics"].pop("seconds")
        out[k] = r
    return out


def errors_of(folder):
    """A busy test machine may add connection errors of its own. The runner repeats those episodes too."""
    return [json.loads(x) for x in (folder / "errors.jsonl").read_text(encoding="utf-8").splitlines()]


def banks(folder):
    return {p.name: p.read_bytes() for p in sorted((folder / "banks").iterdir())}


def test_a_stopped_run_gives_the_same_banks_and_games(toy, capsys):
    """The whole chunk at once, and the same chunk stopped in the middle of a record and continued with another number
    of parallel episodes, with a worker that dies and a game whose first answers are empty."""
    assert run(toy, "a") == 0
    a = toy["tmp"] / "a"
    recs = content(a)
    assert len(recs) == 12 * 2 + 6 * 5 and G.check(str(a)) == []
    assert set(banks(a)) == {"grow-003.jsonl", "grow-006.jsonl", "grow-012.jsonl", "nomem-012.jsonl"}
    grown = [json.loads(x)["task"] for x in banks(a)["grow-012.jsonl"].decode().splitlines()]
    stream = G.plan(1)["stream"]
    assert 2 < len(grown) < 12 and grown == [t for t in stream if recs[("stream", "grow", t)]["metrics"]["won"]]
    assert sum(r["metrics"]["multi_action_answers"] for r in recs.values()) > 0

    b = toy["tmp"] / "b"
    b.mkdir()
    shutil.copy(a / "run.json", b / "run.json")
    lines = (a / "records.jsonl").read_bytes().split(b"\n")
    (b / "records.jsonl").write_bytes(b"\n".join(lines[:17]) + b"\n" + lines[17][:200])
    (toy["root"] / stream[10] / "game.tw-pddl.crash").write_text("")
    assert run(toy, "b", parallel=2) == 0
    assert content(b) == recs and banks(b) == banks(a) and G.check(str(b)) == []
    assert (b / "records.torn.jsonl").read_bytes() == lines[17][:200] + b"\n"
    died = [e for e in errors_of(b) if e["error"] == "the worker process died"]
    assert len(died) == 1 and died[0]["key"][2] == stream[10]
    sessions = [json.loads(x) for x in (b / "sessions.jsonl").read_text().splitlines()]
    assert sessions[0]["episodes"] == len(recs) - 17

    # the check sees a changed result, a changed bank and a changed choice of runs
    path, good = b / "records.jsonl", (b / "records.jsonl").read_text(encoding="utf-8")
    rows = [json.loads(x) for x in good.splitlines()]
    early = next(r for r in rows if r["cond"] == "grow" and r["metrics"]["won"] and r["position"] <= 3)
    early["metrics"].update(won=False, won_step=None)
    early["solved"] = False
    early.pop("trajectory")
    path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert any("not the bank that the records give" in x for x in G.check(str(b)))
    with pytest.raises(ValueError, match="does not match the bank"):
        run(toy, "b")
    path.write_text(good + good.splitlines()[0] + "\n", encoding="utf-8")
    with pytest.raises(ValueError, match="two records"):
        G.read_records(str(b))

    # a run never continues under other settings
    monkey = json.loads((a / "run.json").read_text())
    (a / "run.json").write_text(json.dumps({**monkey, "max_tokens": 5}))
    with pytest.raises(SystemExit, match="max_tokens"):
        run(toy, "a")


def test_an_empty_answer_is_played_again_not_lost(toy):
    task = G.plan(1)["stream"][0]
    Model.state["empty"] = "put " + next(g["goal"] for g in toy["games"]["stream"] if g["task"] == task).split()[1] + " in bin"
    assert run(toy, "c") == 0
    errors = [e for e in errors_of(toy["tmp"] / "c") if "EmptyAnswer" in e["error"]]
    assert len(errors) == 1 and errors[0]["key"][2] == task
    recs = G.read_records(str(toy["tmp"] / "c"))
    assert len(recs) == 54 and all(r["actions"] and len(r["actions"]) == r["metrics"]["steps"] for r in recs.values())
    assert G.read_errors(str(toy["tmp"] / "c" / "errors.jsonl"))[tuple(errors[0]["key"])] == 1


def test_a_server_failure_is_an_error_not_a_loss(toy, monkeypatch):
    G.init_worker(str(toy["root"]), "v6")
    monkeypatch.setattr(A.time, "sleep", lambda s: None)
    job = next(iter(G.jobs_of(1).values()))
    assert G.play(job)["metrics"]["steps"] > 0
    monkeypatch.setitem(A.CFG, "base_url", "http://127.0.0.1:9")
    r = G.play(job)
    assert set(r) == {"error", "key"} and "model server failed" in r["error"]


def test_a_wrong_setup_is_refused(toy):
    Model.state["probe"] = "length"
    with pytest.raises(SystemExit, match="thinking mode"):
        run(toy, "d")
    task = toy["games"]["heldout"][0]["task"]
    (toy["root"] / task / "game.tw-pddl").write_text("{}")
    if task in G.plan(1)["heldout"]:
        with pytest.raises(SystemExit, match="reference archive"):
            run(toy, "d")
    else:
        with pytest.raises(SystemExit, match="reference archive"):
            G.check_games([task], str(toy["root"]), toy["games"])


# --- the decision over chunks ---------------------------------------------------------------------------------------------
def fake_chunk(pool, c, rates, **cfg):
    """A complete chunk where each held-out condition wins a given number of its 120 games."""
    recs = {}
    for i, (k, j) in enumerate(G.jobs_of(c, pool).items()):
        n = rates.get(k[1], 60)
        ok = k[0] == "stream" or G.plan(c, pool)["heldout"].index(k[2]) < n
        m = {"won": ok, "won_step": 9 if ok else None, "steps": 9 if ok else 50, "untagged_not_truncated": 0,
             "truncated": 0, "invalid_actions": 0, "block_length_diff": 0.01, "multi_action_answers": 0,
             "empty_retries": 0, "bank_size": 5, "shown_same_type": 2}
        recs[k] = {"phase": k[0], "cond": k[1], "task": k[2], "metrics": m, "solved": ok}
    return {"chunk": c, "model": G.MODEL, "prompt": "v6", "vllm": "x", "max_model_len": 16384, **cfg}, recs


def test_decide(pool, monkeypatch):
    monkeypatch.setattr(G, "games", lambda: pool)
    plans = {c: G.plan(c, pool) for c in range(1, 9)}
    monkeypatch.setattr(G, "plan", lambda c, p=None: plans[c])
    up = [fake_chunk(pool, c, {"grow@300": 66 + c % 2, "grow@50": 55}) for c in range(1, 9)]
    d = G.decide(up)
    assert d["reading"] == "keeps learning" and d["problems"] == []
    assert d["primary"]["mean"] == pytest.approx(11.5 / 120, abs=1e-3) and len(d["primary"]["per_chunk"]) == 8
    flat = [fake_chunk(pool, c, {"grow@300": 60 + c % 3 - 1, "grow@50": 60}) for c in range(1, 9)]
    assert G.decide(flat)["reading"].startswith("levels off")
    # no answer from a part of the chunks, from another model, from mixed settings or from an incomplete chunk
    assert G.decide(up[:5])["reading"] == "no registered answer" and G.decide(up[:5])["primary"]
    assert "not the registered model" in G.decide([({**c, "model": "other"}, r) for c, r in up])["problems"][0]
    mixed = up[:7] + [({**up[7][0], "max_tokens": 9}, up[7][1])]
    assert "different settings" in G.decide(mixed)["problems"][0]
    short = up[:7] + [(up[7][0], dict(list(up[7][1].items())[:-1]))]
    assert "an incomplete chunk" in G.decide(short)["problems"]
    # a difference in answer format between the two compared conditions blocks the answer
    for _, r in up:
        for k, x in r.items():
            if k[:2] == ("eval", "grow@300"):
                x["metrics"]["untagged_not_truncated"] = 2
    assert "answer format" in G.decide(up)["problems"][0]


# --- the forecast ---------------------------------------------------------------------------------------------------------
def test_forecast_parts(pool):
    import forecast as F
    assert F.solve([[1.0, 0.0], [1.0, 1.0], [1.0, 2.0]], [1.0, 3.0, 5.0]) == pytest.approx([1.0, 2.0])
    p = F.power(0.0, 2000)
    assert p["levels off (within 8 points)"] > 0.75 and F.power(0.08, 2000)["keeps learning"] > 0.85
    # the shortcut for choosing runs agrees with the V6 rule
    A.init("unused", R.V6_BANK, None)
    bank = [{**F.entry(b["task"], b["goal"], []), "words": A.words(b["goal"])} for b in A.BANK]
    for game in pool["heldout"][::30]:
        assert [e["task"] for e in F.pick(game, bank, 0)] == A.choose_memory(game["task"], game["goal"], "retrieved_task", 0, A.BANK)[1]
