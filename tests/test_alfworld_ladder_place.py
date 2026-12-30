"""CPU tests of the place-or-procedure test (tools/alfworld_ladder/rule_v2/src/place_agent.py and place_analysis.py):
no model, no API, no game engine. Token counts are faked with a word count; the bank, the 134 games and their
walkthrough pairs are the published files."""
import collections
import hashlib
import importlib.util
import os
import json
import time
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


@pytest.fixture()
def games(monkeypatch, tmp_path):
    monkeypatch.setattr(P, "game_files_sha", lambda root, tasks: "games")
    yield str(tmp_path / "ledger.jsonl")


def test_only_the_allowed_players_and_settings(games):
    assert set(P.PRICES) == set(P.ALLOWED_PLAYERS)
    assert all(pi <= 0.25 for pi, _c, _o in P.PRICES.values())
    for args in (("gpt-6.3-astra", 0.7, None, 2048), ("gpt-6-luna", 0.7, None, 4096), ("gpt-6-luna", 1.0, None, 2048),
                 ("gpt-6-luna", None, None, 2048), ("gpt-6-luna", None, "high", 2048), ("gpt-6-luna", 0.7, "low", 2048)):
        with pytest.raises(ValueError):
            P.make_manifest("pilot", *args, 1, 20, True, False, games, "root")
    P.make_manifest("pilot", "gpt-6-luna", None, "low", 2048, 1, 20, True, False, games, "root")
    P.make_manifest("pilot", "gpt-4o-mini", 0.7, None, 2048, 1, 20, True, False, games, "root")


# --- money ---------------------------------------------------------------------------------------------------------
@pytest.fixture()
def ledger(tmp_path):
    P.LEDGER.update(path=str(tmp_path / "ledger.jsonl"), offset=0, reserved={}, settled=0.0, stop_file=None)
    P.RUN.update(fake=False, answers_file=None)
    P.USAGE.clear()
    yield tmp_path / "ledger.jsonl"
    P.LEDGER.update(path=None, offset=0, reserved={}, settled=0.0, stop_file=None)


def body(max_tokens=64):
    return {"model": "gpt-6-luna", "messages": [{"role": "user", "content": "x" * 2000}],
            "max_completion_tokens": max_tokens}


BOUND100 = P.cost("gpt-6-luna", 2000 + 64, 0, 100)          # 2000 one-byte characters, 64 overhead, 100 out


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
    assert P.spent() == pytest.approx(BOUND100 + P.cost("gpt-6-luna", 1000, 0, 0))
    assert len(P.LEDGER["reserved"]) == 1            # the timed-out attempt stays counted
    assert P.USAGE["ledger_usd"] == pytest.approx(P.spent())      # the episode carries it in its cost


def test_an_answer_without_counters_is_charged_its_upper_bound(monkeypatch, ledger):
    monkeypatch.setattr(P, "post", lambda b, t: {"choices": answer(0)["choices"]})
    P.call_openai(body(max_tokens=100))
    assert P.spent() == pytest.approx(BOUND100)
    assert P.USAGE["ledger_usd"] == pytest.approx(BOUND100) and P.USAGE["unmetered"] == 1


def test_a_5xx_keeps_its_reservation(monkeypatch, ledger):
    import io
    import urllib.error
    monkeypatch.setattr(P.time, "sleep", lambda s: None)
    state = {"n": 0}

    def post(b, timeout):
        state["n"] += 1
        if state["n"] == 1:
            raise urllib.error.HTTPError(P.API, 502, "bad gateway", {}, io.BytesIO(b"{}"))
        return answer(0)
    monkeypatch.setattr(P, "post", post)
    P.call_openai(body(max_tokens=100))
    assert P.spent() == pytest.approx(BOUND100)


def test_the_bound_covers_every_byte_of_the_prompt():
    text = "zażółć gęślą jaźń " * 100                    # many bytes per character
    assert P.bound_of("gpt-6-luna", text, 0) >= P.cost("gpt-6-luna", len(text.encode()), 0, 0)


def test_a_broken_ledger_line_stops_paid_calls(ledger):
    ledger.write_text('{"kind": "settle", "id": "a", "usd": 1.0}\n{"kind": "sett\n{"kind": "settle", "id": "b", "usd": 1}\n')
    with pytest.raises(P.Stop):
        P.spent()


