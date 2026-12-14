"""CPU tests of the relevance test (tools/alfworld_ladder/rule_v2/src/relevance_agent.py, relevance_analysis.py): no GPU,
no ALFWorld. The model server is a small local HTTP server with scripted answers, the game a scripted stand-in."""
import collections
import csv
import http.server
import importlib.util
import json
import pathlib
import random
import sys
import threading
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(name + "_under_test", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M = load("relevance_agent")
X = load("relevance_analysis")
A, B, R = M.A, M.B, M.R
GOALS = json.loads((LADDER / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
UNITS = R.units()
WIN = "<think>ok</think><action>go to desk 1</action>"


class Server:
    """Answers /tokenize with a word count and /v1/chat/completions from a list of scripted replies."""

    def __init__(self):
        self.replies, self.requests = [], 0
        outer = self

        class H(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                if self.path == "/tokenize":
                    return self.reply(200, {"count": len(body["prompt"].split())})
                outer.requests += 1
                r = outer.replies.pop(0) if outer.replies else WIN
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

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), H)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


class Env:
    """A game that is won by the second `go to desk 1`."""
    def __init__(self, path):
        self.goal = next(GOALS[t] for t in UNITS if t in path.replace("\\", "/"))

    def reset(self):
        self.n, goal = 0, self.goal
        return f"-= Welcome =-\n\nYou are in a room.\n\nYour task is to: {goal}.", {"admissible_commands": ["go to desk 1"]}

    def step(self, action):
        self.n += action == "go to desk 1"
        return "You arrive at desk 1.", 0, self.n == 2, {"won": self.n == 2, "admissible_commands": ["go to desk 1"]}

    def close(self):
        pass


@pytest.fixture()
def lab(monkeypatch):
    server = Server()
    tw, gym = types.ModuleType("textworld"), types.ModuleType("textworld.gym")
    tw.EnvInfos, tw.gym = (lambda **k: k), gym
    gym.register_game, gym.make = (lambda path, *a, **k: path), Env
    wrappers = types.ModuleType("alfworld.agents.environment.alfred_tw_env")
    wrappers.AlfredDemangler, wrappers.AlfredInfos = (lambda: None), None
    mods = {"textworld": tw, "textworld.gym": gym, "alfworld": types.ModuleType("alfworld"),
            "alfworld.agents": types.ModuleType("alfworld.agents"),
            "alfworld.agents.environment": types.ModuleType("alfworld.agents.environment"),
            "alfworld.agents.environment.alfred_tw_env": wrappers}
    for name, mod in mods.items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setitem(A.CFG, "base_url", server.url)
    monkeypatch.setattr(A.time, "sleep", lambda s: None)
    R.init_worker("unused", None, "v6", 20, 50)
    yield server
    server.http.shutdown()
    server.http.server_close()


def job(arm="random_same_type", task=UNITS[0], **extra):
    return {"unit": f"rel1~{task}", "task": task, "arm": arm, "seed": 0, "attempt": 1, "runner": "x", **extra}


def table():
    return list(csv.DictReader(open(M.TABLE, encoding="utf-8")))


# --- instrument and blocks -------------------------------------------------------------------------------------------
def test_pinned_files_and_the_frozen_table_are_unchanged(monkeypatch):
    assert len(M.check_instrument()) == 12
    monkeypatch.setitem(M.PINS, "agent.py", "0" * 64)
    with pytest.raises(ValueError, match="agent.py differs"):
        M.check_instrument()


def test_both_samplers_render_the_bank_exactly_as_v6_does():
    entries = [json.loads(x) for x in open(R.V6_BANK, encoding="utf-8")]
    assert all(A.render(e) == B.render(e) for e in entries)
    assert A.MEMORY_WRAPPER == B.MEMORY_WRAPPER and A.CFG["k"] == B.CFG["k"] == 2


def test_frozen_table_keeps_the_exclusions():
    rows = table()
    assert len(rows) == 300 * 4 and {r["task"] for r in rows} == set(UNITS)
    shown = {(r["task"], r["arm"]): (r["source_1"], r["source_2"]) for r in rows}
    for (task, arm), src in shown.items():
        assert len(set(src)) == 2
        assert all(M.family(s) != M.family(task) for s in src)
        if arm != "retrieved_task":
            assert not set(src) & set(shown[(task, "retrieved_task")])
        types_ = {A.ttype_of(s) == A.ttype_of(task) for s in src}
        assert arm not in ("random_same_type", "random_other_type") or types_ == {arm == "random_same_type"}


def test_frozen_table_lengths_are_the_documented_ones():
    off = collections.Counter(r["arm"] for r in table() if abs(float(r["length_diff"])) > 0.03)
    assert off == {"random_same_type": 34, "random_other_type": 26, "random_bank": 6}
    assert all(abs(int(r["tokens"]) / int(r["target_tokens"]) - 1 - float(r["length_diff"])) < 1e-3 for r in table())


def test_place_hint_is_the_published_one_for_retrieved_task():
    hit = collections.defaultdict(set)
    for r in csv.DictReader(open(LADDER / "rule_v2" / "data" / "stale_pr_table.csv", encoding="utf-8")):
        hit[r["unit"].split("~", 1)[1]].update({r["item"]} if r["P_holds_target"] == "1" else ())
    got = {r["task"]: int(r["place_right"]) for r in table() if r["arm"] == "retrieved_task"}
    assert got == {t: len(hit[t]) for t in UNITS} and sum(v > 0 for v in got.values()) == 198
    assert sum(r["pair_in_bank"] == "0" for r in table() if r["arm"] == "retrieved_task") == 67


def test_drawing_is_deterministic_and_length_matched(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", lambda text: len(text.split()))
    A.init("unused", R.V6_BANK, None)
    for task in UNITS[::75]:
        for arm in M.RANDOM_ARMS:
            one = M.draw(task, GOALS[task], arm, 0, A.BANK)
            assert one == M.draw(task, GOALS[task], arm, 0, A.BANK)
            assert abs(one[1] / one[2] - 1) < 0.5
    assert M.draw(UNITS[0], GOALS[UNITS[0]], "random_same_type", 0, A.BANK)[0] != \
        M.draw(UNITS[0], GOALS[UNITS[0]], "random_same_type", 1, A.BANK)[0]


@pytest.mark.parametrize("arm", M.ARMS)
def test_the_prompt_shows_the_table_pair_and_records_its_exposure(lab, arm):
    task = UNITS[120]
    sel = M.select(task, GOALS[task], arm, 0, "v6")
    if arm == "placebo":
        assert sel["sources"] == []
        return
    row = M.load_table()[(task, arm)]
    by_task = {b["task"]: b for b in A.BANK}
    assert sel["sources"] == [row["source_1"], row["source_2"]]
    assert sel["block"] == A.wrap([A.render(by_task[s]) for s in sel["sources"]]) and sel["block"] in sel["suffix"]
    assert sel["suffix"].endswith(A.FORMAT_REMINDER)
    for k in ("place_right", "same_pair", "pair_in_bank"):
        assert sel["metrics"][k] == int(row[k])


def test_a_changed_retrieval_is_refused(lab, monkeypatch):
    monkeypatch.setitem(M._TABLE, M.TABLE, {(UNITS[0], "retrieved_task"): {"source_1": "a", "source_2": "b"}})
    with pytest.raises(RuntimeError, match="differ from the frozen table"):
        M.select(UNITS[0], GOALS[UNITS[0]], "retrieved_task", 0, "v6")


# --- the two reported flaws ------------------------------------------------------------------------------------------
def test_an_episode_is_played_and_recorded(lab, tmp_path):
    rec = M.episode(job(answers_dir=str(tmp_path)))
    assert rec["solved"] and rec["metrics"]["won_step"] == 2 and rec["metrics"]["stage"] == "relevance-v1"
    assert rec["metrics"]["multi_action_answers"] == 0 and len(rec["memory_sources"]) == 2
    saved = json.loads(next(tmp_path.iterdir()).read_text(encoding="utf-8"))
    assert saved["answers"] == [WIN, WIN]


def test_answers_with_two_action_pairs_are_counted_and_the_last_one_is_played(lab):
    lab.replies = ["<action>look</action> or <action>go to desk 1</action>",
                   "<action>go to desk 1</action><action>go to desk 1</action>"]
    m = M.episode(job())["metrics"]
    assert (m["multi_action_answers"], m["multi_action_conflicts"]) == (2, 1) and m["won_step"] == 2
    assert m["multi_action_samples"][0] == ["look", "go to desk 1"]
    assert M.episode(job())["metrics"]["multi_action_answers"] == 0          # the counter starts again


@pytest.mark.parametrize("replies", [[500] * 4, ["", 500, "", 500], [""] * 4, ["", 500, 500, 500]])
def test_no_answer_is_an_error_and_never_a_loss(lab, replies):
    lab.replies = [WIN] + replies
    rec = M.episode(job())
    assert "ServerError" in rec["error"] and "solved" not in rec and "metrics" not in rec


def test_v6_alone_would_have_recorded_the_mixed_case_as_an_empty_answer(lab):
    lab.replies = ["", 500, "", 500]
    assert M._V6_CHAT("p", 1)[0] == ""


def test_a_passing_failure_is_retried_within_the_answer(lab):
    lab.replies = [500, "", WIN]
    m = M.episode(job())["metrics"]
    assert m["won"] and m["empty_retries"] == 1


# --- jobs, interruption, resuming ------------------------------------------------------------------------------------
def test_batch_interleaves_arms_and_mixes_types():
    jobs = M.jobs_for(UNITS, M.ARMS)
    M.check_jobs(jobs)
    assert len(jobs) == 1200 and jobs == M.jobs_for(UNITS, M.ARMS)
    groups = [jobs[i:i + 4] for i in range(0, 1200, 4)]
    assert all(len({j["task"] for j in g}) == 1 and {j["arm"] for j in g} == set(M.ARMS) for g in groups)
    assert len({tuple(j["arm"] for j in g) for g in groups}) > 10
    assert len({A.ttype_of(g[0]["task"]) for g in groups[:20]}) == 6
    with pytest.raises(ValueError, match="duplicate"):
        M.check_jobs(jobs[:1] * 2)
    with pytest.raises(ValueError, match="300 RULE-V2 games only"):
        M.check_jobs([{**jobs[0], "task": "valid_seen/x/y", "unit": "rel1~valid_seen/x/y"}])


def fake_episode(fail=()):
    def submit(j, callback):
        ident = {k: j[k] for k in ("unit", "arm", "seed")}
        callback({**ident, "error": "ServerError('down')"} if M.key(j) in fail
                 else {**ident, "solved": True, "metrics": {"attempt": j["attempt"]}})
    return submit


def test_interrupted_run_resumes_without_repeating_or_losing_jobs(tmp_path):
    out, jobs = str(tmp_path / "r.jsonl"), M.jobs_for(UNITS[:3], M.ARMS)
    calls = []
    stop = lambda: calls.append(1) or ("STOP file" if len(calls) > 5 else None)
    written, errors, reason = M.run_jobs(fake_episode({M.key(jobs[1])}), jobs, out, 2, stop)
    assert reason == "STOP file" and errors == 1 and written == len(M.read_jsonl(out)) < 11
    with open(out, "a", encoding="utf-8") as f:
        f.write('{"unit": "cut off by a cra')                                     # a crash in the middle of a line
    have = {M.key(r) for r in M.read_jsonl(out)}
    assert M.run_jobs(fake_episode(), [j for j in jobs if M.key(j) not in have], out, 2)[1:] == (0, None)
    recs = M.read_jsonl(out)
    assert sorted(M.key(r) for r in recs) == sorted(M.key(j) for j in jobs)
    again = [r["metrics"]["attempt"] for r in recs if M.key(r) == M.key(jobs[1])]
    assert again == [2] and len(M.read_jsonl(out + ".errors.jsonl")) == 1


def test_a_dead_server_stops_the_run_instead_of_using_up_the_jobs(tmp_path):
    jobs = M.jobs_for(UNITS[:30], M.ARMS)
    written, errors, reason = M.run_jobs(fake_episode({M.key(j) for j in jobs}), jobs, str(tmp_path / "r.jsonl"), 4)
    assert (written, reason) == (0, "server") and errors < 10


def test_records_made_with_other_settings_or_code_are_refused(tmp_path):
    M.main(["batch", "--games", "1", "--out", str(tmp_path / "b.jsonl")])
    (tmp_path / "r.jsonl").write_text(json.dumps({"unit": "u", "arm": "placebo", "seed": 0, "metrics": {}}) + "\n")
    with pytest.raises(SystemExit, match="other settings or code"):
        M.main(["run", "--batch", str(tmp_path / "b.jsonl"), "--out", str(tmp_path / "r.jsonl"), "--data-root", "x"])


def test_workers_are_replaced_after_20_episodes_and_every_record_has_the_counters(lab, tmp_path, monkeypatch):
    """The pool is a stand-in that runs in this process (no fork on Windows), with the real runner and V6 loop."""
    seen = {}

    class Pool:
        def __init__(self, n, **kw):
            seen.update(kw, n=n)

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def apply_async(self, f, args, callback, error_callback):
            callback(f(*args))

    monkeypatch.setattr(M, "get_context", lambda kind: types.SimpleNamespace(Pool=Pool))
    M.main(["batch", "--games", "2", "--out", str(tmp_path / "b.jsonl")])
    run = ["run", "--batch", str(tmp_path / "b.jsonl"), "--out", str(tmp_path / "r.jsonl"), "--data-root", "x"]
    lab.replies = ["", 500, "", 500]                      # the first answer fails for good: that episode is an error
    assert M.main(run) == 6 and seen["maxtasksperchild"] == 20
    recs = M.read_jsonl(str(tmp_path / "r.jsonl"))
    assert len(recs) == 7 and all({"multi_action_answers", "empty_retries"} <= r["metrics"].keys() for r in recs)
    assert M.main(run) == 0                                # the same command plays only the failed episode again
    recs = M.read_jsonl(str(tmp_path / "r.jsonl"))
    assert len(recs) == 8 and [r["metrics"]["attempt"] for r in recs] == [1] * 7 + [2]
    assert sum(X.errors_by_arm(str(tmp_path / "r.jsonl")).values()) == 1


def test_status_shows_no_results(tmp_path, capsys):
    recs = synthetic({a: 0.5 for a in M.ARMS})
    (tmp_path / "b.jsonl").write_text("\n".join(json.dumps(j) for j in M.jobs_for(UNITS, M.ARMS)), encoding="utf-8")
    (tmp_path / "r.jsonl").write_text("\n".join(map(json.dumps, recs)), encoding="utf-8")
    M.main(["status", "--batch", str(tmp_path / "b.jsonl"), "--records", str(tmp_path / "r.jsonl")])
    text = capsys.readouterr().out
    assert "1200/1200 records" in text and "solved" not in text and "won" not in text


# --- analysis --------------------------------------------------------------------------------------------------------
def synthetic(rates, early=None, seed=7, by_hint=None):
    """Full set of records; every arm wins a game if the game's own draw is below the arm's rate (nested wins)."""
    rng, tab, recs = random.Random(seed), M.load_table(), []
    for t in UNITS:
        u, v = rng.random(), rng.random()
        for a in M.ARMS:
            row = tab.get((t, a))
            rate = rates[a] if by_hint is None or a == "placebo" else by_hint[a][int(row["place_right"]) > 0]
            won, obj = u < rate, M.parts(t)["object"]
            first = f"take {obj} 1 from desk 1" if v < (early or rates)[a] else "look"
            recs.append({"unit": f"rel1~{t}", "arm": a, "seed": 0, "solved": won, "actions": [first] + ["look"] * 9,
                         "memory_sources": [] if a == "placebo" else [row["source_1"], row["source_2"]],
                         "metrics": {"won": won, "won_step": 10 if won else None, "steps": 10, "attempt": 1,
                                     "untagged_not_truncated": 0, "truncated": 0, "multi_action_answers": 0,
                                     "multi_action_conflicts": 0, "invalid_actions": 0, "empty_retries": 0}})
    return recs


def test_statistics_reproduce_the_published_rule_v2_numbers():
    w = X.wins(X.rows(X.OLD_4B), 20)
    c = X.contrast(w["retrieved_task"], w["type_rule"], X.Z95)
    assert (c["gains"], c["losses"], c["diff"]) == (63, 16, 0.1567) and c["ci_newcombe"] == [0.1004, 0.2112]
    z4 = X.NormalDist().inv_cdf(1 - 0.05 / 8)
    assert X.contrast(w["retrieved_task"], w["type_rule"], z4)["ci_clustered"] == pytest.approx([0.081, 0.233], abs=5e-4)
    assert X.mcnemar(63, 16) == pytest.approx(9.44e-08, rel=1e-2) and X.holm([0.01, 0.04, 0.03]) == [0.03, 0.06, 0.06]


def test_the_where_to_look_world_is_read_as_such():
    hints = {"retrieved_task": {True: .58, False: .30}, "random_same_type": {True: .36, False: .30},
             "random_other_type": {True: .27, False: .27}}
    o = X.analyse(synthetic({a: .24 for a in M.ARMS}, by_hint=hints, early={
        "placebo": .2, "random_other_type": .22, "random_same_type": .28, "retrieved_task": .45}))
    assert o["checks"]["problems"] == [] and o["reading_of_the_explanation"] == "supported: where to look"
    assert sum(c["n"] for c in o["by_place_hint_of_both_arms"]["retrieved_task - random_same_type"].values()) == 300
    assert sum(v["share"] for v in o["shares_of_the_gain"].values()) == pytest.approx(1, abs=0.002)
    d = [c["diff"] for c in o["primary"].values()]
    assert sum(d) == pytest.approx(o["checks"]["retrieved_task - placebo"]["diff"], abs=0.001)


def test_the_syntax_and_plan_world_rejects_the_explanation():
    r = {"placebo": .24, "random_other_type": .30, "random_same_type": .47, "retrieved_task": .47}
    o = X.analyse(synthetic(r))
    assert o["reading_of_the_explanation"].startswith("rejected")
    assert o["primary"]["random_same_type - random_other_type"]["reading"].startswith("positive")


def test_a_run_without_the_known_effect_is_not_read():
    o = X.analyse(synthetic({a: .3 for a in M.ARMS}))
    assert o["reading_of_the_explanation"].startswith("not read")


def test_missing_episodes_are_reported_and_an_unfinished_run_is_refused(tmp_path):
    recs = [r for r in synthetic({"placebo": .24, "random_other_type": .3, "random_same_type": .36, "retrieved_task": .47})
            if not (r["arm"] == "random_same_type" and r["unit"].split("~")[1] in UNITS[:9])]
    o = X.analyse(recs)
    assert o["checks"]["missing"]["random_same_type"] == 9 and any("missing" in p for p in o["checks"]["problems"])
    lo, hi = o["primary"]["retrieved_task - random_same_type"]["missing_bounds"]
    assert lo < o["primary"]["retrieved_task - random_same_type"]["diff"] < hi
    path = tmp_path / "r.jsonl"
    path.write_text("\n".join(map(json.dumps, recs)), encoding="utf-8")
    with pytest.raises(SystemExit, match="only when the run is complete"):
        X.main(["report", "--records", str(path)])
    assert X.main(["report", "--records", str(path), "--incomplete", "test", "--json", str(tmp_path / "o.json")]) == 0
