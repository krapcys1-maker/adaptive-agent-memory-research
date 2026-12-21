"""The format repair of #466 (tools/alfworld_ladder/rule_v2/src/repair_agent.py): CPU only, no GPU, no ALFWorld.
The unit tests use a scripted model; the end-to-end tests start the real command with stand-ins for `textworld` and
`alfworld` and a small local model server, as tests/test_alfworld_ladder_guarded_run.py does."""
import hashlib
import http.server
import importlib.util
import json
import multiprocessing
import os
import pathlib
import subprocess
import sys
import threading

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


RA = load("repair_agent_under_test", SRC / "repair_agent.py")
RULE = load("rule_agent_for_repair_test", SRC / "rule_agent.py")
TASKS = json.loads((LADDER / "rule_v2" / "data" / "units.json").read_text(encoding="utf-8"))
GO = "<think>ok</think><action>go to desk 1</action>"
UNTAGGED = "I think I should go to the desk first."
CUT = "I think and think"


def test_the_runner_files_stay_pinned():
    """The repair is added without editing rule_agent.py, whose digest other runners pin."""
    digest = hashlib.sha256((SRC / "rule_agent.py").read_bytes()).hexdigest()
    pinned = [line for p in (SRC / "places_agent.py", SRC / "relevance_agent.py")
              for line in p.read_text(encoding="utf-8").splitlines() if '"rule_v2/src/rule_agent.py"' in line]
    assert pinned and all(digest in line for line in pinned)


class Model:
    """(text, finish_reason) per call, then GO."""

    def __init__(self, answers):
        self.answers, self.seeds = list(answers), []

    def __call__(self, prompt, seed):
        self.seeds.append(seed)
        text, finish = self.answers.pop(0) if self.answers else (GO, "stop")
        return text, 10, 0, finish


@pytest.fixture()
def repair(monkeypatch):
    def use(n, answers):
        model = Model(answers)
        monkeypatch.setattr(RA, "A", RULE.A)
        monkeypatch.setattr(RA, "INNER", model)
        monkeypatch.setitem(RA.REPAIR, "n", n)
        RA.reset()
        return model
    return use


def test_off_is_the_single_call_of_the_runner(repair):
    model = repair(0, [(UNTAGGED, "stop")])
    assert RA.repair_chat("p", 11) == (UNTAGGED, 10, 0, "stop")
    assert model.seeds == [11] and (RA.STATE["untagged_first"], RA.STATE["calls"], RA.STATE["first"]) == (1, 0, [])


def test_an_untagged_answer_is_asked_again_with_a_new_seed(repair):
    model = repair(2, [(UNTAGGED, "stop"), (GO, "stop")])
    assert RA.repair_chat("p", 11) == (GO, 20, 0, "stop")
    assert model.seeds == [11, RULE.A._h(11, "repair", 1) % (2 ** 31)]
    assert (RA.STATE["calls"], RA.STATE["repaired"], RA.STATE["first"]) == (1, 1, [{"step": 1, "answer": UNTAGGED}])


def test_the_repair_stops_after_n_attempts(repair):
    model = repair(2, [(UNTAGGED, "stop")] * 3)
    assert RA.repair_chat("p", 11)[0] == UNTAGGED
    assert len(set(model.seeds)) == 3 and (RA.STATE["calls"], RA.STATE["repaired"]) == (2, 0)


def test_cut_answers_are_never_repaired(repair):
    model = repair(2, [(CUT, "length")])
    assert RA.repair_chat("p", 11)[0] == CUT and len(model.seeds) == 1 and RA.STATE["untagged_first"] == 0
    model = repair(2, [(UNTAGGED, "stop"), (CUT, "length")])
    assert RA.repair_chat("p", 11)[0] == CUT and len(model.seeds) == 2 and RA.STATE["repaired"] == 0


def test_an_episode_with_unanswered_steps_is_an_error(repair, monkeypatch):
    """Every step of the record must have gone through the repair."""
    repair(0, [])

    def guarded(job):
        RA.repair_chat("p", 11)
        return {"unit": job["unit"], "arm": job["arm"], "seed": job["seed"], "metrics": {"steps": 2}}
    monkeypatch.setattr(RA, "GUARDED_EPISODE", guarded)
    rec = RA.episode({"unit": "u", "arm": "none", "seed": 3})
    assert rec == {"unit": "u", "arm": "none", "seed": 3, "error": "1 answered steps in 2 steps"}


def test_a_records_file_from_another_version_is_refused(tmp_path):
    out = tmp_path / "records.jsonl"
    out.write_text(json.dumps({"metrics": {"format_repair": 2, "repair_agent": RA.DIGEST}}) + "\n")
    assert RA.same_setting(str(out), 2) is None
    out.write_text(json.dumps({"metrics": {"format_repair": 2, "repair_agent": "0" * 12}}) + "\n")
    assert "use a new file" in RA.same_setting(str(out), 2)


def test_the_command_checks_its_setting():
    with pytest.raises(SystemExit, match="needs --format-repair"):
        RA.main(["run", "--batch", "b", "--out", "o"])
    with pytest.raises(SystemExit, match="0 to 3"):
        RA.main(["run", "--format-repair", "4", "--batch", "b", "--out", "o"])


TEXTWORLD = '''
import time
time.sleep = lambda seconds: None


class EnvInfos:
    def __init__(self, **k):
        pass
'''
GYM = '''
class Env:
    def reset(self):
        self.n = 0
        return ("-= Welcome =-\\n\\nYou are in a room.\\n\\nYour task is to: put some mug in desk.",
                {"won": False, "admissible_commands": ["go to desk 1", "look"]})

    def step(self, action):
        self.n += action == "go to desk 1"
        return "ok.", 0, self.n == 2, {"won": self.n == 2, "admissible_commands": ["go to desk 1", "look"]}

    def close(self):
        pass


def register_game(*a, **k):
    return "game"


def make(env_id):
    return Env()
'''


