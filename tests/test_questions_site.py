"""The question pages: numbers equal to the published packages, links that exist, and a site that builds."""
from __future__ import annotations

import re
import shutil
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
import build_site as B  # noqa: E402


def test_pages_agree_with_the_packages_and_link_to_existing_files():
    assert B.check() == []


@pytest.mark.parametrize("old, new", [("+22.3", "+32.3"), ("+15.5 to", "+16.5 to"), ("| 300 |", "| 301 |"),
                                      ("`retrieved_task`", "`retrieved_self`"), ("| +22.3 |", "| 22.3 |"),
                                      ("own-experience.md", "missing.md")])
def test_check_reports_a_wrong_number_or_link(tmp_path, monkeypatch, old, new):
    pages = tmp_path / "docs" / "questions"
    shutil.copytree(B.PAGES, pages)
    text = (pages / "README.md").read_text(encoding="utf-8")
    body = text.replace("](../../", f"]({ROOT.as_posix()}/").replace("](../", f"]({ROOT.as_posix()}/docs/")
    (pages / "README.md").write_text(body, encoding="utf-8")
    for other in (p for p in pages.glob("*.md") if p.name != "README.md"):
        other.write_text('---\ntitle: "t"\ndescription: "d"\n---\n', encoding="utf-8")
    monkeypatch.setattr(B, "PAGES", pages)
    assert B.check() == []
    lines = body.splitlines()
    at = next(i for i, x in enumerate(lines) if old in x and (x.startswith("| [RULE-V2]") or old.endswith(".md")))
    lines[at] = lines[at].replace(old, new)
    (pages / "README.md").write_text("\n".join(lines), encoding="utf-8")
    assert len(B.check()) == 1


def test_contributed_and_side_study_numbers_are_in_their_sources():
    """Numbers outside the checked tables, quoted from packages that use another table format."""
    quoted = {
        "data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md": [
            "+0.157 | [+0.081, +0.233]", "+0.077 | [+0.018, +0.136]", "−0.053 | [−0.125, +0.018]", "+0.040 [−0.017, +0.097]",
            "= +0.180"],
        "data/lab/stale-notes-v1/README.md": [
            "+47.4 [+38.5, +56.3]", "+11.5 [+4.3, +18.8]", "+66.0 [+57.1, +74.6]", "152/156", "124/156"],
        "data/lab/autolab-alfworld-api-haiku-rule-v2/README.md": ["retrieved_task-none | +0.123"],
        "docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md": [
            "+0.200 | [+0.091, +0.308]", "+0.260 | [+0.155, +0.366]"],
        "docs/11-research-laboratory/errata/2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md": [
            "+0.221 | [+0.100, +0.343]"],
    }
    for path, parts in quoted.items():
        text = (ROOT / path).read_text(encoding="utf-8")
        assert [p for p in parts if p not in text] == [], path


def test_site_has_one_described_page_per_question_and_no_dead_relative_link(tmp_path):
    out = tmp_path / "site"
    urls = B.build(out)
    pages = {p.name: p.read_text(encoding="utf-8") for p in out.glob("*.html")}
    assert len(urls) == len(pages) == len(list(B.PAGES.glob("*.md"))) and "index.html" in pages
    assert len({re.search("<title>(.+?)</title>", t)[1] for t in pages.values()}) == len(pages)
    for name, text in pages.items():
        assert text.count("<h1>") == 1 and text.count('name="description"') == 1 and "---" not in text, name
        for href in re.findall(r'href="([^"]+)"', text):
            assert href.startswith(("https://", "#")) or href == "./" or href.split("#")[0] in pages, (name, href)
    sitemap = (out / "sitemap.xml").read_text(encoding="utf-8")
    assert all(f"<loc>{u}</loc>" in sitemap for u in urls) and (out / "preview.png").exists()
