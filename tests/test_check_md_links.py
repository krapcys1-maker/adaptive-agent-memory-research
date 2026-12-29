"""scripts/check_md_links.py: relative links and anchors of Markdown documents.

A small tree of invented documents, and one check of this repository's own entry documents.
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import check_md_links as links  # noqa: E402

GUIDE = """\
# Guide

## Set up `my_tool`: step 1, _then_ [step 2](other.md) & more
## Notes
## Notes
Two words
---------
<a id="Old-Name" name="older"></a>
```bash
# not a heading
```
<h2 align="center">Zażółć <b>it</b></h2>
"""

GOOD = """\
[file](docs/guide.md) [folder](docs) [space](docs/with%20space.md) [angle](<docs/with space.md> "title")
[own](#start) [long](docs/guide.md#set-up-my_tool-step-1-then-step-2--more) [again](docs/guide.md#notes-1)
[setext](docs/guide.md#two-words) [id](docs/guide.md#Old-Name) [name](docs/guide.md#older) [html](docs/guide.md#za%C5%BC%C3%B3%C5%82%C4%87-it)
[![image](docs/a(1).svg)](/docs/guide.md#guide) <img src="docs/a(1).svg?raw=true" alt="x"> [line](run.py#L10)
[web](https://example.org/no#where) [mail](mailto:a@example.org) [site](../../labels/kernel) [reference][ref]
`[code](missing-1.md)` <!-- [comment](missing-2.md) -->

~~~
[block](missing-3.md)
~~~

# Start

[ref]: docs/guide.md#notes
"""


@pytest.fixture()
def tree(tmp_path):
    root = tmp_path / "site" / "repo"
    (root / "docs").mkdir(parents=True)
    for name, text in {
        "docs/guide.md": GUIDE, "docs/with space.md": "", "docs/a(1).svg": "", "run.py": "", "README.md": GOOD,
    }.items():
        (root / name).write_text(text, encoding="utf-8")
    return root


def run(root: Path, capsys, *names: str) -> tuple[int, list[str]]:
    code = links.main(list(names) or ["README.md"], root)
    return code, capsys.readouterr().out.splitlines()


def test_links_that_github_resolves_are_accepted(tree, capsys):
    assert run(tree, capsys) == (
        0,
        ["0 broken of 16 relative links in 1 documents; 1 to pages of the GitHub site not checked"],
    )


@pytest.mark.parametrize(
    ("text", "target", "reason"),
    [
        ("[x](docs/gone.md)", "docs/gone.md", "no such file or folder"),
        ("[x](docs/Guide.md)", "docs/Guide.md", "no such file or folder"),
        ("[x]\n\n[x]: docs/gone.md", "docs/gone.md", "no such file or folder"),
        ('<a\n  href="docs/gone.md">x</a>', "docs/gone.md", "no such file or folder"),
        ("[![x](docs/gone.svg)](docs/guide.md)", "docs/gone.svg", "no such file or folder"),
        ("one ` alone\n \n[x](docs/gone.md) and ` again", "docs/gone.md", "no such file or folder"),
        ("[x](#nowhere)", "#nowhere", "no heading with the anchor '#nowhere'"),
        ("[x](docs/guide.md#notes-2)", "docs/guide.md#notes-2", "no heading with the anchor '#notes-2'"),
        ("[x](docs/guide.md#not-a-heading)", "docs/guide.md#not-a-heading", "no heading with the anchor '#not-a-heading'"),
        ("[x](docs#guide)", None, None),
    ],
)
def test_a_broken_link_is_reported_with_its_line(tree, capsys, text, target, reason):
    (tree / "page.md").write_text("# Page\n\n```\n[x](skipped.md)\n```\n" + text + "\n", encoding="utf-8")
    code, out = run(tree, capsys, "page.md")
    if target is None:
        assert (code, len(out)) == (0, 1)
        return
    line = 6 + text[: text.index(target)].count("\n")
    assert code == 1
    assert out[0] == f"page.md:{line}: {target}: {reason}"


def test_all_takes_every_tracked_document_but_the_experiment_records(tree, capsys):
    for name in ("docs/tracked.md", "docs/untracked.md", "data/lab/run/PLAN.md"):
        (tree / name).parent.mkdir(parents=True, exist_ok=True)
        (tree / name).write_text("[x](gone.md)\n", encoding="utf-8")
    subprocess.run(["git", "init", "-q"], cwd=tree, check=True)
    subprocess.run(["git", "add", "README.md", "docs/guide.md", "docs/tracked.md", "data"], cwd=tree, check=True)
    code, out = run(tree, capsys, "--all")
    assert code == 1
    assert out == [
        "docs/guide.md:3: other.md: no such file or folder",
        "docs/tracked.md:1: gone.md: no such file or folder",
        "2 broken of 18 relative links in 3 documents; 1 to pages of the GitHub site not checked",
    ]


def test_a_document_that_does_not_exist_is_an_error(tree, capsys):
    assert links.main(["gone.md"], tree) == 2
    assert "gone.md" in capsys.readouterr().err


def test_the_entry_documents_of_this_repository_have_no_broken_link(capsys):
    assert links.main([]) == 0, capsys.readouterr().out
