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
        assert masked[0].startswith(P.MASK_DEFINITION + "\n")
        items = re.split(r"Retrieved Item \d+:\n", masked[0])[1:][-2:]       # filler items come first
        for item, src, text in zip(masked[2]["stale_places"], pair, items):
            obj = S.target_and_dest(src)[0]
            assert re.search(rf"take {obj} \d+ from P[12]?'", text)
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


def test_masked_names_two_places_p1_and_p2(lab):
    two = [b for b in P.bank().values() if len(S.places(b)) == 2]
    e = two[0]
    choice = S.choose_stale(e, P._CACHE["stats"], "some/task", 0)
    masked = P.mask_choice(e, choice)
    assert [c["R"] for c in masked] == ["P1", "P2"]
    new, counts = S.rewrite(e, "loc_stale", masked)
    text = A.render(new)
    assert "P1" in text and "P2" in text and all(n >= 1 for n in counts)
    for c in choice:
        assert not re.search(rf"from {re.escape(c['P'])}'", text)
    one = [b for b in P.bank().values() if len(S.places(b)) == 1][0]
    assert [c["R"] for c in P.mask_choice(one, S.choose_stale(one, P._CACHE["stats"], "x", 0))] == ["P"]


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


def test_cost_counts_cached_tokens_at_their_price():
    assert P.cost("gpt-6-luna", 1_000_000, 0, 0) == pytest.approx(0.10)
    assert P.cost("gpt-6-luna", 1_000_000, 1_000_000, 0) == pytest.approx(0.01)
    assert P.cost("gpt-6-luna", 0, 0, 1_000_000) == pytest.approx(0.50)


def test_only_the_allowed_players_and_no_expensive_model():
    assert set(P.PRICES) == set(P.ALLOWED_PLAYERS)
    assert all(pi <= 0.25 for pi, _c, _o in P.PRICES.values())
    with pytest.raises(ValueError):
        P.make_manifest("pilot", "gpt-6.3-astra", 0.7, None, 2048, 1, 20, True, False)


# --- money ---------------------------------------------------------------------------------------------------------
@pytest.fixture()
def ledger(tmp_path):
    P.LEDGER.update(path=str(tmp_path / "ledger.jsonl"), offset=0, reserved={}, settled=0.0, stop_file=None)
    P.RUN.update(fake=False)
    yield tmp_path / "ledger.jsonl"
    P.LEDGER.update(path=None, offset=0, reserved={}, settled=0.0, stop_file=None)


def body(max_tokens=64):
    return {"model": "gpt-6-luna", "messages": [{"role": "user", "content": "x" * 2000}],
            "max_completion_tokens": max_tokens}


def answer(prompt_tokens, out_tokens=0):
    return {"usage": {"prompt_tokens": prompt_tokens, "completion_tokens": out_tokens},
            "choices": [{"message": {"content": "<action>look</action>"}, "finish_reason": "stop"}]}


def test_every_attempt_is_reserved_first_and_settled_from_the_counters(monkeypatch, ledger):
    seen = []

    def post(b, timeout):
        seen.append(P.spent())                       # the reservation is in the ledger while the call runs
        return answer(1000, 10)
    monkeypatch.setattr(P, "post", post)
    P.call_openai(body())
    assert seen[0] > 0
    assert P.spent() == pytest.approx(P.cost("gpt-6-luna", 1000, 0, 10))
    lines = [json.loads(x) for x in ledger.read_text().splitlines()]
    assert [x["kind"] for x in lines] == ["reserve", "settle"]
    # a second reader (another worker) sees the same spend from the file
    P.LEDGER.update(offset=0, reserved={}, settled=0.0)
    assert P.spent() == pytest.approx(P.cost("gpt-6-luna", 1000, 0, 10))


def test_stop_line_is_checked_before_every_attempt(monkeypatch, ledger):
    calls = []
    monkeypatch.setattr(P, "post", lambda b, t: calls.append(1) or answer(1_000_000))   # 0.10 USD an answer
    ledger.write_text(json.dumps({"kind": "settle", "id": "old", "usd": 37.85}) + "\n")
    P.call_openai(body())                            # starts at 37.85, ends at 37.95
    P.call_openai(body())                            # starts at 37.95 (< 38), ends at 38.05
    with pytest.raises(P.Stop):
        P.call_openai(body())                        # 38.05: no third attempt
    assert len(calls) == 2
    assert P.spent() == pytest.approx(38.05)