def test_a_line_seen_before_its_bytes_is_read_again_not_skipped(ledger):
    """2026-12-21 in WSL on the Windows drive: a reader saw an append before its bytes and the run stopped."""
    import threading
    good = '{"kind": "settle", "id": "a", "usd": 1.0}\n{"kind": "settle", "id": "b", "usd": 2.0}\n'
    ledger.write_bytes(good.split("\n")[0].encode() + b"\n" + b"\0" * 40 + b"\n")

    def bytes_arrive():                                   # in place: write_bytes would empty the file first, and a read just then sees no lines
        with open(ledger, "r+b") as f:
            f.seek(good.index("\n") + 1)
            f.write(good.encode()[good.index("\n") + 1:])
    threading.Timer(0.3, bytes_arrive).start()
    assert P.spent() == pytest.approx(3.0)            # both lines counted once the bytes are there
    assert P.LEDGER["offset"] == len(good.encode())


def test_settle_lines_are_written_under_the_append_lock(monkeypatch, ledger):
    seen = []
    real = P._write_line
    monkeypatch.setattr(P, "_write_line", lambda line: (seen.append(os.path.exists(str(ledger) + ".append.lock")),
                                                        real(line)))
    P.settle("x", 0.5)
    assert seen == [True] and P.spent() == pytest.approx(0.5)


def test_two_threads_of_one_process_read_the_ledger_without_losing_their_place(monkeypatch, ledger):
    """2026-12-21, main run: the pool's feeding thread (stop_now) and the main thread (the progress line) read at once
    and moved the shared offset into the middle of a line; the run stopped twice. Reads are slowed down here so that
    the two threads always overlap."""
    import builtins
    import threading
    real_open = builtins.open

    class Slow:
        def __init__(self, f):
            self.f = f
        def __enter__(self):
            return self
        def __exit__(self, *e):
            self.f.close()
        def seek(self, n):
            self.f.seek(n)
        def read(self):
            data = self.f.read()
            time.sleep(0.2)
            return data

    monkeypatch.setattr(P, "open", lambda path, mode="r", *a, **k: Slow(real_open(path, mode, *a, **k))
                        if path == str(ledger) and mode == "rb" else real_open(path, mode, *a, **k), raising=False)
    for i in range(10):
        P._append({"kind": "settle", "id": str(i), "usd": 1.0})
    errors = []

    def read():
        try:
            P.spent()
        except P.Stop as e:
            errors.append(e)

    ts = [threading.Thread(target=read) for _ in range(2)]
    [t.start() for t in ts]
    [t.join() for t in ts]
    for i in range(10, 13):
        P._append({"kind": "settle", "id": str(i), "usd": 1.0})
    read()
    assert not errors and P.spent() == pytest.approx(13.0)


def _reserve_in_process(path, start, n, out):
    P.LEDGER.update(path=path, offset=0, reserved={}, settled=0.0, stop_file=None)
    start.wait()
    got = 0
    for _ in range(n):
        try:
            P.reserve("gpt-6-luna", "x" * 10_000_000, 0)   # about 1.0 USD a reservation
            got += 1
        except P.Stop:
            break
    out.put(got)


def test_four_processes_never_pass_the_hard_line_together(tmp_path):
    import multiprocessing as mp
    path = str(tmp_path / "ledger.jsonl")
    pathlib.Path(path).write_text(json.dumps({"kind": "settle", "id": "old", "usd": 33.0}) + "\n")
    ctx = mp.get_context("spawn")
    start, out = ctx.Event(), ctx.Queue()
    procs = [ctx.Process(target=_reserve_in_process, args=(path, start, 5, out)) for _ in range(4)]
    for x in procs:
        x.start()
    start.set()
    for x in procs:
        x.join(120)
    total = sum(out.get(timeout=5) for _ in procs)
    P.LEDGER.update(path=path, offset=0, reserved={}, settled=0.0, stop_file=None)
    assert P.spent() <= P.HARD_USD
    assert P.spent() == pytest.approx(33.0 + total * P.bound_of("gpt-6-luna", "x" * 10_000_000, 0))
    assert total == 5                                # 33 + 5 x 1.0 = 38: the sixth would start at the stop line
    P.LEDGER.update(path=None, offset=0, reserved={}, settled=0.0, stop_file=None)


