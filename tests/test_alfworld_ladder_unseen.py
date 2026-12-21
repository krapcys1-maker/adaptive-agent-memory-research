"""The valid_unseen confirmation: the frozen prediction, the closed games, the jobs and the analysis (no model, no game).
The games here are invented names; nothing of `valid_unseen` is read."""
import collections
import hashlib
import importlib.util
import json
import pathlib
import subprocess
import sys
import types

import pytest

SRC = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder" / "rule_v2" / "src"
DATA = SRC.parent / "data"


def load(name):
    spec = importlib.util.spec_from_file_location(f"t_{name}", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


# confirm_agent.py registers its episode runner by name for its worker pool; another test file needs its own copy there
_before = sys.modules.get("confirm_relevance_agent")
Z = load("unseen_analysis")
if _before is not None:
    sys.modules["confirm_relevance_agent"] = _before
U, S = Z.U, Z.S
ROOMS = {"pick_heat_then_place_in_recep": "1", "pick_cool_then_place_in_recep": "1"}
FAKE = [f"valid_unseen/{ty}-Mug{i // 2}-None-Shelf-{ROOMS.get(ty, str(i % 4 + 1))}/trial_T{i}"
        for ty, n in U.PUBLISHED.items() for i in range(n)]
SMALL, NINE = Z.MODELS["qwen3-4b"], Z.MODELS["qwen3.5-9b"]


@pytest.fixture()
def opened(tmp_path, monkeypatch):
    """The state after `unseal`, with invented games."""
    bad = sorted(Z.unfinished_wins())[0]
    (tmp_path / "t.csv").write_text("task,arm,source_1,source_2\n" + "".join(
        f"{t},retrieved_task,{bad if i in (1, 2) else 'x'},y\n" for i, t in enumerate(FAKE)), encoding="utf-8")
    doc = {"prediction_sha256": U.PREDICTION_SHA256, "files_sha256": "f", "fixed_files_sha256": U.file_digests(),
           "blocks_sha256": U.R.sha256(str(tmp_path / "t.csv")),
           "games": [{"task": t, "goal": "g", "target": "mug", "holding": [], "two_places": i < 2}
                     for i, t in enumerate(FAKE)]}
    (tmp_path / "g.json").write_text(json.dumps(doc), encoding="utf-8")
    monkeypatch.setattr(U, "GAMES", str(tmp_path / "g.json"))
    monkeypatch.setattr(U, "TABLE", str(tmp_path / "t.csv"))
    monkeypatch.setattr(U, "_DOC", {})
    return tmp_path


def test_prediction_is_frozen_and_is_the_one_from_train(tmp_path):
    U.check_prediction()
    out = tmp_path / "p.json"
    assert Z.main(["predict-from-train", "--out", str(out)]) == 0
    assert out.read_bytes() == (DATA / "unseen_prediction.json").read_bytes()
    plan = Z.frozen()
    assert plan["examples_needed"] == ["pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep"]
    assert {len(c) for c in plan["cells"].values()} == {6}
    assert U.PREDICTION_SHA256 in (SRC.parent / "UNSEEN_PLAN.md").read_text(encoding="utf-8")


def test_nothing_runs_while_the_games_are_closed(tmp_path, monkeypatch):
    monkeypatch.setattr(U, "GAMES", str(tmp_path / "none.json"))
    monkeypatch.setattr(U, "_DOC", {})
    for cmd in ("batch", "card", "run", "status", "replay"):
        with pytest.raises(SystemExit, match="still closed"):
            U.main([cmd, "--out", str(tmp_path / "x")])
    assert not (tmp_path / "x").exists()


def test_unseal_stops_before_it_opens_a_wrong_set_of_games(tmp_path, monkeypatch):
    monkeypatch.setattr(U, "GAMES", str(tmp_path / "g.json"))
    monkeypatch.setattr(U, "TABLE", str(tmp_path / "t.csv"))
    monkeypatch.setattr(U, "ATTEMPTS", str(tmp_path / "log.jsonl"))
    monkeypatch.setattr(U, "read_game", lambda *a: pytest.fail("a game was opened"))
    tok = types.SimpleNamespace(Tokenizer=types.SimpleNamespace(from_file=lambda p: None))
    for name, mod in (("tokenizers", tok), ("alfworld", None), ("textworld", types.ModuleType("textworld"))):
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(U, "get_context", lambda kind: types.SimpleNamespace(Pool=None))
    for t in FAKE[1:] + ["valid_unseen/pick_and_place_with_movable_recep-A-B-C-1/trial_T1"]:
        (tmp_path / "root" / t).mkdir(parents=True)
        (tmp_path / "root" / t / "game.tw-pddl").write_text("", encoding="utf-8")
    (tmp_path / "x").write_text("tok", encoding="utf-8")
    argv = ["unseal", "--data-root", str(tmp_path / "root"), "--tokenizer", str(tmp_path / "x"), "--approved", "test"]
    with pytest.raises(SystemExit, match="not the tokenizer"):
        U.main(argv)
    monkeypatch.setattr(U, "TOKENIZER_SHA256", U.R.sha256(str(tmp_path / "x")))
    assert len(U.find_games(str(tmp_path / "root"))) == 133

    def refuse():
        raise ValueError("not in origin/main")
    monkeypatch.setattr(U, "merged_commit", refuse)
    with pytest.raises(SystemExit, match="nothing opened: not in origin/main"):
        U.main(argv)
    assert not (tmp_path / "log.jsonl").exists()                 # nothing was looked at so far
    monkeypatch.setattr(U, "merged_commit", lambda: "c1")
    with pytest.raises(SystemExit, match="nothing opened: this needs Linux"):
        U.main(argv)                                             # alfworld is missing
    assert not (tmp_path / "log.jsonl").exists()
    monkeypatch.setitem(sys.modules, "alfworld", types.ModuleType("alfworld"))
    with pytest.raises(SystemExit, match="nothing opened: the names give"):
        U.main(argv)
    log = [json.loads(x) for x in (tmp_path / "log.jsonl").read_text(encoding="utf-8").splitlines()]
    assert [x["event"] for x in log] == ["start", "end"] and log[0]["commit"] == "c1" and log[1]["list_written"] is False
    assert "the names give" in log[1]["reason"] and not (tmp_path / "g.json").exists()
    with pytest.raises(SystemExit):
        U.main(argv[:-2])                                        # without the approval
    (tmp_path / "g.json").write_text("{}", encoding="utf-8")
    with pytest.raises(SystemExit, match="opened before"):
        U.main(argv)


def test_unseal_writes_the_list_once_and_logs_it(tmp_path, monkeypatch):
    """The whole command on invented games, with words counted instead of tokens."""
    for name in ("GAMES", "TABLE", "ATTEMPTS"):
        monkeypatch.setattr(U, name, str(tmp_path / name))
    monkeypatch.setattr(U, "_DOC", {})
    monkeypatch.setattr(U.V, "_STATES", dict(U.V._STATES))
    monkeypatch.setattr(U.A, "count_tokens", U.A.count_tokens)
    monkeypatch.setattr(U, "merged_commit", lambda: "c1")
    monkeypatch.setattr(U, "check_games", lambda found: None)    # tested on its own
    words = types.SimpleNamespace(encode=lambda text: types.SimpleNamespace(ids=text.split()))
    tok = types.SimpleNamespace(Tokenizer=types.SimpleNamespace(from_file=lambda p: words))
    for name, mod in (("tokenizers", tok), ("alfworld", types.ModuleType("a")), ("textworld", types.ModuleType("t"))):
        monkeypatch.setitem(sys.modules, name, mod)

    class Pool:
        def __init__(self, *a, **k): pass
        def __enter__(self): return self
        def __exit__(self, *a): return False
        def starmap(self, f, xs, chunksize): return [f(*x) for x in xs]
    monkeypatch.setattr(U, "get_context", lambda kind: types.SimpleNamespace(Pool=Pool))
    monkeypatch.setattr(U, "read_game", lambda root, t: {"task": t, "goal": "put some mug in shelf", "target": "mug",
                                                         "holding": [], "two_places": False, "solvable": True})
    for t in FAKE:
        (tmp_path / "root" / t).mkdir(parents=True)
        (tmp_path / "root" / t / "game.tw-pddl").write_text(t, encoding="utf-8")
    (tmp_path / "x").write_text("tok", encoding="utf-8")
    monkeypatch.setattr(U, "TOKENIZER_SHA256", U.R.sha256(str(tmp_path / "x")))
    argv = ["unseal", "--data-root", str(tmp_path / "root"), "--tokenizer", str(tmp_path / "x"), "--approved", "test"]
    assert U.main(argv) == 0
    doc = json.loads((tmp_path / "GAMES").read_text(encoding="utf-8"))
    assert doc["commit"] == "c1" and doc["approved"] == "test" and len(doc["games"]) == 134
    assert doc["fixed_files_sha256"] == U.file_digests()
    log = [json.loads(x) for x in (tmp_path / "ATTEMPTS").read_text(encoding="utf-8").splitlines()]
    assert [x["event"] for x in log] == ["start", "end"] and log[1]["list_written"] is True
    assert log[1]["games_sha256"] == U.R.sha256(U.GAMES)
    U._DOC.clear()
    U.check_fixed_files()                                        # what it wrote is accepted by the run and the reports
    U.C.check_files(str(tmp_path / "root"))
    assert sorted(U.C.units()) == sorted(FAKE)
    with pytest.raises(SystemExit, match="opened before"):
        U.main(argv)


@pytest.mark.requires_git
def test_unseal_needs_a_clean_checkout_of_a_merged_commit(tmp_path, monkeypatch):
    def git(*x):
        subprocess.run(["git", "-C", str(tmp_path), "-c", "user.name=t", "-c", "user.email=t@example.org", *x], check=True,
                       capture_output=True)
    monkeypatch.setattr(U, "HERE", str(tmp_path))
    git("init", "-q")
    (tmp_path / "a").write_text("1", encoding="utf-8")
    with pytest.raises(ValueError):                              # no commit yet
        U.merged_commit()
    git("add", "a")
    git("commit", "-q", "-m", "one")
    with pytest.raises(ValueError, match="not in origin/main"):
        U.merged_commit()
    git("update-ref", "refs/remotes/origin/main", "HEAD")
    assert len(U.merged_commit()) == 40
    for name in ("a", "new"):                                    # a changed file, then a file git does not know
        (tmp_path / name).write_text("2", encoding="utf-8")
        with pytest.raises(ValueError, match="not committed"):
            U.merged_commit()
        git("add", name)
        git("commit", "-q", "-m", "more")
        with pytest.raises(ValueError, match="not in origin/main"):
            U.merged_commit()
        git("update-ref", "refs/remotes/origin/main", "HEAD")


def test_reports_refuse_a_changed_plan_or_analysis(opened, monkeypatch):
    U.check_fixed_files()
    assert set(U.opened()["fixed_files_sha256"]) == {"UNSEEN_PLAN.md", "src/unseen_analysis.py", "src/confirm_analysis.py"}
    monkeypatch.setitem(U.opened()["fixed_files_sha256"], "UNSEEN_PLAN.md", "other")
    for argv in (["report", "--records", "r", "--card", "c"], ["prediction", "--records", "a", "b", "--cards", "c", "d"]):
        with pytest.raises(SystemExit, match="changed since the games were opened: .'UNSEEN_PLAN.md'"):
            Z.main(argv)


def test_games_that_cannot_be_played_as_planned_are_refused():
    good = {"task": "valid_unseen/pick_heat_then_place_in_recep-Egg-None-Shelf-9999/trial_T1", "solvable": True,
            "goal": "heat some egg and put it in shelf"}
    U.check_games([good])
    for change in ({"goal": ""}, {"goal": "put a clean egg in shelf"}, {"solvable": False},
                   {"task": good["task"].replace("9999", U.room(U.C.R_UNITS()[0]))}):
        with pytest.raises(ValueError):
            U.check_games([{**good, **change}])


def test_the_list_must_belong_to_the_prediction_and_the_table(opened):
    assert U.C.units() == FAKE and U.C.GAMES_SHA256 == U.R.sha256(U.GAMES) and U.C.FILES_SHA256 == "f"
    U.check_instrument()
    for name, old in (("t.csv", "task,arm"), ("g.json", U.PREDICTION_SHA256)):
        p = opened / name
        before = p.read_text(encoding="utf-8")
        p.write_text(before.replace(old, "other"), encoding="utf-8")
        U._DOC.clear()
        with pytest.raises(ValueError):
            U.opened()
        p.write_text(before, encoding="utf-8", newline="\n")


def test_jobs(opened):
    jobs = U.jobs_for(FAKE, list(U.ARMS))
    U.C.V.check_jobs(jobs)
    assert len(jobs) == 134 * 5 * 3
    for i in range(0, len(jobs), 5):
        assert len({j["unit"] for j in jobs[i:i + 5]}) == 1 and {j["arm"] for j in jobs[i:i + 5]} == set(U.ARMS)
    for bad in ({"arm": "type_rule_bare"}, {"seed": 1}, {"unit": "cf1~" + jobs[0]["task"]},
                {"task": U.C.R_UNITS()[0], "unit": "vu1~" + U.C.R_UNITS()[0]}):
        with pytest.raises(ValueError):
            U.check_jobs([{**jobs[0], **bad}])
    out = opened / "b.jsonl"
    assert U.main(["batch", "--out", str(out)]) == 0
    assert out.read_text(encoding="utf-8") == U.C.batch_text(jobs)


def test_the_rule_arm_shows_the_rule_of_the_games_type_at_the_length_of_the_examples(opened, monkeypatch):
    """The whole choice of the block, with words counted instead of tokens."""
    monkeypatch.setattr(U.A, "count_tokens", lambda text: len(text.split()))
    monkeypatch.setattr(U.A, "_BLOCK_CACHE", {}, raising=False)
    U.A.init("unused", U.R.V6_BANK, None)
    U.R.load_rules()
    task = next(t for t in FAKE if "heat" in t)
    monkeypatch.setitem(U.V._STATES, task, {"target": "mug0", "holding": []})
    sel = U.V.select(task, "heat some mug and put it in shelf", "type_rule", 0, "v6")
    assert "heat O with microwave" in sel["block"] and sel["sources"] == []
    assert sel["metrics"]["rule_type_matches_task"] == 1 and abs(sel["metrics"]["block_length_diff"]) < 0.05


def records(won, model=NINE, repeats=3):
    """won(arm, task, repeat) -> step of the win or None"""
    m = {**U.C.FIXED, "model": model, "runner": "r1", "stage": U.PROGRAM, "block_length_diff": 0.0}
    return [{"unit": f"vu{r}~{t}", "arm": a, "seed": 0, "metrics": {**m, "won_step": won(a, t, r)}}
            for r in range(1, repeats + 1) for t in FAKE for a in U.ARMS]


def kind(t):
    return U.task_type(t).split("_")[1]


def test_known_defects_are_left_out_in_the_checks(opened):
    bad = Z.unfinished_wins()
    assert len(bad) == 11 and sum("Mug-None-CoffeeMachine" in t for t in bad) == 10
    two, shown, both = Z.left_out().values()
    assert (two, shown, both) == (set(FAKE[:2]), set(FAKE[1:3]), set(FAKE[:3]))
    out = S.analyse(records(AS_PREDICTED))
    assert [c["n"] for c in out["checks"][-10:]] == [132] * 5 + [131] * 5 and len(out["checks"]) == 20
    assert [c["n"] for c in report(AS_PREDICTED)["checks"].values()] == [132, 132, 131]


def AS_PREDICTED(a, t, r):
    if a == "retrieved_task":
        return 9 if int(t.rsplit("T", 1)[1]) % 5 else None
    return 9 if a == "type_rule" and kind(t) not in ("heat", "cool") and int(t.rsplit("T", 1)[1]) % 5 else None


def test_five_claims_share_the_error_and_rooms_are_shown(opened):
    assert len(S.CLAIMS) == 5 and S.ALPHA == pytest.approx(0.01) and S.CLAIMS[:4] == Z._load("confirm_analysis").CLAIMS
    assert len(S.DESCRIBED) == 13 and not set(S.DESCRIBED) & {c[1:] for c in S.CLAIMS}
    out = S.analyse(records(AS_PREDICTED))
    assert out["games"] == 134 and [c["verdict"] for c in out["claims"]][:4] == ["confirmed"] * 4
    last = out["claims"][4]                                      # the lead over the rule is all in room 1 here
    assert last["sign"] == 1 and last["verdict"] == "not confirmed, open: one room decides"
    assert set(last["by_room"]) == {"1", "2", "3", "4"} and last["goals_and_rooms"] < 134 and "rooms" not in last
    assert sum(r["games"] for r in last["by_room"].values()) == 134


def test_a_lead_that_one_room_makes_alone_is_not_confirmed(opened):
    """Strong lead in room 1, a small loss elsewhere: the interval is above 0, the verdict stays open."""
    def won(a, t, r):
        home = U.room(t) == "1"
        loses = not home and t.endswith(("T5", "T6", "T7"))
        return 9 if (a == "retrieved_task" and home) or (a != "retrieved_task" and loses) else None
    c = S.analyse(records(won))["claims"][0]
    assert c["sign"] == 1 and c["without_room"]["1"] < 0 and c["verdict"].startswith("not confirmed, open")


def test_too_few_games_stay_too_few(opened):
    c = S.analyse([r for r in records(AS_PREDICTED) if r["unit"].split("~")[1] in FAKE[-95:]])["claims"][4]
    assert c["n"] == 95 and c["verdict"] == "too few games, no verdict"


def test_equal_arms_give_no_verdict_on_either_side(opened):
    out = S.analyse(records(lambda a, t, r: 9 if (int(t.rsplit("T", 1)[1]) + r + U.ARMS.index(a)) % 2 else None))
    assert {c["verdict"] for c in out["claims"]} == {"not confirmed, open"}


def tables(won, lim=20):
    return {m: S.table(records(won, full), lim, 3) for m, full in Z.MODELS.items()}


def report(won):
    return Z.prediction_report(tables(won), tables(won, 50))


def test_prediction_holds_is_wrong_or_open(opened):
    out = report(AS_PREDICTED)
    assert out["test"]["verdict"] == "the prediction holds" and out["test"]["games_examples_needed"] == 44
    assert len(out["cells"]) == 12 and out["test"]["lead_elsewhere"] == 0
    assert all(c["observed"] == "retrieved_task" for c in out["cells"] if kind("x/" + c["type"] + "-") in ("heat", "cool"))
    flip = report(lambda a, t, r: 9 if a == "retrieved_task" and kind(t) not in ("heat", "cool")
                  and int(t.rsplit("T", 1)[1]) % 5 else None)
    assert flip["test"]["verdict"] == "the prediction is wrong"
    same = report(lambda a, t, r: 9 if a == "retrieved_task" and int(t[-1]) % 2 else None)
    assert same["test"]["verdict"] == "open"
    few = {m: dict(list(t.items())[:119]) for m, t in tables(AS_PREDICTED).items()}
    assert Z.prediction_report(few, few)["test"]["verdict"] == "too few games, no verdict"


def test_prediction_stays_open_if_the_kitchen_or_one_model_disagrees(opened):
    home = lambda t: U.room(t) == "1"                            # all cooling and heating games and some others are there
    out = report(lambda a, t, r: 9 if a == "retrieved_task" and home(t) and (
        kind(t) not in ("heat", "cool") or int(t.rsplit("T", 1)[1]) % 5) else None)
    assert out["test"]["sign"] == 1 and out["inside_the_rooms_of_the_needed_types"]["diff"] < 0
    assert out["test"]["verdict"] == "open: not the same sign inside the kitchens"
    against = lambda a, t, r: 9 if a == "retrieved_task" and kind(t) not in ("heat", "cool") and int(t[-1]) % 5 == 0 else None
    mix = {lim: {"qwen3-4b": tables(AS_PREDICTED, lim)["qwen3-4b"], "qwen3.5-9b": tables(against, lim)["qwen3.5-9b"]}
           for lim in (20, 50)}
    out = Z.prediction_report(mix[20], mix[50])
    assert out["test"]["sign"] == 1 and out["each_model_alone"]["qwen3.5-9b"]["diff"] < 0
    assert out["test"]["verdict"] == "open: not the same sign for each model"


def test_fifty_steps_and_the_share_of_the_room_left_are_described(opened):
    """Wins in step 9 with examples, in step 30 with the rule: a lead within 20 steps, none within 50."""
    out = report(lambda a, t, r: {"retrieved_task": 9, "type_rule": 30}.get(a) if int(t[-1]) % 2 else None)
    assert out["test"]["lead_examples_needed"] > 0.4 and out["within_50_steps"]["lead_examples_needed"] == 0
    g = out["gains"]
    assert set(g) == {f"{m}, {lim} steps" for m in Z.MODELS for lim in (20, 50)}
    part = g["qwen3-4b, 20 steps"]["larger gain predicted"]
    assert part["type_rule"] == 0 and part["gain"] == part["share_of_the_room_left"] == part["retrieved_task"]
    assert g["qwen3-4b, 50 steps"]["larger gain predicted"]["gain"] == 0


def test_a_run_that_stopped_at_once_is_reported_without_a_verdict(opened):
    one = {m: dict(list(t.items())[:1]) for m, t in tables(AS_PREDICTED).items()}
    for tabs in (one, {m: {} for m in one}):
        assert Z.prediction_report(tabs, tabs)["test"]["verdict"] == "too few games, no verdict"


def test_smallest_help_counts_a_gain_of_exactly_the_margin():
    f = lambda *x: Z.smallest_help(dict(zip(Z.HELP, x)))
    assert f(0.5, 0.55, 0.59) == "none" and f(0.5, 0.6, 0.69) == "type_rule" and f(0.5, 0.5, 0.6) == "retrieved_task"
    assert f(0.1, 0.2, 0.3) == "retrieved_task" and f(0.6, 0.5, 0.4) == "none"


def test_records_are_checked_against_this_plan(opened):
    recs = records(AS_PREDICTED)
    batch = U.C.batch_text(U.jobs_for(FAKE, list(U.ARMS)))
    card = {"settings": {**U.C.FIXED, "model": NINE}, "runner": "r1", "games_sha256": U.C.GAMES_SHA256,
            "batch_sha256": hashlib.sha256(batch.encode()).hexdigest()}
    back = [{"unit": r["unit"], "arm": r["arm"], "ok": True, "record_sha256": U.C.record_digest(r)} for r in recs]
    S.check_records(recs, card, back)
    for c, b in (({**card, "games_sha256": "x"}, back), ({**card, "batch_sha256": "x"}, back), (card, back[1:])):
        with pytest.raises(ValueError):
            S.check_records(recs, c, b)
    old = [{**recs[0], "metrics": {**recs[0]["metrics"], "stage": "confirm-v1"}}]
    with pytest.raises(ValueError):
        S.check_records(old, card, back[:1])


def test_prediction_needs_two_finished_runs(opened, monkeypatch, capsys):
    """The command on files: one run of each model, and a reason if a run is not finished."""
    batch = hashlib.sha256(U.C.batch_text(U.jobs_for(FAKE, list(U.ARMS))).encode()).hexdigest()
    U.opened()

    def write(name, model, drop):
        recs = records(lambda a, t, r: AS_PREDICTED(a, t, r) or (30 if a == "type_rule" else None), model)
        recs = recs[:len(recs) - drop]
        card, path = opened / f"{name}.card.json", opened / name
        card.write_text(json.dumps({"settings": {**U.C.FIXED, "model": model}, "runner": "r1", "batch_sha256": batch,
                                    "games_sha256": U.C.GAMES_SHA256}), encoding="utf-8")
        path.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
        (opened / f"{name}.card").write_text(U.R.sha256(str(card)), encoding="utf-8")
        (opened / f"{name}.replay.jsonl").write_text("".join(json.dumps(
            {"unit": r["unit"], "arm": r["arm"], "ok": True, "record_sha256": U.C.record_digest(r)}) + "\n" for r in recs),
            encoding="utf-8")
        return str(path), str(card)
    (a, ca), (b, cb), (c, cc) = write("a", SMALL, 0), write("b", NINE, 0), write("c", NINE, 700)
    go = lambda x, y, *more: Z.main(["prediction", "--records", a, x, "--cards", ca, y, *more])
    with pytest.raises(SystemExit, match="one run of each model"):
        go(a, ca)
    with pytest.raises(SystemExit, match="700 jobs"):
        go(c, cc)
    capsys.readouterr()
    assert go(b, cb) == 0
    out = json.loads(capsys.readouterr().out)
    assert out["test"]["verdict"] == "the prediction holds"
    assert out["gains"]["qwen3-4b, 50 steps"] != out["gains"]["qwen3-4b, 20 steps"]     # the second table is the one of 50 steps
    assert go(c, cc, "--stopped", "time") == 0
    out = json.loads(capsys.readouterr().out)
    assert out["stopped"] == "time" and out["runs"]["qwen3.5-9b"] == {"repeats_counted": 1, "given_up": 0,
                                                                      "never_finished": 700}


def test_published_counts():
    assert sum(U.PUBLISHED.values()) == 134 == len(FAKE)
    assert collections.Counter(map(U.task_type, FAKE)) == U.PUBLISHED
