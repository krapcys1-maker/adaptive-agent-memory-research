"""CPU tests of the RULE-V2 local-model instrument (tools/alfworld_ladder/rule_v2): no GPU, no model server, no
ALFWorld install. Token counts are faked with a word count; the bank, rules and games are the published files."""
import hashlib
import importlib.util
import json
import pathlib

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SPEC = importlib.util.spec_from_file_location("rule_v2_agent", LADDER / "rule_v2" / "src" / "rule_agent.py")
R = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(R)
A = R.A
GOALS = json.loads((LADDER / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8"))


def words(text):
    return len(text.split())


@pytest.fixture()
def lab(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", words)
    A.init("unused", R.V6_BANK, None)
    R.load_rules()
    yield
    R.STATE.update(self=None, self_by_task=None)


def sha(p):
    return hashlib.sha256(pathlib.Path(p).read_bytes()).hexdigest()


def test_frozen_files_have_their_pinned_digests():
    assert sha(R.RULES_FILE) == R.RULES_SHA256 == "e7961f036b30a2fca6f515db0d2b4c2d0f2eef3940e034536d7a2365dac5a8f2"
    assert sha(R.UNITS_FILE) == R.UNITS_SHA256


def test_rules_rederive_byte_for_byte_from_the_public_v6_bank():
    assert R.cmd_check_rules(None) == 0
    doc = json.loads(pathlib.Path(R.RULES_FILE).read_text(encoding="utf-8"))
    assert doc["source"]["bank_sha256"] == sha(R.V6_BANK)
    assert doc["source"]["derived_by_sha256"] == sha(LADDER / "rule_v2" / "src" / "rule_derive.py")


def test_units_are_the_300_rule_v2_games_and_separate_from_the_bank():
    units = R.units()
    assert len(units) == len(set(units)) == 300
    assert set(units) <= set(json.loads((LADDER / "v6" / "data" / "units.json").read_text(encoding="utf-8")))
    bank_families = {t.split("/")[1] for t in R.build_tasks()}
    assert not bank_families & {t.split("/")[1] for t in units}
    published = (ROOT / "data" / "lab" / "autolab-alfworld-api-haiku-rule-v2" / "per_unit.csv").read_text(encoding="utf-8")
    assert {line.split(",")[1].split("~", 1)[1] for line in published.splitlines()[1:]} == set(units)


def test_every_game_goal_gets_its_own_task_type(lab):
    for t in R.units():
        assert R.rule_derive.classify(GOALS[t], R.STATE["rules"]) == A.ttype_of(t)


@pytest.mark.parametrize("mode", R.PROMPTS)
def test_each_arm_renders_its_block(lab, mode):
    t = R.units()[7]
    goal = GOALS[t]
    out = {arm: R.select(t, goal, arm, 0, mode) for arm in R.ARMS if arm != "retrieved_self"}
    assert out["none"]["block"] is None and out["none"]["memory_tokens"] == 0
    assert out["retrieved_task"]["sources"] and all(s in R.build_tasks() for s in out["retrieved_task"]["sources"])
    for arm in ("placebo", "type_rule", "type_rule_bare"):
        assert out[arm]["sources"] == []
    rule = R.STATE["rules"][A.ttype_of(t)]["text"]
    assert out["type_rule"]["block"].endswith(rule) and out["type_rule"]["metrics"]["rule_filler_items"] >= 1
    assert out["type_rule_bare"]["block"] == A.wrap([rule])
    assert out["type_rule_bare"]["metrics"]["block_length_diff"] is None
    for arm in ("placebo", "type_rule"):
        assert abs(out[arm]["metrics"]["block_length_diff"]) <= 0.05, (arm, out[arm]["metrics"])
    assert out["retrieved_task"]["metrics"]["block_length_diff"] == 0.0
    for arm in ("placebo", "retrieved_task", "type_rule", "type_rule_bare"):
        assert out[arm]["metrics"]["matched_block_tokens"] == out["retrieved_task"]["memory_tokens"]
    for arm, s in out.items():
        assert s == R.select(t, goal, arm, 0, mode)                     # deterministic
        closing = R.ACTION_ONLY if mode == "hard" else A.FORMAT_REMINDER
        assert s["suffix"].endswith(closing)
        if mode == "hard":
            assert "admissible" not in s["suffix"] and "<think>" not in s["suffix"]


def test_hard_prompt_has_the_grammar_and_no_action_list():
    hist = [("You are in the middle of a room.", "go to desk 1")]
    adm = ["go to desk 1", "look", "help"]
    hard = R.base_prompt(1, "put a pen in desk", hist, "You arrive at desk 1.", adm, "hard")
    v6 = R.base_prompt(1, "put a pen in desk", hist, "You arrive at desk 1.", adm, "v6")
    assert R.GRAMMAR in hard and "'look'" not in hard and "admissible" not in hard
    assert "'look'" in v6 and "'help'" not in v6 and R.GRAMMAR not in v6
    assert R.GRAMMAR in R.base_prompt(0, "", [], "You are in a room.", adm, "hard")


def self_entry(src, noops):
    steps = [{"action": "open drawer 9", "observation": "Nothing happens."}] * noops + src["steps"]
    return {**{k: src[k] for k in ("task", "family", "type", "initial_observation")}, "steps": steps, "won": True,
            "all_admissible": False}


def test_retrieved_self_trims_noops_first_and_matches_the_length(lab, tmp_path):
    bank = [json.loads(x) for x in open(R.V6_BANK, encoding="utf-8")]
    path = tmp_path / "self_bank.jsonl"
    path.write_text("".join(json.dumps(self_entry(b, 25)) + "\n" for b in bank[::3]), encoding="utf-8")
    R.load_self_bank(str(path))
    t = R.units()[11]
    s = R.select(t, GOALS[t], "retrieved_self", 0, "hard")
    m = s["metrics"]
    assert len(s["sources"]) == 2 and set(s["sources"]) <= set(R.STATE["self_by_task"])
    assert m["self_noop_dropped"] > 0 and m["self_steps_shown"] < m["self_steps_total"]
    assert abs(m["block_length_diff"]) <= 0.05
    full = R.STATE["self_by_task"][s["sources"][0]]
    assert R.render_kept(full, range(len(full["steps"]))) == A.render(full)


def test_self_bank_refuses_games_outside_the_v6_bank(lab, tmp_path):
    bad = tmp_path / "bad.jsonl"
    e = {"task": R.units()[0], "initial_observation": "Your task is to: x.", "steps": []}
    bad.write_text((json.dumps(e) + "\n") * 2, encoding="utf-8")
    with pytest.raises(ValueError):
        R.load_self_bank(str(bad))


def test_jobs_are_checked():
    t = R.units()[0]
    ok = {"unit": f"rv2~{t}", "task": t, "arm": "none", "seed": 0}
    R.check_jobs([ok], None)
    for bad in ({**ok, "task": "valid_unseen/x/y"}, {**ok, "arm": "mismatched_type"},
                {**ok, "stage": R.SELF_BUILD}, {**ok, "arm": "retrieved_self"}):
        with pytest.raises(ValueError):
            R.check_jobs([bad], None)
    with pytest.raises(ValueError):
        R.check_jobs([ok, ok], None)
    b = R.build_tasks()[0]
    R.check_jobs([{"unit": f"rv2~{b}", "task": b, "arm": "none", "seed": 0, "stage": R.SELF_BUILD}], None)


def test_batch_blocks(tmp_path):
    out = tmp_path / "b.jsonl"
    R.main(["batch", "--out", str(out), "--arms", "none,type_rule", "--block", "15"])
    jobs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(jobs) == 40 and {j["task"] for j in jobs} == set(R.units()[280:])
    R.main(["batch", "--out", str(out), "--self-build", "--block", "7"])
    jobs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(jobs) == 50 and all(j["stage"] == R.SELF_BUILD and j["arm"] == "none" for j in jobs)


def record(unit, arm, won_step, stage="rule-v2", max_steps=50):
    return {"unit": unit, "arm": arm, "seed": 0, "solved": won_step is not None and won_step <= 20,
            "metrics": {"won": won_step is not None, "won_step": won_step, "steps": won_step or max_steps,
                        "invalid_actions": 1, "truncated": 0, "block_length_diff": 0.01, "max_steps": max_steps,
                        "stage": stage}}


def test_summary_pairs_the_registered_contrasts():
    recs = []
    for i in range(10):
        recs.append(record(f"rv2~g{i}", "retrieved_task", 8 if i < 8 else None))
        recs.append(record(f"rv2~g{i}", "type_rule", 15 if i < 5 else (30 if i < 7 else None)))
    s = R.summarize(recs, 20)
    assert s["arms"]["retrieved_task"]["solved"] == 0.8 and s["arms"]["type_rule"]["solved"] == 0.5
    assert s["arms"]["type_rule"]["solved_30"] == 0.7
    c = s["contrasts"]["retrieved_task - type_rule"]
    assert (c["n"], c["diff"], c["gains"], c["losses"]) == (10, 0.3, 3, 0)
    short = R.summarize([record("rv2~g0", "none", 5, max_steps=20)], 20)["arms"]["none"]
    assert "solved_20" in short and "solved_30" not in short
    with pytest.raises(ValueError):
        R.summarize([record("rv2~g0", "none", 5, max_steps=20)], 30)
    with pytest.raises(ValueError):
        R.summarize(recs + recs[:1], 20)


def test_self_bank_is_built_from_won_stage1_records(tmp_path):
    tasks = R.build_tasks()
    recs = []
    for i, t in enumerate(tasks[:4]):
        r = record(f"rv2~{t}", "none", 6 if i % 2 == 0 else None, stage=R.SELF_BUILD)
        if i % 2 == 0:
            r["trajectory"] = {"initial_observation": "Room.\n\nYour task is to: x.",
                               "steps": [{"action": "look", "observation": "Room."}] * 6, "all_admissible": True}
        recs.append(r)
    src = tmp_path / "rec.jsonl"
    src.write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")
    out = tmp_path / "self.jsonl"

    class Args:
        records, out_ = str(src), None
    Args.out = str(out)
    assert R.cmd_self_bank(Args) == 0
    bank = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert [b["task"] for b in bank] == [tasks[0], tasks[2]] and all(b["won"] for b in bank)
