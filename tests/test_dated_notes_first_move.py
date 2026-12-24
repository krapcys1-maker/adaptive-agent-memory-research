"""The second dated-notes run: the versions differ only as the plan says, and the report follows the plays."""
import csv
import hashlib
import importlib.util
import json
from pathlib import Path

import pytest

TOOL = Path(__file__).resolve().parents[1] / "tools/alfworld_ladder/dated_notes/first_move.py"


@pytest.fixture(scope="module")
def tool():
    spec = importlib.util.spec_from_file_location("first_move", TOOL)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


@pytest.fixture(scope="module")
def agent(tool):
    return tool.module("alfworld_v6_agent", tool.ROOT / "tools/alfworld_ladder/v6/src/agent.py")


def test_plan_size(tool):
    jobs = list(tool.jobs())
    assert len(jobs) == len({(g["task"], v, r) for g, _, v, r in jobs}) == 180 * 8 * 2
    assert {r for *_, r in jobs[:1440]} == {1}


def test_known_versions_have_the_prompts_of_the_first_study(tool, agent):
    with (tool.DATA / "per_play.csv").open(encoding="utf-8", newline="") as f:
        first = {(r["task"], r["version"]): r["first_prompt_sha256"] for r in csv.DictReader(f) if r["moves"] == "4"}
    checked = 0
    for g, n, v, r in tool.jobs():
        if r == 1 and (g["task"], v) in first:
            p = tool.prompt(agent, g, [], g["observation"].split("\n\n", 1)[-1], tool.ending(agent, n, v))
            assert hashlib.sha256(p.encode()).hexdigest() == first[g["task"], v]
            checked += 1
    assert checked == 4 * 180


def test_new_versions_change_only_what_the_plan_says(tool, agent):
    for g, n, v, r in tool.jobs():
        if r == 2:
            continue
        e = lambda version: tool.ending(agent, n, version)
        if v == "order_said_oldest_first":
            assert e(v).replace(tool.OLDEST, "") == e("undated_oldest_first") != e(v)
        elif v == "order_said_newest_first":
            assert tool.shown_notes(n, v) == n["notes"]["undated_newest_first"] and e(v).count(tool.NEWEST) == 1
        elif v == "latest_marked_mixed":
            marked = [x for x in tool.shown_notes(n, v) if x.endswith(" (latest note).")]
            assert e(v).replace(" (latest note)", "") == e("undated_mixed") and len(marked) == 3
            assert f"- The {n['object']} was at {n['current']} (latest note)." in marked
            newest, seen = [], set()
            for x in n["notes"]["undated_newest_first"]:
                if (thing := x.split(" was at ")[0]) not in seen:
                    seen.add(thing)
                    newest.append(x[:-1] + " (latest note).")
            assert sorted(marked) == sorted(newest)
        elif v == "dated_mixed_no_warning":
            assert e("dated_mixed").replace(tool.WARNING, "") == e(v) != e("dated_mixed")


def test_play_goes_on_until_a_place_is_chosen(tool, agent, monkeypatch):
    g, n, v, r = next(j for j in tool.jobs() if j[2] == "dated_mixed")
    said = iter(["no action", "<action>look</action>", f"<action>go to {n['current']}</action>"])
    prompts = []
    monkeypatch.setattr(agent, "chat", lambda p, seed: (prompts.append(p) or next(said), 1, 0, "stop"))
    row = tool.play(agent, g, n, v, r)
    assert (row["result"], row["went_to"], len(row["answers"]), row["answers"][0]["valid"]) == ("current", n["current"], 3, False)
    assert g["invalid"] in prompts[1] and g["look"] in prompts[2] and prompts[2].endswith(tool.ending(agent, n, v))


def write(tool, path, result):
    rows = [{"task": g["task"], "version": v, "repeat": r, "result": result(g, v, r), "settings": {"model": "m"}, "answers": [{"valid": True, "finish": "stop"}]} for g, _, v, r in tool.jobs()]
    path.write_text("".join(json.dumps(x) + "\n" for x in rows), encoding="utf-8")
    return rows


def test_report_finds_a_built_in_difference_and_no_other(tool, tmp_path):
    rows = write(tool, tmp_path / "x.jsonl", lambda g, v, r: "current" if v == "order_said_oldest_first" or tool.number(g["task"]) % 2 else "old")
    text = {x.split(".")[0].strip(): x for x in tool.report(tmp_path / "x.jsonl") if x.startswith("  ")}
    assert text["1"].endswith("  difference") and text["2"].endswith("  difference")
    assert "+0.0" in text["3"] and text["3"].endswith("  the same") and text["4"].endswith("  the same")
    half = 100 * sum(x["result"] == "current" for x in rows if x["version"] == "dated_mixed") / 360
    assert f"{100 - half:+5.1f}" in text["1"]


def test_no_report_before_the_end(tool, tmp_path):
    rows = write(tool, tmp_path / "x.jsonl", lambda g, v, r: "current")
    (tmp_path / "x.jsonl").write_text("".join(json.dumps(x) + "\n" for x in rows[:-1]), encoding="utf-8")
    with pytest.raises(SystemExit, match="not every play"):
        tool.report(tmp_path / "x.jsonl")


def test_server_trouble_is_not_an_answer(tool, agent, monkeypatch, tmp_path):
    good = lambda p, seed: ("<action>go to " + "nowhere</action>", 1, 0, "stop")
    for broken in (("", 0, 1, None), ("half", 1, 0, "error")):
        monkeypatch.setattr(agent, "chat", lambda p, seed, broken=broken: broken)
        with pytest.raises(agent.ServerError):
            tool.play(agent, *next(tool.jobs()))
    monkeypatch.setattr(agent, "chat", lambda p, seed: ("", 0, 4, None))
    assert tool.play(agent, *next(tool.jobs()))["result"] == "none"
    monkeypatch.setattr(agent, "chat", good)
    assert tool.play(agent, *next(tool.jobs()), lambda: True) is None


def test_run_resumes_after_half_a_line_and_refuses_another_model(tool, agent, monkeypatch, tmp_path):
    out = tmp_path / "x.jsonl"
    real = tool.module
    monkeypatch.setattr(tool, "module", lambda name, path: agent if name == "alfworld_v6_agent" else real(name, path))
    monkeypatch.setattr(agent, "chat", lambda p, seed: ("<action>" + [x for x in p.split("'") if x.startswith("go to ")][seed % 3] + "</action>", 1, 0, "stop"))
    assert tool.run(out, 1) == 0
    whole = out.read_bytes()
    out.write_bytes(whole[:-40])
    assert tool.run(out, 1) == 0
    line = lambda raw: sorted(json.loads(x)["first_prompt_sha256"] for x in raw.splitlines())
    assert line(out.read_bytes()) == line(whole) and len(line(whole)) == 8 and out.with_name("x.jsonl.half").exists()
    first = tool.only_one(out)
    with pytest.raises(SystemExit, match="another run"):
        tool.run(out, 1)
    first.close()
    monkeypatch.setitem(agent.CFG, "model", "another")
    with pytest.raises(SystemExit, match="started with"):
        tool.run(out, 2)
