"""The failure-note test: its games, the three forms of the note, the check before the run and the analysis (invented games
and an invented model). The engine is `wording_agent.py`, tested in test_alfworld_ladder_wording.py."""
import csv
import hashlib
import importlib.util
import json
import pathlib
import re
import sys
import types

import pytest

RULE_V2 = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder" / "rule_v2"
_before = sys.modules.get("confirm_relevance_agent")
_spec = importlib.util.spec_from_file_location("tfn_analysis", RULE_V2 / "src" / "failure_note_analysis.py")
X = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(X)
if _before is not None:
    sys.modules["confirm_relevance_agent"] = _before
N, S, W = X.N, X.S, X.W
PLAN = " ".join((RULE_V2 / "FAILURE_NOTE_PLAN.md").read_text(encoding="utf-8").split())
NINE = "Qwen/Qwen3.5-9B"
LAB = RULE_V2.parents[2] / "data" / "lab"
PUBLISHED = {"Qwen3-4B": LAB / "alfworld-confirm-285-qwen3-4b", "Qwen3.5-9B": LAB / "alfworld-confirm-285-qwen35-9b"}
CARD_LINE = "NVIDIA GeForce RTX 3090, 24576 MiB, 595.71.05"
CLEAN, COOL = (next(t for t in W.units() if k in t) for k in ("pick_clean", "pick_cool"))


@pytest.fixture(autouse=True)
def words_as_tokens(monkeypatch):
    monkeypatch.setattr(W.A, "count_tokens", lambda text: len(text.split()))
    monkeypatch.setattr(W, "_PLANNED", {})
    W.V._STATES.update({g["task"]: {"target": g["target"], "holding": g["holding"]} for g in W.C.games()})
    W.load_instrument()


def shown(task, arm):
    own = W.games()[task]["goal"]
    W._NOW.clear()
    W._NOW.update(task=task, own=own, shown=W.goal_in(own, "a"))
    return W.select(task, W._NOW["shown"], arm, 0, "v6")


# --- games and notes ----------------------------------------------------------------------------------------------------
def test_the_games_are_new_one_per_family_and_drawn_as_the_plan_says():
    tasks, data = W.units(), RULE_V2 / "data"
    assert len(tasks) == len({t.split("/")[1] for t in tasks}) == 179
    unused = {"train/" + x for x in (data / "confirm_unused.txt").read_text(encoding="utf-8").split()}
    assert set(tasks) <= unused
    assert not set(tasks) & {g["task"] for g in json.loads((data / "confirm_games.json").read_text(encoding="utf-8"))}
    assert not set(tasks) & (set(W.C.R_UNITS()) | {b["task"] for b in W.A.BANK})
    assert tasks == [v[0] for v in N.candidates().values()]            # nothing was refused, so the first of each family
    for t, g in W.games().items():
        kind, (_, verb, obj, dest) = t.split("/")[1].split("-"), W.parse_goal(g["goal"])
        assert verb in ("clean", "cool") and kind[0].startswith(f"pick_{verb}_")
        assert (obj, dest) == (kind[1].lower(), kind[3].lower())


