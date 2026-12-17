"""CPU tests of the TextCraft syntax study (tools/textcraft_syntax): no GPU, no model, no Minecraft files.

The game runs on an invented set of recipe files in the same format. A local stand-in for the vLLM server gives answers
that depend only on the prompt and the seed, and it fails on purpose now and then. Two tests read the real recipes. They
run only if TEXTCRAFT_RECIPES points to the data/minecraft folder of the README."""
import collections
import gzip
import itertools
import json
import os
import pathlib
import random
import re
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

import pytest

ROOT = pathlib.Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools" / "textcraft_syntax" / "src"))
import syntax_agent as S  # noqa: E402
import textcraft as T  # noqa: E402

MODEL = "Qwen/Qwen3.5-9B"
REAL_WORLD, REAL_ASK = T.WORLD_SHA256, S.Server.ask
COMMAND = ("python -m vllm.entrypoints.openai.api_server --model Qwen/Qwen3.5-9B --revision "
           "c202236235762e1c871ad0ccb60c8ee5ba337b9a --dtype bfloat16 "
           "--default-chat-template-kwargs '{\"enable_thinking\": false}'")


def count(text: str) -> int:
    return len(re.findall(r"\w+|[^\w\s]", text))


# --- an invented world -----------------------------------------------------------------------------------------------
def write_recipes(root: pathlib.Path) -> None:
    """22 kinds of wood with planks, slab, gate and post, and a circle of metal, block and nugget."""
    (root / "recipes").mkdir(parents=True)
    (root / "tags" / "items").mkdir(parents=True)

    def recipe(name, n, parts, shaped=False):
        data = {"result": {"item": f"minecraft:{name}", "count": n}}
        if shaped:
            (item, k), = parts.items()
            data |= {"type": "minecraft:crafting_shaped", "pattern": ["#" * k], "key": {"#": {"item": f"minecraft:{item}"}}}
        else:
            data |= {"type": "minecraft:crafting_shapeless",
                     "ingredients": [{"tag" if i[0] == "#" else "item": f"minecraft:{i.lstrip('#')}"}
                                     for i, k in parts.items() for _ in range(k)]}
        (root / "recipes" / f"{name}.json").write_text(json.dumps(data), encoding="utf-8")
    for a, b in itertools.product("abcdefghijk", "ou"):
        wood = f"{a}{b}x"
        recipe(f"{wood}_planks", 4, {f"{wood}_log": 1})
        recipe(f"{wood}_slab", 6, {f"{wood}_planks": 3}, shaped=True)
        recipe(f"{wood}_gate", 1, {f"{wood}_planks": 2, "#sticks": 4})
        recipe(f"{wood}_post", 3, {f"{wood}_slab": 1, "metal": 1})
    recipe("metal_block", 1, {"metal": 9})
    recipe("metal", 9, {"metal_block": 1})
    recipe("metal_nugget", 9, {"metal": 1})
    (root / "recipes" / "smelting.json").write_text('{"type": "minecraft:smelting", "result": "minecraft:x"}')
    (root / "tags" / "items" / "sticks.json").write_text('{"values": ["#minecraft:more", "minecraft:rod"]}')
    (root / "tags" / "items" / "more.json").write_text('{"values": ["minecraft:bar"]}')


@pytest.fixture(scope="module")
def recipes(tmp_path_factory):
    root = tmp_path_factory.mktemp("minecraft")
    write_recipes(root)
    old, T.WORLD_SHA256 = T.WORLD_SHA256, T.World(T.load_recipes(root)).sha256()
    yield root
    T.WORLD_SHA256 = old


@pytest.fixture(scope="module")
def study(recipes):
    return S.Study(T.load_world(recipes))


