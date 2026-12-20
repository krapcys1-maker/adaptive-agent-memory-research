"""The registered analysis of TEXTCRAFT-SYNTAX-V1 on Qwen3-4B (#427, PR #469) and the Qwen3.5-9B tune run (PR #459)
(paper/preprint-1/scripts/textcraft_syntax.py, after other_tasks.py).

The expected values are the ones in the description of PR #469, which NIA reproduced with `decide`, and in the README of
PR #459.
"""
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def values():
    sys.path.insert(0, str(ROOT / "paper/preprint-1/scripts"))
    try:
        import build_evidence as be
        import other_tasks
        import textcraft_syntax
        before = len(be.CHECKS)
        have = other_tasks.run(be)
        out = textcraft_syntax.run(be, have)
        assert all(c["ok"] for c in be.CHECKS[before:]), [c for c in be.CHECKS[before:] if not c["ok"]]
        return {**have, **out}
    finally:
        sys.path.pop(0)


def test_counts(values):
    assert (values["Syntax/chunks"], values["Syntax/groups"], values["Syntax/earlier"]) == ("8", "255", "300")
    assert values["Syntax/solve/none"] == "0.823"                           # 836 of 1,016 games without help


def test_registered_answer(values):
    assert (values["Syntax/memory-hint/diff"], values["Syntax/memory-hint/ci"]) == ("+0.010", "[-0.013, +0.033]")
    assert (values["Syntax/hint-placebo/diff"], values["Syntax/hint-placebo/ci"]) == ("+0.068", "[+0.044, +0.091]")
    assert values["Syntax/memory-none/diff"] == "+0.065" and values["Syntax/memory-placebo/diff"] == "+0.078"
    assert values["Syntax/answer"] == "the hint is enough" and values["Syntax/margin"] == "0.05"


def test_needed_step_split(values):
    assert (values["Syntax/step/n"], values["Syntax/nostep/n"]) == ("498", "518")
    assert (values["Syntax/step/won/memory"], values["Syntax/step/won/hint"]) == ("431", "410")
    assert (values["Syntax/nostep/won/memory"], values["Syntax/nostep/won/hint"]) == ("471", "482")
    assert (values["Syntax/step/memory-hint/diff"], values["Syntax/nostep/memory-hint/diff"]) == ("+0.042", "-0.021")


def test_other_planned_splits(values):
    assert (values["Syntax/batch/n"], values["Syntax/batch/won/memory"], values["Syntax/batch/won/hint"]) == ("518", "456", "450")
    assert (values["Syntax/single/n"], values["Syntax/single/won/memory"], values["Syntax/single/won/hint"]) == ("498", "446", "442")
    assert [values[f"Syntax/stage/{d}/n"] for d in "1234"] == ["282", "462", "250", "22"]
    assert [values[f"Syntax/stage/{d}/won/memory"] for d in "1234"] == ["270", "431", "197", "4"]
    assert [values[f"Syntax/stage/{d}/won/hint"] for d in "1234"] == ["276", "421", "188", "7"]


def test_tune_run_of_qwen35_9b(values):
    assert (values["Syntax/tune/won"], values["Syntax/tune/n"], values["Syntax/tune/share"]) == ("77", "80", "0.96")
    assert values["Syntax/band"] == "0.15--0.85"


def test_groups_hold_no_material_names():
    rows = (ROOT / "paper/preprint-1/data/textcraft_syntax_groups.csv").read_text(encoding="utf-8").splitlines()
    assert rows[0] == "target,group" and len(rows) == 509
    groups = [int(r.rsplit(",", 1)[1]) for r in rows[1:]]
    assert sorted(set(groups)) == list(range(1, 256))                       # numbers only, 255 groups
    assert all(g <= max(groups[:i], default=0) + 1 for i, g in enumerate(groups))   # numbered in order of the items


def test_decide_output_is_the_runners():
    printed = json.loads((ROOT / "paper/preprint-1/data/textcraft_syntax_decide_4b.json").read_text(encoding="utf-8"))
    assert printed["program"] == "textcraft-syntax-v1" and printed["problems"] == []
    assert printed["answer"] == "the hint is enough: memory leads by less than 5 points"