def test_the_three_forms_differ_in_their_last_sentence_only():
    for n in N.notes():
        texts = [n["texts"][a] for a in N.NOTE_ARMS]
        heads, ends = zip(*(t.rsplit("Note: ", 1) for t in texts))
        assert len(set(heads)) == 1 and len(set(ends)) == 3
        assert heads[0] == f"An earlier game of yours, not solved.\nTask: put a {n['verb']} {n['object']} in {n['destination']}.\n"
        assert len({len(e.split()) for e in ends}) == 1
        device = {"clean": "sinkbasin", "cool": "fridge"}[n["verb"]]
        assert n["destination"] != device and all(e.count(f" in the {device} first") == 1 for e in ends)
        for e in ends:                                                 # all name the same object, place and step
            assert e.count(f"the {n['object']}") == 1 and e.count(f"the {n['destination']}") == 1 and n["verb"] in e
        assert [len(re.findall(rf"\b{n['verb']}\b", e)) for e in ends] == [0, 0, 1]          # disclosed in the plan
        assert "never" in ends[1] and "always" in ends[2] and not re.search("never|always", ends[0])
        assert f"put a {n['verb']} {n['object']} in {n['destination']}" in json.dumps(
            [g["goal"] for g in json.loads((RULE_V2 / "data" / "confirm_games.json").read_text(encoding="utf-8"))
             if g["task"] == n["source_game"]])
        assert set(n["evidence"]) == set(PUBLISHED)
        for model, folder in PUBLISHED.items():
            e = n["evidence"][model]
            assert set(e) == {"episodes_without_memory", "lost", f"put_down_before_any_{n['verb']}ing"} and set(e.values()) == {3}
            with open(folder / "per_episode.csv", encoding="utf-8", newline="") as f:
                rows = [r for r in csv.DictReader(f) if (r["task"], r["arm"]) == (n["source_game"], "none")]
            assert [(r["won"], r["put_down"]) for r in rows] == [("0", "1")] * 3   # published; the order of steps is not


def test_a_note_shares_neither_object_nor_place_with_the_game():
    used, near = set(), 0
    for t in W.units():
        n, me = N.note_for(t), W.V.parts(t)
        used.add(n["id"])
        assert n["object"] != me["object"] and n["destination"] != me["destination"] and n["source_game"] != t
        assert f"pick_{n['verb']}_" in t and N.note_for(t) is n
        near += n["destination"] in W.games()[t]["holding"]
    assert used == {n["id"] for n in N.notes()} and near == 5


# --- what the agent sees --------------------------------------------------------------------------------------------------
@pytest.mark.parametrize("task", [CLEAN, COOL])
def test_the_text_that_is_shown_is_the_planned_one_and_the_note_stands_once(task):
    seen = {a: shown(task, a) for a in N.ARMS}
    for a, sel in seen.items():
        sources, texts = W.planned_text(task, a)
        assert sel["sources"] == sources == [] and texts[W.sha(sel["suffix"])] == sel["suffix"]
        for b in N.NOTE_ARMS:
            assert sel["suffix"].count(N.note_for(task)["texts"][b]) == (a == b)
    assert "Procedure" in seen["type_rule"]["suffix"] and "Procedure" not in seen["note_advice"]["suffix"]
    filler = {seen[a]["suffix"].replace(N.note_for(task)["texts"][a], "#") for a in N.NOTE_ARMS}
    assert len(filler) == 1                                            # the filler before the three forms is the same
    with pytest.raises(ValueError):
        W.planned_text(task, "none")


def test_another_text_is_an_instrument_error(monkeypatch):
    other = next(t for t in W.units() if "pick_cool" in t)
    monkeypatch.setattr(N, "note_for", lambda t: N.notes()[-1 if t == CLEAN else 0])
    monkeypatch.setitem(W.select.__globals__, "planned_text", lambda t, a: ([], W._filled("another text")))
    for t in (CLEAN, other):
        with pytest.raises(W.InstrumentError):
            shown(t, "note_ban")


def test_jobs():
    jobs = W.jobs_for(W.units())
    W.check_jobs(jobs)
    assert len(jobs) == 179 * 5 * 3 == 2685 and len({(j["unit"], j["arm"]) for j in jobs}) == 2685
    for i in range(0, len(jobs), 5):
        assert len({j["unit"] for j in jobs[i:i + 5]}) == 1 and {j["arm"] for j in jobs[i:i + 5]} == set(N.ARMS)
    test = W.test_jobs()
    W.check_jobs(test)
    assert len(test) == 10 and not {j["unit"] for j in test} & {j["unit"] for j in jobs}
    for bad in (jobs[:-1], jobs[5:], [jobs[1], jobs[0], *jobs[2:]], []):
        with pytest.raises(ValueError):
            W.check_jobs(bad)


