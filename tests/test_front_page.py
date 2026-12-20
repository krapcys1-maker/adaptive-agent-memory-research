"""The front page must not recommend closed tasks.

The task lists in README.md and START_HERE.md are generated from the open issues, between the `aamr-tasks` markers,
and updated at least once a day by the project's assistant (NIA). A hand-written issue link next to them goes stale the
day the issue closes, so this test refuses one. To list a task, label its issue: `quick-start`, `no-gpu-needed` or
`gpu-volunteer`, with `effort:S`, `effort:M` or `effort:L`; `status:blocked` marks it as on hold and an assignee as
taken.
"""
from __future__ import annotations

import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
BOARDS = {84, 179, 274}                   # standing issues: the status board, the cell board and the report
BLOCK = re.compile(r"<!-- aamr-tasks:start\b[^\n]*?-->.*?<!-- aamr-tasks:end -->", re.S)
LINK = re.compile(r"(?<!\w)issues/(\d+)\b")
SHORT = re.compile(r"(?<![\w/&])#(\d+)\b")


def _section(text: str, heading: str) -> str:
    m = re.search(rf"^## {re.escape(heading)}\n(.*?)(?=^## |\Z)", text, re.S | re.M)
    assert m, f"section '{heading}' is missing"
    return m.group(1)


def _read(name: str) -> str:
    return (ROOT / name).read_text(encoding="utf-8").replace("\r\n", "\n")


def hand_written_tasks(text: str, short: bool = True) -> set[int]:
    """Issue numbers outside the generated block, the standing boards excepted."""
    rest = BLOCK.sub("", text)
    found = {int(n) for n in LINK.findall(rest)}
    if short:
        found |= {int(n) for n in SHORT.findall(rest)}
    return found - BOARDS


@pytest.mark.parametrize("name", ["README.md", "START_HERE.md"])
def test_exactly_one_generated_task_block(name):
    text = _read(name)
    assert text.count("<!-- aamr-tasks:start") == text.count("<!-- aamr-tasks:end -->") == len(BLOCK.findall(text)) == 1
    assert BLOCK.search(text).group(0) in _section(text, "Where to help now")
    assert re.search(r"as of \d{4}-\d{2}-\d{2}", BLOCK.search(text).group(0))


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
    block = f"<!-- aamr-tasks:start (x) -->\n- [a]({url}5) (#5)\n<!-- aamr-tasks:end -->"
    assert hand_written_tasks(block) == set()
    assert hand_written_tasks(f"{block}\n[try this]({url}176), #183, [#113](x), board #84, [all](../../issues/84)") == {
        176, 183, 113}
    assert hand_written_tasks("(recheck #289)") == {289} and hand_written_tasks("ask (#357)") == {357}
