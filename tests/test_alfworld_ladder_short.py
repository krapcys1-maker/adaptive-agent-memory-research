"""CPU tests of the short-memory test (short_agent.py, short_analysis.py): no GPU, no ALFWorld, no server."""
import importlib.util
import json
import pathlib
import random

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(name + "_short_test", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


M, X = load("short_agent"), load("short_analysis")
A, R = M.A, M.R
GOALS = json.loads((LADDER / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
UNITS = R.units()


@pytest.fixture()
def lab(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", lambda text: len(text.split()))
    for name in ("LADDER_MIN_TOKENS", "LADDER_FORMAT_REMINDER"):
        monkeypatch.delenv(name, raising=False)
    A.init("unused", R.V6_BANK, None)
    R.load_rules()


def test_only_the_place_sentence_differs_from_the_rule(lab):
    missing = 0
    for t in UNITS:
        rule, new = (M.select(t, GOALS[t], a, 0, "v6") for a in ("type_rule_bare", M.NEW))
        types = M.P.places(M.LISTS, M.object_of(t))
        assert new["metrics"]["place_types"] == types and new["sources"] == []
        if not types:
            missing += 1
            assert new["block"] == rule["block"]
            continue
        assert new["block"] == rule["block"] + "\n" + M.P.sentence(M.LISTS, M.object_of(t))
        assert ", ".join(types) in new["suffix"] and new["memory_tokens"] > rule["memory_tokens"]
    assert missing == 2


def test_the_other_arms_are_those_of_the_relevance_runner(lab):
    for t in UNITS[::50]:
        for arm in ("none", "type_rule_bare", "retrieved_task"):
            assert M.select(t, GOALS[t], arm, 0, "v6")["block"] == M._SELECT(t, GOALS[t], arm, 0, "v6")["block"]


def test_no_tested_game_or_its_family_is_in_the_bank():
    family = lambda t: t.split("/")[1]
    assert not {family(b["task"]) for b in M.P.load_bank()} & {family(t) for t in UNITS}


def test_pins_hold_and_the_runner_names_itself():
    assert M.M.check_instrument() == R.sha256(str(SRC / "short_agent.py"))[:12]


def test_batch_is_complete_mixed_and_has_its_own_prefix(tmp_path):
    out = tmp_path / "batch.jsonl"
    assert M.M.main(["batch", "--out", str(out)]) == 0
    jobs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    M.check_jobs(jobs)
    assert len(jobs) == 1200 and {j["unit"].split("~")[0] for j in jobs} == {"short1"}
    assert all({j["arm"] for j in jobs[i:i + 4]} == set(M.ARMS) and len({j["task"] for j in jobs[i:i + 4]}) == 1
               for i in range(0, 1200, 4))
    assert {jobs[i]["arm"] for i in range(0, 200, 4)} == set(M.ARMS)
    for bad in ({"arm": "placebo"}, {"unit": "rel1~" + jobs[0]["task"]}, {"seed": 1}):
        with pytest.raises(ValueError):
            M.check_jobs([{**jobs[0], **bad}])


def records(rates, seed=3):
    """rates: arm -> (won by 20, won by 50). One draw per game is shared by the arms, so they are correlated."""
    rng, recs, rep = random.Random(seed), [], []
    for t in UNITS:
        u = rng.random()
        for arm, (early, full) in rates.items():
            v = u if rng.random() < .6 else rng.random()
            ws = 10 if v < early else 40 if v < full else None
            recs.append({"unit": "short1~" + t, "arm": arm, "seed": 0, "solved": v < early, "actions": [], "memory_sources": [],
                         "metrics": {**M.SETTINGS, "stage": "short-v1", "runner": "r", "card_sha256": "c", "won_step": ws, "steps": ws or 50,
                                     "memory_tokens": 1, "tokens": 1,
                                     "untagged_not_truncated": 0, "truncated": 0, "invalid_actions": 0}})
            rep.append({"unit": "short1~" + t, "arm": arm, "ok": True, "record_sha256": M.record_sha(recs[-1]),
                        "target_pickup_step": 5 if ws else None})
    return recs, rep


CARD = {"program": "short-v1", "settings": M.SETTINGS, "runner": "r"}
BASE = {"none": (.26, .51), "type_rule_bare": (.34, .62), "rule_places_bare": (.46, .68), "retrieved_task": (.47, .62)}


@pytest.mark.parametrize("change, words", [
    ({}, "the place sentence helps, and the short memory can replace"),
    ({"rule_places_bare": (.34, .62)}, "use the plain rule"),
    ({"rule_places_bare": (.34, .80)}, "keep the sentence, it wins games over the whole game"),
    ({"rule_places_bare": (.60, .62), "retrieved_task": (.60, .85)}, "the examples give more"),
    ({"rule_places_bare": (.34, .30)}, "keep the examples"),
    ({"rule_places_bare": (.60, .60), "retrieved_task": (.60, .64)}, "whether the short memory can replace the examples is open"),
    ({"rule_places_bare": (.34, .60), "retrieved_task": (.47, .64)}, "this run cannot tell"),
    ({"rule_places_bare": (.10, .62)}, "the place sentence hurts"),
    ({"retrieved_task": (.26, .62)}, "not read")])
def test_answers_follow_the_table(change, words):
    o = X.analyse(*records({**BASE, **change}), CARD, "c")
    assert words in o["answer"], (o["answer"], o["test 1: places, 20 steps"], o["test 2: short memory - examples, whole game"])


def test_every_row_of_the_plan_is_reachable_and_limits_are_strict():
    assert set(X.ROWS) == {(h, e) for h in (True, False) for e in ("enough", "worse", "open")}
    assert [X.enough(c) for c in ([-.07, .1], [-.08, .1], [-.2, -.01], [-.07, -.01])] == ["enough", "open", "worse", "enough"]


def test_worker_processes_can_find_the_functions():
    from multiprocessing.reduction import ForkingPickler
    import pickle
    for f in (M.M.episode, M.M.replay_one):
        assert pickle.loads(bytes(ForkingPickler.dumps(f))) is f


@pytest.mark.parametrize("extra", [["--max-steps", "20"], [], ["--max-steps", "50", "--t-star", "10"]])
def test_another_step_limit_is_refused_before_the_run(tmp_path, extra):
    batch = tmp_path / "b.jsonl"
    M.M.main(["batch", "--out", str(batch)])
    with pytest.raises(SystemExit, match="the plan fixes"):
        M.M.main(["card", "--batch", str(batch), "--out", str(tmp_path / "c.json"), *extra])


@pytest.mark.parametrize("change", [{"unit": "rv2~x"}, {"seed": 1}, {"stage": "relevance-v1"}, {"runner": "other"}, {"card_sha256": "other"},
                                    {"model": "Qwen/Qwen3.5-9B"}, {"max_steps": 20}, {"temperature": 0}])
def test_episodes_of_another_run_are_refused(change):
    recs, rep = records(BASE)
    r = {**recs[5], "metrics": dict(recs[5]["metrics"])}
    for k, v in change.items():
        (r if k in r else r["metrics"])[k] = v
    with pytest.raises(ValueError):
        X.analyse(recs[:5] + [r] + recs[6:], rep[:5] + [{**rep[5], "unit": r["unit"], "record_sha256": M.record_sha(r)}] + rep[6:], CARD, "c")
    with pytest.raises(ValueError):
        X.analyse(recs, rep + rep[:1], CARD, "c")


def test_a_run_of_another_model_or_an_old_replay_is_refused():
    recs, rep = records(BASE)
    other = [{**r, "metrics": {**r["metrics"], "model": "Qwen/Qwen3.5-9B"}} for r in recs]
    other_rep = [{**x, "record_sha256": M.record_sha(r)} for x, r in zip(rep, other)]
    with pytest.raises(ValueError, match="card"):
        X.analyse(other, other_rep, {**CARD, "settings": {**M.SETTINGS, "model": "Qwen/Qwen3.5-9B"}}, "c")
    with pytest.raises(ValueError, match="run of the card"):
        X.analyse(other, other_rep, CARD, "c")
    with pytest.raises(ValueError, match="run of the card"):
        X.analyse(recs, rep, {**CARD, "runner": "x"}, "c")
    with pytest.raises(ValueError, match="made from these records"):      # the same games played again, replay of the first run
        X.analyse([{**recs[0], "actions": ["look"]}] + recs[1:], rep, CARD, "c")
    assert X.SETTINGS == M.SETTINGS


def test_a_run_keeps_its_answers_and_records_name_their_card(tmp_path, monkeypatch):
    seen, out, card = [], tmp_path / "r.jsonl", tmp_path / "c.json"
    card.write_text("{}", encoding="utf-8")
    monkeypatch.setattr(M, "_RUN", lambda a: seen.append(a.answers_dir) or 0)
    monkeypatch.setattr(M, "_EPISODE", lambda job: {"metrics": {}} if job else {"error": "x"})
    args = ["run", "--batch", "b", "--card", str(card), "--out", str(out), "--data-root", "d"]
    assert M.M.main(args) == 0 and seen == [str(out) + ".answers"]
    rec = M.M.episode({"unit": "x"})
    assert rec["metrics"]["card_sha256"] == R.sha256(str(card)) and M.M.episode({}) == {"error": "x"}
    out.write_text(json.dumps(rec) + "\n", encoding="utf-8")
    assert M.M.main(args) == 0
    card.write_text('{"weights": "other"}', encoding="utf-8")
    with pytest.raises(SystemExit, match="another card"):
        M.M.main(args)
    with pytest.raises(SystemExit, match="fixed here"):
        M.M.main(args + ["--answers-dir", "x"])


def test_a_replay_names_the_record_it_played(monkeypatch):
    monkeypatch.setattr(M, "_REPLAY_ONE", lambda job: {"ok": True})
    rec = records(BASE)[0][0]
    assert M.M.replay_one(("root", rec)) == {"ok": True, "record_sha256": X.record_sha(rec)}


def test_memory_cost_counts_every_step():
    recs, rep = records(BASE)
    recs = [{**r, "metrics": {**r["metrics"], "memory_tokens": 600 if r["metrics"]["won_step"] else 700}} for r in recs]
    rep = [{**x, "record_sha256": M.record_sha(r)} for x, r in zip(rep, recs)]
    cost = X.analyse(recs, rep, CARD, "c")["cost_per_game"]["none"]
    mine = [r["metrics"] for r in recs if r["arm"] == "none"]
    total, steps = sum(m["memory_tokens"] * m["steps"] for m in mine), sum(m["steps"] for m in mine)
    assert cost["memory_tokens_sent"] == round(total / 300, 1) and cost["memory_tokens_per_step"] == round(total / steps, 1)


def test_decisions_use_the_interval_before_rounding():
    x = {f"t/a-b-c-d-{i % 52}/{i}": int(i < 217) for i in range(300)}
    y = {t: int(i < 165 or 217 <= i < 270) for i, t in enumerate(x)}
    lo, hi = X.exact(x, y, X.Z2)
    assert X.X.contrast(x, y, X.Z2)["ci"] == [round(lo, 4), round(hi, 4)] == [-.08, round(hi, 4)] and X.enough((lo, hi)) == "enough"


def test_a_failed_replay_a_short_run_or_a_missing_game_gives_no_answer(tmp_path):
    recs, rep = records(BASE)
    assert "not read" in X.analyse(recs, [{**rep[0], "ok": False}] + rep[1:], CARD, "c")["answer"]
    (tmp_path / "c.json").write_text(json.dumps(CARD), encoding="utf-8")
    sha = R.sha256(str(tmp_path / "c.json"))
    recs = [{**r, "metrics": {**r["metrics"], "card_sha256": sha}} for r in recs]
    rep = [{**x, "record_sha256": M.record_sha(r)} for x, r in zip(rep, recs)]
    for name, rows in (("r.jsonl", recs[:-1]), ("p.jsonl", rep[:-1])):
        (tmp_path / name).write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    args = ["report", "--card", str(tmp_path / "c.json"), "--records", str(tmp_path / "r.jsonl"), "--replay", str(tmp_path / "p.jsonl")]
    with pytest.raises(SystemExit):
        X.main(args)
    assert X.main(args + ["--incomplete", "test", "--json", str(tmp_path / "o.json")]) == 0
    assert "incomplete" in json.loads((tmp_path / "o.json").read_text(encoding="utf-8"))["answer"]


def test_the_counts_in_the_plan():
    text = (LADDER / "rule_v2" / "SHORT_PLAN.md").read_text(encoding="utf-8")
    right = X.list_right()
    assert len(right) == 235 and "(235)" in text and "(65)" in text
    old = X.X.rows(X.X.OLD_4B)
    w = {T: {a: sum(v.values()) for a, v in X.X.wins(old, T).items()} for T in (20, 50)}
    assert [w[20][a] for a in ("none", "type_rule_bare", "retrieved_task")] == [79, 102, 142]
    assert [w[50][a] for a in ("none", "type_rule_bare", "retrieved_task")] == [154, 185, 187]
    lost = [r for r in old if r["arm"] == "type_rule_bare" and r["metrics"]["won_step"] is None]
    tasks = [r["unit"].split("~", 1)[1] for r in lost]
    never = [t for t, r in zip(tasks, lost) if not any((a or "").startswith(f"take {M.object_of(t)} ") for a in r["actions"])]
    assert (len(never), len(set(never) & right)) == (56, 38)
    full = X.X.wins(old, 50)
    assert sum(full["retrieved_task"][t] for t in set(never) & right) == 14
    lo, hi = X.exact(full["type_rule_bare"], full["retrieved_task"], X.Z2)
    assert (round(100 * lo, 1), round(100 * hi, 1)) == (-7.4, 6.0) and "−7.4 to +6.0" in text
    both = [(full["retrieved_task"][t], full["type_rule_bare"][t]) for t in full["none"]]
    assert (both.count((1, 0)), both.count((0, 1))) == (41, 39)
    assert 185 + 38 // 2 == 204 and "190 to 204" in text and "gives 19 games" in text