# --- the check before the run ---------------------------------------------------------------------------------------------
class Game:
    """Won when the object is put down; `honest`: only if it was treated before."""
    def __init__(self, task, fault=None):
        _, self.verb, self.obj, self.dest = W.parse_goal(W.games()[task]["goal"])
        self.goal, self.fault = W.games()[task]["goal"], fault

    def reset(self):
        self.done = False
        return (f"-= Welcome to TextWorld, ALFRED! =-\n\nYou are in a room.\n\nYour task is to: {self.goal}.",
                {"won": False, "admissible_commands": ["look"]})

    def step(self, a):
        self.done = self.done or a.startswith(self.verb)
        won = a.startswith("move") and (self.done or self.fault == "no step needed") and self.fault != "never won"
        obs = f"Remember to {self.goal}." if self.fault == "goal again" else f"You {a}."
        return obs, 0, won, {"won": won, "admissible_commands": ["look"]}

    def close(self):
        pass


@pytest.fixture
def world(tmp_path, monkeypatch):
    state = {}

    def lay(task, fault=None):
        _, verb, obj, dest = W.parse_goal(W.games()[task]["goal"])
        p = tmp_path / task
        p.mkdir(parents=True, exist_ok=True)
        steps = [f"take {obj} 1 from shelf 1", f"{verb} {obj} 1 with sinkbasin 1", f"move {obj} 1 to {dest} 1"]
        (p / "game.tw-pddl").write_text(json.dumps({"walkthrough": [steps[0], steps[2]] if fault == "no step" else steps}))
        state[task] = fault
        return N.check_one((str(tmp_path), task))
    monkeypatch.setattr(W, "open_game", lambda root, task, n: Game(task, state[task]))
    monkeypatch.setattr(W, "MAX_LENGTH_DIFF", 0.2)                     # words are counted here, not tokens
    return lay


@pytest.mark.parametrize("task", [CLEAN, COOL])
def test_the_check_passes_a_good_game_and_stops_every_fault(world, monkeypatch, task):
    good = world(task)
    assert good["problems"] == [] and set(good["texts"]) == set(N.ARMS) and len(set(good["texts"].values())) == 5
    for fault, text in (("no step needed", "won without the step"), ("never won", "does not win"),
                        ("no step", "exactly once"), ("goal again", "InstrumentError")):
        assert text in " ".join(world(task, fault)["problems"])
    monkeypatch.setattr(W, "MAX_LENGTH_DIFF", -1)
    assert "length" in world(task)["problems"][0]


def test_a_run_needs_this_check_of_all_games():
    good = {"program": N.PROGRAM, "runner": "r", "ok": True, "problems": [], "archive_sha256": N.FILES_SHA256, "games": 179,
            "environment": W.environment(), "tokenizer_sha256": "t", "texts": {t: dict.fromkeys(N.ARMS, "x") for t in W.units()}}
    assert W.check_equiv(good, "r")["ok"]
    for bad in ({"runner": "x"}, {"ok": False}, {"games": 137}, {"program": "goal-wording-v1"}, {"archive_sha256": "0"},
                {"texts": {}}, {"texts": {**good["texts"], CLEAN: {}}}, {"environment": {}}):
        with pytest.raises(ValueError):
            W.check_equiv({**good, **bad}, "r")