def test_world_and_game(study, recipes):
    w = study.world
    assert len(w.recipes) == 90 and {"metal", "bar", "aox log"} <= w.raw                      # the circle is cut at metal
    assert w.recipes["aox gate"].command() == "craft 1 aox gate using 2 aox planks, 4 bar"          # first member of a tag
    assert w.depth["aox post"] == 3 and w.materials("aox post") == ("aox log", "metal")
    for target in w.recipes:
        env, task = T.Env(w, study.task(target)), study.task(target)
        assert {w.recipes[i].command() for i in w.parts_of(target) | {target} if i in w.recipes} <= set(task.commands)
        assert all(env.step(a)[1] == "ok" for a in T.expert_actions(w, target)) and env.won
    env = T.Env(w, study.task("aox slab"))
    said = [env.step(a) for a in ("get 1 aox_log", "get 1 aox log, 1 metal", "get 1 aox planks", "None", "Get 1 Aox Log",
                                  "craft 4 aox planks using 1 aox log", "craft 1 aox slab using 3 aox planks",
                                  "craft 6 aox slab using 3 box planks", "craft 12 aox slab using 6 aox planks", "inventory")]
    assert [v for _o, v in said] == ["no_item", "no_item", "no_item", "form", "ok", "ok", "amount", "recipe", "missing", "ok"]
    assert said[6][0] == ("The ingredients for aox slab are right but the quantities are wrong: use the quantities of its "
                          "crafting command or a whole multiple of them")                     # the measured sentence
    assert said[7][0] == "Could not find a valid recipe for aox slab"
    hidden = next(i for i, r in w.recipes.items() if r.command() not in env.task.commands)           # no confirmed guesses
    guess = w.recipes[hidden].command().replace(f"craft {w.recipes[hidden].count} ", f"craft {w.recipes[hidden].count + 1} ", 1)
    assert T.Env(w, env.task).step(guess) == (f"Could not find a valid recipe for {hidden}", "amount")
    assert said[5][0] == "Crafted 4 minecraft:aox_planks" and said[-1][0] == "Inventory: [aox planks] (4)" and not env.won
    assert env.step("craft 6 aox slab using 3 aox planks")[1] == "ok" and env.won
    with pytest.raises(SystemExit, match="world of this study"):
        (other := recipes.parent / "other").mkdir()
        write_recipes(other / "m")
        (other / "m" / "recipes" / "aox_gate.json").unlink()
        T.load_world(other / "m")


# --- no leaks, equal lengths -----------------------------------------------------------------------------------------
def leaks(study) -> None:
    assert len(study.tuning) == 40 and len(set(study.tuning + study.rest)) == len(study.world.recipes)
    played = collections.Counter(t for c in range(1, 9) for t in study.measured(c))
    assert set(played) == set(study.rest) and set(played.values()) == {2} and not set(played) & set(study.tuning)
    for chunk in range(1, 9):
        measured = set(study.measured(chunk))
        assert not measured & set(study.sources(chunk)) and not set(study.sources(chunk)) & set(study.tuning)
        assert len(study.jobs(chunk)) == len(set(study.jobs(chunk))) == 4 * len(measured)
    for chunk in range(1, 5):
        for target in study.measured(chunk):
            blocks = {c: study.block(chunk, c, target, count) for c in S.CONDS}
            memory = blocks["experience_memory"]
            sources = [u.split("/")[1].replace("_", " ") for u in memory["sources"]]
            assert len(set(sources)) == 2 and set(sources) <= set(study.sources(chunk)) and target not in sources
            for s in sources:                                                 # nowhere in the run, also not in a cut line
                run = study.entry(s)
                shown = run.initial_observation + "\n" + "\n".join(x.action for x in run.steps)
                assert not re.search(rf"craft \d+ {re.escape(target)} using", shown)
            for name in ("placebo", "syntax_hint"):
                assert not S.off_length(blocks[name]["tokens"], memory["tokens"]) and blocks[name]["sources"] == []
                assert blocks[name]["target_tokens"] == memory["tokens"] == count(memory["text"])
            assert blocks["none"]["text"] == ""


def test_no_leaks_and_equal_lengths(study):
    leaks(study)


def test_hint_is_invented_and_valid():
    real = {"craft", "get", "task", "observation", "action", "item", "retrieved"}
    for e in S.EXAMPLES:
        recipes = []
        for line in e.initial_observation.split("\n")[1:]:
            m = T._CRAFT.match(line)
            parts = [p.split(" ", 1) for p in m.group(3).split(", ")]
            recipes.append(T.Recipe(m.group(2), int(m.group(1)), tuple((i, int(n)) for n, i in parts)))
        w = T.World(recipes)
        task = T.Task(e.goal.removeprefix("craft "), 1, tuple(r.command() for r in recipes))
        env = T.Env(w, task)
        assert [(s.action, env.step(s.action)[0]) for s in e.steps] == [(s.action, s.observation) for s in e.steps]
        assert env.won and {x for i in w.depth for x in i.split()} <= set(S.INVENTED_WORDS) - real
    assert S.HINT.count(".") == 1 and S.HINT in S.hint_text(0) and "wug" not in S.placebo_text(40)
    assert S.hint_text(5).split("\n\n")[0].endswith("\n".join(S.em.DEFAULT_FILLER[:3]))


