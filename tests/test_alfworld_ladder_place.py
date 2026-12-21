"""CPU tests of the place-or-procedure test (tools/alfworld_ladder/rule_v2/src/place_agent.py and place_analysis.py):
no model, no API, no game engine. Token counts are faked with a word count; the bank, the 134 games and their
walkthrough pairs are the published files."""
import collections
import importlib.util
import json
import pathlib
import random
import re

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
SRC = ROOT / "tools" / "alfworld_ladder" / "rule_v2" / "src"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, SRC / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


P = load("place_agent_test", "place_agent.py")
AN = load("place_analysis_test", "place_analysis.py")
A, S = P.A, P.S


def words(text):
    return len(text.split())


@pytest.fixture()
def lab(monkeypatch):
    monkeypatch.setattr(A, "count_tokens", words)
    monkeypatch.setattr(P, "count_tokens", words)
    A.init(None, P.R.V6_BANK, None)
    P._CACHE.clear()
    P.bank()
    yield


def blocks():
    return {(g["task"], arm): P.block(g["task"], g["goal"], arm) for g in P.unseen_games() for arm in P.ARMS}


def test_every_arm_uses_the_499_pair_and_hides_what_it_should(lab):
    games = P.unseen_games()
    assert len(games) == 134
    out = blocks()
    for g in games:
        t = g["task"]
        pair = P.unseen_pairs()[t]
        full = out[(t, "full")][0]
        assert full == A.wrap([A.render(P.bank()[s]) for s in pair])
        assert out[(t, "none")][0] is None
        assert out[(t, "placebo")][1] == []
        for arm in ("full", "masked", "stale", "places_only"):
            assert out[(t, arm)][1] == pair
        masked, stale, po = out[(t, "masked")], out[(t, "stale")], out[(t, "places_only")][0]
        assert masked[0].startswith(S.DEFINITION + "\n")
        items = re.split(r"Retrieved Item \d+:\n", masked[0])[1:][-2:]       # filler items come first
        for item, src, text in zip(masked[2]["stale_places"], pair, items):
            obj = S.target_and_dest(src)[0]
            assert re.search(rf"take {obj} \d+ from P'", text)
            for c in item:
                # the take of the object never names the place any more
                assert not re.search(rf"take {obj} \d+ from {re.escape(c['P'])}'", text)
                assert c["mentions_changed"] >= 2
        for item in stale[2]["stale_places"]:
            for c in item:
                assert c["shown_as"] != c["P"] and c["shown_as"] in stale[0]
        assert "Action" not in po and "Observation" not in po
        for src in pair:
            obj = S.target_and_dest(src)[0]
            ps = [p for p, _ in S.places(P.bank()[src])]
            assert f"The {obj} was found at {' and at '.join(ps)}." in po
        for arm in ("placebo", "masked", "places_only"):
            assert abs(out[(t, arm)][2]["length_diff"]) <= 0.05


def test_places_only_carries_no_step_and_two_places_when_two_takes(lab):
    two = [b for b in P.bank().values() if len(S.places(b)) == 2]
    assert two, "the bank has two-object walkthroughs"
    txt = P.places_text(two[0])
    assert txt.count(" and at ") == 1 and "go to" not in txt and "take" not in txt


def test_jobs_are_whole_repeats_in_order():
    tasks = [f"valid_unseen/x-{i}/t" for i in range(7)]
    jobs = P.jobs_for(tasks, 3, "pp")
    assert len(jobs) == 7 * 6 * 3
    assert len({P.key(j) for j in jobs}) == len(jobs)
    reps = [j["repeat"] for j in jobs]
    assert reps == sorted(reps)                      # repeat 1 is played before repeat 2
    first = collections.Counter((j["task"]) for j in jobs if j["repeat"] == 1)
    assert set(first.values()) == {6}
    assert P.jobs_for(tasks, 3, "pp") == jobs        # fixed order


