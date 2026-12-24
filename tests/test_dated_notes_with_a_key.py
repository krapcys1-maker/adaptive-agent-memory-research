"""The run with an API key, against a stand-in server: the key stays out of the files, the limit holds, the check finds changes."""
import http.server
import importlib.util
import json
import re
import threading
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools/alfworld_ladder/dated_notes/with_a_key.py"
KEY = "sk-test-0123456789"


@pytest.fixture()
def tool(monkeypatch):
    spec = importlib.util.spec_from_file_location("with_a_key", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    monkeypatch.setattr(m.time, "sleep", lambda s: None)
    monkeypatch.setenv("NOTES_KEY", KEY)
    return m


@pytest.fixture()
def server():
    class Handler(http.server.BaseHTTPRequestHandler):
        seen, answer = [], None

        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            self.seen.append((self.headers["Authorization"], body))
            code, reply = type(self).answer(body, len(self.seen))
            data = json.dumps(reply).encode()
            self.send_response(code)
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *a):
            pass

    Handler.seen = []
    s = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=s.serve_forever, daemon=True).start()
    yield Handler, f"http://127.0.0.1:{s.server_port}/v1"
    s.shutdown()
    s.server_close()


def good(body, n):
    go = re.findall(r"'(go to [^']+)'", body["messages"][0]["content"])
    return 200, {"model": "stand-in", "usage": {"prompt_tokens": 600, "completion_tokens": 50, "total_tokens": 650},
                 "choices": [{"finish_reason": "stop", "message": {"content": f"<think>{KEY}</think><action>{go[n % len(go)]}</action>"}}]}


def start(tool, url, out, *more, games=("--games", "1")):
    return tool.main(["run", str(out), "--base-url", url, "--model", "m", "--key-env", "NOTES_KEY", "--price-in", "0.1", "--price-out", "0.4", *games, *more])


def spent(out):
    return sum(json.loads(x).get("usd", 0) for x in Path(str(out) + ".spent").read_text(encoding="utf-8").splitlines())


def reply(content="<action>go to nowhere</action>", finish="stop", **more):
    return 200, {"model": "stand-in", "usage": {"prompt_tokens": 600, "completion_tokens": 50}, "choices": [{"finish_reason": finish, "message": {"content": content}}], **more}


def test_a_run_its_cost_and_its_check(tool, server, tmp_path, capsys):
    handler, url = server
    handler.answer = staticmethod(good)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1") == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 8 == len(handler.seen) and handler.seen[0][0] == "Bearer " + KEY
    assert "min_tokens" not in handler.seen[0][1] and rows[0]["settings"]["endpoint"] == "127.0.0.1"
    assert spent(out) == pytest.approx(8 * (600 * 0.1 + 50 * 0.4) / 1e6)
    assert KEY not in capsys.readouterr().out and not any(KEY in f.read_text(encoding="utf-8") for f in tmp_path.iterdir())
    assert start(tool, url, out, "--max-usd", "1") == 0 and len(handler.seen) == 8
    assert tool.main(["check", str(out)]) == 3 and "NOT COMPLETE" in capsys.readouterr().out
    rows[3]["result"] = "current" if rows[3]["result"] != "current" else "old"
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert tool.main(["check", str(out)]) == 1


def test_the_limit_holds_also_after_a_new_start(tool, server, tmp_path, capsys):
    handler, url = server
    handler.answer = staticmethod(good)
    out = tmp_path / "o.jsonl"
    limit = 0.0011                                               # room for one request at its upper bound, then for a few more
    for _ in range(3):
        assert start(tool, url, out, "--max-usd", str(limit), "--workers", "1") == 5
    assert 0 < spent(out) <= limit and "the spending limit" in capsys.readouterr().out and len(handler.seen) < 8


def test_a_refused_key_stops_the_run_and_costs_nothing(tool, server, tmp_path, capsys):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (401, {"error": {"message": f"bad key {KEY}"}}))
    assert start(tool, url, tmp_path / "o.jsonl", "--max-usd", "1", "--workers", "1") == 5
    text = capsys.readouterr().out
    assert len(handler.seen) == 1 and "the key was refused" in text and KEY not in text
    assert spent(tmp_path / "o.jsonl") == pytest.approx(0)