def test_no_attempt_at_or_over_the_stop_line(monkeypatch, ledger):
    calls = []
    monkeypatch.setattr(P, "post", lambda b, t: calls.append(1) or answer(10))
    ledger.write_text(json.dumps({"kind": "settle", "id": "old", "usd": 38.0}) + "\n")
    with pytest.raises(P.Stop):
        P.call_openai(body())
    assert calls == []
    ledger.write_text(json.dumps({"kind": "settle", "id": "old", "usd": 30.0}) + "\n")
    P.LEDGER.update(offset=0, reserved={}, settled=0.0, stop_file=str(ledger) + ".STOP")
    open(str(ledger) + ".STOP", "w").close()
    with pytest.raises(P.Stop):
        P.call_openai(body())
    assert calls == []


def test_hard_line_holds_even_for_one_large_reservation(monkeypatch, ledger):
    monkeypatch.setattr(P, "post", lambda b, t: answer(10))
    ledger.write_text(json.dumps({"kind": "settle", "id": "old", "usd": 37.0}) + "\n")
    big = {"model": "gpt-6-luna", "messages": [{"role": "user", "content": "x" * 70_000_000}],
           "max_completion_tokens": 64}                 # ~3.5 USD upper bound: 37 + 3.5 > 40
    with pytest.raises(P.Stop):
        P.call_openai(big)


