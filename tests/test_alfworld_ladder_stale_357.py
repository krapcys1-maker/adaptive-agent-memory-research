"""CPU tests of the #357 stale-experience arms (tools/alfworld_ladder/rule_v2/src/stale_blocks.py and
stale_agent.py): no GPU, no model server. Token counts are faked with a word count; the bank, the games and the
initial states are the published files. The check of the initial states against the game files runs only when
ALFWORLD_DATA points to the folder that contains json_2.1.1."""
import collections
import csv
import importlib.util
import io
import json
import os
import pathlib
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
LADDER = ROOT / "tools" / "alfworld_ladder"
SRC = LADDER / "rule_v2" / "src"
SPEC = importlib.util.spec_from_file_location("stale_agent_357", SRC / "stale_agent.py")
SA = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(SA)
R, A, S = SA.R, SA.A, SA.S
GOALS = json.loads((LADDER / "v6" / "data" / "unit_goals.json").read_text(encoding="utf-8"))
TABLE = LADDER / "rule_v2" / "data" / "stale_pr_table.csv"
OPENABLE = {"drawer", "cabinet", "fridge", "microwave", "safe"}
LEVELS_BY_P = {0: 299, 1: 9, 2: 2}


def words(text):
    return len(text.split())


@pytest.fixture()
def lab(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", words)
    A.init("unused", R.V6_BANK, None)
    R.load_rules()
    yield


def table():
    return list(csv.DictReader(TABLE.open(encoding="utf-8")))


def bank():
    return [json.loads(x) for x in open(R.V6_BANK, encoding="utf-8") if x.strip()]


def shown_walkthroughs():
    by_task = {b["task"]: b for b in bank()}
    return [by_task[t] for t in sorted({r["walkthrough"] for r in table()})]


def by_unit(rows):
    out = {}
    for r in rows:
        out.setdefault(r["unit"], []).append(r)
    return out


def name_re(name):
    return re.compile(r"(?<![a-z0-9])" + re.escape(name) + r"(?![a-z0-9])")


def test_the_new_arms_are_known_to_rule_agent():
    # R.select may be wrapped again by another runner's test module (places_agent); each wrapper passes other arms on
    assert set(S.ARMS) <= set(R.ARMS) and SA._RULE_V2_SELECT is not SA.select
    jobs = [{"unit": f"rv2~{t}", "task": t, "arm": arm, "seed": 0} for t in R.units()[:3] for arm in SA.ARMS]
    R.check_jobs(jobs, None)


def test_batch_has_the_five_arms_in_block_order(tmp_path):
    out = tmp_path / "batch.jsonl"
    SA.main(["batch", "--out", str(out)])
    jobs = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(jobs) == 1500 and [j["arm"] for j in jobs[:5]] == list(SA.ARMS)
    assert [j["task"] for j in jobs[::5]] == R.units()


def test_pr_table_rebuilds_byte_for_byte(lab):
    rows = SA.pr_rows(0)
    buf = io.StringIO()
    w = csv.DictWriter(buf, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    assert buf.getvalue() == TABLE.read_text(encoding="utf-8")


def test_pr_table_is_deterministic_and_covers_every_shown_walkthrough(lab):
    assert SA.pr_rows(0) == SA.pr_rows(0)
    rows = by_unit(table())
    assert len(rows) == 300
    for unit, rs in rows.items():
        task = unit.split("~", 1)[1]
        walks = list(dict.fromkeys(r["walkthrough"] for r in rs))
        assert walks == [w["task"] for w in SA.shown(task, GOALS[task], 0)]
        assert [int(r["item"]) for r in rs] == sorted(int(r["item"]) for r in rs)


def test_every_p_is_a_take_of_the_walkthroughs_own_target():
    for e in shown_walkthroughs():
        obj = e["task"].split("/")[1].split("-")[1].lower()
        ps = S.places(e)
        assert ps, e["task"]
        assert 1 <= len(ps) <= 2
        for p, last in ps:
            assert e["steps"][last]["action"].startswith(f"take {obj} ") and e["steps"][last]["action"].endswith(
                f" from {p}")
            assert not any(s["action"].startswith(f"take {obj} ") and s["action"].endswith(f" from {p}")
                           for s in e["steps"][last + 1:])


@pytest.mark.parametrize("arm", S.ARMS)
def test_only_the_planned_mentions_change(arm):
    stats = S.bank_stats(bank())
    for e in shown_walkthroughs():
        choice = S.choose_stale(e, stats, "any-game", 0)
        new, counts = S.rewrite(e, arm, choice)
        assert new["initial_observation"] == e["initial_observation"]
        assert all(n > 0 for n in counts)
        windows = {c["P"]: c["last_take"] for c in choice}
        for i, (a, b) in enumerate(zip(e["steps"], new["steps"])):
            for k in ("action", "observation"):
                back = b[k]
                for c in choice:
                    shown_as = S.SYMBOL if arm == "loc_masked" else c["R"]
                    if i <= c["last_take"]:
                        assert not name_re(c["P"]).search(b[k]), (e["task"], i, b[k])
                        back = name_re(shown_as).sub(c["P"], back)
                if all(i > last for last in windows.values()):
                    assert b[k] == a[k]
                assert back == a[k], (e["task"], i, k)


def test_every_r_meets_the_rule_of_its_level():
    entries = bank()
    stats = S.bank_stats(entries)
    by_task = {b["task"]: b for b in entries}
    levels = {}
    for rs in by_unit(table()).values():
        per_walk = {}
        for r in rs:
            per_walk.setdefault(r["walkthrough"], []).append(r)
        for walk, ws in per_walk.items():
            e = by_task[walk]
            obj, dest = walk.split("/")[1].split("-")[1].lower(), walk.split("/")[1].split("-")[3].lower()
            listed = re.findall(r"an? ([a-z]+ \d+)", [x for x in e["initial_observation"].split("\n\n")
                                                      if "Looking quickly around you" in x][0])
            named = {p for s in e["steps"] for p in re.findall(r"([a-z]+ \d+)", s["action"])}
            assert len({r["R"] for r in ws}) == len(ws)                      # two P's, two R's
            for r in ws:
                level = int(r["relax_level"])
                assert r["R"] in listed and r["R"] not in named
                assert (r["R_type"] in OPENABLE) == (r["P_type"] in OPENABLE)
                assert r["R_type"] in stats["take_types"]
                if level < 2:
                    assert r["R_type"] != dest
                if level == 0:
                    assert r["R_type"] not in stats["taken_from"][obj] and not stats["seen"][obj][r["R_type"]]
                    assert r["R_type"] not in {x["P_type"] for x in ws}
                else:
                    # a lower level had no candidate left: none at all, or only the R of the other P
                    other = {x["R"] for x in ws if x is not r}
                    assert not set(S.candidates(e, r["P"], stats, level - 1)) - other
                levels[(walk, r["P"])] = level
    assert len(levels) == 310
    assert collections.Counter(levels.values()) == LEVELS_BY_P


def test_relaxation_counts_by_walkthrough():
    worst = collections.defaultdict(int)
    for r in table():
        worst[r["walkthrough"]] = max(worst[r["walkthrough"]], int(r["relax_level"]))
    assert len(worst) == 282
    assert collections.Counter(worst.values()) == {0: 271, 1: 9, 2: 2}


def test_p_right_counts():
    rows = table()
    assert collections.Counter(SA.p_right(rows).values()) == {0: 116, 1: 112, 2: 72}
    first = [r for r in rows if r["place"] == "1"]
    assert collections.Counter(SA.p_right(first).values()) == {0: 121, 1: 110, 2: 69}   # the counts in the plan


def test_table_matches_the_initial_states_file():
    states = SA.load_initial_states()
    assert set(states) == set(R.units())
    for r in table():
        st = states[r["unit"].split("~", 1)[1]]
        assert r["target"] == st["target"]
        assert int(r["P_holds_target"]) == (r["P_type"] in st["holding"])
        assert int(r["R_holds_target"]) == (r["R_type"] in st["holding"])


PDDL = """(define (problem plan) (:init
  (receptacleType CoffeeTable_1 CoffeeTableType) (receptacleType Sofa_1 SofaType)
  (objectType Box_1 BoxType) (objectType Pillow_1 PillowType)
  (inReceptacle Box_1 CoffeeTable_1) (inReceptacle Pillow_1 Sofa_1))
 (:goal (and (exists (?r - receptacle) (exists (?o - object)
  (and (inReceptacle ?o ?r) (objectType ?o BoxType) (receptacleType ?r SofaType)))))))"""


def test_initial_state_does_not_read_the_goal():
    """The goal "a box in a sofa" is not a start place of the box."""
    assert S.initial_state(PDDL, "box") == {"target": "box", "holding": ["coffeetable"]}
    assert S.initial_state(PDDL, "pillow")["holding"] == ["sofa"]       # the last fact before the closing bracket
    with pytest.raises(ValueError):
        S.initial_state(PDDL.replace("(:init", "(:other"), "box")


def test_known_games_do_not_start_at_their_destination():
    states = SA.load_initial_states()
    for family, dest in (("pick_and_place_simple-Box-None-Sofa-220", "sofa"),
                         ("pick_clean_then_place_in_recep-Cloth-None-Toilet-408", "toilet")):
        games = [t for t in states if family in t]
        assert games and all(dest not in states[t]["holding"] for t in games)


@pytest.mark.skipif(not os.environ.get("ALFWORLD_DATA"), reason="needs ALFWORLD_DATA with json_2.1.1")
def test_initial_states_file_equals_the_game_files():
    root = pathlib.Path(os.environ["ALFWORLD_DATA"]) / "json_2.1.1"
    states = SA.load_initial_states()
    for task in R.units():
        pddl = json.loads((root / task / "game.tw-pddl").read_text(encoding="utf-8"))["pddl_problem"]
        assert S.initial_state(pddl, S.target_and_dest(task)[0]) == states[task]


@pytest.mark.parametrize("mode", R.PROMPTS)
def test_blocks_are_length_matched_and_show_the_same_walkthroughs(lab, mode):
    for t in R.units()[::10]:
        ref = R.select(t, GOALS[t], "retrieved_task", 0, mode)
        for arm in S.ARMS:
            out = R.select(t, GOALS[t], arm, 0, mode)
            m = out["metrics"]
            assert out["sources"] == ref["sources"]
            assert m["matched_block_tokens"] == ref["memory_tokens"]
            assert m["stale_program"] == "AAMR-357"
            if arm == "loc_masked":
                assert out["block"].startswith(S.DEFINITION + "\n")
            else:
                assert all(p["shown_as"] in out["block"] for item in m["stale_places"] for p in item)
            # filler can always bring a short block up to the target; a long one cannot be cut
            assert m["block_length_diff"] >= -0.03, (arm, t, m)


def test_reading_rule():
    assert SA.reading([0.01, 0.10]) == "positive, small"
    assert SA.reading([0.05, 0.20]) == "positive"
    assert SA.reading([-0.20, -0.02]) == "negative"
    assert SA.reading([-0.11, -0.01]) == "negative, small"
    assert SA.reading([-0.08, 0.09]) == "equivalent"
    assert SA.reading([-0.05, 0.15]) == "inconclusive"


def test_summary_flags_a_speed_only_result():
    units = R.units()[:40]
    recs = []
    for i, u in enumerate(units):
        # retrieved_task wins sooner (within 20) in half the games, loc_masked wins late (step 30) in every game
        recs.append({"unit": f"rv2~{u}", "arm": "retrieved_task", "seed": 0,
                     "metrics": {"won_step": 10 if i % 2 else None, "steps": 20, "untagged_not_truncated": 0}})
        recs.append({"unit": f"rv2~{u}", "arm": "loc_masked", "seed": 0,
                     "metrics": {"won_step": 30, "steps": 30, "untagged_not_truncated": 0}})
    s = SA.summarize(recs)
    c = s["primary"]["retrieved_task - loc_masked"]
    assert c["diff"] == 0.5 and c["at_50"]["diff"] == -0.5 and c["speed_only"]
    assert "primary_length_matched" not in s
    recs[1]["metrics"]["block_length_diff"] = 0.04          # one masked block too long: that game is left out
    s = SA.summarize(recs)
    assert s["primary_length_matched"]["games_left_out"] == 1
    assert s["primary_length_matched"]["retrieved_task - loc_masked"]["n"] == 39
