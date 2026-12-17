"""The confirmation on unused games: the frozen list, the shown pairs, the jobs and the analysis (no model, no game)."""
import collections
import csv
import importlib.util
import json
import pathlib
import pickle

import pytest

LADDER = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(f"t_{name}", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


C, S = load("confirm_agent"), load("confirm_analysis")
BANK = [json.loads(x) for x in (LADDER / "v6/data/bank.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
OLD = json.loads((LADDER / "rule_v2/data/units.json").read_text(encoding="utf-8"))


def test_list_is_frozen_and_shares_no_family_with_bank_or_old_games():
    C.check_instrument()
    tasks = C.units()
    fams = [C.fam(t) for t in tasks]
    assert len(tasks) == len(set(fams)) == 285
    assert not set(fams) & ({b["family"] for b in BANK} | {C.fam(t) for t in OLD})
    assert all(t.startswith("train/") for t in tasks)
    assert all(g["goal"] and g["target"] for g in C.games())


def test_no_game_of_the_list_is_named_in_another_list_of_the_tools():
    names = {t.split("/")[-1] for t in C.units()}
    for p in LADDER.rglob("*"):
        if p.suffix in (".json", ".jsonl", ".csv", ".txt") and not p.name.startswith("confirm_"):
            text = p.read_text(encoding="utf-8")
            assert not [n for n in names if n in text], p


def test_shown_pairs():
    rows = list(csv.DictReader(open(C.TABLE, encoding="utf-8", newline="")))
    bank = {b["task"]: b for b in BANK}
    by = {(r["task"], r["arm"]): {r["source_1"], r["source_2"]} for r in rows}
    assert len(rows) == len(by) == 2 * 285
    for t in C.units():
        rnd, ret = by[(t, "random_same_type")], by[(t, "retrieved_task")]
        assert len(rnd) == len(ret) == 2 and not rnd & ret
        assert {bank[s]["type"] for s in rnd} == {C.fam(t).split("-")[0]}


def test_jobs_are_complete_games_in_random_order():
    jobs = C.jobs_for(C.units(), list(C.ARMS), 3)
    C.check_jobs(jobs)
    assert len(jobs) == 285 * 4 * 3
    for i in range(0, len(jobs), 4):
        assert len({j["unit"] for j in jobs[i:i + 4]}) == 1 and {j["arm"] for j in jobs[i:i + 4]} == set(C.ARMS)
    assert jobs[:285 * 4] == C.jobs_for(C.units(), list(C.ARMS), 1)
    assert [j["task"] for j in jobs[:1140:4]] != [j["task"] for j in jobs[1140:2280:4]]
    for bad in ({"arm": "type_rule"}, {"seed": 1}, {"unit": "rel1~x"}, {"task": OLD[0], "unit": "cf1~" + OLD[0]}):
        with pytest.raises(ValueError):
            C.check_jobs([{**jobs[0], **bad}])
    with pytest.raises(ValueError):
        C.check_jobs([jobs[0], jobs[0]])


def test_changed_list_is_refused(tmp_path, monkeypatch):
    p = tmp_path / "g.json"
    p.write_text("[]", encoding="utf-8")
    monkeypatch.setattr(C, "GAMES", str(p))
    monkeypatch.setattr(C, "_GAMES", [])
    with pytest.raises(ValueError):
        C.units()


def test_two_places_counts_the_start_only():
    pddl = "(:init (objectType a MugType) (inReceptacle a r1) {} ) (:goal (inReceptacle a r3))"
    assert not C.both_places(pddl.format(""), "mug")
    assert C.both_places(pddl.format("(inReceptacle a r2)"), "mug")


def records(won, repeats=1, games=None):
    """won(arm, i, rep) -> step of the win or None"""
    tasks = games or C.units()
    return [{"unit": f"cf{r}~{t}", "arm": a, "seed": 0, "metrics": {"won_step": won(a, i, r)}}
            for i, t in enumerate(tasks) for a in S.ARMS for r in range(1, repeats + 1)]


def test_verdicts():
    meta = C.games()
    out = S.analyse(records(lambda a, i, r: 10 if a == "retrieved_task" and i % 3 else None), meta, 1)
    assert [c["verdict"] for c in out["claims"]] == ["confirmed"] * 4
    assert out["claims"][0]["diff"] == pytest.approx(190 / 285, abs=1e-4)
    out = S.analyse(records(lambda a, i, r: 10 if a != "retrieved_task" and i % 3 else None), meta, 1)
    assert [c["verdict"] for c in out["claims"]] == ["contradicted"] * 4
    out = S.analyse(records(lambda a, i, r: 10 if (i + S.ARMS.index(a)) % 2 else None), meta, 1)
    assert out["claims"][1]["verdict"] == "not confirmed, open"
    late = S.analyse(records(lambda a, i, r: 30 if a == "retrieved_task" else None), meta, 1)
    assert late["wins"][20]["retrieved_task"] == 0 and late["wins"][50]["retrieved_task"] == 285


def test_incomplete_games_do_not_count_and_few_games_give_no_verdict():
    recs = records(lambda a, i, r: 5 if a == "retrieved_task" else None, repeats=3)
    out = S.analyse(recs[:-1], C.games(), 3)
    assert out["games"] == 284
    out = S.analyse([r for r in recs if S.split(r["unit"])[1] in C.units()[:149]], C.games(), 3)
    assert out["games"] == 149 and out["claims"][0]["verdict"] == "too few games, no verdict"


def test_interval_uses_the_rooms_when_they_agree_inside():
    tab = {}
    for i, t in enumerate(C.units()):
        good = int(S.room(t)) % 2
        tab[t] = {"none": 0, "placebo": 0, "random_same_type": 0, "retrieved_task": good}
    c = S.contrast(tab, "retrieved_task", "none", 0.05)
    n, p = c["n"], c["diff"]
    assert c["ci"][1] - c["ci"][0] > 2 * 2 * 1.96 * (p * (1 - p) / n) ** 0.5


def test_report_refuses_failed_replay_and_unfinished_run(tmp_path):
    recs = records(lambda a, i, r: 5)
    def go(rs, ok=True, extra=()):
        (tmp_path / "r").write_text("\n".join(map(json.dumps, rs)), encoding="utf-8")
        (tmp_path / "p").write_text("\n".join(json.dumps({"unit": r["unit"], "arm": r["arm"], "ok": ok}) for r in rs),
                                    encoding="utf-8")
        return S.main(["report", "--records", str(tmp_path / "r"), "--replay", str(tmp_path / "p"), "--repeats", "1",
                       *extra])
    assert go(recs) == 0
    with pytest.raises(SystemExit):
        go(recs, ok=False)
    with pytest.raises(SystemExit):
        go(recs[:-4])
    assert go(recs[:-4], extra=("--stopped", "time")) == 0


def test_weights_give_every_type_the_same_share():
    tab = {t: dict.fromkeys(S.ARMS, 0) for t in C.units()}
    w, by = S.type_weights(tab), collections.defaultdict(float)
    for t, v in w.items():
        by[S.task_type(t)] += v
    assert all(v == pytest.approx(1 / len(by)) for v in by.values())


def test_card_names_the_machine_that_runs_the_model(tmp_path, monkeypatch):
    model = C.A.CFG["model"]
    base = {"gpu": "local card", "weights": {"root": "/far/model"}}
    monkeypatch.setattr(C, "_make_card", lambda a, r: dict(base))
    monkeypatch.delenv("LADDER_SERVER_INFO", raising=False)
    with pytest.raises(ValueError):
        C.make_card(None, "x")
    info = tmp_path / "info.json"
    info.write_text(json.dumps({"model": model, "revision": "abc", "sha256": {"w": "1"}, "gpu": "far card"}),
                    encoding="utf-8")
    monkeypatch.setenv("LADDER_SERVER_INFO", str(info))
    card = C.make_card(None, "x")
    assert card["gpu"] == "far card" and card["weights"] == {"root": "/far/model", "sha256": {"w": "1"},
                                                             "revision": ["abc"]}
    info.write_text(json.dumps({"model": "other", "revision": "abc", "sha256": {"w": "1"}, "gpu": "x"}), encoding="utf-8")
    with pytest.raises(ValueError):
        C.make_card(None, "x")


def test_episodes_can_be_sent_to_the_worker_pool():
    assert pickle.loads(pickle.dumps(C.V.episode)) is C.V.episode
    assert pickle.loads(pickle.dumps(C.V.replay_one)) is C.V.replay_one