def test_prompts_differ_only_in_the_block(study):
    target = study.measured(1)[0]
    task, seen = study.task(target), set()
    for history in ([], [(task.observation, "get 1 x"), ("Could not find x", "None")]):
        for cond in S.CONDS:
            block = study.block(1, cond, target, count)["text"]
            text = S.prompt(task, history, "now", block)
            seen.add(text.replace(block, "") if block else None)
            assert task.goal in text if history else "Your task is to" not in text
    assert len(seen - {None}) == 2


@pytest.mark.parametrize("answer, action", [
    ("<think>x</think><action>get 1 log</action>", "get 1 log"), ("<action>a</action> so <action>'b'</action>", "b"),
    ("<Action> b </ACTION>", "b"), ("<acción>b</acción>", "b"), ("<action>b", "None"), ("<action></action>", "None")])
def test_parser(answer, action):
    assert S.parse_action(answer) == action


# --- the runner, with a stand-in for the server ----------------------------------------------------------------------
class Fake:
    """Plays the expert's next step, and a wrong one with a chance that depends on the prompt. Every 37th of the first TROUBLE requests fails.

    Four of these failures send an episode back. Threads decide which one, so all four can hit the same episode. That
    must stay below MAX_TRIES, or the run gives the episode up and a test fails by chance."""
    TROUBLE = 300

    def __init__(self, world):
        self.world, self.n, self.trouble, self.finish, self.lock = world, 0, True, "stop", threading.Lock()
        fake = self

        class Handler(BaseHTTPRequestHandler):
            def log_message(self, *a):
                pass

            def reply(self, data, code=200):
                body = json.dumps(data).encode()
                self.send_response(code)
                self.send_header("Content-Length", str(len(body)))
                self.end_headers()
                self.wfile.write(body)

            def do_GET(self):
                self.reply(*fake.handle(self.path))

            def do_POST(self):
                self.reply(*fake.handle(self.path, json.loads(self.rfile.read(int(self.headers["Content-Length"])))))
        self.http = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        self.url = f"http://127.0.0.1:{self.http.server_port}"
        threading.Thread(target=self.http.serve_forever, daemon=True).start()

    @staticmethod
    def trouble_kind(n: int) -> int:
        """0 no failure, 1 HTTP 500 (asked again at once), 2 an empty answer, 3 an aborted one (2 and 3: episode again)"""
        return n // 37 % 4 if n % 37 == 0 else 0

    def handle(self, path, body=None) -> tuple:
        """(reply, HTTP status)"""
        if path == "/version":
            return {"version": "0.33.0"}, 200
        if path == "/v1/models":
            return {"data": [{"id": MODEL, "root": MODEL, "max_model_len": 16384}]}, 200
        if path == "/tokenize":
            return {"count": count(body["prompt"])}, 200
        with self.lock:
            self.n += 1
            bad = self.trouble and self.n < self.TROUBLE and "seed" in body and self.trouble_kind(self.n)
        if bad == 1:
            return {"error": "broken"}, 500
        text, finish = " " if bad == 2 else self.answer(body), "abort" if bad == 3 else self.finish
        return {"id": "x", "choices": [{"message": {"content": text}, "finish_reason": finish}],
                "usage": {"prompt_tokens": 10, "completion_tokens": 5}}, 200

    def ask(self, path, body=None, timeout=30):
        """In place of Server.ask: thousands of connections would use up the ports of the machine."""
        data, code = self.handle(path, body)
        if code != 200:
            raise OSError(f"HTTP {code}")
        return data

    def answer(self, body: dict) -> str:
        text = body["messages"][0]["content"]
        if "seed" not in body:
            return "OK"
        target = re.search(r"Goal: craft (.+?)\.", text).group(1)
        done = re.findall(r"Action \d+: '(.+?)'\]", text.split("You are now at step")[0]) if "You are now" in text else []
        plan = [a for a in T.expert_actions(self.world, target) if a not in done]
        skill = 0.85 if "wug" in text or "Final observation" in text else 0.6
        rng = random.Random(f"{body['seed']}")
        stuck = random.Random(target).random() > skill
        if stuck or rng.random() > 0.9:
            return rng.choice(["<action>craft 1 aox slab using 3 aox planks</action>", "no tag", "<action>get 1 wug</action>"])
        return f"<think>next</think><action>{plan[0]}</action>"