def test_a_failed_episode_keeps_its_answers_and_is_marked_stopped(monkeypatch, ledger, tmp_path):
    ans = tmp_path / "answers"
    ans.mkdir()
    P.RUN.update(answers_dir=str(ans), keep_prompts=True)
    P.LEDGER.update(stop_file=None)
    P.MANIFEST.clear()
    P.MANIFEST.update(sha256="m")

    def ep(job):
        P.ANSWERS.append({"text": "<action>look</action>", "prompt": "p"})
        return {"unit": job["unit"], "arm": job["arm"], "seed": 0, "error": "Stop('spend 38.0000 USD at the stop line')"}
    monkeypatch.setattr(P, "_EPISODE", ep)
    rec = P.episode({"unit": "pp1~a/b/c", "arm": "full", "seed": 0, "repeat": 1})
    assert rec["stopped"] is True and rec["manifest_sha256"] == "m" and "cost_usd" in rec
    files = list(ans.iterdir())
    lines = [json.loads(x) for x in files[0].read_text().splitlines()]
    assert len(files) == 1 and lines[0]["head"]["unit"] == "pp1~a/b/c" and lines[-1] == {"end": True, "ok": False}
    P.RUN.update(answers_dir=None, keep_prompts=False)


def test_answers_are_on_disk_before_the_episode_returns(monkeypatch, ledger, tmp_path):
    f = tmp_path / "a.jsonl"
    P.RUN.update(answers_file=str(f), keep_prompts=False)
    P.PLAYER.update(model="gpt-6-luna", temperature=None, reasoning_effort="low", max_tokens=2048)
    monkeypatch.setattr(P, "post", lambda b, t: answer(10))
    P.chat("p", 1)
    P.chat("p", 2)
    assert len(f.read_text().splitlines()) == 2      # a killed worker keeps what was paid for
    P.RUN.update(answers_file=None)


# --- manifest ------------------------------------------------------------------------------------------------------
def test_pilot_manifest_holds_the_80_pilot_jobs_and_detects_a_change(tmp_path, games):
    doc = P.make_manifest("pilot", "gpt-6-luna", None, "low", 2048, 1, 20, True, False, games, "root")
    assert len(doc["jobs"]) == 80 and doc["sha256"] == P.manifest_sha(doc)
    assert doc["ledger"] == os.path.abspath(games) and doc["format_reminder"] is True
    assert doc["placebo_sha256"] and doc["analysis_sha256"]
    f = tmp_path / "m.json"
    doc["primary_steps"] = 50
    f.write_text(json.dumps(doc))
    with pytest.raises(ValueError):
        P.load_manifest(str(f))
    with pytest.raises(ValueError):
        P.make_manifest("pilot", "gpt-6-luna", float("nan"), None, 2048, 1, 20, True, False, games, "root")
    with pytest.raises(ValueError):
        P.make_manifest("pilot", "gpt-6-luna", None, "low", 2048, 2, 20, True, False, games, "root")


def decision(model, passes, ledger, primary=20, repeats=2, temperature=None, effort="low"):
    d = {"player": {"model": model, "temperature": temperature, "reasoning_effort": effort, "max_tokens": 2048},
         "passes": passes, "primary_steps": primary if passes else None, "repeats": repeats if passes else 0,
         "ledger": os.path.abspath(ledger)}
    d["sha256"] = hashlib.sha256(json.dumps(d, sort_keys=True).encode()).hexdigest()
    return d


