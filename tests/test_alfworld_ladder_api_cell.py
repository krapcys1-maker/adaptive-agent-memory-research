"""The 40-game check for volunteers with an API key (tools/alfworld_ladder/rule_v2/src/api_cell.py): the frozen file, the
estimate, the money, the key and the whole command line. No real endpoint and no game engine: a small HTTP server on
this computer answers, and a toy game stands in for `textworld`."""
import collections
import csv
import http.client
import http.server
import importlib.util
import json
import os
import pathlib
import re
import shutil
import socket
import sys
import threading
import types

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
RULE = ROOT / "tools" / "alfworld_ladder" / "rule_v2"
_spec = importlib.util.spec_from_file_location("t_api_cell", RULE / "src" / "api_cell.py")
X = importlib.util.module_from_spec(_spec)
sys.modules["t_api_cell"] = X
_spec.loader.exec_module(X)
P, C, A = X.P, X.C, X.A
KEY = "test-key-Zq81_not-a-real-one"
FILLER = "Retrieved Experiences:"


# --- the frozen file -----------------------------------------------------------------------------------------------
def test_games_are_the_fixed_draw_from_the_285():
    games = [g["task"] for g in X.frozen()["games"]]
    of_285 = {g["task"]: g for g in C.games()}
    assert games == X.draw_games() and len(set(games)) == 40
    assert set(collections.Counter(A.ttype_of(t) for t in games).values()) == {8}
    assert all(t.startswith("train/") and t in of_285 and not of_285[t]["two_places"] for t in games)
    assert all(g["goal"] == of_285[g["task"]]["goal"] for g in X.frozen()["games"])
    jobs = X.jobs()
    assert len(jobs) == len({P.key(j) for j in jobs}) == 120
    assert all({j["arm"] for j in jobs[i:i + 3]} == set(X.ARMS) and len({j["task"] for j in jobs[i:i + 3]}) == 1
               for i in range(0, 120, 3))