@pytest.fixture()
def fake(study, monkeypatch):
    monkeypatch.setattr(S.time, "sleep", lambda s: None)
    f = Fake(study.world)
    monkeypatch.setattr(S.Server, "ask", lambda self, *a, **k: f.ask(*a, **k))
    yield f
    f.http.shutdown()


TUNED = ("--tune-result", "https://example.org/tune")


def run(fake, recipes, out, chunk=1, command=COMMAND, name="run", tuned=TUNED):
    (path := out.parent / "serve.sh").write_text(command)
    return S.main([name, "--recipes", str(recipes), "--out", str(out), "--server-command", str(path), "--server", fake.url,
                   "--parallel", "8"] + (["--chunk", str(chunk), *tuned] if name == "run" else []))


def results(folder):
    return {k: (r["solved"], r["actions"], r["block_sha256"]) for k, r in S.read_records(folder).items() if not r["empty_repeats"]}


def test_the_fake_server_cannot_use_up_the_tries_of_one_episode():
    kinds = [Fake.trouble_kind(n) for n in range(1, Fake.TROUBLE)]
    assert {1, 2, 3} <= set(kinds) and sum(k in (2, 3) for k in kinds) < S.MAX_TRIES


def test_failures_interruption_and_replay(study, recipes, fake, tmp_path, monkeypatch):
    whole, cut = tmp_path / "whole", tmp_path / "cut"
    assert run(fake, recipes, whole) == 0
    errors = S.read_rows(whole, "errors")
    assert {"EmptyAnswer", "RuntimeError"} <= {x["error"].split("(")[0] for x in errors}
    _cfg, records, bad = S.check(study, whole)
    assert not bad and len(records) == len(study.jobs(1)) and {r["solved"] for r in records.values()} == {True, False}
    with gzip.open(whole / "answers.jsonl.gz", "rt") as f:
        answers = {tuple(x["key"]): x for x in map(json.loads, f)}
    assert all(len(answers[k]["answers"]) == r["steps"] for k, r in records.items())

    append, n = S.append, itertools.count(1)                     # Ctrl-C after ten episodes, then a line torn by a crash

    def stop_at_ten(path, row):
        append(path, row)
        if path.name == "records.jsonl" and next(n) == 10:
            raise KeyboardInterrupt
    monkeypatch.setattr(S, "append", stop_at_ten)
    assert run(fake, recipes, cut) == 3
    monkeypatch.setattr(S, "append", append)
    assert len(S.read_records(cut)) == 10
    with open(cut / "records.jsonl", "r+b") as f:
        f.truncate(f.seek(0, 2) - 25)
    assert run(fake, recipes, cut) == 0 and S.check(study, cut)[2] == []
    one, two = results(whole), results(cut)
    assert all(one[k] == two[k] for k in one.keys() & two.keys()) and len(one.keys() & two.keys()) > len(records) / 2
    assert run(fake, recipes, cut) == 0                     # nothing left to do

    assert S.main(["summary", "--recipes", str(recipes), str(whole)]) == 0
    summary = json.loads((whole / "summary.json").read_text())
    lost = sum(not r["solved"] for r in records.values())
    assert summary["cut_off_per_step"] == {**dict.fromkeys(S.CONDS, 0), **{f"{x} - {y}": 0 for x, y in S.PAIRS}}
    assert len(summary["lost_games"]) == lost and all(g["useless_steps"] for g in summary["lost_games"])
    with pytest.raises(SystemExit, match="another chunk|other settings"):
        run(fake, recipes, whole, chunk=2)

    rows = [json.loads(x) for x in (whole / "records.jsonl").read_text().splitlines()]          # a changed result is found
    changed = next(r for r in rows if not r["solved"] and r["cond"] == "syntax_hint")
    changed["solved"] = True
    next(r for r in rows if r["cond"] == "experience_memory")["memory_sources"].reverse()
    next(r for r in rows if r["cond"] == "placebo")["filler_lines"] += 1
    (whole / "records.jsonl").write_text("".join(json.dumps(r) + "\n" for r in rows[:-1]))
    bad = S.check(study, whole)[2]
    assert len(bad) == 4 and sum("replay" in x for x in bad) == 1 and sum("not the one of the plan" in x for x in bad) == 2

    odd = {**next(r for r in rows if r["solved"]), "cut_off": 49, "untagged_not_cut_off": 2}              # impossible counts
    (whole / "records.jsonl").write_text(json.dumps(odd) + "\n")
    assert any("answers without a command" in x for x in S.check(study, whole)[2])

    late = next(r for r in rows if r["solved"])                                  # a game won after the limit of 50 steps
    late["actions"], late["steps"] = ["inventory"] * (51 - late["steps"]) + late["actions"], 51
    (whole / "records.jsonl").write_text(json.dumps(late) + "\n")
    assert any("51 steps, allowed are 1 to 50" in x for x in S.check(study, whole)[2])


