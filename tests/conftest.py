"""Skip tests that need git where git is not there, and say so.

Two markers, registered in pytest.ini:

- ``requires_git``: the test runs the ``git`` command-line tool, usually on a repository it creates under
  ``tmp_path``. It needs the tool, not this checkout's history.
- ``requires_git_history``: the test reads this repository's own history (``git show <commit>:<path>``,
  ``git rev-parse HEAD``, ``git ls-files``, a pinned commit). It needs the tool and a full, non-shallow ``.git``
  at the repository root.

Some environments have neither. The lab coordinator runs this suite in an isolated snapshot of the tree with no
``.git``, no network and no git binary in the image. There, 180 tests failed or errored for that reason alone, which
made the snapshot's baseline red while CI was green (audit A10-I8, 2026-12-07). The coordinator could not tell those
failures from new ones whenever its own baseline run was unavailable.

Where the environment is missing, a marked test is skipped with a reason that starts with ``requires_git:``. The
coordinator recognises that reason (its B74 rule) and reports such tests instead of counting them.

On CI (``CI`` set to anything but empty, ``0`` or ``false``) nothing is skipped: a CI runner without git or with a
shallow clone is broken, and the marked tests must fail loudly there. So a marker can never hide a test on CI.
"""

from __future__ import annotations

import os
import shutil
import subprocess
from functools import lru_cache
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


# A test file whose bytes a research manifest freezes (``scripts/pinned_files.py``) cannot take a decorator: the edit
# would fail the claim audit. Its tests that read this repository's history are marked here, by node id.
FROZEN_FILE_MARKS = {
    "tests/test_audit_foundation_delayed_reveal.py::test_counterfactual_fork_requires_same_prefix_and_incompatible_tasks":
        "requires_git_history",
    "tests/test_audit_foundation_delayed_reveal.py::test_frozen_delayed_reveal_audit_passes": "requires_git_history",
    "tests/test_audit_foundation_delayed_reveal.py::test_write_side_access_must_stay_inside_prefix_allowlist":
        "requires_git_history",
    "tests/test_validate_foundation_contract_construction.py::test_frozen_construction_passes": "requires_git_history",
    "tests/test_wmb_retrieval_bench.py::"
    "test_frozen_digests_once_filled_match_the_files_and_the_input_digests_are_the_ones_the_readme_states":
        "requires_git_history",
}


def _on_ci() -> bool:
    return os.environ.get("CI", "").strip().lower() not in ("", "0", "false", "no")


@lru_cache(maxsize=1)
def _git_missing() -> str | None:
    """Why the git tool cannot run here, or None."""
    if shutil.which("git") is None:
        return "requires_git: the git tool is not installed here"
    return None


def _git(*args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, timeout=60, check=False)


@lru_cache(maxsize=1)
def _history_missing() -> str | None:
    """Why this repository's history cannot be read here, or None."""
    missing = _git_missing()
    if missing:
        return missing
    # The .git of this repository, not of a directory above it (a snapshot may sit inside another checkout).
    if not (ROOT / ".git").exists():
        return "requires_git: this checkout has no .git (snapshot without history)"
    try:
        head = _git("rev-parse", "--verify", "-q", "HEAD^{commit}")
        shallow = _git("rev-parse", "--is-shallow-repository")
    except (OSError, subprocess.SubprocessError) as exc:
        return f"requires_git: git does not run here ({type(exc).__name__})"
    if head.returncode != 0:
        return "requires_git: the .git of this checkout has no readable HEAD commit"
    if shallow.stdout.strip() == "true":
        return "requires_git: this is a shallow clone; the pinned commits are not in it"
    return None


def pytest_collection_modifyitems(config: pytest.Config, items: list[pytest.Item]) -> None:
    for item in items:
        name = FROZEN_FILE_MARKS.get(item.nodeid)
        if name:
            item.add_marker(getattr(pytest.mark, name))
    if _on_ci():
        return
    for item in items:
        if item.get_closest_marker("requires_git_history") is not None:
            reason = _history_missing()
        elif item.get_closest_marker("requires_git") is not None:
            reason = _git_missing()
        else:
            continue
        if reason:
            item.add_marker(pytest.mark.skip(reason=reason))