def test_key_never_leaks_in_errors():
    assert "sk-proj-abcdEFGH1234" not in P.redact("Incorrect API key provided: sk-proj-abcdEFGH1234.")
    assert "sk-<redacted>" in P.redact("key sk-****************WXYZ was wrong")


def test_spend_line_stops_new_calls(monkeypatch, tmp_path):
    calls = []

    def fake(body, timeout=180):
        calls.append(body)
        return {"usage": {"prompt_tokens": 1_000_000, "completion_tokens": 0}, "choices": [
            {"message": {"content": "<action>look</action>"}, "finish_reason": "stop"}]}
    monkeypatch.setattr(P, "call_openai", fake)
    P.PLAYER.update(model="gpt-6-luna", temperature=0.7, reasoning_effort=None, max_tokens=64)
    P._SPEND.update(file=str(tmp_path / "spend.jsonl"), before=37.85, stop=38.0, read_at=0.0, value=0.0)
    text, *_ = P.chat("p", 1)                        # 37.85 + 0.10 = 37.95: still under the line
    assert text and len(calls) == 1
    P.chat("p", 2)                                   # 38.05 after this call
    P._SPEND["read_at"] = 0.0
    with pytest.raises(P.Stop):
        P.chat("p", 3)
    assert len(calls) == 2
    assert abs(P.spent() - 38.05) < 1e-9
    P._SPEND.update(file=None, before=0.0, stop=None, value=0.0)


def test_cost_counts_cached_tokens_at_their_price():
    assert P.cost("gpt-6-luna", 1_000_000, 0, 0) == pytest.approx(0.10)
    assert P.cost("gpt-6-luna", 1_000_000, 1_000_000, 0) == pytest.approx(0.01)
    assert P.cost("gpt-6-luna", 0, 0, 1_000_000) == pytest.approx(0.50)


# --- analysis on made-up records -----------------------------------------------------------------------------------
def fake_records(rates: dict, repeats=2, seed=1, drop=None):
    games = [g["task"] for g in P.unseen_games()]
    rng = random.Random(seed)
    out = []
    for r in range(1, repeats + 1):
        for t in games:
            for arm in AN.ARMS:
                if drop and (r, t, arm) == drop:
                    continue
                won = rng.random() < rates[arm]
                out.append({"unit": f"pp{r}~{t}", "arm": arm, "repeat": r, "actions": ["go to desk 1"],
                            "metrics": {"won": won, "won_step": 5 if won else None, "invalid_actions": 0,
                                        "steps": 5, "cost_usd": 0.01}})
    return out


def run_main(tmp_path, recs, capsys):
    f = tmp_path / "r.jsonl"
    f.write_text("".join(json.dumps(x) + "\n" for x in recs), encoding="utf-8")
    AN.main(["main", "--records", str(f), "--primary-steps", "20"])
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("rates,expected", [
    ({"none": .3, "placebo": .3, "full": .8, "masked": .78, "stale": .6, "places_only": .32}, "mainly the procedure"),
    ({"none": .3, "placebo": .3, "full": .8, "masked": .32, "stale": .2, "places_only": .78}, "mainly the place"),
    ({"none": .3, "placebo": .3, "full": .9, "masked": .55, "stale": .4, "places_only": .55}, "both: each adds to the other"),
    ({"none": 0, "placebo": 0, "full": 0, "masked": 0, "stale": 0, "places_only": 0}, "no gain to split"),
])
def test_reading_table(tmp_path, capsys, rates, expected):
    rep = run_main(tmp_path, fake_records(rates, repeats=3), capsys)
    assert rep["reading"] == expected
    assert rep["complete_repeats"] == [1, 2, 3]


def test_incomplete_repeat_is_left_out(tmp_path, capsys):
    rates = {"none": .3, "placebo": .3, "full": .8, "masked": .78, "stale": .6, "places_only": .32}
    t0 = P.unseen_games()[0]["task"]
    rep = run_main(tmp_path, fake_records(rates, repeats=2, drop=(2, t0, "full")), capsys)
    assert rep["complete_repeats"] == [1] and rep["incomplete_repeats"] == [2]