def test_a_short_failure_is_tried_again_and_stays_paid(tool, server, tmp_path):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (503, {}) if n == 1 else good(body, n))
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 0
    assert len(handler.seen) == 9
    assert spent(out) > 9 * (600 * 0.1 + 50 * 0.4) / 1e6


def test_a_model_cut_off_before_its_answer_stops_the_run(tool, server, tmp_path, capsys):
    handler, url = server
    silent = {"usage": {"prompt_tokens": 600, "completion_tokens": 50}, "choices": [{"finish_reason": "length", "message": {"content": ""}}]}
    handler.answer = staticmethod(lambda body, n: (200, silent))
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 5
    assert not out.exists() and len(handler.seen) == 1 and "answered nothing" in capsys.readouterr().out


def test_four_empty_answers_are_an_answer_as_in_the_first_program(tool, server, tmp_path):
    handler, url = server
    empty = {"usage": {"prompt_tokens": 600, "completion_tokens": 1}, "choices": [{"finish_reason": "stop", "message": {"content": ""}}]}
    handler.answer = staticmethod(lambda body, n: (200, empty) if n <= 4 else good(body, n))
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 0
    first = json.loads(out.read_text(encoding="utf-8").splitlines()[0])
    assert first["answers"][0]["text"] == "" and first["answers"][0]["empty_before"] == 4 and not first["answers"][0]["valid"] and first["answers"][1]["valid"]
    assert tool.main(["check", str(out)]) == 3


def test_without_games_the_whole_plan_is_played(tool, tmp_path, monkeypatch, capsys):
    def send(self, prompt, seed):
        assert self.purse.reserve(1e-6)
        self.purse.settle(answer=1)
        place = re.findall(r"'(go to [^']+)'", prompt)[0]
        return f"<action>{place}</action>", "stop"

    monkeypatch.setattr(tool.Endpoint, "send", send)
    out = tmp_path / "o.jsonl"
    assert start(tool, "http://127.0.0.1:9/v1", out, "--max-usd", "1", "--workers", "16", games=()) == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len({(r["task"], r["version"], r["repeat"]) for r in rows}) == 2880 and {r["repeat"] for r in rows} == {1, 2}
    assert tool.main(["check", str(out)]) == 0 and "good and complete" in capsys.readouterr().out
    assert len(tool.MOVE.report(out)) > 10


def test_the_limit_holds_with_several_workers_and_a_timeout_stays_paid(tool, server, tmp_path):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (408, {}))
    out = tmp_path / "o.jsonl"
    limit = 0.0031
    for _ in range(3):
        assert start(tool, url, out, "--max-usd", str(limit), "--workers", "4") == 5
    most = sum((len(b["messages"][0]["content"].encode()) + 64 + len("{}")) * 0.1 + 2048 * 0.4 for _, b in handler.seen) / 1e6
    assert 0 < len(handler.seen) <= 3 and most <= limit and spent(out) == pytest.approx(most)


def test_no_run_without_the_file_of_what_was_spent(tool, server, tmp_path):
    handler, url = server
    handler.answer = staticmethod(good)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1") == 0
    kept = (tmp_path / "o.jsonl.spent").read_text(encoding="utf-8")
    for text in (None, kept.splitlines()[0] + "\n"):
        (tmp_path / "o.jsonl.spent").unlink()
        if text:
            (tmp_path / "o.jsonl.spent").write_text(text, encoding="utf-8")
        with pytest.raises(SystemExit, match="what was spent is not known"):
            start(tool, url, out, "--max-usd", "1", games=("--games", "2"))
        (tmp_path / "o.jsonl.spent").touch()
    assert len(handler.seen) == 8


@pytest.mark.parametrize("answer", [reply(None, "error"), reply(None, "content_filter"), reply(finish=None), (200, {"error": {"message": "x"}})])
def test_an_error_is_not_an_answer_of_the_model(tool, server, tmp_path, answer):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: answer)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 5 and not out.exists()