def test_torn_answers_are_repaired(recipes, fake, tmp_path, monkeypatch):
    """A crash while an entry of answers.jsonl.gz is written: its record is missing and the next start comes after it."""
    append, out = S.append, tmp_path / "c"

    def stop_at_ten(path, row):
        append(path, row)
        if path.name == "records.jsonl" and len(S.read_records(out)) == 10:
            raise KeyboardInterrupt
    monkeypatch.setattr(S, "append", stop_at_ten)
    assert run(fake, recipes, out) == 3
    monkeypatch.setattr(S, "append", append)
    with open(out / "answers.jsonl.gz", "ab") as f:
        f.write(gzip.compress(b'{"key": ["none", "x", 0]}\n')[:-4])
    assert run(fake, recipes, out) == 0
    with gzip.open(out / "answers.jsonl.gz", "rt") as f:
        kept = {(tuple(x["key"]), x["attempt"]) for x in map(json.loads, f)}
    assert kept == {(k, r["attempt"]) for k, r in S.read_records(out).items()}


def test_damaged_or_missing_answers_are_never_thrown_away(tmp_path, capsys):
    path, rows = tmp_path / "answers.jsonl.gz", [{"key": ["none", f"g{i}", 0], "attempt": 1} for i in range(4)]
    parts = [gzip.compress(json.dumps(x).encode() + b"\n") for x in rows]
    records = {tuple(x["key"]): x for x in rows}
    path.write_bytes(b"".join(parts))
    S.repair_answers(path, records)
    assert path.read_bytes() == b"".join(parts) and capsys.readouterr().err == ""
    S.repair_answers(path, {**records, ("none", "g9", 0): {"attempt": 1}})              # a record without its answers
    assert "no stored answers for 1 finished" in capsys.readouterr().err
    broken = parts[0][:-8] + bytes(4) + parts[0][-4:] + b"".join(parts[1:])              # damage in the middle
    path.write_bytes(broken)
    with pytest.raises(SystemExit, match="Nothing was changed"):
        S.repair_answers(path, records)
    assert path.read_bytes() == broken


def test_cut_off_answer_is_a_step_and_not_a_failure(study, fake, monkeypatch):
    """The only test over real HTTP."""
    monkeypatch.setattr(S.Server, "ask", REAL_ASK)
    server, game = S.Server(fake.url, MODEL), ("none", study.measured(1)[0], 0)
    assert server.info()["max_model_len"] == 16384 and server.count("two words") == 2 and server.problem(server.info()) is None
    fake.trouble, fake.answer, fake.finish = False, lambda body: "<think>2 + 2", "length"
    record, _answers = S.play(study, server, 1, game)
    assert (record["solved"], record["steps"], record["cut_off"], record["untagged_not_cut_off"]) == (False, 50, 50, 0)
    fake.finish = "abort"                                                          # the server broke off: no result at all
    with pytest.raises(RuntimeError, match="abort"):
        S.play(study, server, 1, game)
    fake.handle = lambda path, body=None: ({"error": "broken"}, 500)
    with pytest.raises(OSError):
        S.play(study, server, 1, game)