def test_the_main_manifest_comes_only_from_a_passing_pilot(games):
    pathlib.Path(games).write_text("")
    ok = decision("gpt-6-luna", True, games, primary=50, repeats=2)
    doc = P.make_manifest("unseen", "gpt-6.3-astra", 1.5, "high", 4096, 3, 20, False, False, games, "root", [ok])
    # the command-line player, limit and repeats are ignored: the decision sets them
    assert doc["player"]["model"] == "gpt-6-luna" and doc["primary_steps"] == 50 and doc["repeats"] == 2
    assert len(doc["jobs"]) == 2 * 134 * 6 and doc["pilot_decisions_sha256"] == [ok["sha256"]]
    with pytest.raises(ValueError):                  # no decision at all
        P.make_manifest("unseen", "gpt-6-luna", None, "low", 2048, 1, 20, False, False, games, "root", [])
    with pytest.raises(ValueError):                  # a failing pilot
        P.make_manifest("unseen", "gpt-6-luna", None, "low", 2048, 1, 20, False, False, games, "root",
                        [decision("gpt-6-luna", False, games)])
    mini = decision("gpt-4o-mini", True, games, temperature=0.7, effort=None)
    with pytest.raises(ValueError):                  # the second candidate without a failed first one
        P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, games, "root", [mini])
    P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, games, "root",
                    [decision("gpt-6-luna", False, games), mini])
    with pytest.raises(ValueError):                  # a decision made on another ledger
        P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, games, "root",
                        [decision("gpt-6-luna", True, games + ".other")])
    pathlib.Path(games).unlink()
    with pytest.raises(ValueError):                  # the pilot's ledger is gone
        P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok])


def test_a_broken_last_record_is_set_aside_and_a_broken_middle_one_stops(tmp_path):
    f = tmp_path / "r.jsonl"
    f.write_text('{"a": 1}\n{"a": 2}\n{"a": 3, "b"')
    assert P.read_records_for_run(str(f)) == [{"a": 1}, {"a": 2}]
    assert f.read_text() == '{"a": 1}\n{"a": 2}\n' and (tmp_path / "r.jsonl.broken").exists()
    f.write_text('{"a": 1}\n{"a": \n{"a": 3}\n')
    with pytest.raises(SystemExit):
        P.read_records_for_run(str(f))


def test_replay_evidence_tail_matches_rule_agent():
    acts = ["go to desk 1", "take mug 1 from desk 1"]
    obs = ["You arrive at desk 1. On the desk 1, you see a mug 1, and a pen 2, and a lot of other things too.",
           "You pick up the mug 1 from the desk 1."]
    hist = [("start", acts[0]), (obs[0], acts[1])]
    cur = obs[1]
    expected = " ; ".join(f"{a} -> {' '.join(o.split())[:60]}" for o, a in
                          list(zip([h[0] for h in hist[1:]] + [cur], [h[1] for h in hist]))[-4:])
    assert P.evidence_tail(acts, obs) == expected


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
    d = P.instrument_digests()
    return {"program": P.PROGRAM, "games": "unseen", "fake": False, "keep_prompts": False,
            "player": {"model": "gpt-6-luna"}, "primary_steps": 20, "max_steps": 50, "repeats": repeats, "jobs": jobs,
            "games_sha256": d["games_sha256"], "table_sha256": d["table_sha256"], "analysis_sha256": d["analysis_sha256"]}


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
    doc, recs = fake_main(rates, repeats=1)
    doc["table_sha256"] = "0" * 64                   # the walkthrough table changed after the manifest
    m, f = write_study(tmp_path, doc, recs)
    with pytest.raises(SystemExit):
        AN.main(["main", "--manifest", m, "--records", f])
    doc, recs = fake_main(rates, repeats=1)
    doc["jobs"] = doc["jobs"][:-1]                   # a repeat that is not 134 x 6
    m, f = write_study(tmp_path, doc, [r for r in recs if (r["unit"], r["arm"]) in {(j["unit"], j["arm"]) for j in doc["jobs"]}])
    with pytest.raises(SystemExit):
        AN.main(["main", "--manifest", m, "--records", f])


