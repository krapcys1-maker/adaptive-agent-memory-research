"""CPU tests of the first-steps test (first_steps_agent.py, first_steps_analysis.py): no GPU, no ALFWorld, no server."""
import importlib.util
import json
import pathlib
import random
import sys
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(name + "_test", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F, X = load("first_steps_agent"), load("first_steps_analysis")
M, A, R = F.M, F.A, F.R
GOALS = json.loads((LADDER / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
UNITS = R.units()


@pytest.fixture()
def lab(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", lambda text: len(text.split()))
    for name in ("LADDER_MIN_TOKENS", "LADDER_FORMAT_REMINDER"):
        monkeypatch.delenv(name, raising=False)
    A.init("unused", R.V6_BANK, None)
    R.load_rules()
    R.CFG.update(mode="v6", t_star=20, max_steps=50)


def play(monkeypatch, task, arm, win_at=None):
    """A whole episode on an invented game, with the real episode loop. Returns (record, prompts sent to the model)."""
    sent = []

    class Env:
        n = 0

        def reset(self):
            return f"Intro\n\nYou are in a room.\n\nYour task is to: {GOALS[task]}.", {"won": False, "admissible_commands": ["look"]}

        def step(self, action):
            self.n += 1
            won = self.n == win_at
            return f"You see thing {self.n}.", 0, won or self.n == 50, {"won": won, "admissible_commands": ["look"]}

        def close(self):
            pass

    gym = types.ModuleType("textworld.gym")
    gym.register_game, gym.make = (lambda *a, **k: "id"), (lambda i: Env())
    tw = types.ModuleType("textworld")
    tw.gym, tw.EnvInfos = gym, (lambda **k: None)
    env = types.ModuleType("alfworld.agents.environment.alfred_tw_env")
    env.AlfredDemangler = env.AlfredInfos = object
    for name, mod in (("textworld", tw), ("textworld.gym", gym), ("alfworld", types.ModuleType("alfworld")),
                      ("alfworld.agents", types.ModuleType("a")), ("alfworld.agents.environment", types.ModuleType("e")),
                      ("alfworld.agents.environment.alfred_tw_env", env)):
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(F, "_CHAT", lambda p, seed: (sent.append((p, seed)), ("<action>look</action>", 10, 0, "stop"))[1])
    rec = M.episode({"unit": "first1~" + task, "task": task, "arm": arm, "seed": 0, "attempt": 1, "runner": "r"})
    assert "error" not in rec, rec
    return rec, sent


def test_the_examples_are_shown_in_five_steps_and_nothing_else_differs(lab, monkeypatch):
    task = UNITS[7]
    (none, pn), (new, p5), (full, pf) = (play(monkeypatch, task, a) for a in F.ARMS)
    assert [len(p) for p in (pn, p5, pf)] == [50, 50, 50]
    assert [p for p, _ in p5[:5]] == [p for p, _ in pf[:5]]              # steps 1 to 5: as with the examples
    assert [p for p, _ in p5[5:]] == [p for p, _ in pn[5:]]              # from step 6: as without
    block = F._SELECT(task, GOALS[task], F.FULL, 0, "v6")["block"]
    assert [block in p for p, _ in p5] == [True] * 5 + [False] * 45 and all(block in p for p, _ in pf)
    assert len({s for _, s in p5 + pf + pn}) == 150                     # every condition has its own sampling seeds
    assert [r["metrics"]["memory_steps"] for r in (none, new, full)] == [0, 5, 50]
    assert new["memory_sources"] == full["memory_sources"] != [] and none["memory_sources"] == []


def test_a_short_game_and_the_next_game_of_the_same_worker(lab, monkeypatch):
    rec, _ = play(monkeypatch, UNITS[7], F.NEW, win_at=3)
    assert rec["metrics"]["memory_steps"] == 3 and rec["metrics"]["won_step"] == 3
    rec, sent = play(monkeypatch, UNITS[8], F.NEW)                        # the count starts again
    block = F._SELECT(UNITS[8], GOALS[UNITS[8]], F.FULL, 0, "v6")["block"]
    assert [block in p for p, _ in sent].count(True) == 5
    _, sent = play(monkeypatch, UNITS[8], F.FULL)                         # nothing is left over from the cut arm
    assert all(block in p for p, _ in sent)


def test_batch_has_two_rounds_in_one_order(tmp_path):
    out = tmp_path / "b.jsonl"
    assert M.main(["batch", "--out", str(out)]) == 0
    jobs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    M.check_jobs(jobs)
    assert len(jobs) == 1500 and all(j["unit"].startswith("first1~") for j in jobs[:900])
    assert all(j["unit"].startswith("first2~") and j["arm"] != "none" for j in jobs[900:])
    assert [j["task"] for j in jobs[:900:3]] == [j["task"] for j in jobs[900::2]] and {j["task"] for j in jobs} == set(UNITS)
    assert all({j["arm"] for j in jobs[i:i + 3]} == set(F.ARMS) for i in range(0, 900, 3))
    for bad in ({"arm": "placebo"}, {"unit": "short1~" + jobs[0]["task"]}, {"seed": 1}, {"unit": "first2~" + jobs[0]["task"], "arm": "none"}):
        with pytest.raises(ValueError):
            M.check_jobs([{**jobs[0], **bad}])
    assert M.main(["batch", "--out", str(out), "--games", "2"]) == 0
    assert len(out.read_text(encoding="utf-8").splitlines()) == 10


def test_pins_hold_settings_are_fixed_and_workers_find_the_functions(tmp_path):
    import pickle
    from multiprocessing.reduction import ForkingPickler
    assert M.check_instrument() == R.sha256(str(SRC / "first_steps_agent.py"))[:12]
    for f in (M.episode, M.replay_one):
        assert pickle.loads(bytes(ForkingPickler.dumps(f))) is f
    batch = tmp_path / "b.jsonl"
    M.main(["batch", "--out", str(batch)])
    with pytest.raises(SystemExit, match="the plan fixes"):
        M.main(["card", "--batch", str(batch), "--out", str(tmp_path / "c.json")])
    assert F.SETTINGS == X.SETTINGS and F.ROUNDS == X.ROUNDS and F.SHOWN == X.SHOWN


CARD = {"program": "first-steps-v1", "settings": F.SETTINGS, "runner": "r", "shown_steps": 5}
BASE = {"none": (.26, .50), "retrieved_first5": (.45, .68), "retrieved_task": (.47, .68)}


def records(rates, second=300, seed=3):
    """rates: arm -> (won by 20, won by 50). One draw per game is shared by the arms, so they are correlated."""
    rng, recs, rep = random.Random(seed), [], []
    for prefix, arms in F.ROUNDS.items():
        for t in UNITS if prefix == "first1~" else UNITS[:second]:
            u = rng.random()
            for arm in arms:
                early, late = rates[arm]
                v = u if rng.random() < .6 else rng.random()
                ws = 10 if v < early else 40 if v < late else None
                n = ws or 50
                recs.append({"unit": prefix + t, "arm": arm, "seed": 0, "solved": v < early, "actions": [], "memory_sources": [],
                             "metrics": {**F.SETTINGS, "stage": "first-steps-v1", "runner": "r", "card_sha256": "c", "won_step": ws,
                                         "steps": n, "memory_steps": {"none": 0, "retrieved_first5": min(n, 5)}.get(arm, n), "tokens": 7,
                                         "untagged_not_truncated": 0, "truncated": 0, "invalid_actions": 0}})
                rep.append({"unit": prefix + t, "arm": arm, "ok": True, "record_sha256": F.record_sha(recs[-1]),
                            "target_pickup_step": 4 if ws else None})
    return recs, rep


@pytest.mark.parametrize("change, row", [
    ({}, ("enough", True)),
    ({"retrieved_first5": (.45, .56), "retrieved_task": (.47, .56)}, ("enough", False)),
    ({"retrieved_first5": (.45, .70), "retrieved_task": (.47, .90)}, ("worse", True)),
    ({"retrieved_first5": (.26, .50), "retrieved_task": (.47, .62)}, ("worse", False)),
    ({"retrieved_first5": (.45, .72), "retrieved_task": (.47, .77)}, ("open", True)),
    ({"retrieved_first5": (.26, .51), "retrieved_task": (.47, .555)}, ("open", False))])
def test_answers_follow_the_table(change, row):
    o = X.analyse(*records({**BASE, **change}), CARD, "c")
    assert o["answer"] == X.ROWS[row], [v for k, v in o.items() if k.startswith("test")]


def test_limits_are_strict_and_all_rows_exist():
    assert set(X.ROWS) == {(e, h) for e in ("enough", "worse", "open") for h in (True, False)}
    assert [X.enough(c) for c in ((-.07, .1), (-.08, .1), (-.2, -.01), (-.07, -.01))] == ["enough", "open", "worse", "enough"]


def test_a_failed_control_or_replay_is_not_read():
    assert X.analyse(*records({**BASE, "retrieved_task": (.26, .68)}), CARD, "c")["answer"].startswith("not read")
    recs, rep = records(BASE)
    rep[4]["ok"] = False
    assert X.analyse(recs, rep, CARD, "c")["answer"].startswith("not read")


def test_round_two_never_changes_the_answer_or_a_table():
    keys = lambda o: {k: v for k, v in o.items() if k not in ("won", "replay", "round_2_no_verdict")}
    alone = X.analyse(*records(BASE, second=0), CARD, "c")
    recs, rep = records(BASE, second=40)
    for r, x in list(zip(recs, rep))[900:]:                              # round 2 says the opposite
        r["metrics"].update(won_step=None if r["arm"] == F.NEW else 9, steps=50 if r["arm"] == F.NEW else 9,
                            memory_steps=5 if r["arm"] == F.NEW else 9, tokens=10 ** 6)
        x["record_sha256"] = F.record_sha(r)
    last = max(i for i, r in enumerate(recs) if r["arm"] == F.FULL)       # and stopped in the middle of a pair
    o = X.analyse(recs[:last] + recs[last + 1:], rep[:last] + rep[last + 1:], CARD, "c")
    assert keys(o) == keys(alone) and "round_2_no_verdict" not in alone
    extra = o["round_2_no_verdict"]
    assert [v["games"] for v in extra.values()] == [39, 300] and list(extra.values())[0]["diff"] == -1


@pytest.mark.parametrize("change", [{"unit": "short1~" + UNITS[0]}, {"seed": 1}, {"stage": "short-v1"}, {"runner": "other"},
                                    {"card_sha256": "other"}, {"max_steps": 20}, {"memory_steps": 6}])
def test_episodes_of_another_run_are_refused(change):
    recs, rep = records(BASE, second=0)
    r = {**recs[1], "metrics": dict(recs[1]["metrics"])}
    for k, v in change.items():
        (r if k in r else r["metrics"])[k] = v
    rep[1] = {**rep[1], "unit": r["unit"], "record_sha256": F.record_sha(r)}
    with pytest.raises(ValueError):
        X.analyse([recs[0], r] + recs[2:], rep, CARD, "c")


def test_report_refuses_an_incomplete_first_round(tmp_path, capsys):
    recs, rep = records(BASE, second=0)
    dump = lambda name, rows: (tmp_path / name).write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    (tmp_path / "card.json").write_text(json.dumps(CARD), encoding="utf-8")
    sha = X.hashlib.sha256((tmp_path / "card.json").read_bytes()).hexdigest()
    for r, x in zip(recs, rep):
        r["metrics"]["card_sha256"] = sha
        x["record_sha256"] = F.record_sha(r)
    args = ["report", "--card", str(tmp_path / "card.json"), "--records", str(tmp_path / "r"), "--replay", str(tmp_path / "p")]
    dump("r", recs), dump("p", rep)
    assert X.main(args) == 0 and json.loads(capsys.readouterr().out)["answer"] == X.ROWS["enough", True]
    dump("r", recs[:-1]), dump("p", rep[:-1])
    with pytest.raises(SystemExit, match="1 of 900"):
        X.main(args)
    assert X.main(args + ["--incomplete", "stopped"]) == 0
    assert json.loads(capsys.readouterr().out)["answer"].startswith("none")
    dump("r", recs[:4]), dump("p", rep[:4])
    with pytest.raises(SystemExit, match="1 games with all three arms: nothing to describe"):
        X.main(args + ["--incomplete", "stopped"])
