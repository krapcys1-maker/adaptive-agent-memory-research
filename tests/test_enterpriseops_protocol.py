"""Regression coverage for EnterpriseOps tool compatibility and replay boundary."""

from pathlib import Path
import sys
import sqlite3

import pytest

pytest.importorskip("pyarrow")
pytest.importorskip("httpx")

SCRIPTS = Path(__file__).resolve().parents[1] / "scripts" / "enterpriseops"
sys.path.insert(0, str(SCRIPTS))
try:
    from adapter_v2 import ARGUMENTS, evaluate_v2, rewrap_messages, strip_sql_prefix, wire_tools
    from allocation_v2 import render_pair, workflow
    from analyze import replay_clock
    from instrument import Task
finally:
    sys.path.remove(str(SCRIPTS))


def test_wraps_only_incompatible_root_and_preserves_choice_constraints():
    native = {"name": "search", "description": "Search", "input_schema": {"type": "object"}}
    original = {"type": "object", "anyOf": [{"required": ["text"]}, {"required": ["id"]}]}
    special = {"name": "update", "description": "Update record", "input_schema": original}
    tools, wrapped = wire_tools([native, special])

    assert tools[0] == native
    assert wrapped == {"update"}
    root = tools[1]["input_schema"]
    assert root["required"] == [ARGUMENTS]
    assert root["properties"][ARGUMENTS] == original
    assert "anyOf" not in root

    arguments = {"text": "test"}
    messages = [{"role": "assistant", "content": [
        {"type": "tool_use", "name": "update", "input": arguments, "id": "sample"}
    ]}]
    rewrapped = rewrap_messages(messages, wrapped)
    assert rewrapped[0]["content"][0]["input"] == {ARGUMENTS: arguments}
    assert messages[0]["content"][0]["input"] == arguments


def test_archived_verifier_accepts_leading_sql_comments(tmp_path):
    query = "/* audit */ -- exact widget\n SELECT count(*) FROM x"
    assert strip_sql_prefix(query) == "SELECT count(*) FROM x"
    clean = tmp_path / "source.sqlite3"
    db = sqlite3.connect(clean)
    db.execute("CREATE TABLE x (value INTEGER)")
    db.execute("INSERT INTO x VALUES (10)")
    db.commit()
    db.close()

    class GymWithArchivedState:
        def snapshot(self):
            return clean.read_bytes()

        def sql(self, stmt):
            assert stmt == "SELECT count(*) FROM x"
            return [{"count": 1}]

    task = Task("x", "calendar", "", "", (), "seed", "hash", {}, [{
        "validation_config": {"query": query, "expected_value": 1}
    }])
    solved, checks, _ = evaluate_v2(GymWithArchivedState(), task, tmp_path / "replay.sqlite3")
    assert solved and checks == [{"index": 0, "passed": True}]
    assert task.checks[0]["validation_config"]["query"] == query


def test_note_only_retains_procedure_and_equalizes_step_and_character_counts():
    first = workflow([
        {"name": "list_calendar_events", "arguments": {"title": "case-specific"}},
        {"name": "patch_event", "arguments": {"when": "2025-01-01"}},
        {"name": "get_calendar", "arguments": {}},
    ])
    second = workflow([
        {"name": "create_calendar", "arguments": {}},
        {"name": "watch_calendar_list", "arguments": {}},
    ])
    a, b = render_pair(first, second)
    assert "case-specific" not in a and "2025-01-01" not in a
    assert len(a.splitlines()) == len(b.splitlines()) == 2
    assert len(a) == len(b)


def test_replay_preserves_original_benchmark_time_window():
    query = "SELECT datetime('now', '-60 seconds')"
    anchored = replay_clock(query, "2026-12-04T14:42:17.166259+00:00")
    assert anchored == "SELECT datetime('2026-12-04 14:42:17.166259', '-60 seconds')"
    assert replay_clock("SELECT 'now'", "2026-12-04T14:42:17.166259+00:00") == "SELECT 'now'"
