"""End-to-end CPU tests of tools/alfworld_ladder/guarded_run.py: no GPU, no ALFWorld. Each test starts the real command with
its real worker processes. The model server is a small local HTTP server with scripted answers, and stand-ins for `textworld`
and `alfworld` play a game that the second `go to desk 1` wins."""
import http.server
import importlib.util
import json
import os
import pathlib
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
RUNNERS = {"ladder": "agent.py", "v5b": "v5b/src/agent.py", "v6": "v6/src/agent.py",
           "rule_v2": "rule_v2/src/rule_agent.py", "stale": "rule_v2/src/stale_agent.py"}
TASKS = json.loads((LADDER / "rule_v2" / "data" / "units.json").read_text(encoding="utf-8"))
GO = "<think>ok</think><action>go to desk 1</action>"
TWO = "<action>look</action> or rather <action>go to desk 1</action>"
TWICE = GO + GO

TEXTWORLD = '''
import time
time.sleep = lambda seconds: None      # the runner waits 5 to 20 s after a failed call


class EnvInfos:
    def __init__(self, **k):
        pass
'''
GYM = '''
import os


class Env:
    def reset(self):
        self.n = 0
        return ("-= Welcome =-\\n\\nYou are in a room.\\n\\nYour task is to: put some mug in desk.",
                {"won": False, "admissible_commands": ["go to desk 1", "look"]})

    def step(self, action):
        self.n += action == "go to desk 1"
        return f"worker {os.getpid()}.", 0, self.n == 2, {"won": self.n == 2, "admissible_commands": ["go to desk 1", "look"]}

    def close(self):
        pass


def register_game(*a, **k):
    return "game"


def make(env_id):
    return Env()
'''


class Server:
    """Answers /tokenize with a word count and a chat request with the next scripted reply (500 = a failure), then GO."""

    def __init__(self):
        self.replies = []
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/tokenize":
                    return self.reply(200, {"count": len(body["prompt"].split())})
                r = outer.replies.pop(0) if outer.replies else GO
                if r == 500:
                    return self.reply(500, {})
                self.reply(200, {"choices": [{"message": {"content": r}, "finish_reason": "stop"}],
                                 "usage": {"prompt_tokens": 10, "completion_tokens": 5}})

            def reply(self, code, obj):
                data = json.dumps(obj).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


@pytest.fixture
def play(tmp_path):
    """play(runner, replies, games, guarded) -> (records, stderr) of one run with a single worker."""
    server = Server()
    files = {"textworld/__init__.py": TEXTWORLD, "textworld/gym.py": GYM, "alfworld/__init__.py": "",
             "alfworld/agents/__init__.py": "", "alfworld/agents/environment/__init__.py": "",
             "alfworld/agents/environment/alfred_tw_env.py": "class AlfredDemangler: pass\nclass AlfredInfos: pass\n"}
    for rel, text in files.items():
        (tmp_path / "stubs" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "stubs" / rel).write_text(text, encoding="utf-8")

    def run(runner, replies, games=1, guarded=True):
        server.replies = list(replies)
        batch, out = tmp_path / "batch.jsonl", tmp_path / "records.jsonl"
        batch.write_text("".join(json.dumps({"unit": f"rv2~{t}", "task": t, "arm": "none", "seed": 0}) + "\n"
                                 for t in TASKS[:games]), encoding="utf-8")
        out.unlink(missing_ok=True)
        command = [str(LADDER / "guarded_run.py"), runner] if guarded else [str(LADDER / RUNNERS[runner])]
        command += ["run"] if runner in ("rule_v2", "stale") else []
        env = {**os.environ, "PYTHONPATH": str(tmp_path / "stubs"), "LADDER_VLLM": server.url, "PYTHONDONTWRITEBYTECODE": "1"}
        p = subprocess.run([sys.executable, *command, "--batch", str(batch), "--out", str(out), "--data-root", "games",
                            "--parallel", "1"], env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)
        assert p.returncode == 0, p.stderr
        return [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()], p.stderr

    yield run
    server.http.shutdown()
    server.http.server_close()


OUTAGE = ["", 500, 500, 500]


