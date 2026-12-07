"""The ``requires_git`` / ``requires_git_history`` markers skip a test only where git really is missing, say why with a
reason starting ``requires_git:``, and never skip anything on CI.

Each case runs pytest in a fresh directory that holds a copy of this repository's ``pytest.ini`` and
``tests/conftest.py`` and one small test file, so the real conftest decides, in a tree without ``.git``.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = """import pytest


@pytest.mark.requires_git
def test_tool():
    pass


@pytest.mark.requires_git_history
def test_history():
    pass


def test_plain():
    pass
"""


def _tree(tmp_path: Path) -> Path:
    tree = tmp_path / "snapshot"
    (tree / "tests").mkdir(parents=True)
    shutil.copyfile(ROOT / "pytest.ini", tree / "pytest.ini")
    shutil.copyfile(ROOT / "tests" / "conftest.py", tree / "tests" / "conftest.py")
    (tree / "tests" / "test_sample.py").write_text(SAMPLE, encoding="utf-8")
    return tree


def _run(tree: Path, *, git_on_path: bool, ci: str | None = None) -> dict[str, str]:
    env = {k: v for k, v in os.environ.items() if k != "CI" and not k.startswith("GIT_")}
    if not git_on_path:
        env["PATH"] = str(Path(sys.executable).parent)       # python only: no git binary
    if ci is not None:
        env["CI"] = ci
    out = subprocess.run(
        [sys.executable, "-m", "pytest", "-p", "no:cacheprovider", "-rA", "--no-fold-skipped",
         "-W", "error::pytest.PytestUnknownMarkWarning"],
        cwd=tree, env=env, capture_output=True, text=True, timeout=300, check=False,
    ).stdout
    status = {}
    for line in out.splitlines():
        for word in ("PASSED", "SKIPPED", "FAILED", "ERROR"):
            if line.startswith(word + " "):
                rest = line[len(word) + 1:]
                status[rest.split(" - ", 1)[0].split("::")[-1]] = word + (" " + rest.split(" - ", 1)[1] if " - " in rest else "")
    assert status, out
    return status


@pytest.mark.requires_git
def test_snapshot_without_git_history_skips_only_the_history_test(tmp_path):
    status = _run(_tree(tmp_path), git_on_path=True)
    assert status["test_tool"] == "PASSED"
    assert status["test_plain"] == "PASSED"
    assert status["test_history"].startswith("SKIPPED Skipped: requires_git: this checkout has no .git")


def test_snapshot_without_the_git_tool_skips_both_marked_tests(tmp_path):
    status = _run(_tree(tmp_path), git_on_path=False)
    assert status["test_plain"] == "PASSED"
    for name in ("test_tool", "test_history"):
        assert status[name].startswith("SKIPPED Skipped: requires_git: the git tool is not installed"), status


def test_nothing_is_skipped_on_ci(tmp_path):
    status = _run(_tree(tmp_path), git_on_path=False, ci="true")
    assert status == {"test_tool": "PASSED", "test_history": "PASSED", "test_plain": "PASSED"}
    status = _run(_tree(tmp_path / "off"), git_on_path=False, ci="false")    # CI=false is not CI
    assert status["test_tool"].startswith("SKIPPED")


def test_markers_are_registered():
    text = (ROOT / "pytest.ini").read_text(encoding="utf-8")
    assert "requires_git:" in text and "requires_git_history:" in text


@pytest.mark.requires_git_history                  # scripts/pinned_files.py reads manifests' history with git
def test_marks_by_node_id_name_existing_tests_in_frozen_files():
    """The node-id table may only stand in for a decorator where the file cannot be edited, and must not rot."""
    import ast
    import importlib.util

    spec = importlib.util.spec_from_file_location("aamr_tests_conftest", ROOT / "tests" / "conftest.py")
    conftest = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(conftest)
    assert conftest.FROZEN_FILE_MARKS
    for node, mark in conftest.FROZEN_FILE_MARKS.items():
        path, name = node.split("::")
        tree = ast.parse((ROOT / path).read_text(encoding="utf-8"))
        assert name in {n.name for n in tree.body if isinstance(n, ast.FunctionDef)}, node
        assert mark in ("requires_git", "requires_git_history"), node
    paths = sorted({n.split("::")[0] for n in conftest.FROZEN_FILE_MARKS})
    out = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / "pinned_files.py"), "--check", *paths],
        cwd=ROOT, capture_output=True, text=True, timeout=300, check=False,
    ).stdout
    for path in paths:                     # frozen now, or frozen once and drifted (still byte-checked)
        block = out.split(f"{path}: ", 1)[1].split("\ntests/", 1)[0]
        assert block.startswith("FROZEN") or "already drifted or superseded" in block, (path, block)