class Server:
    """/tokenize: a word count; chat: UNTAGGED for a seed in `untagged_seeds`, else the next scripted reply, then GO."""

    def __init__(self):
        self.replies, self.untagged_seeds = [], set()
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/tokenize":
                    return self.reply({"count": len(body["prompt"].split())})
                if body.get("seed") in outer.untagged_seeds:
                    text = UNTAGGED
                else:
                    text = outer.replies.pop(0) if outer.replies else GO
                self.reply({"choices": [{"message": {"content": text}, "finish_reason": "stop"}],
                            "usage": {"prompt_tokens": 10, "completion_tokens": 5}})

            def reply(self, obj):
                data = json.dumps(obj).encode()
                self.send_response(200)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


LAUNCH = '''
import multiprocessing
import runpy
import sys

if __name__ == "__main__":
    multiprocessing.set_start_method(sys.argv[1])
    sys.argv = sys.argv[2:]
    runpy.run_path(sys.argv[0], run_name="__main__")
'''


@pytest.fixture
def run(tmp_path):
    """run(n, replies) -> (returncode, records, stderr) of one game with a single worker; the records file is kept.
    With `games`, `parallel` and `method` it plays that many games with that many workers, started that way."""
    server = Server()
    files = {"textworld/__init__.py": TEXTWORLD, "textworld/gym.py": GYM, "alfworld/__init__.py": "",
             "alfworld/agents/__init__.py": "", "alfworld/agents/environment/__init__.py": "",
             "alfworld/agents/environment/alfred_tw_env.py": "class AlfredDemangler: pass\nclass AlfredInfos: pass\n"}
    for rel, text in files.items():
        (tmp_path / "stubs" / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / "stubs" / rel).write_text(text, encoding="utf-8")
    (tmp_path / "launch.py").write_text(LAUNCH, encoding="utf-8")

    def go(n, replies, out="records.jsonl", games=1, parallel=1, method=None, untagged_seeds=()):
        server.replies, server.untagged_seeds = list(replies), set(untagged_seeds)
        batch = tmp_path / f"batch{games}.jsonl"
        batch.write_text("".join(json.dumps({"unit": f"rv2~{t}", "task": t, "arm": "none", "seed": 3}) + "\n"
                                 for t in TASKS[:games]))
        path = tmp_path / out
        env = {**os.environ, "PYTHONPATH": str(tmp_path / "stubs"), "LADDER_VLLM": server.url, "PYTHONDONTWRITEBYTECODE": "1"}
        start = [str(tmp_path / "launch.py"), method] if method else []
        p = subprocess.run([sys.executable, *start, str(SRC / "repair_agent.py"), "run", "--format-repair", str(n),
                            "--batch", str(batch), "--out", str(path), "--data-root", "games",
                            "--parallel", str(parallel)],
                           env=env, capture_output=True, text=True, encoding="utf-8", timeout=180)
        recs = [json.loads(x) for x in path.read_text(encoding="utf-8").splitlines()] if path.exists() else []
        return p.returncode, recs, p.stderr

    yield go
    server.http.shutdown()
    server.http.server_close()


def test_a_repaired_step_is_played_and_recorded(run):
    code, recs, err = run(2, [UNTAGGED, GO, GO])
    assert code == 0, err
    m = recs[0]["metrics"]
    assert recs[0]["actions"] == ["go to desk 1", "go to desk 1"] and m["won_step"] == 2
    assert (m["format_repair"], m["untagged_before_repair"], m["untagged_not_truncated"], m["repair_calls"],
            m["repaired_steps"]) == (2, 1, 0, 1, 1)
    assert m["repair_first_answers"] == [{"step": 1, "answer": UNTAGGED}]
    assert m["repair_agent"] == RA.DIGEST and "guarded_run" in m and "multi_action_answers" in m


def test_without_repair_the_untagged_step_is_wasted_as_before(run):
    code, recs, err = run(0, [UNTAGGED, GO, GO])
    assert code == 0, err
    m = recs[0]["metrics"]
    assert recs[0]["actions"] == ["None", "go to desk 1", "go to desk 1"] and m["won_step"] == 3
    assert (m["format_repair"], m["untagged_before_repair"], m["untagged_not_truncated"], m["repair_calls"]) == (0, 1, 1, 0)


def test_a_records_file_holds_one_setting(run):
    assert run(2, [GO, GO])[0] == 0
    code, recs, err = run(1, [GO, GO])
    assert code != 0 and "use a new file" in err and len(recs) == 1


@pytest.mark.parametrize("method", [m for m in ("fork", "spawn", "forkserver") if m in multiprocessing.get_all_start_methods()])
def test_every_worker_has_the_repair(run, method):
    """Two games on two workers: only the first step of the first game is untagged, and only its record shows a repair."""
    first = f"rv2~{TASKS[0]}"
    code, recs, err = run(2, [], games=2, parallel=2, method=method,
                          untagged_seeds={RULE.A._h(first, "none", 3, 0) % (2 ** 31)})
    assert code == 0, err
    got = {r["unit"]: (r["actions"], r["metrics"]["untagged_before_repair"], r["metrics"]["untagged_not_truncated"],
                       r["metrics"]["repair_calls"], r["metrics"]["repaired_steps"], r["metrics"]["repair_agent"])
           for r in recs}
    assert got == {first: (["go to desk 1", "go to desk 1"], 1, 0, 1, 1, RA.DIGEST),
                   f"rv2~{TASKS[1]}": (["go to desk 1", "go to desk 1"], 0, 0, 0, 0, RA.DIGEST)}
