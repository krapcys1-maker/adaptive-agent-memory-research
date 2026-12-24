"""The confirmation on unused games: the frozen list, the shown pairs, the jobs and the analysis (no model, no game)."""
import collections
import csv
import hashlib
import importlib.util
import json
import pathlib
import pickle
import sys

import pytest

LADDER = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"


def load(name):
    spec = importlib.util.spec_from_file_location(f"t_{name}", SRC / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S, C = load("confirm_analysis"), load("confirm_agent")      # the runner last: its workers need the newest copy
_before = sys.modules.get("confirm_relevance_agent")
L = load("confirm_llama31_agent")
if _before is not None:
    sys.modules["confirm_relevance_agent"] = _before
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
            if p.name == "failure_notes.json":                         # it says from which lost games its notes come
                notes = json.loads(text)
                sources = [n.pop("source_game") for n in notes]
                assert len(sources) == 4 and set(sources) <= set(C.units())
                text = json.dumps(notes)
            assert not [n for n in names if n in text], p


def test_list_is_the_draw_from_the_unused_games():
    unused = pathlib.Path(C.UNUSED).read_text(encoding="utf-8").split()
    assert len(unused) == len(set(unused)) == 812
    assert C.pool() == C.units()
    with pytest.raises(ValueError):
        C.draw_pool(["trial_T1_1_1"], set())


def test_shown_pairs():
    rows = list(csv.DictReader(open(C.TABLE, encoding="utf-8", newline="")))
    bank = {b["task"]: b for b in BANK}
    by = {(r["task"], r["arm"]): {r["source_1"], r["source_2"]} for r in rows}
    assert len(rows) == len(by) == 2 * 285
    for t in C.units():
        rnd, ret = by[(t, "random_same_type")], by[(t, "retrieved_task")]
        assert len(rnd) == len(ret) == 2 and not rnd & ret
        assert {bank[s]["type"] for s in rnd} == {C.fam(t).split("-")[0]}


def test_llama31_wrapper_table_and_card(tmp_path, monkeypatch):
    bank = {b["task"]: b for b in BANK}
    qwen_expected = {(r["task"], r["arm"]): r for r in csv.DictReader(open(C.TABLE, encoding="utf-8", newline=""))}
    llama_rows = list(csv.DictReader(open(L.TABLE, encoding="utf-8", newline="")))
    llama_expected = {(r["task"], r["arm"]): r for r in llama_rows}
    assert len(llama_rows) == len(llama_expected) == 2 * 285
    assert llama_expected != qwen_expected
    for t in C.units():
        lret, qret = llama_expected[(t, "retrieved_task")], qwen_expected[(t, "retrieved_task")]
        lrnd = {llama_expected[(t, "random_same_type")]["source_1"], llama_expected[(t, "random_same_type")]["source_2"]}
        lret_set = {lret["source_1"], lret["source_2"]}
        assert (lret["source_1"], lret["source_2"]) == (qret["source_1"], qret["source_2"])
        assert len(lrnd) == len(lret_set) == 2 and not lrnd & lret_set
        assert {bank[s]["type"] for s in lrnd} == {C.fam(t).split("-")[0]}

    runner_c, runner_l = C.check_instrument(), L.check_instrument()
    assert runner_l != runner_c
    assert L.V.PINS["rule_v2/data/confirm_blocks_llama31_8b.csv"] == L.TABLE_SHA256
    assert "rule_v2/data/confirm_blocks.csv" not in L.V.PINS
    assert L.V.load_table() == llama_expected
    assert C.V.PINS["rule_v2/data/confirm_blocks.csv"] == C.TABLE_SHA256
    assert C.V.load_table() == qwen_expected

    want = L.MODELS[L.MODEL]
    path = tmp_path / "info.json"
    good = {"model": L.MODEL, "revision": want["revision"], "sha256": want["sha256"], "gpu": "card", "gpu_id": "a",
            "versions": {}, "args": ["--seed", "0", "--max-model-len", "16384"]}
    path.write_text(json.dumps(good), encoding="utf-8")
    monkeypatch.setenv("LADDER_SERVER_INFO", str(path))
    monkeypatch.delenv("LADDER_EPISODE_TIMEOUT", raising=False)
    monkeypatch.setattr(L.C, "_make_card", lambda a, r: {"gpu": "local", "weights": {"root": "/m"},
                                                         "served_models": [L.MODEL], "vllm_version": L.C.VLLM})
    args = type("Args", (), {"prompt": "v6", "max_steps": 50, "t_star": 20})()
    monkeypatch.setitem(L.A.CFG, "model", L.MODEL)
    made = L.C.make_card(args, runner_l)
    assert made["weights"]["sha256"] == want["sha256"] and made["confirm_agent_sha256"] == L.CONFIRM_SHA256
    monkeypatch.setitem(L.A.CFG, "model", NINE)
    with pytest.raises(ValueError):
        L.C.make_card(args, runner_l)

    monkeypatch.setattr(L, "CONFIRM_SHA256", "0" * 64)
    with pytest.raises(ValueError, match="confirm_agent.py"):
        L.check_instrument()


def test_jobs_are_complete_games_in_random_order():
    jobs = C.jobs_for(C.units(), list(C.ARMS))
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


NINE = "Qwen/Qwen3.5-9B"


def records(won, repeats=3, model=NINE):
    """won(arm, i, rep) -> step of the win or None"""
    m = {**C.FIXED, "model": model, "runner": "r1", "stage": C.PROGRAM, "block_length_diff": 0.0}
    return [{"unit": f"cf{r}~{t}", "arm": a, "seed": 0, "metrics": {**m, "won_step": won(a, i, r)}}
            for r in range(1, repeats + 1) for i, t in enumerate(C.units()) for a in S.ARMS]


def card(model=NINE):
    batch = C.batch_text(C.jobs_for(C.units(), list(C.ARMS)))
    return {"settings": {**C.FIXED, "model": model}, "runner": "r1", "games_sha256": C.GAMES_SHA256, "gpu": "g",
            "batch_sha256": hashlib.sha256(batch.encode()).hexdigest()}


def replay(recs, ok=True):
    return [{"unit": r["unit"], "arm": r["arm"], "ok": ok, "record_sha256": C.record_digest(r)} for r in recs]


def BEST(a, i, r):
    return 10 if a == "retrieved_task" and i % 3 else None


def test_verdicts():
    out = S.analyse(records(BEST))
    assert [c["verdict"] for c in out["claims"]] == ["confirmed"] * 4 and out["repeats_counted"] == 3
    assert out["claims"][0]["diff"] == pytest.approx(190 / 285, abs=1e-4)
    out = S.analyse(records(lambda a, i, r: 10 if a != "retrieved_task" and i % 3 else None))
    assert [c["verdict"] for c in out["claims"]] == ["contradicted"] * 4
    out = S.analyse(records(lambda a, i, r: 10 if (i + S.ARMS.index(a)) % 2 else None))
    assert out["claims"][1]["verdict"] == "not confirmed, open"
    late = S.analyse(records(lambda a, i, r: 30 if a == "retrieved_task" else None))["wins"]
    assert late["20 steps"]["retrieved_task"] == 0 and late["50 steps"]["retrieved_task"] == 855


def test_verdict_uses_the_unrounded_limit():
    """50 games better, 28 worse, 207 equal, opposite results in the same room: the lower limit is about +0.00001."""
    by = collections.defaultdict(list)
    for t in C.units():
        by[S.room(t)].append(t)
    pairs = [g[i:i + 2] for g in by.values() for i in range(0, len(g) - 1, 2)]
    val = {}
    for x, y in pairs[:28]:
        val[x], val[y] = 1, -1
    rest = [t for t in C.units() if t not in val]
    seen = collections.Counter()
    for t in sorted(rest, key=lambda t: len(by[S.room(t)])):
        if sum(v == 1 for v in val.values()) < 50 and not seen[S.room(t)]:
            val[t] = 1
            seen[S.room(t)] += 1
    tab = {t: {"x": max(val.get(t, 0), 0), "y": max(-val.get(t, 0), 0)} for t in C.units()}
    c, d = S.contrast(tab, "x", "y", S.ALPHA), S.contrast(tab, "y", "x", S.ALPHA)
    assert (c["better"], c["worse"]) == (50, 28) and c["ci"][0] == 0.0 and d["ci"][1] == 0.0
    assert S.verdict(c) == "confirmed" and S.verdict(d) == "contradicted"


def test_a_run_that_stops_early_keeps_its_full_repeats():
    recs = records(BEST)
    two = [r for r in recs if S.split(r["unit"])[0] < 3 or S.split(r["unit"])[1] in C.units()[:100]]
    out = S.analyse(two)
    assert (out["repeats_counted"], out["games"]) == (2, 285) and out["claims"][0]["verdict"] == "confirmed"
    out = S.analyse(recs[:-1])
    assert (out["repeats_counted"], out["games"]) == (3, 284)
    for n, want in ((276, 2), (277, 3)):
        part = [r for r in recs if S.split(r["unit"])[0] < 3 or S.split(r["unit"])[1] in C.units()[:n]]
        assert S.full_repeats(part, 285) == want
    some = [r for r in recs if S.split(r["unit"])[0] < 2 and S.split(r["unit"])[1] in C.units()[:149]]
    assert S.analyse(some)["claims"][0]["verdict"] == "too few games, no verdict"


def test_described_list_is_the_one_of_the_plan():
    assert len(S.DESCRIBED) == 8 and not set(S.DESCRIBED) & {c[1:] for c in S.CLAIMS}


def test_interval_uses_the_rooms_when_they_agree_inside():
    tab = {}
    for i, t in enumerate(C.units()):
        good = int(S.room(t)) % 2
        tab[t] = {"none": 0, "placebo": 0, "random_same_type": 0, "retrieved_task": good}
    c = S.contrast(tab, "retrieved_task", "none", 0.05)
    n, p = c["n"], c["diff"]
    assert c["ci"][1] - c["ci"][0] > 2 * 2 * 1.96 * (p * (1 - p) / n) ** 0.5


def test_records_must_be_of_this_plan_model_and_replay():
    recs = records(BEST)
    S.check_records(recs, card(), replay(recs))
    small = "Qwen/Qwen3-4B-Instruct-2507-FP8"
    for change in ({"max_steps": 20}, {"model": small}, {"runner": "r2"}, {"prompt": "hard"}, {"stage": "relevance-v1"}):
        bad = [{**recs[0], "metrics": {**recs[0]["metrics"], **change}}] + recs[1:]
        with pytest.raises(ValueError):
            S.check_records(bad, card(), replay(bad))
    other = replay(records(lambda a, i, r: 9, model=small))
    for rp in (other, replay(recs, ok=False), replay(recs) + replay(recs[:1]), replay(recs)[:-1]):
        with pytest.raises(ValueError):
            S.check_records(recs, card(), rp)
    for c in (card(small), {**card(), "batch_sha256": "x"}):
        with pytest.raises(ValueError):
            S.check_records(recs, c, replay(recs))
    with pytest.raises(ValueError):
        S.check_records(recs + recs[:1], card(), replay(recs))


def test_report_takes_a_model_of_a_wrapper_runner(tmp_path):
    """#506: the run of Llama-3.1-8B-Instruct (confirm_llama31_agent.py) is reported by the same command; a model that
    no runner of the plan pins is still refused, and the wrapper does not take over the worker pool's module name."""
    before = sys.modules.get("confirm_relevance_agent")
    assert S.runner_for(NINE) is S.C
    assert L.MODEL in S.runner_for(L.MODEL).MODELS and S.runner_for(L.MODEL) is not S.C
    assert sys.modules.get("confirm_relevance_agent") is before
    recs = records(BEST, model=L.MODEL)
    S.check_records(recs, card(L.MODEL), replay(recs))
    with pytest.raises(ValueError, match="not of a run of this plan"):
        S.check_records(recs, card("meta-llama/Llama-3.1-70B-Instruct"), replay(recs))
    with pytest.raises(ValueError):
        S.check_records(recs, card(NINE), replay(recs))      # the records name another model than the card
    p = tmp_path / "r.jsonl"
    for suffix, rows in (("", recs), (".replay.jsonl", replay(recs))):
        (tmp_path / f"r.jsonl{suffix}").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    (tmp_path / "c").write_text(json.dumps(card(L.MODEL)), encoding="utf-8")
    (tmp_path / "r.jsonl.card").write_text(C.R.sha256(str(tmp_path / "c")), encoding="utf-8")
    out = tmp_path / "out.json"
    assert S.main(["report", "--records", str(p), "--card", str(tmp_path / "c"), "--json", str(out)]) == 0
    assert json.loads(out.read_text(encoding="utf-8"))["model"] == L.MODEL


def test_report_needs_a_reason_for_an_unfinished_run(tmp_path):
    def go(recs, errors=(), extra=(), mark=None):
        p = tmp_path / "r.jsonl"
        for suffix, rows in (("", recs), (".replay.jsonl", replay(recs)), (".errors.jsonl", errors)):
            (tmp_path / f"r.jsonl{suffix}").write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
        (tmp_path / "c").write_text(json.dumps(card()), encoding="utf-8")
        (tmp_path / "r.jsonl.card").write_text(mark or C.R.sha256(str(tmp_path / "c")), encoding="utf-8")
        return S.main(["report", "--records", str(p), "--card", str(tmp_path / "c"), *extra])
    recs = records(BEST)
    assert go(recs) == 0
    with pytest.raises(SystemExit):
        go(recs, mark="of another card")
    with pytest.raises(SystemExit):
        go(recs[:-1])
    assert go(recs[:-1], extra=("--stopped", "time")) == 0
    last = {k: recs[-1][k] for k in ("unit", "arm", "seed")}
    assert go(recs[:-1], errors=[{**last, "error": "x", "kind": "episode"}] * 3) == 0


def test_weights_give_every_type_the_same_share():
    tab = {t: dict.fromkeys(S.ARMS, 0) for t in C.units()}
    w, by = S.type_weights(tab), collections.defaultdict(float)
    for t, v in w.items():
        by[S.task_type(t)] += v
    assert all(v == pytest.approx(1 / len(by)) for v in by.values())


def test_card_checks_the_machine_that_runs_the_model(tmp_path, monkeypatch):
    want, path = C.MODELS[NINE], tmp_path / "info.json"
    good = {"model": NINE, "revision": want["revision"], "sha256": want["sha256"], "gpu": "far card", "gpu_id": "a", "versions": {},
            "args": ["--seed", "0", *[x for kv in want["server_args"].items() for x in kv]]}
    monkeypatch.setitem(C.A.CFG, "model", NINE)
    monkeypatch.setattr(C, "_make_card", lambda a, r: {"gpu": "local card", "weights": {"root": "/far/model"},
                                                       "served_models": [NINE], "vllm_version": live["vllm"]})
    live = {"vllm": "0.33.0"}
    args = type("Args", (), {"prompt": "v6", "max_steps": 50, "t_star": 20})()
    monkeypatch.delenv("LADDER_SERVER_INFO", raising=False)
    with pytest.raises(ValueError):
        C.make_card(args, "x")
    monkeypatch.setenv("LADDER_SERVER_INFO", str(path))
    path.write_text(json.dumps(good), encoding="utf-8")
    made = C.make_card(args, "x")
    assert made["gpu"] == "far card" and made["weights"]["sha256"] == want["sha256"]
    for change in ({"model": "other"}, {"revision": "abc"}, {"sha256": {"w": "1"}}, {"args": ["--seed", "0"]},
                   {"args": good["args"] + ["--dtype", "float16"]}, {"args": good["args"] + good["args"]}):
        path.write_text(json.dumps({**good, **change}), encoding="utf-8")
        with pytest.raises(ValueError):
            C.make_card(args, "x")
    path.write_text(json.dumps(good), encoding="utf-8")
    args.max_steps = 20
    with pytest.raises(ValueError):
        C.make_card(args, "x")
    args.max_steps, live["vllm"] = 50, "0.34.0"
    with pytest.raises(ValueError):
        C.make_card(args, "x")
    live["vllm"] = "0.33.0"
    monkeypatch.setenv("LADDER_EPISODE_TIMEOUT", "60")
    with pytest.raises(ValueError):
        C.make_card(args, "x")
    monkeypatch.delenv("LADDER_EPISODE_TIMEOUT")
    args.max_steps, args.card = 50, str(tmp_path / "card.json")
    monkeypatch.setattr(C, "_check_card", lambda a, r: None)
    pathlib.Path(args.card).write_text(json.dumps(made), encoding="utf-8")
    C.check_card(args, "x")
    for change in ({"gpu": "another card"}, {"gpu_id": "b"}):
        path.write_text(json.dumps({**good, **change}), encoding="utf-8")
        with pytest.raises(ValueError):
            C.check_card(args, "x")


@pytest.mark.parametrize("n", ["0", "-1", "286"])
def test_a_wrong_number_of_test_games_writes_nothing(tmp_path, n):
    with pytest.raises(SystemExit):
        C.main(["batch", "--out", str(tmp_path / "b"), "--games", n])
    assert not (tmp_path / "b").exists()


def test_episodes_can_be_sent_to_the_worker_pool():
    assert pickle.loads(pickle.dumps(C.V.episode)) is C.V.episode
    assert pickle.loads(pickle.dumps(C.V.replay_one)) is C.V.replay_one


def test_run_refuses_files_of_another_card_and_a_second_process(tmp_path, monkeypatch):
    fcntl = pytest.importorskip("fcntl")
    monkeypatch.setattr(C, "check_files", lambda root: None)
    monkeypatch.setattr(C, "_RUN", lambda a: 0)
    a = type("Args", (), {"data_root": "x", "out": str(tmp_path / "r"), "card": str(tmp_path / "c")})()
    (tmp_path / "c").write_text("one", encoding="utf-8")
    (tmp_path / "r.errors.jsonl").write_text("", encoding="utf-8")
    with pytest.raises(SystemExit):
        C.cmd_run(a)                                            # logs of an earlier run without a card
    (tmp_path / "r.errors.jsonl").unlink()
    assert C.cmd_run(a) == 0 and C.cmd_run(a) == 0
    with open(a.out + ".lock", "w") as other:
        fcntl.flock(other, fcntl.LOCK_EX)
        with pytest.raises(SystemExit):
            C.cmd_run(a)
    (tmp_path / "c").write_text("two", encoding="utf-8")
    with pytest.raises(SystemExit):
        C.cmd_run(a)


def test_other_game_files_are_refused(tmp_path):
    for t in C.units():
        (tmp_path / t).mkdir(parents=True)
        (tmp_path / t / "game.tw-pddl").write_text("another archive", encoding="utf-8")
    with pytest.raises(ValueError):
        C.check_files(str(tmp_path))