def test_wrong_server_or_settings_are_refused(recipes, fake, tmp_path):
    for command, why in ((COMMAND.replace("c2022", "d2022"), "revision"), (COMMAND.replace("bfloat16", "float16"), "precision"),
                         (COMMAND.replace("false", "true"), "thinking"),
                         (COMMAND.replace('false}', 'false, "enable_thinking": true}'), "thinking"),
                         (COMMAND + " --dtype float16", "--dtype more than once"),
                         (COMMAND + " --max_model_len=8192 --max-model-len 16384", "--max-model-len more than once"),
                         (COMMAND.replace("--revision", "\n# --revision"), "revision"),
                         (COMMAND.replace(S.MODELS[MODEL]["revision"], "main") + f" # --revision {S.MODELS[MODEL]['revision']}",
                          "revision")):
        with pytest.raises(SystemExit, match=why):
            run(fake, recipes, tmp_path / "x", command=command)
    fake.answer = lambda body: "Let me think"
    with pytest.raises(SystemExit, match="thinking mode"):
        run(fake, recipes, tmp_path / "x")
    assert not (tmp_path / "x").exists()
    info = {"vllm": "0.33.0", "max_model_len": 16384}
    good = {**S.settings(1, MODEL, info, COMMAND), "tune_result": TUNED[1]}
    assert S.deviations(good) == [] == S.deviations({**good, "server_command": COMMAND + " # --dtype float16"})
    assert "stored server command" in S.deviations({**good, "server_command": COMMAND.replace("bfloat16", "float16")})[0]
    for text, ok in (("https://", False), ("https://example.org", False), ("0 of 80 tuning games solved", False),
                     ("12 of 80 tuning games solved", True), ("69 of 80 tuning games solved", False), ("6 of 8 tuning games solved", False)):
        assert (S.deviations({**good, "tune_result": text}) == []) == ok, text
    assert S.deviations(good) == [] and "less than 16384" in S.deviations({**good, "max_model_len": 8192})[0]
    assert "--tune-result" in S.deviations({**good, "tune_result": None})[0]
    small = "Qwen/Qwen3-4B-Instruct-2507-FP8"
    assert S.deviations(S.settings(1, small, info, f"--revision {S.MODELS[small]['revision']}")) == []


def test_tuning(recipes, study, fake, tmp_path, capsys):
    fake.trouble, fake.answer = False, lambda body: "<action>inventory</action>" if "seed" in body else "OK"
    assert run(fake, recipes, tmp_path / "t", name="tune") == 4
    assert "too hard" in capsys.readouterr().out and len(S.read_records(tmp_path / "t")) == 80
    assert {k[1] for k in S.read_records(tmp_path / "t")} == set(study.tuning)
    with pytest.raises(SystemExit, match="0 of 80 tuning games"):                        # too hard: no chunk of the 9B model
        run(fake, recipes, tmp_path / "x", tuned=("--tune-result", str(tmp_path / "t")))
    with pytest.raises(SystemExit, match="--tune-result"):
        run(fake, recipes, tmp_path / "x", tuned=())
    with pytest.raises(SystemExit, match="neither the folder"):
        run(fake, recipes, tmp_path / "x", tuned=("--tune-result", "nowhere"))
    assert not (tmp_path / "x").exists()


def test_a_good_tuning_run_opens_the_chunks(recipes, study, fake, tmp_path, monkeypatch):
    expert, hard = fake.answer, {f"Goal: craft {t}." for t in study.tuning[::2]}
    fake.trouble = False
    fake.answer = lambda body: "no tag" if any(x in str(body) for x in hard) else expert(body)
    assert run(fake, recipes, tmp_path / "t", name="tune") == 0
    monkeypatch.setattr(S, "run_chunk", lambda a, chunk, study, server, cfg, out: cfg["tune_result"])
    assert re.fullmatch(r"\d\d of 80 tuning games solved",
                        run(fake, recipes, tmp_path / "x", tuned=("--tune-result", str(tmp_path / "t"))))