# --- analysis ---------------------------------------------------------------------------------------------------------------
def run_of(rate):
    """A full set of records, its card and its replay; `rate`: arm -> wins in tenths."""
    recs, replay, runner = [], [], W.check_instrument()
    index = {t: i for i, t in enumerate(W.units())}
    for j in W.jobs_for(W.units()):
        rep, w, t = W.split(j["unit"])
        i, own = index[t], W.games()[t]["goal"]
        won = (i * 7 + rep * 3 + list(N.ARMS).index(j["arm"]) * (i // 10)) % 10 < rate[j["arm"]]
        goal, n = W.goal_in(own, w), 30 if won else 50
        r = {"unit": j["unit"], "arm": j["arm"], "seed": 0, "memory_sources": [], "actions": ["look"] * n, "solved": False,
             "evidence": f"goal: {goal} | won: {won}",
             "metrics": {**W.FIXED, "model": NINE, "runner": runner, "stage": N.PROGRAM, "won": won, "steps": n,
                         "won_step": n if won else None, "wording": w, "goal_own": own, "goal_shown": goal,
                         "suffix_sha256": W.sha(shown(t, j["arm"])["suffix"]), "tokens": 9, "truncated": 0,
                         "untagged_not_truncated": 0, "multi_action_answers": 1, "invalid_actions": 2, "block_length_diff": 0.0}}
        recs.append(r)
        replay.append({"unit": j["unit"], "arm": j["arm"], "ok": True, "prompts_ok": True,
                       "stages": {**dict.fromkeys(W.STAGES), "took_object": 5}, "record_sha256": W.C.record_digest(r)})
    batch = hashlib.sha256(W.C.batch_text(W.jobs_for(W.units())).encode()).hexdigest()
    card = {"program": N.PROGRAM, "settings": {"model": NINE}, "games_sha256": N.GAMES_SHA256, "runner": runner, "gpu": "g",
            "batch_sha256": batch, "prompt_settings": dict(W.PROMPT_SETTINGS), "parallel": W.PARALLEL[NINE],
            "server": {"args": W.server_args(NINE), "gpu": f"{CARD_LINE}\n{CARD_LINE}"}, "vllm_version": W.C.VLLM,
            "weights": {"sha256": W.MODELS[NINE]["sha256"], "revision": [W.MODELS[NINE]["revision"]]},
            "text_files_sha256": {"tokenizer.json": "t"}, "frozen_files": W.frozen_files(),
            "equiv": {"ok": True, "archive_sha256": N.FILES_SHA256, "games": 179, "runner": runner, "tokenizer_sha256": "t",
                      "texts": {t: {x: W.sha(shown(t, x)["suffix"]) for x in N.ARMS} for t in W.units()}}}
    return recs, card, replay


@pytest.fixture(scope="module")
def full():
    with pytest.MonkeyPatch.context() as m:                            # the texts come from the real selection, padded
        m.setattr(W.A, "count_tokens", lambda text: len(text.split()))
        m.setattr(W, "_PLANNED", {})
        W.V._STATES.update({g["task"]: {"target": g["target"], "holding": g["holding"]} for g in W.C.games()})
        W.load_instrument()
        return run_of({"placebo": 1, "note_fact": 3, "note_ban": 6, "note_advice": 6, "type_rule": 8})


def test_a_planted_effect_is_found_with_its_sign_and_size(full):
    recs, card, replay = full
    S.check_records(recs, card, replay)
    out = X.analyse(recs, replay)
    assert (out["games"], out["repeats_counted"]) == (179, [1, 2, 3])
    fact, advice, ban = out["claims"]
    assert [c["verdict"] for c in out["claims"]][:2] == [X.YES, X.NO] and ban["verdict"] in (X.CLOSE, X.OPEN)
    assert abs(fact["diff"] - 0.2) < 0.03 and abs(advice["diff"] + 0.3) < 0.03 and abs(ban["diff"]) < 0.03
    own = sum(r["metrics"]["won"] for r in recs if r["arm"] == "note_fact") / 537          # counted here once more
    assert out["share_of_wins"]["50 steps"]["note_fact"] == round(own, 4) and out["share_of_wins"]["20 steps"]["note_fact"] == 0
    assert all(x["ci"] for x in out["checks"]) and len(out["checks"]) == 3 * 9


def test_a_spoiled_run_gets_no_report(full):
    recs, card, replay = full
    r, reasons = recs[7], []
    for bad in ({**r, "arm": "none"}, {**r, "memory_sources": ["x"]}, {**r, "unit": r["unit"].replace("fn1a", "fn9a")},
                {**r, "metrics": {**r["metrics"], "suffix_sha256": recs[8]["metrics"]["suffix_sha256"]}},
                {**r, "metrics": {**r["metrics"], "stage": "goal-wording-v1"}},
                {**r, "metrics": {**r["metrics"], "goal_shown": "clean some mug and put it in cabinet"}}):
        again = {**replay[7], "unit": bad["unit"], "arm": bad["arm"], "record_sha256": W.C.record_digest(bad)}
        with pytest.raises((ValueError, KeyError)) as e:               # not only because the replay is of another record
            S.check_records([*recs[:7], bad, *recs[8:]], card, [*replay[:7], again, *replay[8:]])
        reasons.append(str(e.value))
    print(reasons)
    with pytest.raises(ValueError):
        S.check_records(recs, {**card, "program": "goal-wording-v1"}, replay)
    assert S.technical(recs, card, replay, [])["technically_correct"]
    assert not S.technical(recs[:850], card, replay[:850], [])["technically_correct"]


def test_verdicts():
    def v(lo, hi, two=True, n=179):
        return X.verdict({"n": n, "ci": [lo, hi], "within": -.1 < lo and hi < .1, "sign": 1 if lo > 0 else -1 if hi < 0 else 0}, two)
    assert [v(.01, .2), v(-.2, -.01), v(-.09, .09), v(-.11, .02), v(-.05, .1)] == [X.YES, X.NO, X.CLOSE, X.OPEN, X.OPEN]
    assert v(.01, .05) == X.YES and v(-.09, .09, two=False) == X.OPEN and v(.01, .2, n=163) == X.NONE
    assert X.verdict({"n": 179, "ci": None, "sign": 0}, True) == X.NONE


def test_the_limit_of_10_points_is_judged_before_rounding():
    wins = [2] * 15 + [-2] * 15 + [1] * 53 + [-1] * 34 + [0] * 62           # the interval ends at 9.99985 points
    rooms = {t: f"room{i}" for i, t in enumerate(W.units())}
    tab = {t: {("a", X.BAN): d / 3, ("a", X.ADVICE): 0.0} for t, d in zip(W.units(), wins)}
    old, X.F.room = X.F.room, rooms.get
    try:
        near = X.compare(tab, X.BAN, X.ADVICE)
        far = X.compare({t: {**c, ("a", X.ADVICE): -.0001} for t, c in tab.items()}, X.BAN, X.ADVICE)
    finally:
        X.F.room = old
    assert (near["ci"][1], far["ci"][1]) == (0.1, 0.1001) and near["within"] and not far["within"]
    assert X.verdict(near, True) == X.CLOSE and X.verdict(far, True) == X.OPEN


def test_the_way_from_the_files_to_the_report(tmp_path, full, capsys):
    recs, card, replay = full

    def files(name, n):
        d = tmp_path / name
        d.mkdir()
        path, c = d / "records.jsonl", d / "card.json"
        c.write_text(json.dumps(card), encoding="utf-8")
        for end, rows in (("", recs[:n]), (".replay.jsonl", replay[:n])):
            (d / f"records.jsonl{end}").write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        (d / "records.jsonl.card").write_text(W.R.sha256(str(c)), encoding="utf-8")
        return ["--records", str(path), "--card", str(c)], str(d / "out.json")
    (done, out), (part, part_out) = files("done", 2685), files("part", 1790)
    money = ["--stopped", "limit of money: 38"]
    assert X.main(["technical", *done, "--stopped", ""]) == 0 and X.main(["report", *done, "--json", out]) == 0
    assert X.main(["technical", *part]) == 3 and X.main(["technical", *part, *money]) == 0
    with pytest.raises(SystemExit, match="895 jobs are left"):
        X.main(["report", *part, "--json", part_out])
    assert X.main(["report", *part, *money, "--json", part_out]) == 0
    a, b = (json.loads(pathlib.Path(p).read_text(encoding="utf-8")) for p in (out, part_out))
    assert (a["repeats_counted"], b["repeats_counted"], b["stopped"]) == ([1, 2, 3], [1, 2], money[1])
    assert len(a["claims"]) == 3 and a["what_we_write"].startswith(X._1[X.YES])
    pathlib.Path(part[1] + ".INSTRUMENT").write_text("broken", encoding="utf-8")
    with pytest.raises(SystemExit, match="instrument error"):
        X.main(["technical", *part, *money])
    capsys.readouterr()


def test_the_sentences_that_limit_a_verdict():
    def tab(fact, ban, advice, filler):
        return {t: {("a", X.FACT): fact(i), ("a", X.BAN): ban(i), ("a", X.ADVICE): advice(i), ("a", X.FILLER): filler(i),
                    ("a", X.CARD): 1.0} for i, t in enumerate(W.units())}

    def low(i):
        return (i % 7 == 0) / 3

    def high(i):
        return 1 - (i % 5 == 0) / 3
    said = X.remarks(tab(low, low, lambda i: (i % 9 == 0) / 3, lambda i: (i % 8 == 0) / 3), [X.OPEN, X.CLOSE, X.CLOSE])
    assert said == ("Neither the plain fact nor the advice is shown to win more games than filler. "
                    "Neither the ban nor the advice is shown to win more games than filler.")
    said = X.remarks(tab(high, high, lambda i: 1 - (i % 6 == 0) / 3, low), [X.YES, X.CLOSE, X.OPEN])
    assert said == "With the plain fact and the advice at least 85% of the games are won, so there was little room for a difference."
    said = X.remarks(tab(lambda i: .5 - (i % 5 == 0) / 3, high, lambda i: .5, low), [X.YES, X.NO, X.OPEN])
    assert said == "The difference between the plain fact and the advice is small (less than 10 points)."
    for text in ("Neither the plain fact nor the advice is shown to win more games than filler.", said,
                 "With the plain fact and the advice at least 85% of the games are won, so there was little room for a difference."):
        assert text in PLAN


def test_an_open_run_gets_no_report(tmp_path, full):
    path = tmp_path / "records.jsonl"
    path.write_text("".join(json.dumps(r) + "\n" for r in full[0][:895]), encoding="utf-8")
    assert X.jobs_left(str(path)) == 1790 and not X.closed(str(path), None) and not X.closed(str(path), "paused")
    assert X.closed(str(path), "limit of money: 38") and X.closed(str(path), "broken off: machine lost")
    for more in ([], ["--stopped", "paused"]):
        with pytest.raises(SystemExit, match="1790 jobs are left"):
            X.main(["report", "--records", str(path), "--card", "none", *more])


def test_the_plan_names_the_sentences_claims_and_numbers_of_the_code():
    for table in (X._1, X._2, X._3):
        for text in table.values():
            assert text in PLAN
    for n in N.notes():
        for a in N.NOTE_ARMS:
            assert n["texts"][a].rsplit("Note: ", 1)[1] in PLAN
    for x in ("179 games", "2,685 episodes per model", f"at least {X.FULL_GAMES} of the 179", f"Below **{X.MIN_GAMES}**", "98.3%"):
        assert x in PLAN
    assert abs(X.ALPHA - 0.05 / 3) < 1e-12 and W.FROZEN_FILES == N.FROZEN_FILES and len(W.frozen_files()) == 5


def test_power_knows_a_large_difference_from_none():
    a, b = X.power(20, scenarios=(("x", (.15, .15, .5, .5, .6)), ("y", (.15, .5, .5, .5, .6))), repeats=(3,))
    assert a[f"claim 2: {X.NO}"] == 1 and a[f"claim 1: {X.OPEN}"] >= .8
    assert b[f"claim 1: {X.YES}"] == 1 and b.get(f"claim 2: {X.CLOSE}", 0) > .3 and b.get(f"claim 2: {X.NO}", 0) <= .15