def test_blocks_are_those_of_the_published_runs():
    games = {g["task"]: g for g in X.frozen()["games"]}
    with open(C.TABLE, encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["task"] in games and r["arm"] == "retrieved_task":
                assert games[r["task"]]["sources"] == [r["source_1"], r["source_2"]]
    n = 0
    with open(ROOT / X.PACKAGES["Qwen3-4B"] / "per_episode.csv", encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if r["task"] in games and r["arm"] in X.ARMS:       # the same length in every arm, filler included
                assert int(r["memory_tokens"]) == games[r["task"]]["memory_tokens"][r["arm"]]
                n += 1
    assert n == 360
    same = collections.Counter()
    with open(ROOT / X.PACKAGES["Llama-3.1-8B"] / "records.jsonl", encoding="utf-8") as f:
        for r in map(json.loads, f):
            t = r["unit"].split("~", 1)[1]
            if t in games and r["arm"] in X.ARMS:
                same[r["arm"], r["metrics"]["prompt_sha256_step0"] == games[t]["step0_sha256"][r["arm"]]] += 1
    # the filler has another number of lines in some games: that run counted with the Llama tokenizer
    assert same["none", True] == same["retrieved_task", True] == 120 and same["placebo", True] == 51
    assert X.block_digests()["file"] == X.GAMES_SHA256


def test_a_changed_block_or_file_is_refused(monkeypatch, tmp_path):
    g = X.frozen()["games"][0]
    monkeypatch.setitem(g, "sources", g["sources"][::-1])
    with pytest.raises(ValueError, match="retrieved_task block"):
        X.block(g["task"], "retrieved_task")
    changed = tmp_path / "g.json"
    data = pathlib.Path(X.GAMES).read_bytes()
    assert data.count(b"put ") > 1
    changed.write_bytes(data.replace(b"put ", b"get ", 1))
    monkeypatch.setattr(X, "GAMES", str(changed))
    monkeypatch.setattr(X, "_CACHE", {})
    with pytest.raises(ValueError, match="pinned"):
        X.frozen()


def test_no_reserved_game_list_is_opened(monkeypatch):
    import builtins
    real, seen = builtins.open, []
    monkeypatch.setattr(builtins, "open", lambda p, *a, **k: (seen.append(str(p)), real(p, *a, **k))[1])
    monkeypatch.setattr(X, "_CACHE", {})
    X.code_digests(), X.block_digests(), X.jobs(), X.published()
    assert len(seen) > 10 and not [p for p in seen if re.search("unseen|holdout|sealed", p)]


# --- estimate ------------------------------------------------------------------------------------------------------
def test_estimate_is_the_published_counts_and_sends_nothing(monkeypatch, capsys):
    monkeypatch.setattr(socket.socket, "connect", lambda *a: pytest.fail("network"))
    games = {g["task"] for g in X.frozen()["games"]}
    with open(ROOT / X.PACKAGES["Qwen3-4B"] / "per_episode.csv", encoding="utf-8", newline="") as f:
        rows = [r for r in csv.DictReader(f) if r["task"] in games and r["arm"] != "random_same_type"]
    tokens, steps = (sum(int(r[k]) for r in rows) / 3 for k in ("tokens", "steps"))
    row = X.estimate(0.5, 2.0, answer_tokens=1000)[0]
    assert row["usd"] == pytest.approx(((tokens - 300 * steps) * 0.5 + 1000 * steps * 2.0) / 1e6)
    assert X.main(["estimate", "--price-in", "0.10", "--price-out", "0.40"]) == 0
    assert "Qwen3-4B" in capsys.readouterr().out


def test_the_guide_shows_the_numbers_of_the_code(capsys):
    guide = (RULE / "API_CELL.md").read_text(encoding="utf-8")
    X.main(["estimate", "--price-in", "0.10", "--price-out", "0.40"])
    for line in capsys.readouterr().out.splitlines():
        assert line.strip() in guide, line
    games = {g["task"] for g in X.frozen()["games"]}
    for name, folder in X.PACKAGES.items():
        won = collections.Counter()
        with open(ROOT / folder / "per_episode.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["task"] in games:
                    won[r["arm"], 20] += int(r["solved"])
                    won[r["arm"], 50] += int(r["won"])
        cells = " | ".join(f"{won[a, 20]} / {won[a, 50]}" for a in X.ARMS)
        assert f"| {name} | {cells} |" in guide, (name, cells)


# --- a toy game and a small server ---------------------------------------------------------------------------------
class Server:
    """Plays `go to desk 1` when it sees walkthroughs, else `look`. `script` holds replies to send first."""

    def __init__(self):
        self.seen, self.script, self.usage = [], [], {"prompt_tokens": 100, "completion_tokens": 10}
        outer = self

        class Handler(http.server.BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def do_GET(self):
                outer.seen.append((self.path, dict(self.headers), None))
                self.reply(200, {})

            def do_POST(self):
                body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                outer.seen.append((self.path, dict(self.headers), body))
                if outer.script:
                    return self.reply(*outer.script.pop(0))
                go = "Final observation:" in body["messages"][0]["content"]
                text = f"<think>.</think><action>{'go to desk 1' if go else 'look'}</action>"
                self.reply(200, answer(text, outer.usage))

            def reply(self, code, obj, headers=None):
                data = json.dumps(obj).encode()
                self.send_response(code)
                for k, v in (headers or {}).items():
                    self.send_header(k, v)
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

        self.http = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}/v1"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()


def answer(text, usage, finish="stop"):
    return {"model": "toy-0", "choices": [{"message": {"content": text}, "finish_reason": finish}], "usage": usage}


GOALS = {g["task"]: g["goal"] for g in C.games()}


class Toy:
    """Won at the third `go to desk 1`."""

    def __init__(self, path):
        self.task, self.n = "/".join(pathlib.Path(path).parts[-4:-1]), 0

    def reset(self):
        return f"-= Welcome =-\n\nYou are in a room.\n\nYour task is to: {GOALS[self.task]}.", self.info()

    def info(self):
        return {"won": self.n >= 3, "admissible_commands": ["go to desk 1", "look"]}

    def step(self, action):
        self.n += action == "go to desk 1"
        return f"You did {action}. Count {self.n}.", 0, self.n >= 3, self.info()

    def close(self):
        pass


@pytest.fixture
def cell(monkeypatch, tmp_path):
    """The command line on 3 of the 40 games (9 episodes), with the toy game and the small server."""
    tw, gym = types.ModuleType("textworld"), types.ModuleType("textworld.gym")
    gym.register_game, gym.make = (lambda path, *a, **k: path), Toy
    tw.gym, tw.EnvInfos = gym, (lambda **k: None)
    env = types.ModuleType("alfworld.agents.environment.alfred_tw_env")
    env.AlfredDemangler = env.AlfredInfos = lambda *a: None
    for name, mod in {"textworld": tw, "textworld.gym": gym, "alfworld": types.ModuleType("alfworld"),
                      "alfworld.agents": types.ModuleType("a"), "alfworld.agents.environment": types.ModuleType("e"),
                      "alfworld.agents.environment.alfred_tw_env": env}.items():
        monkeypatch.setitem(sys.modules, name, mod)
    monkeypatch.setattr(X, "FORK", False)
    monkeypatch.setattr(C, "check_files", lambda root: None)
    monkeypatch.setattr(X, "_CACHE", {})
    games = X.frozen()["games"][::17]
    for g in games:                                       # the toy game has other first prompts than the real one
        obs, info = Toy(f"x/{g['task']}/game.tw-pddl").reset()
        g["step0_sha256"] = {a: X.sha(X.R.base_prompt(0, g["goal"], [], obs.split("\n\n", 1)[1], info["admissible_commands"],
                                                      "v6") + X.R.suffix(X.block(g["task"], a), "v6")) for a in X.ARMS}
    X._CACHE["frozen"]["games"] = games
    monkeypatch.setenv("TOY_KEY", KEY)
    server, folder = Server(), tmp_path / "cell"
    now = P.time.sleep
    monkeypatch.setattr(P.time, "sleep", lambda s: now(min(s, 0.01)))

    def cli(cmd, *more):
        args = {"prepare": ["--base-url", server.url, "--model", "toy", "--price-in", "1", "--price-out", "10",
                            "--max-usd", "5"],
                "run": ["--base-url", server.url, "--key-env", "TOY_KEY", "--data-root", "x"],
                "check": ["--data-root", "x"], "summary": []}[cmd]
        return X.main([cmd, "--dir", str(folder), *args, *more])

    def records():
        return [json.loads(x) for x in (folder / "records.jsonl").read_text(encoding="utf-8").splitlines()]

    yield types.SimpleNamespace(cli=cli, server=server, dir=folder, records=records)
    server.http.shutdown()
    server.http.server_close()


def everything_written(folder):
    return "".join(p.read_text(encoding="utf-8", errors="replace") for p in folder.rglob("*") if p.is_file())


# --- the whole command line ----------------------------------------------------------------------------------------
def test_a_cell_from_prepare_to_summary(cell, capsys):
    assert cell.cli("prepare") == 0 and cell.server.seen == []
    assert cell.cli("run", "--limit", "4") == 6
    first = cell.records()
    assert len(first) == 4
    with open(cell.dir / "records.jsonl", "a", encoding="utf-8") as f:
        f.write('{"unit": "api1~cut')                     # a killed run
    assert cell.cli("run") == 0
    recs = cell.records()
    assert recs[:4] == first and len(recs) == len({(r["unit"], r["arm"]) for r in recs}) == 9
    sent = len(cell.server.seen)
    assert sent == sum(r["metrics"]["steps"] for r in recs) == 3 * (50 + 50 + 3)
    assert cell.cli("run") == 0 and len(cell.server.seen) == sent             # complete: nothing is played again

    paths, headers, bodies = zip(*cell.server.seen)
    assert set(paths) == {"/v1/chat/completions"}
    assert {h["Authorization"] for h in headers} == {"Bearer " + KEY}
    assert all(set(b) == {"model", "messages", "temperature", "max_tokens", "seed"} for b in bodies)
    assert {(b["model"], b["temperature"], b["max_tokens"]) for b in bodies} == {("toy", 0.7, 2048)}
    assert len({b["seed"] for b in bodies}) > 300

    assert cell.cli("check") == 0
    capsys.readouterr()
    assert cell.cli("summary") == 0
    out = capsys.readouterr().out
    s = json.loads((cell.dir / "summary.json").read_text(encoding="utf-8"))
    assert s["checked"] and "NOT CHECKED" not in out and "INCOMPLETE" not in out
    assert [(s["arms"][a]["won_within_20"], s["arms"][a]["answers"]) for a in X.ARMS] == [(0, 150), (0, 150), (3, 9)]
    assert s["same_game_pairs"]["retrieved_task vs none, 20 steps"] == {"only_first_won": 3, "only_second_won": 0}
    assert s["arms"]["none"]["usd"] == pytest.approx(150 * (100 * 1 + 10 * 10) / 1e6, abs=1e-3)
    with open(cell.dir / "per_game.csv", encoding="utf-8", newline="") as f:
        assert [r["retrieved_task_won_step"] for r in csv.DictReader(f)] == ["3", "3", "3"]
    assert KEY not in everything_written(cell.dir) + out
    assert "127.0.0.1" in (cell.dir / "card.json").read_text(encoding="utf-8")
    assert str(cell.dir) not in (cell.dir / "card.json").read_text(encoding="utf-8")


@pytest.mark.skipif(not hasattr(os, "fork"), reason="needs fork")
def test_the_worker_pool_plays_and_replays_the_same_cell(cell, monkeypatch):
    monkeypatch.setattr(X, "FORK", True)
    cell.cli("prepare")
    assert cell.cli("run", "--workers", "2") == 0 and cell.cli("check") == 0
    assert len(cell.records()) == 9 and len(cell.server.seen) == 309


def test_the_wins_within_20_and_50_steps_are_told_apart():
    card = {"sha256": "c", "player": {"model": "m", "temperature": 0.7, "max_tokens": 2048, "reasoning_effort": None},
            "request": {"seed": True, "extra": {}}, "endpoint_host": "h"}
    steps = {"none": [20, 21, None], "placebo": [None, 50, None], "retrieved_task": [1, 20, 51]}
    good = {("api1~" + g["task"], a): {"metrics": {"won_step": steps[a][i % 3], "steps": 5, "invalid_actions": 0,
                                                   "truncated": 0, "empty_retries": 0, "usage": {"calls": 5}, "cost_usd": 0.0}}
            for i, g in enumerate(X.frozen()["games"]) for a in X.ARMS}
    out, rows = X.summarize(card, good)                   # 40 games: 14, 13 and 13 of the three kinds
    assert [out["arms"][a][f"won_within_{n}"] for a in X.ARMS for n in (20, 50)] == [14, 27, 0, 13, 27, 27]
    del good["api1~" + X.frozen()["games"][0]["task"], "none"]
    out, rows = X.summarize(card, good)
    assert out["games_counted"] == len(rows) == 39


# --- money ---------------------------------------------------------------------------------------------------------
def ledger_total(folder):
    rows = [json.loads(x) for x in (folder / "ledger.jsonl").read_text(encoding="utf-8").splitlines()]
    settled = {r["id"]: r["usd"] for r in rows if r["kind"] == "settle"}
    return sum(settled.get(r["id"], r["usd"]) for r in rows if r["kind"] == "reserve")


def test_the_run_stops_before_the_limit_and_goes_on_with_a_higher_one(cell, capsys):
    cell.cli("prepare")
    cell.server.usage = {"prompt_tokens": 1000, "completion_tokens": 900}     # 0.01 USD an answer
    assert cell.cli("run", "--max-usd", "0.60") == 5
    paid = len(cell.server.seen) * 0.01
    assert 0.5 < paid <= 0.60 and ledger_total(cell.dir) == pytest.approx(paid)
    assert "higher --max-usd" in capsys.readouterr().out
    refused(cell, "--max-usd", "run", "--max-usd", "0.60")                   # still stopped
    assert cell.cli("run") == 0
    os.remove(cell.dir / "ledger.jsonl")
    refused(cell, "already spent")


def test_an_answer_above_its_bound_stops_the_run(cell, capsys):
    cell.cli("prepare")
    cell.server.usage = {"prompt_tokens": 100, "completion_tokens": 10, "total_tokens": 9110}   # hidden reasoning
    assert cell.cli("run") == 5 and len(cell.server.seen) == 1
    assert "upper bound" in capsys.readouterr().out
    assert ledger_total(cell.dir) == pytest.approx((100 * 1 + 9010 * 10) / 1e6)


def test_token_counters_that_cannot_be_trusted_are_not_used():
    assert X.counters(None) is None and X.counters({"prompt_tokens": 0, "completion_tokens": 5}) is None
    u = X.counters({"prompt_tokens": 5, "completion_tokens": 2, "total_tokens": 107, "prompt_tokens_details": None,
                    "completion_tokens_details": {"reasoning_tokens": None}})
    assert u["completion_tokens"] == 102 and u["prompt_tokens_details"]["cached_tokens"] == 0


# --- the key and a failing endpoint --------------------------------------------------------------------------------
def test_a_refused_key_stops_at_once_and_is_not_written(cell, capsys):
    cell.cli("prepare")
    cell.server.script = [(401, {"error": {"message": "x" * 255 + f" bad key {KEY}"}})]    # cut in the middle by the runner
    assert cell.cli("run") == 5 and len(cell.server.seen) == 1
    out = capsys.readouterr().out
    text = everything_written(cell.dir) + out
    assert "HTTP 401" in out and KEY[:8] not in text
    assert cell.cli("run") == 0                           # the runner clears its own stop


def test_the_key_is_not_carried_to_another_address(cell):
    other = Server()
    cell.cli("prepare")
    cell.server.script = [(302, {}, {"Location": other.url})]
    assert cell.cli("run") == 5 and len(cell.server.seen) == 1 and other.seen == []
    other.http.shutdown()
    other.http.server_close()


def test_an_echoed_key_in_an_answer_is_removed(cell):
    cell.cli("prepare")
    cell.server.script = [(200, answer(f"no action, {KEY}", cell.server.usage))]
    assert cell.cli("run") == 0
    assert KEY not in everything_written(cell.dir) and "<key>" in everything_written(cell.dir)


def test_key_name_messages_do_not_repeat_what_was_typed(cell, monkeypatch):
    cell.cli("prepare")
    for name in (KEY, "MISSING_KEY"):
        with pytest.raises(SystemExit) as e:
            X.main(["run", "--dir", str(cell.dir), "--base-url", cell.server.url, "--key-env", name, "--data-root", "x"])
        assert name not in str(e.value)
    monkeypatch.setenv("TOY_KEY", "abc def\nghi")
    with pytest.raises(SystemExit) as e:
        cell.cli("run")
    assert "abc" not in str(e.value) and cell.server.seen == []


def test_a_model_without_text_stops_after_the_first_game(cell, capsys):
    cell.cli("prepare")
    cell.server.script = [(200, answer(None, cell.server.usage, "length"))] * 40
    assert cell.cli("run") == 5 and len(cell.server.seen) == 4
    assert "reasoning" in capsys.readouterr().out
    assert all("error" in r for r in cell.records())      # an error, never a lost game


def test_an_error_sent_with_status_200_is_tried_again_and_stays_counted(cell):
    cell.cli("prepare")
    cell.server.script = [(200, {"error": {"code": 502, "message": "upstream"}}), (429, {}, {"Retry-After": "Wed, 21 Oct"})]
    assert cell.cli("run", "--limit", "1") == 6
    assert "error" not in cell.records()[0]
    kinds = collections.Counter(json.loads(x)["kind"] for x in (cell.dir / "ledger.jsonl").read_text().splitlines())
    assert kinds["reserve"] - kinds["settle"] == 1         # the 429 is settled at 0, the other one is not


def test_another_first_prompt_sends_nothing(cell, capsys):
    cell.cli("prepare")
    for g in X.frozen()["games"]:
        g["step0_sha256"] = dict.fromkeys(X.ARMS, "0" * 64)
    assert cell.cli("run") == 5 and cell.server.seen == []
    assert "game archive" in capsys.readouterr().out


def test_a_stop_file_of_the_user_stays(cell):
    cell.cli("prepare")
    (cell.dir / "records.jsonl.STOP").write_text("", encoding="utf-8")
    assert cell.cli("run") == 5 and cell.server.seen == [] and (cell.dir / "records.jsonl.STOP").exists()


# --- the card and the check ----------------------------------------------------------------------------------------
def test_card_refuses_what_would_break_the_limit_or_leak(cell):
    for more in (["--base-url", "http://example.org/v1"], ["--base-url", "https://me:secret@example.org/v1"],
                 ["--base-url", "https://example.org/v1?key=1"], ["--extra", '{"n": 8}'], ["--extra", '{"max_tokens": 9}'],
                 ["--price-in", "-1"], ["--price-in", "nan"], ["--price-in", "0", "--price-out", "0"],
                 ["--max-usd", "0"], ["--max-usd", "inf"], ["--max-usd", "nan"]):
        with pytest.raises(SystemExit):
            cell.cli("prepare", *more)
        assert not cell.dir.exists(), more
    assert cell.cli("prepare", "--no-temperature", "--no-seed", "--max-tokens-field", "max_completion_tokens",
                    "--extra", '{"reasoning": {"enabled": false}}') == 0
    with pytest.raises(SystemExit, match="exists"):
        cell.cli("prepare")
    cell.cli("run", "--limit", "1")
    assert set(cell.server.seen[0][2]) == {"model", "messages", "max_completion_tokens", "reasoning"}


def test_a_changed_card_or_another_endpoint_is_refused(cell):
    cell.cli("prepare")
    with pytest.raises(SystemExit, match="one endpoint"):
        X.main(["run", "--dir", str(cell.dir), "--base-url", "https://example.org/v1", "--key-env", "TOY_KEY", "--data-root", "x"])
    path = cell.dir / "card.json"
    path.write_text(path.read_text(encoding="utf-8").replace('"temperature": 0.7', '"temperature": 0.0'), encoding="utf-8")
    with pytest.raises(SystemExit, match="changed after"):
        cell.cli("run")
    assert cell.server.seen == []


def test_check_finds_every_kind_of_damage(cell):
    cell.cli("prepare")
    cell.cli("run")
    path = cell.dir / "records.jsonl"
    whole = path.read_text(encoding="utf-8")
    recs = cell.records()
    win = next(i for i, r in enumerate(recs) if r["solved"])
    loss = next(i for i, r in enumerate(recs) if not r["solved"])

    def damage(i, change):
        out = json.loads(json.dumps(recs))
        change(out[i])
        return out

    def pretend_win(r):
        r["solved"] = r["metrics"]["won"] = True
        r["metrics"]["won_step"] = 7

    cases = {
        "a missing episode": (recs[:-1], "have no record"),
        "an episode twice": (recs + recs[:1], "two records"),
        "a game that is not in the cell": (damage(0, lambda r: r.update(unit="api1~train/x/y")), "not a job"),
        "another card": (damage(0, lambda r: r.update(manifest_sha256="0")), "another card"),
        "another model": (damage(0, lambda r: r["metrics"].update(model="other")), "model"),
        "another temperature": (damage(0, lambda r: r["metrics"].update(temperature=0.0)), "temperature"),
        "another first prompt": (damage(0, lambda r: r["metrics"].update(prompt_sha256_step0="0")), "first prompt"),
        "steps without answers": (damage(0, lambda r: r["metrics"]["usage"].update(calls=1)), "one paid answer"),
        "a loss told as a win": (damage(loss, pretend_win), "won_step"),
        "an action changed": (damage(win, lambda r: r["actions"].__setitem__(1, "look")), "replay differs"),
        "refused actions hidden": (damage(win, lambda r: r["metrics"].update(invalid_actions=2)), "refused actions"),
    }
    for name, (rows, words) in cases.items():
        path.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
        assert cell.cli("check") == 1, name
        found = json.loads((cell.dir / "check.json").read_text(encoding="utf-8"))["problems"]
        assert any(words in x for x in found), (name, found)
    path.write_text(whole, encoding="utf-8")
    assert cell.cli("check") == 0
    path.write_text("".join(json.dumps(r) + "\n" for r in recs[:-1]), encoding="utf-8")
    with pytest.raises(SystemExit, match="incomplete"):
        cell.cli("summary")
    assert cell.cli("summary", "--partial") == 0          # the passed check was of other records
    assert json.loads((cell.dir / "summary.json").read_text(encoding="utf-8"))["checked"] is False


def test_a_changed_runner_is_refused(monkeypatch, tmp_path):
    shutil.copy(RULE / "src" / "place_agent.py", tmp_path)
    monkeypatch.setitem(X.CODE_SHA256, "place_agent.py", "0" * 64)
    with pytest.raises(ValueError, match="place_agent.py"):
        X.code_digests()


# --- findings of the first review: each of these failed before the fix ---------------------------------------------
def refused(cell, words, cmd="run", *more):
    n = len(cell.server.seen)
    with pytest.raises(SystemExit) as e:
        cell.cli(cmd, *more)
    assert words in str(e.value), e.value
    assert len(cell.server.seen) == n


def test_one_input_price_only(cell):
    """A separate price for cached input let NaN switch the limit off, and could make a request dearer than its bound."""
    for value in ("nan", "10"):
        with pytest.raises(SystemExit):
            cell.cli("prepare", "--price-in", "0", "--price-cached", value)
        assert not cell.dir.exists()


def test_hidden_reasoning_without_text_is_charged_in_full(cell):
    cell.cli("prepare")
    usage = {"prompt_tokens": 100, "completion_tokens": 0, "completion_tokens_details": {"reasoning_tokens": 2048}}
    cell.server.script = [(200, answer(None, usage, "length"))] * 4
    assert cell.cli("run") == 5 and len(cell.server.seen) == 4
    assert ledger_total(cell.dir) >= 4 * 2048 * 10 / 1e6
    good = {"prompt_tokens": 9, "completion_tokens": 5}
    assert X.counters(good)["completion_tokens"] == 5
    for bad in ({"completion_tokens": 0}, {"completion_tokens": True}, {"completion_tokens": -1}, {"total_tokens": 10},
                {"total_tokens": 0}, {"total_tokens": False}, {"total_tokens": ""},
                {"completion_tokens": 5.5}, {"total_tokens": "14"}, {"completion_tokens_details": {"reasoning_tokens": 6}},
                {"prompt_tokens_details": {"cached_tokens": 10}}, {"prompt_tokens_details": "x"}):
        assert X.counters({**good, **bad}) is None, bad


def test_a_ledger_that_does_not_cover_the_records_is_refused(cell):
    cell.cli("prepare")
    cell.cli("run", "--limit", "1")
    path = cell.dir / "ledger.jsonl"
    older = path.read_text(encoding="utf-8")
    cell.cli("run", "--limit", "2")
    whole = path.read_text(encoding="utf-8")
    first = whole.splitlines()[0]
    for text in ("", older, first + "\n", whole.replace(whole.splitlines()[1] + "\n", ""),
                 whole + '{"kind": "settle", "id": "x", "usd": NaN}\n', whole + '{"kind": "reserve", "id": "x", "usd": Infinity}\n',
                 whole + '{"kind": "reserve", "id": "x", "usd": -5}\n',
                 whole.replace(json.loads(first).get("sha256", first), "0" * 64), whole + "not json\n"):
        path.write_text(text, encoding="utf-8")
        refused(cell, "ledger")
    path.write_text(whole + '{"kind": "settle", "id', encoding="utf-8")     # cut off by a crash: that reservation stays
    assert cell.cli("run") == 0


def test_a_card_with_a_new_digest_is_still_checked(cell):
    cell.cli("prepare")
    path = cell.dir / "card.json"
    card = json.loads(path.read_text(encoding="utf-8"))
    inf = float("inf")
    for change in ({"request": {**card["request"], "extra": {"n": 8}}}, {"request": {**card["request"], "extra": {"max_tokens": 9}}},
                   {"request": {**card["request"], "extra": {"messages": []}}}, {"request": {**card["request"], "more": 1}},
                   {"request": {**card["request"], "max_tokens_field": "n"}}, {"player": {**card["player"], "max_tokens": 10 ** 6}},
                   {"player": {**card["player"], "temperature": 0.1}}, {"player": {**card["player"], "model": 5}},
                   {"usd_per_million": {**card["usd_per_million"], "output": float("nan")}}, {"max_usd": inf}, {"max_usd": True},
                   {"usd_per_million": {**card["usd_per_million"], "input": -1.0}}, {"surprise": 1}, {"keep_prompts": True}):
        bad = {**card, **change}
        bad["sha256"] = P.manifest_sha(bad)
        path.write_text(json.dumps(bad), encoding="utf-8")
        refused(cell, "card")


def test_a_key_in_any_field_of_an_answer_is_removed(cell, capsys):
    cell.cli("prepare")
    bad = answer("<action>look</action>", cell.server.usage, f"stop {KEY}")
    bad["model"] = "m" * 90 + KEY
    cell.server.script = [(200, bad)]
    assert cell.cli("run") == 0 and cell.cli("check") == 0 and cell.cli("summary") == 0
    assert KEY[:8] not in everything_written(cell.dir) + capsys.readouterr().out


def test_a_local_address_is_never_reached_through_a_proxy(cell, monkeypatch):
    proxy = Server()
    for name in ("http_proxy", "HTTP_PROXY", "https_proxy", "HTTPS_PROXY"):
        monkeypatch.setenv(name, proxy.url[: -len("/v1")])
    for name in ("no_proxy", "NO_PROXY"):
        monkeypatch.delenv(name, raising=False)
    old = X.OPENER
    for name in ("api_cell_confirm_agent", "api_cell_place_agent"):       # put back: the workers look functions up there
        monkeypatch.setitem(sys.modules, name, sys.modules[name])
    spec = importlib.util.spec_from_file_location("t_api_cell_proxy", RULE / "src" / "api_cell.py")
    fresh = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(fresh)                        # the opener reads the proxy settings when it is made
    monkeypatch.setattr(X, "OPENER", fresh.OPENER)
    monkeypatch.setattr(X, "LOCAL_OPENER", fresh.LOCAL_OPENER)
    assert X.OPENER is not old
    cell.cli("prepare")
    cell.cli("run", "--limit", "1")
    assert proxy.seen == [] and len(cell.server.seen) > 0
    proxy.http.shutdown()
    proxy.http.server_close()


def test_the_first_refused_reservation_ends_the_run(cell):
    """A long prompt does not fit any more, a shorter one would: nothing more is bought."""
    cell.cli("prepare", "--price-in", "100", "--price-out", "0.01")
    order = [j["arm"] for j in X.jobs()]
    assert "none" in order[order.index("retrieved_task"):]
    long = len(X.block(X.jobs()[order.index("retrieved_task")]["task"], "retrieved_task"))
    cell.server.usage = {"prompt_tokens": 1, "completion_tokens": 1}
    assert cell.cli("run", "--max-usd", str(long * 100 / 1e6)) == 5
    recs = cell.records()
    assert [bool(r.get("stopped")) for r in recs] == [False] * (len(recs) - 1) + [True]
    assert order[len(recs) - 1] != "none"
    refused(cell, "--max-usd", "run", "--max-usd", str(long * 100 / 1e6))


def test_a_first_limit_that_is_too_small_can_be_raised(cell):
    cell.cli("prepare")
    assert cell.cli("run", "--max-usd", "0.000001") == 5 and cell.server.seen == []
    assert cell.cli("run") == 0


def test_a_stop_made_while_a_worker_waits_for_the_lock_holds(cell, monkeypatch):
    cell.cli("prepare")
    enter = P._Lock.__enter__

    def slow(self):
        if self.path.endswith(".reserve.lock"):
            X.halt("another worker met an error")
        return enter(self)

    monkeypatch.setattr(P._Lock, "__enter__", slow)
    assert cell.cli("run") == 5 and cell.server.seen == []


def test_an_error_next_to_a_text_is_not_an_action_and_stays_charged(cell):
    cell.cli("prepare")
    first = X.jobs()[0]["arm"]
    bad = answer("<think>.</think><action>examine error</action>", {"prompt_tokens": 100, "completion_tokens": 10})
    cell.server.script = [(200, {**bad, "error": {"code": 502, "message": "cut"}}),
                          (200, answer("<action>examine error</action>", bad["usage"], "error")),
                          (200, {"error": {"code": 429, "message": "busy"}, "usage": bad["usage"]})]
    assert cell.cli("run", "--limit", "1") == 6
    r = cell.records()[0]
    assert "examine error" not in r["actions"] and r["arm"] == first
    kinds = collections.Counter(json.loads(x)["kind"] for x in (cell.dir / "ledger.jsonl").read_text().splitlines())
    assert kinds["reserve"] - kinds["settle"] == 3


@pytest.mark.parametrize("code", ["401", 402, "invalid_api_key", "insufficient_quota"])
def test_a_refusal_sent_with_status_200_stops_at_once(cell, code):
    cell.cli("prepare")
    cell.server.script = [(200, {"error": {"code": code, "message": "no"}})] * 3
    assert cell.cli("run") == 5 and len(cell.server.seen) == 1


def test_limit_and_workers_must_be_positive(cell):
    cell.cli("prepare")
    for more in (["--limit", "-1"], ["--limit", "0"], ["--workers", "0"]):
        with pytest.raises(SystemExit):
            cell.cli("run", *more)
    assert cell.server.seen == []


def rewrite(r, actions):
    """The record of the same toy game with other actions, consistent in every field a public reader sees."""
    toy, obs = Toy(f"x/{r['unit'].split('~', 1)[1]}/game.tw-pddl"), []
    for a in actions:
        obs.append(toy.step(a)[0])
    won = toy.n >= 3
    r["actions"], r["solved"] = actions, won and len(actions) <= 20
    r["metrics"]["usage"]["calls"] = len(actions)
    r["metrics"].update(won=won, won_step=len(actions) if won else None, steps=len(actions))
    r["evidence"] = r["evidence"].split("| last: ")[0] + "| last: " + P.evidence_tail(actions, obs)


def save(cell, recs):
    (cell.dir / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in recs), encoding="utf-8")


def found(cell):
    return json.loads((cell.dir / "check.json").read_text(encoding="utf-8"))


def test_a_shortened_loss_is_found_without_the_answers(cell):
    cell.cli("prepare")
    cell.cli("run")
    shutil.rmtree(cell.dir / "records.jsonl.answers")     # what a reader of the pull request has
    assert cell.cli("check") == 0
    recs = cell.records()
    loss = next(r for r in recs if not r["solved"])
    rewrite(loss, ["look"] * 5)
    save(cell, recs)
    assert cell.cli("check") == 1
    rewrite(loss, ["look"] * 60)
    save(cell, recs)
    assert cell.cli("check") == 1


def test_a_removed_step_is_found_with_the_answers_only(cell, capsys):
    cell.cli("prepare")
    before = [j["arm"] for j in X.jobs()].index("retrieved_task")
    if before:
        cell.cli("run", "--limit", str(before))
    cell.server.script = [(200, answer("<action>look</action>", cell.server.usage))]
    cell.cli("run")
    recs = cell.records()
    r = recs[before]
    assert r["actions"] == ["look"] + ["go to desk 1"] * 3 and r["solved"]    # a win with a useless first step
    rewrite(r, r["actions"][1:])
    save(cell, recs)
    assert cell.cli("check") == 1 and any("answers" in x for x in found(cell)["problems"])
    shutil.rmtree(cell.dir / "records.jsonl.answers")
    capsys.readouterr()
    assert cell.cli("check") == 0                         # a public replay cannot see it, and says so
    assert found(cell)["answers_checked"] is False and "stored answers are not here" in capsys.readouterr().out


def test_another_action_than_the_answer_is_found(cell):
    cell.cli("prepare")
    cell.cli("run")
    recs = cell.records()
    loss = next(r for r in recs if not r["solved"])
    rewrite(loss, ["look"] * 49 + ["go to desk 1"])       # still a loss after 50 steps, with as many answers
    save(cell, recs)
    assert cell.cli("check") == 1
    assert [x for x in found(cell)["problems"] if "actions from the stored answers" in x] == found(cell)["problems"]


def test_a_finished_loss_cannot_be_marked_as_an_error_and_played_again(cell):
    cell.cli("prepare")
    cell.cli("run")
    recs = cell.records()
    next(r for r in recs if not r["solved"])["error"] = "timeout"
    save(cell, recs)
    refused(cell, "records.jsonl")
    assert cell.cli("check") == 1 and any("error" in x and "result" in x for x in found(cell)["problems"])
    for change in ({"seed": 1}, {"repeat": 2}, {"attempt": "x"}):
        recs = [{k: v for k, v in r.items() if k != "error"} for r in recs]
        save(cell, [{**recs[0], **change}] + recs[1:])
        assert cell.cli("check") == 1, change


def test_records_changed_during_the_check_are_not_vouched_for(cell, monkeypatch):
    cell.cli("prepare")
    cell.cli("run")
    real, path = X.replay_all, cell.dir / "records.jsonl"

    def swap(*a, **k):
        out = real(*a, **k)
        path.write_bytes(path.read_bytes() + b"\n")
        return out

    monkeypatch.setattr(X, "replay_all", swap)
    assert cell.cli("check") == 1


def test_summary_counts_every_answer_and_every_failed_try(cell):
    cell.cli("prepare")
    cell.cli("run", "--limit", "1")
    cell.server.script = [(200, answer("", cell.server.usage)), (200, answer("<action>look</action>", cell.server.usage)),
                          (400, {"error": "too long"})]
    assert cell.cli("run", "--limit", "1") == 6           # one failed try, two paid answers
    cell.server.script = [(200, answer("", cell.server.usage))]               # an empty answer in a game that is finished
    assert cell.cli("run") == 0 and cell.cli("check") == 0 and cell.cli("summary") == 0
    s = json.loads((cell.dir / "summary.json").read_text(encoding="utf-8"))
    paid = (100 * 1 + 10 * 10) / 1e6
    assert sum(x["failed_tries"] for x in s["arms"].values()) == 1
    assert sum(x["failed_usd"] for x in s["arms"].values()) == pytest.approx(2 * paid, abs=1e-6)
    assert s["spend"]["usd"] == pytest.approx(ledger_total(cell.dir)) and s["spend"]["requests"] == len(cell.server.seen)
    assert s["spend"]["usd"] == pytest.approx(sum(x["usd"] + x["failed_usd"] for x in s["arms"].values()), abs=1e-3)
    recs = cell.records()
    assert sum(x["answers"] - x["steps"] for x in s["arms"].values()) == 1
    assert all(s["arms"][a]["answers"] == sum(r["metrics"]["usage"]["calls"] for r in recs if r["arm"] == a and "error" not in r)
               for a in X.ARMS)


def test_a_damaged_record_is_named_by_its_line(cell):
    cell.cli("prepare")
    cell.cli("run")
    recs = cell.records()
    del recs[0]["metrics"]
    recs[1]["metrics"]["won_step"] = "3"
    recs[2]["actions"] = None
    recs[3]["metrics"]["usage"] = None
    recs[4] = 7
    recs[5]["attempt"] = []
    recs[6]["attempt"] = 123456789012
    save(cell, recs)
    (cell.dir / "check.json").write_text('{"ok": true}', encoding="utf-8")
    assert cell.cli("check") == 1
    text = " ".join(found(cell)["problems"])
    assert found(cell)["ok"] is False and all(f"line {i}:" in text for i in range(1, 8))
    with open(cell.dir / "records.jsonl", "a", encoding="utf-8") as f:
        f.write("not json\n")
    assert cell.cli("check") == 1 and "line 10:" in " ".join(found(cell)["problems"])


# --- findings of the second review --------------------------------------------------------------------------------
def test_a_lost_ledger_is_refused_before_the_first_record(cell):
    """A run that is killed in its first game has paid for answers, and has no record yet."""
    cell.cli("prepare")
    path = cell.dir / "ledger.jsonl"
    new = path.read_text(encoding="utf-8")
    assert len(new.splitlines()) == 1
    path.unlink()
    refused(cell, "ledger")
    path.write_text(new, encoding="utf-8")
    cell.cli("run", "--limit", "1")
    whole = path.read_text(encoding="utf-8")
    (cell.dir / "records.jsonl").write_text("", encoding="utf-8")
    answers = next((cell.dir / "records.jsonl.answers").glob("*.jsonl"))
    lines = answers.read_text(encoding="utf-8").splitlines(True)
    answers.write_text("".join(lines[:4]) + lines[4][:9], encoding="utf-8")       # 3 answers, and a line cut off by the kill
    for older in (new, "".join(whole.splitlines(True)[:5])):                      # no reservation, or 2 of the 3
        path.write_text(older, encoding="utf-8")
        refused(cell, "ledger")
    path.write_text(whole, encoding="utf-8")
    assert cell.cli("run", "--limit", "1") == 6


@pytest.mark.parametrize("status, code", [(401, 0), (400, 0), (503, 0), (200, 400), (200, 502)])
def test_no_text_of_the_provider_reaches_a_file(cell, monkeypatch, capsys, status, code):
    key = "abc/DEF+123/xyz"
    monkeypatch.setenv("TOY_KEY", key)
    forms = [key, key.replace("/", "\\/"), key.replace("/", "\\u002F").replace("+", "\\u002b"), "abc%2FDEF%2B123%2Fxyz",
             "abc%2fDEF%2b123%2fxyz", "abc/DEF%2B123/xyz"]
    cell.cli("prepare")
    cell.server.script = [(status, {"error": {"code": code, "message": "ZEBRA " + " ".join(forms)}})] * 40
    assert cell.cli("run") == 5
    shown, written = capsys.readouterr().out, everything_written(cell.dir)
    assert "ZEBRA" in shown and "<key>" in shown and "ZEBRA" not in written
    assert "DEF" not in shown + written and f"{code or status}" in written
    bad = answer("<action>look</action> " + " ".join(forms), cell.server.usage)
    bad["model"] = " ".join(forms)
    cell.server.script = [(200, bad)]
    cell.cli("run", "--limit", "1")
    assert "DEF" not in everything_written(cell.dir) and "<key>" in everything_written(cell.dir)


def test_a_reply_that_is_not_http_or_json_reaches_no_file(cell, monkeypatch):
    cell.cli("prepare")
    errors = [http.client.BadStatusLine("ZEBRA"), UnicodeDecodeError("utf-8", b"ZEBRA", 0, 1, "x"), OSError("ZEBRA")]

    def broken(*a, **k):
        raise errors[broken.n]

    for broken.n in range(3):
        monkeypatch.setattr(X.LOCAL_OPENER, "open", broken)
        assert cell.cli("run", "--max-usd", "50") == 5
    assert len(cell.records()) == 3 and "ZEBRA" not in everything_written(cell.dir)


def test_a_finished_loss_cannot_be_replaced_by_an_error_record(cell):
    cell.cli("prepare")
    cell.cli("run")
    recs = cell.records()
    i = next(i for i, r in enumerate(recs) if not r["solved"])
    r = recs[i]
    recs[i] = {**{k: r[k] for k in ("unit", "arm", "seed", "repeat", "attempt", "manifest_sha256")},
               "error": "HTTP 503: server error", "cost_usd": r["metrics"]["cost_usd"]}
    save(cell, recs)
    refused(cell, "finished")
    assert cell.cli("check") == 1 and any("finished" in x for x in found(cell)["problems"])
    save(cell, recs[:i] + recs[i + 1:])                   # or left out
    refused(cell, "finished")
    assert cell.cli("check") == 1 and any("finished" in x for x in found(cell)["problems"])


def test_a_missing_last_newline_does_not_join_two_records(cell):
    cell.cli("prepare")
    cell.cli("run", "--limit", "1")
    path = cell.dir / "records.jsonl"
    path.write_bytes(path.read_bytes().rstrip(b"\r\n"))
    assert cell.cli("run") == 0 and len(cell.records()) == 9 and cell.cli("check") == 0


def test_a_changed_cost_is_found_with_the_ledger(cell):
    cell.cli("prepare")
    cell.cli("run")
    recs = cell.records()
    recs[0]["metrics"]["cost_usd"] = 0.0
    save(cell, recs)
    assert cell.cli("check") == 1 and any("cost" in x for x in found(cell)["problems"])


# --- the same stops with real workers ------------------------------------------------------------------------------
needs_fork = pytest.mark.skipif(not hasattr(os, "fork"), reason="needs fork")


@needs_fork
def test_four_workers_never_pass_the_limit(cell, monkeypatch):
    monkeypatch.setattr(X, "FORK", True)
    cell.cli("prepare")
    cell.server.usage = {"prompt_tokens": 1000, "completion_tokens": 1900}    # 0.02 USD, close to the bound
    assert cell.cli("run", "--workers", "4", "--max-usd", "0.50") == 5
    n = len(cell.server.seen)
    assert 15 <= n <= 25 and ledger_total(cell.dir) == pytest.approx(n * 0.02)
    refused(cell, "--max-usd", "run", "--max-usd", "0.50")
    cell.server.usage = {"prompt_tokens": 100, "completion_tokens": 10}
    assert cell.cli("run", "--workers", "4") == 0 and cell.cli("check") == 0


@needs_fork
def test_four_workers_stop_after_a_refused_key(cell, monkeypatch):
    monkeypatch.setattr(X, "FORK", True)
    cell.cli("prepare")
    cell.server.script = [(401, {"error": "no"})] * 100
    assert cell.cli("run", "--workers", "4") == 5
    assert 1 <= len(cell.server.seen) <= 4


@needs_fork
def test_four_workers_stop_when_games_fail_in_a_row(cell, monkeypatch):
    monkeypatch.setattr(X, "FORK", True)
    monkeypatch.setattr(X, "FAILS_IN_A_ROW", 3)
    cell.cli("prepare")
    assert cell.cli("run", "--limit", "1") == 6
    n = len(cell.server.seen)
    cell.server.script = [(400, {"error": "no"})] * 100
    assert cell.cli("run", "--workers", "4") == 5
    # three failures reach the parent, and at most the games already handed out follow
    assert 3 <= len(cell.server.seen) - n <= 8
    assert (cell.dir / "records.jsonl.STOP").read_text(encoding="utf-8").startswith("auto: games fail")