def test_no_shares_when_the_gate_fails(tmp_path, capsys):
    rates = {"none": .8, "placebo": .3, "full": .8, "masked": .32, "stale": .2, "places_only": .78}
    rep = run_main(tmp_path, *fake_main(rates), capsys)
    assert rep["reading"] == "no gain to split" and isinstance(rep["secondary"]["shares"], str)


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
    # cooling another object does not count, nor cooling before the pick-up
    assert AN.failure(rec, obs + ["You cool the apple 1 using the fridge 1."], "mug", cool, 20) \
        == "took it, no step of the task type"
    assert AN.failure(rec, ["You cool the mug 2 using the fridge 1.", "You pick up the mug 1 from the desk 1."],
                      "mug", cool, 20) == "took it, no step of the task type"
    two = "pick_two_obj_and_place"
    assert AN.failure(rec, obs, "mug", two, 20) == "took only one of the two objects"
    assert AN.failure(rec, obs + ["You pick up the mug 2 from the shelf 1."], "mug", two, 20) \
        == "took it, did the step, did not finish"
    look = "look_at_obj_in_light"
    assert AN.failure(rec, ["You turn on the desklamp 1."] + obs, "mug", look, 20) == "took it, no step of the task type"
    assert AN.failure(rec, obs + ["You turn on the desklamp 1."], "mug", look, 20) == "took it, did the step, did not finish"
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
    doc = P.make_manifest("pilot", "gpt-6-luna", None, "low", 2048, 1, 20, True, False, "ledger.jsonl", "root")
    doc = {k: v for k, v in doc.items() if k not in ("sha256", "ledger")}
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
def test_pilot_rule(tmp_path, capsys, games, none_w, full_w, primary):
    code, out = run_pilot(tmp_path, *pilot_study(none_w, full_w), capsys)
    assert out["primary_steps"] == primary
    assert (code == 0) == (primary is not None)


def test_pilot_needs_the_replay_and_every_job(tmp_path, capsys, games):
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, replay=False)
    assert code == 1 and not out["format_ok"]
    doc, recs = pilot_study(at(6, 5), at(12, 5))
    code, out = run_pilot(tmp_path, doc, recs[:-1], capsys)
    assert code == 1 and out["missing"] == 1


def test_pilot_repeats_follow_the_money(tmp_path, capsys, games):
    # 6 arms x 0.01 USD x 134 games x 1.2 = 9.648 USD a repeat
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, spent=2.0)
    assert out["cost_per_repeat_with_safety"] == pytest.approx(9.648)
    assert out["repeats"] == 3                       # 3 x 9.648 = 28.9 <= 38 - 2 - 1
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, spent=20.0)
    assert out["repeats"] == 1
    code, out = run_pilot(tmp_path, *pilot_study(at(6, 5), at(12, 5)), capsys, spent=30.0)
    assert out["repeats"] == 0 and code == 1


def test_pilot_decision_is_written_once_and_makes_the_main_manifest(tmp_path, capsys, games):
    doc, recs = pilot_study(at(6, 5), at(12, 5))
    m, f = write_study(tmp_path, doc, recs)
    led = tmp_path / "ledger.jsonl"
    led.write_text(json.dumps({"kind": "settle", "id": "x", "usd": 1.0}) + "\n")
    out = tmp_path / "decision.json"
    assert AN.main(["pilot", "--manifest", m, "--records", f, "--ledger", str(led), "--out", str(out)]) == 0
    capsys.readouterr()
    d = P.load_decision(str(out))
    assert d["passes"] and d["primary_steps"] == 20 and d["repeats"] == 3 and d["records_sha256"]
    with pytest.raises(SystemExit):                  # never twice
        AN.main(["pilot", "--manifest", m, "--records", f, "--ledger", str(led), "--out", str(out)])
    main = P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, str(led), "root", [d])
    assert main["player"] == doc["player"] and main["repeats"] == 3
    x = json.loads(out.read_text())
    x["repeats"] = 3 if x["repeats"] != 3 else 2
    out.write_text(json.dumps(x))
    with pytest.raises(ValueError):                  # a changed decision is refused
        P.load_decision(str(out))


def test_records_are_carried_only_between_manifests_that_differ_in_the_runner():
    old = {"jobs": [1], "player": {"model": "gpt-6-luna"}, "runner_sha256": "a", "made_utc": "x", "sha256": "OLD"}
    new = dict(old, runner_sha256="b", made_utc="y", sha256="NEW")
    rec = {"unit": "u", "arm": "full", "manifest_sha256": "OLD", "metrics": {"runner_sha256": "edited later"}}
    err = dict(rec, arm="none", error="boom")
    out = P.carry_records(old, [rec, err], new)
    assert out == [dict(rec, manifest_sha256="NEW", carried={"manifest_sha256": "OLD", "runner_sha256": "a"})]
    with pytest.raises(ValueError):                  # another player is not a bookkeeping fix
        P.carry_records(old, [rec], dict(new, player={"model": "gpt-4o-mini"}))
    with pytest.raises(ValueError):                  # a record of a third manifest
        P.carry_records(old, [dict(rec, manifest_sha256="X")], new)
    with pytest.raises(ValueError):
        P.carry_records(old, [rec, rec], new)
    third = dict(new, runner_sha256="c", sha256="THIRD")           # carried twice: where it was played stays
    again = P.carry_records(new, out, third)
    assert again[0]["manifest_sha256"] == "THIRD"
    assert again[0]["carried"] == {"manifest_sha256": "OLD", "runner_sha256": "a"}


