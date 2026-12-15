"""CPU tests of the #404 arms (tools/alfworld_ladder/rule_v2/src/place_lists.py and places_agent.py): no GPU, no
model server. Token counts are faked with a word count; the bank, the games and the initial states are the published
files."""
import collections
import importlib.util
import json
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"
SPEC = importlib.util.spec_from_file_location("places_agent_404", SRC / "places_agent.py")
PA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(PA)
R, A, P, S = PA.R, PA.A, PA.P, PA.S
GOALS = json.loads((LADDER / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
STATES = json.loads((LADDER / "rule_v2" / "data" / "stale_initial_states.json").read_text(encoding="utf-8"))
NO_LIST = {"vase", "wateringcan"}


def words(text):
    return len(text.split())


@pytest.fixture()
def lab(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", words)
    A.init("unused", R.V6_BANK, None)
    R.load_rules()
    yield


def bank():
    return P.load_bank()


def test_the_new_arms_are_known_to_rule_agent():
    # R.select may be wrapped again by another runner's test module (stale_agent); each wrapper passes other arms on
    assert set(PA.NEW) <= set(R.ARMS) and PA._RULE_V2_SELECT is not PA.select
    R.check_jobs(PA.jobs(), None)


def test_batch_has_both_new_arms_everywhere_and_type_rule_on_two_blocks(tmp_path):
    out = tmp_path / "batch.jsonl"
    PA.main(["batch", "--out", str(out)])
    jobs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(jobs) == 1280
    assert collections.Counter(j["arm"] for j in jobs) == {"rule_places": 600, "places_only": 600, "type_rule": 80}
    assert collections.Counter(j["seed"] for j in jobs) == {1: 640, 2: 640}
    units = R.units()
    order = [units.index(j["task"]) for j in jobs]
    assert order == sorted(order)
    drift = {units.index(j["task"]) // R.MAIN_BLOCK + 1 for j in jobs if j["arm"] == "type_rule"}
    assert drift == set(PA.DRIFT_BLOCKS)


def test_the_pinned_inputs_are_the_published_files():
    PA.check_pins()
    assert PA.PINS["rule_v2/data/place_lists.json"] == PA.LISTS_SHA256


def test_place_lists_rebuild_byte_for_byte():
    assert P.dumps(P.build()) == pathlib.Path(P.LISTS_FILE).read_text(encoding="utf-8")
    assert R.sha256(P.LISTS_FILE) == PA.LISTS_SHA256


def test_lists_come_from_the_bank_only():
    doc = P.load()
    assert doc["source"]["bank_sha256"] == R.sha256(R.V6_BANK) and doc["source"]["bank_walkthroughs"] == 350
    tested = set(R.units())
    assert not tested & {b["task"] for b in bank()}
    assert not {t.split("/")[1] for t in tested} & {b["family"] for b in bank()}
    takes = {(m.group(1), S.rtype(m.group(2))) for b in bank() for s in b["steps"]
             if (m := S._TAKE.match(s["action"]))}
    assert all((obj, x["type"]) in takes for obj, xs in doc["objects"].items() for x in xs)


def test_order_and_ties_follow_the_plan():
    took = collections.defaultdict(collections.Counter)
    for b in bank():
        for obj, rtype in {(m.group(1), S.rtype(m.group(2))) for s in b["steps"]
                           if (m := S._TAKE.match(s["action"]))}:
            took[obj][rtype] += 1
    doc = P.load()
    for obj, xs in doc["objects"].items():
        assert {x["type"]: x["walkthroughs"] for x in xs} == dict(took[obj])
        keys = [(-x["walkthroughs"], -x["seen"], x["type"]) for x in xs]
        assert keys == sorted(keys)
    by_name = 0
    for st in STATES.values():
        xs = doc["objects"].get(st["target"], [])
        if len(xs) > P.K and (xs[P.K - 1]["walkthroughs"], xs[P.K - 1]["seen"]) == (xs[P.K]["walkthroughs"],
                                                                                   xs[P.K]["seen"]):
            by_name += 1
    assert by_name == 7


def test_list_lengths_and_coverage_match_the_plan():
    doc = P.load()
    lengths = collections.Counter(len(P.places(doc, st["target"])) for st in STATES.values())
    assert lengths == {3: 239, 2: 48, 1: 11, 0: 2}
    assert {st["target"] for st in STATES.values() if not P.places(doc, st["target"])} == NO_LIST
    right = sum(bool(set(P.places(doc, st["target"])) & set(st["holding"])) for st in STATES.values())
    assert right == 235


def test_both_arms_show_the_same_sentence(lab):
    rules = R.STATE["rules"]
    for task in R.units()[::7]:
        obj = PA.target_of(task)
        if obj in NO_LIST:
            continue
        sentence = P.sentence(P.load(), obj)
        rp = PA.select(task, GOALS[task], "rule_places", 1, "v6")["block"]
        po = PA.select(task, GOALS[task], "places_only", 1, "v6")["block"]
        assert rp.count(sentence) == 1 and po.count(sentence) == 1
        text = rules[R.rule_derive.classify(GOALS[task], rules)]["text"]
        assert text + "\n" + sentence in rp
        assert "Procedure" not in po


def test_games_without_a_list_fall_back_to_type_rule_and_placebo(lab):
    tasks = [t for t in R.units() if PA.target_of(t) in NO_LIST]
    assert len(tasks) == 2
    for task in tasks:
        for seed in PA.SEEDS:
            pick = lambda arm: PA.select(task, GOALS[task], arm, seed, "v6")["block"]
            assert pick("rule_places") == pick("type_rule")
            assert pick("places_only") == pick("placebo")


def test_length_match_and_determinism(lab):
    for task in R.units()[::3]:
        for seed in PA.SEEDS:
            for arm in PA.NEW:
                a = PA.select(task, GOALS[task], arm, seed, "v6")
                assert abs(a["metrics"]["block_length_diff"]) <= 0.03
                assert a["metrics"]["places_program"] == "AAMR-404"
                assert PA.select(task, GOALS[task], arm, seed, "v6")["block"] == a["block"]


def record(unit, arm, seed, won, bank_tasks):
    return {"unit": unit, "arm": arm, "seed": seed, "memory_sources": bank_tasks if arm == "retrieved_task" else [],
            "metrics": {"won_step": 5 if won else None, "steps": 10, "truncated": 0, "untagged_not_truncated": 0,
                        "block_length_diff": 0.0}}


def synthetic(wins: dict):
    units = [f"rv2~{t}" for t in R.units()]
    shown = [b["task"] for b in bank()[:2]]
    main, base = [], []
    for u in units:
        for s in (0,) + PA.SEEDS:
            for arm, w in wins.items():
                (main if arm in PA.NEW else base).append(record(u, arm, s, w, shown))
        for s in PA.SEEDS:
            if R.units().index(u.split("~", 1)[1]) // R.MAIN_BLOCK + 1 in PA.DRIFT_BLOCKS:
                main.append(record(u, "type_rule", s, False, shown))
    return main, base


def test_summary_reads_places_when_the_list_closes_the_gap():
    main, base = synthetic({"rule_places": True, "places_only": False, "type_rule": False,
                            "retrieved_task": True, "placebo": False})
    out = PA.summarize(main, base)
    assert out["games_complete"] == 300
    t = out["tests"]
    assert t["rule_places - type_rule"]["diff"] == 1.0 and t["rule_places - type_rule"]["reading"] == "positive"
    assert t["rule_places - (type_rule + retrieved_task) / 2"]["diff"] == 0.5
    assert out["outcome"].startswith("the list closes more than half")
    assert out["drift"] == {"episodes": 80, "games": 40, "this_batch": 0.0, "base_batch": 0.0, "diff": 0.0,
                            "changed_games": 0, "changed_game_seed_pairs": 0}


def test_summary_reads_no_place_effect_and_ignores_seed_0_and_the_drift_arm():
    main, base = synthetic({"rule_places": False, "places_only": False, "type_rule": False,
                            "retrieved_task": True, "placebo": False})
    for r in main:
        if r["arm"] == "type_rule":
            r["metrics"]["won_step"] = 3          # the drift arm must not enter the tests
    out = PA.summarize(main, base)
    t = out["tests"]
    assert t["rule_places - type_rule"]["reading"] == "inconclusive"
    assert t["rule_places - (type_rule + retrieved_task) / 2"]["reading"] == "negative"
    assert out["outcome"].startswith("no sign that places help")
    assert out["drift"]["this_batch"] == 1.0
    assert out["drift"]["changed_games"] == 40 and out["drift"]["changed_game_seed_pairs"] == 80
    assert re.fullmatch(r"[01]\.0+", str(out["solved"]["type_rule"]))


def test_drift_counts_a_game_once_and_reports_the_pairs_beside_it():
    main, base = synthetic({"rule_places": False, "places_only": False, "type_rule": False,
                            "retrieved_task": True, "placebo": False})
    drift = sorted({r["unit"] for r in main if r["arm"] == "type_rule"})
    for r in main:
        if r["arm"] == "type_rule" and (r["unit"] == drift[0] or (r["unit"] == drift[1] and r["seed"] == 1)):
            r["metrics"]["won_step"] = 3          # one game changes with both seeds, one with seed 1 only
    d = PA.summarize(main, base)["drift"]
    assert (d["games"], d["changed_games"], d["changed_game_seed_pairs"]) == (40, 2, 3)


def test_every_pair_of_readings_has_an_outcome():
    readings = ("positive", "negative", "inconclusive")
    assert all(PA.outcome(t1, t2) for t1 in readings for t2 in readings)
    assert PA.outcome("inconclusive", "positive") == "the study cannot tell"