def test_interval_is_the_wider_one():
    # all games of one family move together: the clustered interval must be the wider one
    diffs = {f"valid_unseen/fam{i % 3}-1/t{i}": (1.0 if i % 3 == 0 else 0.0) for i in range(30)}
    c = AN.interval(diffs, 0.95)
    assert c["half_width_families"] > c["half_width_games"]
    assert c["high"] - c["mean"] == pytest.approx(c["half_width_families"], abs=2e-4)


def test_failure_causes():
    rec = {"actions": ["go to desk 1", "take mug 1 from desk 1", "go to fridge 1"],
           "metrics": {"won": False, "won_step": None}}
    assert AN.failure(rec, "mug", "pick_cool_then_place_in_recep") == "took it, no step of the task type"
    rec["actions"].append("cool mug 1 with fridge 1")
    assert AN.failure(rec, "mug", "pick_cool_then_place_in_recep") == "took it, did the step, did not finish"
    rec["actions"] = ["go to desk 1", "take cup 1 from desk 1"]
    assert AN.failure(rec, "mug", "pick_cool_then_place_in_recep") == "never took the object"
    assert AN.first_goto_right({"actions": ["look", "go to countertop 2"]}, {"countertop"}) == 1


def test_pilot_games_mix_types_and_stay_outside_the_134():
    tasks = P.pilot_tasks()
    assert len(tasks) == 20 and len(set(tasks)) == 20
    assert not set(tasks) & {g["task"] for g in P.unseen_games()}
    assert len({t.split("/")[1].split("-")[0] for t in tasks[:P.PILOT_ALL_ARMS]}) >= 4
    jobs = P.pilot_jobs()
    assert len(jobs) == 10 * 6 + 10 * 2 and len({P.key(j) for j in jobs}) == len(jobs)


def pilot_recs(none_w, full_w, steps_won=5):
    out = []
    for i, t in enumerate(P.pilot_tasks()):
        for arm in (AN.ARMS if i < 10 else ("none", "full")):
            won = {"none": i < none_w, "full": i < full_w}.get(arm, False)
            out.append({"unit": f"pilot1~{t}", "arm": arm, "repeat": 1, "actions": [],
                        "metrics": {"won": won, "won_step": steps_won if won else None, "invalid_actions": 0,
                                    "steps": 10, "cost_usd": 0.01, "usage": {"input": 1000}}})
    return out


@pytest.mark.parametrize("none_w,full_w,steps,primary", [
    (6, 12, 5, 20),          # 30% / 60%: passes within 20 steps
    (1, 12, 5, None),        # floor at 20 and at 50 (won at step 5): fails
    (1, 12, 30, None),       # won at step 30: under the floor within 20, and within 50 none is still 1 of 20
    (6, 18, 5, None),        # full 90%: ceiling
    (6, 7, 5, None),         # gap 5 points
])
def test_pilot_rule(tmp_path, capsys, none_w, full_w, steps, primary):
    f = tmp_path / "p.jsonl"
    f.write_text("".join(json.dumps(x) + "\n" for x in pilot_recs(none_w, full_w, steps)), encoding="utf-8")
    code = AN.main(["pilot", "--records", str(f), "--spent", "0"])
    out = json.loads(capsys.readouterr().out)
    assert out["primary_steps"] == primary
    assert (code == 0) == (primary is not None)


def test_pilot_switches_to_50_steps_only_from_the_floor(tmp_path, capsys):
    recs = pilot_recs(6, 12, 30)        # every win at step 30: nothing within 20, 30% / 60% within 50
    f = tmp_path / "p.jsonl"
    f.write_text("".join(json.dumps(x) + "\n" for x in recs), encoding="utf-8")
    AN.main(["pilot", "--records", str(f), "--spent", "0"])
    assert json.loads(capsys.readouterr().out)["primary_steps"] == 50