# --- the extra question: an empty skeleton -------------------------------------------------------------------------
ENTRY = {"initial_observation": "-= Welcome to TextWorld, ALFRED! =-\n\nYou are in the middle of a room. Looking quickly "
                                "around you, you see a desk 1, and a shelf 2.\n\nYour task is to: put a mug in desk.",
         "steps": [{"action": "go to shelf 2", "observation": "You arrive at shelf 2. On the shelf 2, you see a mug 1."},
                   {"action": "take mug 1 from shelf 2", "observation": "You pick up the mug 1 from the shelf 2."}]}


def test_the_skeleton_is_the_full_item_with_every_field_emptied(monkeypatch):
    monkeypatch.setattr(P, "count_tokens", words)                         # no real tokenizer in the tests
    sk = P.skeleton_text(ENTRY)
    left = set(re.findall(r"[A-Za-z]+", sk))
    assert left == {"Task", "Observation", "Action", "Final", "observation"}
    assert re.findall(r"\d+", sk) == ["1", "1", "2", "2"]               # the step numbers only
    assert P.count_tokens(sk) >= P.count_tokens(P.A.render(ENTRY))         # each field keeps its size
    monkeypatch.setattr(P, "blank", lambda text: text)
    assert P.skeleton_text(ENTRY) == P.A.render(ENTRY)                     # and nothing else changes


def test_the_skeleton_jobs_pair_with_the_main_run(games):
    pathlib.Path(games).write_text("")
    ok = decision("gpt-6-luna", True, games, primary=20, repeats=3)
    main = P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok])
    with pytest.raises(ValueError):                                       # only with the main run's manifest
        P.make_manifest("skeleton", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok])
    sk = P.make_manifest("skeleton", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok], main)
    assert sk["main_manifest_sha256"] == main["sha256"]
    for k in ("rule_agent_sha256", "placebo_sha256", "bank_sha256"):    # another game loop, filler or bank
        with pytest.raises(ValueError):
            P.make_manifest("skeleton", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok],
                            dict(main, **{k: "edited"}))
    other = decision("gpt-6-luna", True, games, primary=50, repeats=3)
    with pytest.raises(ValueError):                                       # another pilot decision than the main run's
        P.make_manifest("skeleton", "x", None, None, 2048, 1, 20, False, False, games, "root", [other], main)
    assert len(sk["jobs"]) == 3 * 134 and {j["arm"] for j in sk["jobs"]} == {"skeleton"}
    assert {j["unit"] for j in sk["jobs"]} == {j["unit"] for j in main["jobs"]}
    assert sk["player"] == main["player"] and sk["repeats"] == 3 and sk["games"] == "skeleton"
    with pytest.raises(ValueError):                                       # only from the pilot decision
        P.make_manifest("skeleton", "gpt-6-luna", None, "low", 2048, 3, 20, False, False, games, "root", [], main)


def test_the_skeleton_run_waits_for_a_complete_main_run(tmp_path, games):
    pathlib.Path(games).write_text("")
    ok = decision("gpt-6-luna", True, games, primary=20, repeats=1)
    main = P.make_manifest("unseen", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok])
    sk = P.make_manifest("skeleton", "x", None, None, 2048, 1, 20, False, False, games, "root", [ok], main)
    mm, mr = tmp_path / "m.json", tmp_path / "m.jsonl"
    mm.write_text(json.dumps(main))
    recs = [{"unit": j["unit"], "arm": j["arm"], "manifest_sha256": main["sha256"]} for j in main["jobs"]]
    mr.write_text("".join(json.dumps(r) + "\n" for r in recs[:-1]) + json.dumps(dict(recs[-1], error="x")) + "\n")
    assert P.main_jobs_open(sk, str(mm), str(mr)) == "1 main jobs without a record"
    assert P.main_jobs_open(sk, None, str(mr))
    mr.write_text("".join(json.dumps(r) + "\n" for r in recs))
    assert P.main_jobs_open(sk, str(mm), str(mr)) is None
    assert P.main_jobs_open(dict(sk, main_manifest_sha256="other"), str(mm), str(mr)) == "another main manifest"