@pytest.mark.parametrize("choices", [{"a": 1}, [{}], [{"message": "x"}], [{"finish_reason": "stop", "message": {"content": 5}}], []])
def test_an_unknown_form_stops_at_once(tool, server, tmp_path, capsys, choices):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (200, {"choices": choices}))
    assert start(tool, url, tmp_path / "o.jsonl", "--max-usd", "1", "--workers", "1") == 5
    assert len(handler.seen) == 1 and "form this program does not know" in capsys.readouterr().out


def test_text_in_parts_is_read(tool, server, tmp_path):
    handler, url = server
    def parts(body, n):
        code, j = good(body, n)
        j["choices"][0]["message"]["content"] = [{"type": "text", "text": j["choices"][0]["message"]["content"]}]
        return code, j
    handler.answer = staticmethod(parts)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1") == 0
    assert all(json.loads(x)["went_to"] for x in out.read_text(encoding="utf-8").splitlines())


def test_another_model_behind_the_name_stops_the_run_and_no_key_is_shown(tool, server, tmp_path, capsys):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (200, {**good(body, n)[1], "model": ("x" * 95 + KEY) if n <= 3 else "other"}))
    assert start(tool, url, tmp_path / "o.jsonl", "--max-usd", "1", "--workers", "1") == 5
    text = capsys.readouterr().out + (tmp_path / "o.jsonl.spent").read_text(encoding="utf-8")
    assert len(handler.seen) == 4 and "names another model" in text and KEY[:4] not in text


@pytest.mark.parametrize("change", [{"text": "", "finish": "length"}, {"text": "", "finish": "stop"}, {"empty_before": -1}, {"empty_before": 4}, {"finish": "content_filter"}])
def test_the_check_refuses_answers_no_run_can_save(tool, server, tmp_path, change):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: good(body, n) if n % 2 else reply("nothing useful"))
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    row = next(r for r in rows if len(r["answers"]) > 1)
    assert not row["answers"][0]["valid"] and tool.main(["check", str(out)]) == 3
    row["answers"][0].update(change)
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert tool.main(["check", str(out)]) == 1


def test_a_refusal_is_the_answer_of_the_model_and_a_filter_stops_the_run(tool, server, tmp_path, capsys):
    handler, url = server
    def no(body, n):
        j = reply(None)[1]
        j["choices"][0]["message"]["refusal"] = "I cannot help with that"
        return (200, j) if n == 1 else good(body, n)
    handler.answer = staticmethod(no)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 0
    first = json.loads(out.read_text(encoding="utf-8").splitlines()[0])["answers"][0]
    assert first["text"] == "I cannot help with that" and not first["valid"] and first["empty_before"] == 0
    n = len(handler.seen)
    handler.answer = staticmethod(lambda body, n: reply("x", "content_filter"))
    assert start(tool, url, tmp_path / "p.jsonl", "--max-usd", "1", "--workers", "1") == 5
    assert len(handler.seen) == n + 1 and "a filter of the provider" in capsys.readouterr().out


@pytest.mark.parametrize("extra", [{"provider": {"api_key": KEY}}, {"provider": {"order": [KEY]}}, {"chat_template_kwargs": {"documents": "x" * 200}},
                                   {"chat_template_kwargs": {"documents": [{"text": "a"}]}}, {"max_tokens": 9}])
def test_extra_carries_no_key_and_no_texts(tool, tmp_path, extra):
    with pytest.raises(SystemExit) as e:
        start(tool, "http://127.0.0.1:9/v1", tmp_path / "o.jsonl", "--max-usd", "1", "--extra", json.dumps(extra))
    assert KEY not in str(e.value) and not list(tmp_path.iterdir())


@pytest.mark.parametrize("settings", [{}, {"temperature": 0}, {"seeds": "other"}, {"model": ""}])
def test_the_check_wants_the_settings_of_the_plan(tool, server, tmp_path, capsys, settings):
    handler, url = server
    handler.answer = staticmethod(good)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1") == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    for r in rows:
        r["settings"] = {**r["settings"], **settings} if settings else {}
    out.write_text("".join(json.dumps(r) + "\n" for r in rows), encoding="utf-8")
    assert tool.main(["check", str(out)]) == 1 and "not the settings of the plan" in capsys.readouterr().out