@pytest.mark.parametrize("runner", RUNNERS)
def test_repairs_hold_for_every_runner(play, tmp_path, runner):
    """Game 1: an outage after an empty answer. Game 2: two different actions in one answer, then the same one twice."""
    records, stderr = play(runner, [*OUTAGE, TWO, TWICE], games=2)
    errors = tmp_path / "records.jsonl.errors.jsonl"                 # stale_agent.py keeps its errors in a file
    assert "no answer in 4 tries: 1 empty, 3 failed" in stderr + (errors.read_text("utf-8") if errors.exists() else "")
    assert [r["unit"] for r in records] == [f"rv2~{TASKS[1]}"]       # the game that met the outage has no record
    m = records[0]["metrics"]
    assert records[0]["actions"] == ["go to desk 1"] * 2 and records[0]["solved"]        # the last pair is still played
    assert (m["multi_action_answers"], m["multi_action_conflicts"], m["untagged_not_truncated"]) == (2, 1, 0)
    assert len(m["guarded_run"]) == 12


def test_the_pinned_runner_alone_turns_the_outage_into_a_step(play):
    records, _ = play("v6", [*OUTAGE, TWO], guarded=False)
    assert records[0]["actions"][0] == "None" and records[0]["metrics"]["empty_retries"] == 1
    assert "multi_action_answers" not in records[0]["metrics"]


def test_four_empty_answers_of_a_working_server_stay_a_step(play):
    records, _ = play("v6", ["", "", "", ""])
    assert records[0]["actions"] == ["None", "go to desk 1", "go to desk 1"]
    assert records[0]["metrics"]["empty_retries"] == 4


def test_an_answer_after_empty_and_failed_tries_is_played(play):
    records, _ = play("v6", ["", 500, 500, GO])
    assert records[0]["actions"] == ["go to desk 1"] * 2 and records[0]["metrics"]["empty_retries"] == 1


@pytest.mark.parametrize("runner", ["v6", "rule_v2", "stale"])
def test_workers_are_replaced_after_20_episodes(play, runner):
    records, _ = play(runner, [], games=41)
    per_worker = {}
    for r in records:
        pid = r["evidence"].split("worker ")[1].split(".")[0]
        per_worker[pid] = per_worker.get(pid, 0) + 1
    assert sorted(per_worker.values()) == [1, 20, 20]


def test_unknown_runner_is_refused():
    p = subprocess.run([sys.executable, str(LADDER / "guarded_run.py"), "v7"], capture_output=True, text=True)
    assert p.returncode != 0 and "usage" in p.stderr


class FakePool:
    """Runs the jobs in this process and records how many episodes a worker would play before it is replaced."""
    episodes = []

    def __init__(self, workers, maxtasksperchild=None):
        self.tasks = maxtasksperchild

    def __enter__(self):
        return self

    def __exit__(self, *a):
        pass

    def map(self, f, jobs, chunksize=1):
        self.episodes.append(self.tasks and self.tasks * chunksize)
        return [f(j) for j in jobs]

    imap = map


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name.replace("-", "_") + "_" + path.stem, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_replay_and_bank_build_replace_their_workers(tmp_path, monkeypatch, capsys):
    monkeypatch.setattr(FakePool, "episodes", [])
    replay = load(ROOT / "data" / "contrib" / "rulev2-qwen3-4b-krapcys1-maker-b1-15" / "replay.py")
    monkeypatch.setattr(replay, "Pool", FakePool, raising=False)
    monkeypatch.setattr(replay, "play", lambda job: (job[1], job[2], True, ()))
    monkeypatch.setattr(sys, "argv", ["replay.py", "--data-root", "games"])
    assert replay.main() == 0 and "records.jsonl: 1800/1800" in capsys.readouterr().out

    build = load(LADDER / "build_data.py")
    for family in ("pick_and_place_simple-Mug-None-Desk-1", "look_at_obj_in_light-CD-None-DeskLamp-2"):
        (tmp_path / "train" / family / "trial").mkdir(parents=True)
        (tmp_path / "train" / family / "trial" / "game.tw-pddl").write_text("{}", encoding="utf-8")
    monkeypatch.setattr(build, "Pool", FakePool)
    monkeypatch.setattr(build, "replay", lambda job: {"task": job[1], "family": build.family_of(job[1]),
                                                      "type": build.ttype_of(job[1]), "won": True, "all_admissible": True})
    monkeypatch.setattr(sys, "argv", ["build_data.py", "--data-root", str(tmp_path), "--out", str(tmp_path / "out")])
    build.main()
    assert len((tmp_path / "out" / "bank.jsonl").read_text(encoding="utf-8").splitlines()) == 2
    assert FakePool.episodes == [20, 20]