def test_every_skeleton_block_of_the_134_games_keeps_only_labels(lab, monkeypatch):
    for g in P.unseen_games():
        sk, sources, m = P.block(g["task"], g["goal"], "skeleton")
        assert sources == [] and m["content_tokens"] == 0
        assert set(re.findall(r"[A-Za-z]+", sk)) <= {"Retrieved", "Item", "Task", "Observation", "Action", "Final",
                                                    "observation"}
    monkeypatch.setattr(P, "blank", lambda text: text)
    for g in P.unseen_games():
        assert P.block(g["task"], g["goal"], "skeleton")[0] == P.block(g["task"], g["goal"], "full")[0]


def test_the_skeleton_reading_is_fixed_before_the_results():
    def c(low, high):
        return {"low": low, "high": high}
    assert AN.skeleton_reading(c(0.05, 0.2), c(0.01, 0.15), c(0.02, 0.2)).startswith("form alone helps")
    assert AN.skeleton_reading(c(-0.08, 0.07), c(-0.09, 0.06), c(0.1, 0.3)) == \
        "no sign that form alone helps (both upper ends under 10 points); content adds to the form"
    assert AN.skeleton_reading(c(-0.05, 0.12), c(-0.09, 0.06), c(-0.1, 0.1)) == "open; content beyond the form not shown"
    # review I1: above filler only (filler hurts) or above the empty prompt only is not "form alone helps"
    assert AN.skeleton_reading(c(-0.04, 0.04), c(0.02, 0.15), c(0.1, 0.3)).startswith(
        "the skeleton beats filler but not the empty prompt")
    assert AN.skeleton_reading(c(0.005, 0.095), c(-0.02, 0.08), c(0.1, 0.3)).startswith(
        "the skeleton beats the empty prompt but not filler")


def test_the_skeleton_analysis_pairs_the_two_runs(tmp_path, capsys):
    rates = {"none": .3, "placebo": .3, "full": .8, "masked": .5, "stale": .4, "places_only": .5}
    main, mrecs = fake_main(rates)
    mdir, sdir = tmp_path / "main", tmp_path / "sk"
    mdir.mkdir(), sdir.mkdir()
    mm, mf = write_study(mdir, main, mrecs)
    rng = random.Random(5)
    sk = dict(main, games="skeleton", jobs=P.skeleton_jobs([g["task"] for g in P.unseen_games()], 3),
              main_manifest_sha256=main["sha256"])
    srecs = []
    for j in sk["jobs"]:
        won = rng.random() < .3
        srecs.append({"unit": j["unit"], "arm": "skeleton", "repeat": j["repeat"], "actions": ["go to desk 1"],
                      "metrics": {"won": won, "won_step": 5 if won else None, "invalid_actions": 0, "steps": 5,
                                  "cost_usd": 0.01, "place_stale_places": None},
                      "_obs": ["You arrive at desk 1. On the desk 1, you see nothing."]})
    sm, sf = write_study(sdir, sk, srecs)
    AN.main(["skeleton", "--main-manifest", mm, "--main-records", mf, "--manifest", sm, "--records", sf])
    rep = json.loads(capsys.readouterr().out)
    assert rep["repeats"] == [1, 2, 3] and rep["primary"]["steps"] == 20 and rep["status"] == "final"
    assert rep["primary"]["reading"].endswith("content adds to the form")
    assert not rep["primary"]["reading"].startswith("INTERIM")
    assert rep["primary"]["contrasts"]["full_minus_skeleton"]["sign"] == "above 0"
    assert sum(rep["primary"]["wins"].values()) > 0
    # a skeleton repeat missing a game: the reading uses repeats 1 and 2 and says it is interim
    srecs2 = [dict(r) for r in srecs if not (r["repeat"] == 3 and r["unit"] == sk["jobs"][-1]["unit"])]
    sm3, sf3 = write_study(sdir, dict(sk), srecs2)
    AN.main(["skeleton", "--main-manifest", mm, "--main-records", mf, "--manifest", sm3, "--records", sf3])
    rep = json.loads(capsys.readouterr().out)
    assert rep["repeats"] == [1, 2] and rep["incomplete_repeats"]["skeleton"] == [3]
    assert rep["primary"]["reading"].startswith("INTERIM: ")
    for k, v in (("player", {"model": "gpt-4o-mini"}), ("rule_agent_sha256", "edited"),
                 ("main_manifest_sha256", "another")):
        sm2, sf2 = write_study(sdir, dict(sk, **{k: v}), [dict(r) for r in srecs])
        with pytest.raises(SystemExit):                                   # not the same study
            AN.main(["skeleton", "--main-manifest", mm, "--main-records", mf, "--manifest", sm2, "--records", sf2])