# --- the one test ----------------------------------------------------------------------------------------------------
def test_interval_counts_games_of_one_group_as_dependent():
    flat = [(i, d) for i, d in enumerate([1, 0, 0, -1, 1, 0, 1, 0] * 30)]
    single = S.interval(flat)
    mean = 0.25
    by_hand = 1.9699 * (sum((d - mean) ** 2 for _i, d in flat) / 239 / 240) ** 0.5
    assert single["mean"] == mean and single["ci95"][1] - mean == pytest.approx(by_hand, rel=1e-3)
    twice = S.interval([(i, d) for i, d in flat for _ in range(2)])            # a second, equal play adds no information
    assert twice["ci95"] == pytest.approx(single["ci95"]) and twice["games"] == 480


@pytest.mark.parametrize("mean, lo, hi, start, chosen", [
    (0.00, -0.03, 0.03, "the hint is enough", "syntax_hint"), (0.02, 0.01, 0.049, "the hint is enough", "syntax_hint"),
    (-0.05, -0.09, -0.01, "the hint is enough", "syntax_hint"), (0.08, 0.04, 0.12, "memory beats this", "experience_memory"),
    (0.05, 0.01, 0.09, "memory beats this hint", "experience_memory"), (0.04, 0.01, 0.07, "memory adds", "syntax_hint"),
    (0.04, 0.03, 0.05, "memory adds", "syntax_hint"), (0.04, -0.01, 0.09, "not settled", None),
    (0.02, -0.01, 0.05, "not settled", None)])
def test_decision_table(mean, lo, hi, start, chosen):
    answer, _decision, recommended = S.reading(mean, lo, hi)
    assert answer.startswith(start) and recommended == chosen


def made_up(study, rates):
    """Eight chunks in which a game is won if a fixed number of the game is below the rate of the condition."""
    chunks = []
    for c in range(1, 9):
        rs = {k: {"chunk": c, "cond": k[0], "target": k[1], "depth": 1, "steps": 1, "actions": ["inventory"],
                  "solved": random.Random(f"{c} {k[1]}").random() < rates[k[0]], "refused": 0, "cut_off": 0,
                  "untagged_not_cut_off": 0, "memory_sources": []} for k in study.jobs(c)}
        chunks.append(({"chunk": c, "model": MODEL, "vllm": str(c), "revision": "r"}, rs, []))
    return chunks


def test_decide(study):
    good = made_up(study, {"none": 0.4, "placebo": 0.5, "syntax_hint": 0.8, "experience_memory": 0.8})
    out = S.decide(study, good)
    assert out["answer"].startswith("the hint is enough") and out["control"] == "the hint beats the filler", out
    content = S.decide(study, made_up(study, {"none": 0.4, "placebo": 0.5, "syntax_hint": 0.5, "experience_memory": 0.8}))
    assert content["answer"] == "memory beats this hint" and "not shown" in content["control"]
    for chunks, why in ((good[:7], "needed 1-8"), (good[:7] + [(good[7][0], good[7][1], ["x"])], "failed the check"),
                        (good[:7] + [({**good[7][0], "revision": "other"}, *good[7][1:])], "different settings"),
                        ([({**c, "model": "other"}, r, b) for c, r, b in good], "not a registered model"),
                        (made_up(study, {"none": 0.9, "placebo": 0.9, "syntax_hint": 1, "experience_memory": 1}), "outside"),
                        (made_up(study, {"none": 0.4, "placebo": 0.6, "syntax_hint": 0.6, "experience_memory": 0.6}), "no gain")):
        out = S.decide(study, chunks)
        assert out["answer"] == "no registered answer" and any(why in p for p in out["problems"]), why
    for r in good[0][1].values():
        r["untagged_not_cut_off"] = 1 if r["cond"] == "syntax_hint" else 0
    assert any("answer format" in p for p in S.decide(study, good)["problems"])


def test_an_addition_worse_than_no_help_is_not_recommended(study):
    for rates, answer, chosen in (((0.8, 0.2, 0.3, 0.5), "memory beats this hint", "experience_memory"),
                                  ((0.8, 0.2, 0.5, 0.5), "the hint is enough", "syntax_hint")):
        out = S.decide(study, made_up(study, dict(zip(S.CONDS, rates))))
        assert out["answer"].startswith(answer) and out["decision"].startswith(f"{chosen} is not recommended")
    out = S.decide(study, made_up(study, dict(zip(S.CONDS, (0.4, 0.5, 0.5, 0.8)))))
    assert out["decision"].startswith("keep the memory")


