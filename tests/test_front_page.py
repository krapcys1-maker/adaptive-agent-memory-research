"""The front page must not recommend closed tasks.

README.md and START_HERE.md name no single task: a hand-written issue link goes stale the day the issue closes. They link
the status board (#84) and the cell board (#179), whose lists come from the open issues. To list a task there, label its
issue: `quick-start`, `no-gpu-needed` or `gpu-volunteer`, with `effort:S`, `effort:M` or `effort:L`; `status:blocked`
marks it as on hold and an assignee as taken.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BOARDS = {84, 179, 274}                   # standing issues: the status board, the cell board and the report
LINK = re.compile(r"(?<!\w)issues/(\d+)\b")
SHORT = re.compile(r"(?<![\w/&])#(\d+)\b")


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert m, f"section '{heading}' is missing"
    return m.group(1)


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def hand_written_tasks(text: str, short: bool = True) -> set[int]:
    """Issue numbers in the text, the standing boards excepted."""
    found = {int(n) for n in LINK.findall(text)}
    if short:
        found |= {int(n) for n in SHORT.findall(text)}
    return found - BOARDS


@pytest.mark.parametrize("name", ["README.md", "START_HERE.md"])
def test_the_help_section_links_both_boards(name):
    section = _section(_read(name), "Where to help now")
    assert {84, 179} <= {int(n) for n in LINK.findall(section)}
    assert "aamr-tasks" not in _read(name)          # the generated lists live on the boards only


@pytest.mark.parametrize("name, heading", [("README.md", "Where to help now"), ("README.md", "Open problems"),
                                           ("START_HERE.md", None)])
def test_no_hand_written_task_links(name, heading):
    text = _read(name)
    assert not hand_written_tasks(_section(text, heading) if heading else text), \
        "link the status board (#84) or label the issue instead; see the top of this file"


def test_contributing_links_no_single_task():
    assert not hand_written_tasks(_read("CONTRIBUTING.md"), short=False)


def test_the_check_sees_links_and_short_references():
    url = "https://github.com/o/r/issues/"
    assert hand_written_tasks(f"[try this]({url}176), #183, [#113](x), board #84, [all](../../issues/84)") == {
        176, 183, 113}
    assert hand_written_tasks("(recheck #289)") == {289} and hand_written_tasks("ask (#357)") == {357}