# --- no stop for one game ------------------------------------------------------------------------------------------
def test_a_long_outage_does_not_end_the_game(monkeypatch, ledger):
    import urllib.error
    waits = []
    monkeypatch.setattr(P.time, "sleep", waits.append)
    state = {"n": 0}

    def post(b, timeout):
        state["n"] += 1
        assert timeout == P.REQUEST_TIMEOUT_S
        if state["n"] < P.TRANSIENT_ATTEMPTS:          # every attempt but the last fails in a passing way
            if state["n"] % 2:
                raise TimeoutError("read timed out")
            raise urllib.error.HTTPError(P.API, 503, "down", {}, __import__("io").BytesIO(b"{}"))
        return answer(1000)
    monkeypatch.setattr(P, "post", post)
    P.call_openai(body(max_tokens=100))
    assert state["n"] == P.TRANSIENT_ATTEMPTS and sum(waits) > 30 * 60     # about 40 minutes of patience
    assert max(waits) < 62


def test_past_the_patience_the_game_ends_as_its_own_error(monkeypatch, ledger):
    monkeypatch.setattr(P.time, "sleep", lambda s: None)
    monkeypatch.setattr(P, "post", lambda b, timeout: (_ for _ in ()).throw(TimeoutError("read timed out")))
    with pytest.raises(P.A.ServerError):
        P.call_openai(body(max_tokens=100))


@pytest.mark.skipif(not hasattr(__import__("signal"), "SIGALRM"), reason="the game clock needs SIGALRM (Linux, WSL)")
def test_a_hanging_game_ends_alone_by_its_clock(monkeypatch):
    monkeypatch.setattr(P, "EPISODE_LIMIT_S", 1)
    monkeypatch.setattr(P, "_EPISODE", lambda job: time.sleep(5))
    t = time.time()
    with pytest.raises(P.EpisodeTimeout):
        P._watched({})
    assert time.time() - t < 3
    monkeypatch.setattr(P, "_EPISODE", lambda job: {"ok": 1})
    assert P._watched({}) == {"ok": 1}                                    # the clock is off again


@pytest.mark.skipif(not hasattr(__import__("signal"), "SIGALRM"), reason="the game clock needs SIGALRM (Linux, WSL)")
def test_the_game_clock_never_cuts_a_ledger_line(monkeypatch, ledger):
    monkeypatch.setattr(P, "EPISODE_LIMIT_S", 1)
    seen = []

    def game(job):
        with P._Lock(P.LEDGER["path"] + ".append.lock"):
            time.sleep(1.5)                              # the clock rings here, inside the lock
            seen.append("line written")
        time.sleep(5)
    monkeypatch.setattr(P, "_EPISODE", game)
    with pytest.raises(P.EpisodeTimeout):
        P._watched({})
    assert seen == ["line written"] and P.CLOCK == {"held": 0, "rang": False}


def test_the_running_notes_name_each_worker_s_game(tmp_path):
    (tmp_path / "123").write_text(json.dumps({"unit": "u1", "arm": "full", "t": 5.0}))
    (tmp_path / "124.tmp").write_text("{half")                           # a note being replaced is skipped
    (tmp_path / "125").write_text("{half")
    assert P._read_running(str(tmp_path)) == {("u1", "full"): (123, 5.0)}