def test_cut_offs_are_reported_and_noted_but_block_nothing(study):
    chunks = made_up(study, dict(zip(S.CONDS, (0.4, 0.5, 0.5, 0.8))))
    plain = S.decide(study, chunks)
    assert plain["answer"] == "memory beats this hint" and plain["cut_off_per_step"]["none"] == 0
    for _cfg, records, _bad in chunks:
        for r in records.values():
            r["steps"], r["cut_off"] = 100, {"syntax_hint": 10, "experience_memory": 7}.get(r["cond"], 0)
    shown = S.decide(study, chunks)                                                       # exactly 0.03 is not more than 0.03
    assert shown["answer"] == plain["answer"]
    assert shown["cut_off_per_step"]["experience_memory - syntax_hint"] == pytest.approx(-0.03)
    next(r for r in chunks[0][1].values() if r["cond"] == "syntax_hint")["cut_off"] += 1
    noted = S.decide(study, chunks)
    assert noted["answer"] == plain["answer"] + S.CUT_NOTE and noted["decision"] == plain["decision"]
    assert noted["problems"] == []


def test_format_gap_of_exactly_3_per_100_is_allowed():
    few, many = ([{"steps": 14000, "untagged_not_cut_off": n}] for n in (280, 700))
    assert 700 / 14000 - 280 / 14000 > 0.03                                                # the trap of floating point
    assert not S.differ_by_more(few, many, "untagged_not_cut_off", S.FORMAT_GAP)
    many[0]["untagged_not_cut_off"] += 1
    assert S.differ_by_more(few, many, "untagged_not_cut_off", S.FORMAT_GAP)


def test_different_models_or_files_are_not_put_together(study):
    good = made_up(study, dict(zip(S.CONDS, (0.4, 0.5, 0.8, 0.8))))
    for change in ({"model": "Qwen/Qwen3-4B-Instruct-2507-FP8"}, {"files_sha256": {"syntax_agent.py": "other"}}):
        with pytest.raises(SystemExit, match="not put together"):
            S.decide(study, good[:7] + [({**good[7][0], **change}, *good[7][1:])])


def test_causes_of_a_lost_game(study):
    r = {"target": "aox slab", "actions": ["craft 1 aox slab using 3 aox planks", "craft 6 aox_slab using 3 aox_planks",
                                           "get 1 aox_log", "get 1 aox log, 1 metal", "get 1 gold", "get 1 aox planks", "None",
                                           "craft 6 aox slab using 3 stone", "craft 4 aox planks using 1 aox log", "inventory"]}
    assert S.causes(study.world, r) == {
        "right recipe, wrong amount": 1, "wrong spelling of a name": 2, "several items in one get": 1,
        "an item that does not exist": 1, "tried to get an item that must be crafted": 1, "no command in the answer": 1,
        "an invented or other recipe": 1, "right recipe, ingredients missing": 1, "looked at the inventory": 1}


# --- the real recipes, if they are there -----------------------------------------------------------------------------
real = pytest.mark.skipif(not os.environ.get("TEXTCRAFT_RECIPES"), reason="TEXTCRAFT_RECIPES is not set")


@real
def test_real_games(monkeypatch):
    monkeypatch.setattr(T, "WORLD_SHA256", REAL_WORLD)
    study = S.Study(T.load_world(os.environ["TEXTCRAFT_RECIPES"]))
    w = study.world
    assert len(study.rest) == 508 and all(len(study.measured(c)) == 127 for c in range(1, 9))
    assert not {x for i in w.depth for x in i.split()} & set(S.INVENTED_WORDS)
    real_numbers = {(r.count, tuple(sorted(n for _i, n in r.ingredients))) for r in w.recipes.values()}
    assert not real_numbers & {(5, (3,)), (7, (4,)), (2, (5,))}
    leaks(study)


@real
def test_forecast(monkeypatch):
    import syntax_forecast
    monkeypatch.setattr(T, "WORLD_SHA256", REAL_WORLD)
    out = syntax_forecast.main(["--recipes", os.environ["TEXTCRAFT_RECIPES"]])
    assert out[1, 0]["the hint is enough"] > 0.8 and out[1, 0.127]["memory beats this hint"] > 0.99