def test_a_timeout_keeps_its_reservation_and_an_http_error_frees_it(monkeypatch, ledger):
    import urllib.error
    monkeypatch.setattr(P.time, "sleep", lambda s: None)
    state = {"n": 0}

    def post(b, timeout):
        state["n"] += 1
        if state["n"] == 1:
            raise TimeoutError("read timed out")
        if state["n"] == 2:
            raise urllib.error.HTTPError(P.API, 429, "busy", {"retry-after": "0"}, __import__("io").BytesIO(b"{}"))
        return answer(1000)
    monkeypatch.setattr(P, "post", post)
    P.call_openai(body(max_tokens=100))
    bound = P.cost("gpt-6-luna", 2000 // 2 + 50, 0, 100)
    assert P.spent() == pytest.approx(bound + P.cost("gpt-6-luna", 1000, 0, 0))
    assert len(P.LEDGER["reserved"]) == 1            # the timed-out attempt stays counted


def test_an_answer_without_counters_is_charged_its_upper_bound(monkeypatch, ledger):
    monkeypatch.setattr(P, "post", lambda b, t: {"choices": answer(0)["choices"]})
    P.call_openai(body(max_tokens=100))
    assert P.spent() == pytest.approx(P.cost("gpt-6-luna", 2000 // 2 + 50, 0, 100))


def test_a_failed_episode_keeps_its_answers_and_is_marked_stopped(monkeypatch, ledger, tmp_path):
    ans = tmp_path / "answers"
    ans.mkdir()
    P.RUN.update(answers_dir=str(ans), keep_prompts=True)
    P.MANIFEST.clear()
    P.MANIFEST.update(sha256="m")

    def ep(job):
        P.ANSWERS.append({"text": "<action>look</action>", "prompt": "p"})
        return {"unit": job["unit"], "arm": job["arm"], "seed": 0, "error": "Stop('spend 38.0000 USD at the stop line')"}
    monkeypatch.setattr(P, "_EPISODE", ep)
    rec = P.episode({"unit": "pp1~a/b/c", "arm": "full", "seed": 0, "repeat": 1})
    assert rec["stopped"] is True and rec["manifest_sha256"] == "m"
    files = list(ans.iterdir())
    assert len(files) == 1 and json.loads(files[0].read_text())["answers"][0]["prompt"] == "p"
    P.RUN.update(answers_dir=None, keep_prompts=False)


# --- manifest ------------------------------------------------------------------------------------------------------
def test_pilot_manifest_holds_the_80_pilot_jobs_and_detects_a_change(tmp_path):
    doc = P.make_manifest("pilot", "gpt-6-luna", 0.7, None, 2048, 1, 20, True, False)
    assert len(doc["jobs"]) == 80 and doc["sha256"] == P.manifest_sha(doc)
    f = tmp_path / "m.json"
    doc["primary_steps"] = 50
    f.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        P.load_manifest(str(f))
    with pytest.raises(ValueError):
        P.make_manifest("pilot", "gpt-6-luna", float("nan"), None, 2048, 1, 20, True, False)
    with pytest.raises(ValueError):
        P.make_manifest("unseen", "gpt-6-luna", 0.7, None, 2048, 4, 20, False, False)


def test_pilot_games_mix_types_and_stay_outside_the_134():
    tasks = P.pilot_tasks()
    assert len(tasks) == 20 and len(set(tasks)) == 20
    assert not set(tasks) & {g["task"] for g in P.unseen_games()}
    assert len({t.split("/")[1].split("-")[0] for t in tasks[:P.PILOT_ALL_ARMS]}) >= 4
    jobs = P.pilot_jobs()
    assert len(jobs) == 10 * 6 + 10 * 2 and len({P.key(j) for j in jobs}) == len(jobs)


# --- analysis on made-up records -----------------------------------------------------------------------------------
def write_study(tmp_path, doc, recs, replay=True, same=True):
    obs = [r.pop("_obs", []) for r in recs]
    body_ = {k: v for k, v in doc.items() if k != "sha256"}
    doc["sha256"] = P.manifest_sha(body_)
    for r in recs:
        r["manifest_sha256"] = doc["sha256"]
    m, f = tmp_path / "m.json", tmp_path / "r.jsonl"
    m.write_text(json.dumps(doc), encoding="utf-8")
    f.write_text("".join(json.dumps(x) + "\n" for x in recs), encoding="utf-8")
    rp = tmp_path / "r.jsonl.replay.jsonl"
    if replay:
        rp.write_text("".join(json.dumps({"record_sha256": AN.record_sha(r), "same": same, "observations": o}) + "\n"
                              for r, o in zip(recs, obs)), encoding="utf-8")
    elif rp.exists():
        rp.unlink()
    return str(m), str(f)


def main_doc(repeats):
    jobs = P.jobs_for([g["task"] for g in P.unseen_games()], repeats, "pp")
    return {"program": P.PROGRAM, "games": "unseen", "fake": False, "keep_prompts": False,
            "player": {"model": "gpt-6-luna"}, "primary_steps": 20, "max_steps": 50, "repeats": repeats, "jobs": jobs}


def fake_main(rates: dict, repeats=3, seed=1, drop=None):
    doc = main_doc(repeats)
    rng = random.Random(seed)
    recs = []
    for j in doc["jobs"]:
        if drop and (j["repeat"], j["task"], j["arm"]) == drop:
            continue
        won = rng.random() < rates[j["arm"]]
        recs.append({"unit": j["unit"], "arm": j["arm"], "repeat": j["repeat"], "actions": ["go to desk 1"],
                     "metrics": {"won": won, "won_step": 5 if won else None, "invalid_actions": 0, "steps": 5,
                                 "cost_usd": 0.01, "place_stale_places": None},
                     "_obs": ["You arrive at desk 1. On the desk 1, you see nothing."]})
    return doc, recs


def run_main(tmp_path, doc, recs, capsys):
    m, f = write_study(tmp_path, doc, recs)
    AN.main(["main", "--manifest", m, "--records", f])
    return json.loads(capsys.readouterr().out)


@pytest.mark.parametrize("rates,expected", [
    ({"none": .3, "placebo": .3, "full": .8, "masked": .78, "stale": .6, "places_only": .32}, "mainly the procedure"),
    ({"none": .3, "placebo": .3, "full": .8, "masked": .32, "stale": .2, "places_only": .78}, "mainly the place"),
    ({"none": .3, "placebo": .3, "full": .9, "masked": .55, "stale": .4, "places_only": .55},
     "both: each adds to the other"),
    ({"none": .3, "placebo": .3, "full": .8, "masked": .8, "stale": .6, "places_only": .8}, "either one is enough"),
    ({"none": 0, "placebo": 0, "full": 0, "masked": 0, "stale": 0, "places_only": 0}, "no gain to split"),
    ({"none": .8, "placebo": .3, "full": .8, "masked": .32, "stale": .2, "places_only": .78}, "no gain to split"),
])
def test_reading_table(tmp_path, capsys, rates, expected):
    rep = run_main(tmp_path, *fake_main(rates), capsys)
    assert rep["reading"] == expected
    assert rep["complete_repeats"] == [1, 2, 3]


def test_reading_rows_on_exact_intervals():
    up = {"low": 0.01, "high": 0.2}
    zero = {"low": -0.05, "high": 0.05}
    down = {"low": -0.2, "high": -0.01}
    # PLACE shown, PROC not, but masked and places_only not told apart: open, not "mainly the place"
    assert AN.reading(up, up, up, zero, zero, up, up) == "open"
    assert AN.reading(up, up, up, zero, down, up, up) == "mainly the place"
    assert AN.reading(up, up, zero, up, up, up, up) == "mainly the procedure"
    assert AN.reading(up, up, down, up, up, up, up) == "open (a primary contrast is below 0)"
    wide = {"low": -0.05, "high": 0.12}                # cannot rule out a 10-point effect: not "either is enough"
    assert AN.reading(up, up, wide, zero, zero, up, up) == "open"
    assert AN.reading(up, zero, up, up, up, up, up) == "no gain to split"
    # decisions read unrounded values: a lower bound of 0.00004 is above 0
    assert AN.sign({"low": 0.00004, "high": 0.1}) == "above 0"


def test_incomplete_repeat_is_left_out(tmp_path, capsys):
    rates = {"none": .3, "placebo": .3, "full": .8, "masked": .78, "stale": .6, "places_only": .32}
    t0 = P.unseen_games()[0]["task"]
    rep = run_main(tmp_path, *fake_main(rates, repeats=2, drop=(2, t0, "full")), capsys)
    assert rep["complete_repeats"] == [1] and rep["incomplete_repeats"] == [2]


def test_analysis_refuses_missing_replay_fake_runs_and_two_successes(tmp_path):
    rates = {a: .5 for a in AN.ARMS}
    doc, recs = fake_main(rates, repeats=1)
    m, f = write_study(tmp_path, doc, recs, replay=False)
    with pytest.raises(SystemExit):
        AN.main(["main", "--manifest", m, "--records", f])
    doc, recs = fake_main(rates, repeats=1)
    recs.append(json.loads(json.dumps(recs[0])))
    recs[-1]["metrics"]["won"] = not recs[-1]["metrics"]["won"]
    m, f = write_study(tmp_path, doc, recs)
    with pytest.raises(SystemExit):
        AN.main(["main", "--manifest", m, "--records", f])
    doc, recs = fake_main(rates, repeats=1)
    doc["fake"] = True
    m, f = write_study(tmp_path, doc, recs)
    with pytest.raises(SystemExit):
        AN.main(["main", "--manifest", m, "--records", f])


def test_interval_is_the_wider_one():
    # all games of one family move together: the clustered interval must be the wider one
    diffs = {f"valid_unseen/fam{i % 3}-1/t{i}": (1.0 if i % 3 == 0 else 0.0) for i in range(30)}
    c = AN.interval(diffs, 0.95)
    assert c["half_width_families"] > c["half_width_games"]
    assert c["high"] - c["mean"] == pytest.approx(c["half_width_families"])


def test_failure_causes_come_from_what_the_game_answered():
    rec = {"actions": ["go to desk 1", "take mug 1 from desk 1", "go to fridge 1"],
           "metrics": {"won": False, "won_step": None}}
    obs = ["You arrive at desk 1. On the desk 1, you see a mug 1.", "You pick up the mug 1 from the desk 1.",
           "You arrive at fridge 1. The fridge 1 is closed."]
    cool = "pick_cool_then_place_in_recep"
    assert AN.failure(rec, obs, "mug", cool, 20) == "took it, no step of the task type"
    assert AN.failure(rec, obs + ["You cool the mug 1 using the fridge 1."], "mug", cool, 20) \
        == "took it, did the step, did not finish"
    # the take was refused by the game: it does not count as taking the object
    assert AN.failure(rec, obs[:1] + ["Nothing happens."] + obs[2:], "mug", cool, 20) == "never took the object"
    assert AN.failure(rec, obs, "mug", cool, 1) == "never took the object"
    assert AN.first_goto_right({"actions": ["look", "go to countertop 2"]}, ["...", "You arrive at countertop 2."],
                               {"countertop"}) == 1
    assert AN.first_goto_right({"actions": ["go to countertop 2", "go to desk 1"]},
                               ["Nothing happens.", "You arrive at desk 1."], {"countertop"}) == 0


def test_stale_misleading_class():
    rec = {"metrics": {"place_stale_places": [[{"P": "countertop 2", "shown_as": "drawer 3"}]]}}
    assert AN.stale_misleading(rec, {"countertop"}) == 1
    assert AN.stale_misleading(rec, {"drawer"}) == 0
    assert AN.stale_misleading(rec, {"countertop", "drawer"}) == 0


# --- pilot ---------------------------------------------------------------------------------------------------------
def pilot_study(none_steps, full_steps, cost=0.01):
    """none_steps / full_steps: {game index: win step}; other games and arms are not won."""
    doc = P.make_manifest("pilot", "gpt-6-luna", 0.7, None, 2048, 1, 20, True, False)
    doc = {k: v for k, v in doc.items() if k != "sha256"}
    idx = {t: i for i, t in enumerate(P.pilot_tasks())}
    recs = []
    for j in doc["jobs"]:
        i = idx[j["task"]]
        ws = {"none": none_steps, "full": full_steps}.get(j["arm"], {}).get(i)
        recs.append({"unit": j["unit"], "arm": j["arm"], "repeat": 1, "actions": [],
                     "metrics": {"won": ws is not None, "won_step": ws, "invalid_actions": 0, "steps": 10,
                                 "cost_usd": cost, "usage": {"input": 1000}}})
    return doc, recs


def run_pilot(tmp_path, doc, recs, capsys, spent=0.0, **kw):
    m, f = write_study(tmp_path, doc, recs, **kw)
    led = tmp_path / "ledger.jsonl"
    led.write_text(json.dumps({"kind": "settle", "id": "x", "usd": spent}) + "\n")
    code = AN.main(["pilot", "--manifest", m, "--records", f, "--ledger", str(led)])
    return code, json.loads(capsys.readouterr().out)


def at(n, step):
    return {i: step for i in range(n)}


@pytest.mark.parametrize("none_w,full_w,primary", [
    (at(6, 5), at(12, 5), 20),                       # 30% / 60%: passes within 20 steps
    (at(1, 5), at(12, 5), None),                     # floor within 20 and within 50: fails
    (at(6, 30), at(12, 30), None),                   # nothing within 20 (no gap either), so no switch to 50
    (at(6, 5), at(18, 5), None),                     # full 90%: ceiling
    (at(6, 5), at(7, 5), None),                      # gap of one game
    ({**at(2, 5), 2: 30, 3: 30, 4: 30, 5: 30}, {**at(4, 5), **{i: 30 for i in range(4, 12)}}, 50),
])
def test_pilot_rule(tmp_path, capsys, none_w, full_w, primary):
    code, out = run_pilot(tmp_path, *pilot_study(none_w, full_w), capsys)
    assert out["primary_steps"] == primary
    assert (code == 0) == (primary is not None)


def test_pilot_needs_the_replay_and_every_job(tmp_path, capsys):
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, replay=False)
    assert code == 1 and not out["format_ok"]
    doc, recs = pilot_study(at(6, 5), at(12, 5))
    code, out = run_pilot(tmp_path, doc, recs[:-1], capsys)
    assert code == 1 and out["missing"] == 1


def test_pilot_repeats_follow_the_money(tmp_path, capsys):
    # 6 arms x 0.01 USD x 134 games x 1.2 = 9.648 USD a repeat
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, spent=2.0)
    assert out["cost_per_repeat_with_safety"] == pytest.approx(9.648)
    assert out["repeats"] == 3                       # 3 x 9.648 = 28.9 <= 38 - 2 - 1
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, spent=20.0)
    assert out["repeats"] == 1
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, spent=30.0)
    assert out["repeats"] == 0 and code == 1
