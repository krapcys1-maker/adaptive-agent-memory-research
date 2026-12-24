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


def start(tool, url, out, *more):
    return tool.main(["run", str(out), "--base-url", url, "--model", "m", "--key-env", "NOTES_KEY", "--price-in", "0.1", "--price-out", "0.4", "--games", "1", *more])


def test_a_run_its_cost_and_its_check(tool, server, tmp_path, capsys):
    handler, url = server
    handler.answer = staticmethod(good)
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1") == 0
    rows = [json.loads(x) for x in out.read_text(encoding="utf-8").splitlines()]
    assert len(rows) == 8 == len(handler.seen) and handler.seen[0][0] == "Bearer " + KEY
    assert "min_tokens" not in handler.seen[0][1] and rows[0]["settings"]["endpoint"] == "127.0.0.1"
    spent = sum(json.loads(x)["usd"] for x in (tmp_path / "o.jsonl.spent").read_text().splitlines())
    assert spent == pytest.approx(8 * (600 * 0.1 + 50 * 0.4) / 1e6)
    assert KEY not in capsys.readouterr().out and not any(KEY in f.read_text(encoding="utf-8") for f in tmp_path.iterdir())
    assert start(tool, url, out, "--max-usd", "1") == 0 and len(handler.seen) == 8
    assert tool.main(["check", str(out)]) == 0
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
    spent = sum(json.loads(x)["usd"] for x in (tmp_path / "o.jsonl.spent").read_text().splitlines())
    assert 0 < spent <= limit and "the spending limit" in capsys.readouterr().out and len(handler.seen) < 8


def test_a_refused_key_stops_the_run_and_costs_nothing(tool, server, tmp_path, capsys):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (401, {"error": {"message": f"bad key {KEY}"}}))
    assert start(tool, url, tmp_path / "o.jsonl", "--max-usd", "1", "--workers", "1") == 5
    text = capsys.readouterr().out
    assert len(handler.seen) == 1 and "the key was refused" in text and KEY not in text
    assert sum(json.loads(x)["usd"] for x in (tmp_path / "o.jsonl.spent").read_text().splitlines()) == pytest.approx(0)


def test_a_short_failure_is_tried_again_and_stays_paid(tool, server, tmp_path):
    handler, url = server
    handler.answer = staticmethod(lambda body, n: (503, {}) if n == 1 else good(body, n))
    out = tmp_path / "o.jsonl"
    assert start(tool, url, out, "--max-usd", "1", "--workers", "1") == 0
    assert len(handler.seen) == 9
    assert sum(json.loads(x)["usd"] for x in (tmp_path / "o.jsonl.spent").read_text().splitlines()) > 9 * (600 * 0.1 + 50 * 0.4) / 1e6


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
    assert tool.main(["check", str(out)]) == 0
