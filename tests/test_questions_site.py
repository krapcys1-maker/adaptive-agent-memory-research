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


@pytest.mark.parametrize("old, new", [("+22.3", "+32.3"), ("+15.5 to", "+16.5 to"), ("· 300 games", "· 301 games"),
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


QWEN = "data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/README.md"
STALE = "data/lab/stale-notes-v1/README.md"
RULE = "data/lab/autolab-alfworld-api-haiku-rule-v2/README.md"
ERR = "docs/11-research-laboratory/errata/"
COMPOUND, SWAP = (f"{ERR}2026-12-13-textcraft-api-haiku-{x}-target-clustering.md" for x in ("compound-v1b", "rt-swap-v1"))


@pytest.mark.parametrize("page, said, source, published", [
    ("rules-or-examples", "padded rule by 15.7 points (+8.1 to +23.3)", QWEN, "`retrieved_task` − `type_rule` | +0.157 | [+0.081, +0.233]"),
    ("rules-or-examples", "bare rule they won by 13.3 points in Qwen3-4B", QWEN, "`retrieved_task` − `type_rule_bare` is within the tolerance: +0.133"),
    ("rules-or-examples", "7.7 points over no memory (+1.8 to +13.6)", QWEN, "`type_rule_bare` − `none` | +0.077 | [+0.018, +0.136]"),
    ("rules-or-examples", "4.0 points (−1.7 to +9.7)", QWEN, "`retrieved_task` − `type_rule` is +0.040 [−0.017, +0.097]"),
    ("rules-or-examples", "12.0 points (+6.2 to +17.8)", QWEN, "`retrieved_task` − `placebo` stays positive at +0.120 [+0.062, +0.178]"),
    ("own-experience", "beat the placebo, by 18.0 points", QWEN, "`retrieved_self` − `placebo` = +0.180"),
    ("own-experience", "5.3 points lower, with an interval from −12.5 to +1.8", QWEN, "`retrieved_self` − `retrieved_task` | −0.053 | [−0.125, +0.018]"),
    ("placebo-control", "22.3 points over the placebo and 12.3 over no memory", RULE, "retrieved_task-none | +0.123"),
    ("placebo-control", "registered for EM7 gives +3.0 to +13.0", "data/lab/autolab-textcraft-m5-em7/README.md", "placebo − none | descriptive | +0.080 | [+0.030, +0.130]"),
    ("irrelevant-examples", "V5B | +15.4 | [+3.5 to +27.3]", f"{ERR}2026-11-19-alfworld-ladder-r4-v5b-secondary-contrast.md", "+0.154 | 0.393 | [+0.035, +0.273]"),
    ("irrelevant-examples", "COMPOUND | +20.0 | +9.1 to +30.8", COMPOUND, "`experience_memory` − `mismatched_target` | +0.200 | [+0.091, +0.308]"),
    ("irrelevant-examples", "−5.0 to +17.3 in [COMPOUND]", COMPOUND, "`mismatched_target` − `placebo` | +0.060 | [−0.050, +0.173]"),
    ("irrelevant-examples", "RT-SWAP ³ | +22.1 | +10.0 to +34.3", SWAP, "`retrieved_task` − `mismatched_target` | +0.221 | [+0.100, +0.343]"),
    ("irrelevant-examples", "+19.2 (+8.0 to +30.1)", SWAP, "`retrieved_task` − `mismatched_target` | +0.192 | [+0.080, +0.301]"),
    ("irrelevant-examples", "−11.4 to +17.1 in [RT-SWAP]", SWAP, "`mismatched_target` − `placebo` | +0.029 | [−0.114, +0.171]"),
    ("irrelevant-examples", "+5.3 points (−1.5 to +12.2)", "data/lab/autolab-alfworld-api-haiku-hard-v1/README.md", "mismatched_type-none | +0.053 | [-0.015, +0.122]"),
    ("outdated-memory", "Claude Haiku | 66.0 points | 57.1 to 74.6", STALE, "+66.0 [+57.1, +74.6] support |"),
    ("outdated-memory", "Gemma 4 12B | 47.4 points | 38.5 to 56.3", STALE, "with the stale note | +47.4 [+38.5, +56.3]"),
    ("outdated-memory", "Qwen3.5 9B | 11.5 points | 4.3 to 18.8", STALE, "support | +11.5 [+4.3, +18.8]"),
    ("outdated-memory", "152 of 156 stale tasks, against 124 of 156", STALE, "152/156"),
])
def test_numbers_in_the_text_are_in_their_sources(page, said, source, published):
    """Numbers outside the checked tables: the words on the page and the line of the source, side by side."""
    plain = lambda p: re.sub(r"\s+", " ", (ROOT / p).read_text(encoding="utf-8"))
    assert said in plain(f"docs/questions/{page}.md") and published in plain(source)


def test_numbers_calculated_for_the_pages():
    import csv
    def solved(name):
        out = {}
        with (ROOT / f"data/lab/autolab-alfworld-{name}/per_unit.csv").open(encoding="utf-8") as f:
            for r in csv.DictReader(f):
                out.setdefault(r["arm"], {})[r["unit"].partition("~")[2]] = r
        return out
    def diff(d, a, b):
        v = [int(d[a][g]["solved"]) - int(d[b][g]["solved"]) for g in d[a]]
        m = sum(v) / len(v)
        half = 1.96 * (sum((x - m) ** 2 for x in v) / (len(v) - 1) / len(v)) ** .5
        return [f"{x * 100:+.1f}" for x in (m, m - half, m + half)]
    hard, rule, rep, v5b = (solved(x) for x in ("api-haiku-hard-v1", "api-haiku-rule-v2", "api-haiku-rep-t20-v1b", "ladder-r4-v5b"))
    page = lambda n: re.sub(r"\s+", " ", (B.PAGES / f"{n}.md").read_text(encoding="utf-8").replace("−", "-"))
    d, lo, hi = diff(hard, "retrieved_task", "mismatched_type")
    assert f"| HARD ⁴ | {d} | {lo} to {hi} |" in page("irrelevant-examples")
    assert "180 of the 201 games of V5B" in page("irrelevant-examples") and "180 of the 201 games of V5B" in page("README")
    assert "12.3 in Claude Haiku" in page("rules-or-examples") and "in 5 of 300 games" in page("irrelevant-examples")
    assert diff(rule, "retrieved_task", "type_rule_bare")[0] == "+12.3" and diff(rule, "type_rule_bare", "none")[0] == "+0.0"
    assert set(hard["none"]) == set(rule["none"]) and len(set(v5b["none"]) & set(rep["none"])) == 180 and len(v5b["none"]) == 201
    assert sum(r["goal_entity_overlap"] == "0" for r in rep["entity_only"].values()) == 5
    assert {r["goal_entity_overlap"] for r in rep["type_only"].values()} == {"0"}


@pytest.mark.parametrize("arm, old, new", [("retrieved_task", "+21.3", "+21.4"), ("retrieved_task", "+27.1", "+27.2"),
                                           ("retrieved_task", "300 games", "299 games"), ("random_other_type", "−1.0", "+1.0"),
                                           ("random_other_type", "`random_other_type`", "`random_same_type`")])
def test_the_relevance_rows_are_checked_too(tmp_path, monkeypatch, arm, old, new):
    page = tmp_path / "docs" / "questions" / "irrelevant-examples.md"
    page.parent.mkdir(parents=True)
    (page.parent / "README.md").write_text('---\ntitle: "t"\ndescription: "d"\n---\n', encoding="utf-8")
    text = (B.PAGES / page.name).read_text(encoding="utf-8").replace("](../../", f"]({ROOT.as_posix()}/").replace(
        "](../", f"]({ROOT.as_posix()}/docs/")
    for other in B.PAGES.glob("*.md"):
        text = text.replace(f"]({other.name})", f"]({other.as_posix()})")
    monkeypatch.setattr(B, "PAGES", page.parent)
    page.write_text(text, encoding="utf-8")
    assert B.check() == []
    line = next(x for x in text.splitlines() if x.startswith("| [RELEVANCE-4B]") and f"`{arm}`" in x)
    assert old in line
    page.write_text(text.replace(line, line.replace(old, new)), encoding="utf-8")
    assert len(B.check()) == 1


def test_relevance_package_numbers_come_from_its_data():
    import importlib.util
    folder = ROOT / "data/lab/alfworld-relevance-v1"
    spec = importlib.util.spec_from_file_location("relevance_check", folder / "check.py")
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    new = C.load()
    tasks = sorted(new)
    text = (folder / "README.md").read_text(encoding="utf-8")
    def interval(a, b, z):
        x, y = ([new[t][arm]["win"] for t in tasks] for arm in (a, b))
        m, lo, hi, *_ = C.newcombe(x, y, z)
        r = C.by_room(tasks, x, y, z)
        return m, min(lo, r[0]), max(hi, r[1])
    for arm, z in ((C.FOUND, C.Z1), (C.SAME, C.Z1), (C.OTHER, C.Z3)):
        assert "| {} | {:+.3f} | [{:+.3f}, {:+.3f}] |".format(arm, *interval(arm, C.FILLER, z)) in text
    table = (B.PAGES / "irrelevant-examples.md").read_text(encoding="utf-8")       # only the first row is a 95% interval
    assert "+15.3 to +27.1 ⁵ |" in table and "−5.7 to +3.7 |" in table
    direct = "| RELEVANCE-4B ⁴ | {:+.1f} | {:+.1f} to {:+.1f} |".format(*(100 * v for v in interval(C.FOUND, C.OTHER, C.Z1)))
    assert direct in (B.PAGES / "irrelevant-examples.md").read_text(encoding="utf-8")


@pytest.mark.parametrize("old, new", [("| [RULE-V2]", "|[RULE-V2]"), ("| [RULE-V2]", "[RULE-V2]"), ("+29.2", "+29.29"), ("`retrieved_task`: two similar expert walkthroughs | +22.3 | +15.5 to +29.2",
                                                           "`retrieved_task-none`: walkthroughs | +12.3 | +5.6 to +19.0")])
def test_another_table_layout_does_not_escape_the_check(tmp_path, monkeypatch, old, new):
    pages = tmp_path / "questions"
    shutil.copytree(B.PAGES, pages)
    for p in pages.glob("*.md"):
        p.write_text(p.read_text(encoding="utf-8").replace("](../../", f"]({ROOT.as_posix()}/").replace(
            "](../", f"]({ROOT.as_posix()}/docs/"), encoding="utf-8")
    monkeypatch.setattr(B, "PAGES", pages)
    assert B.check() == []
    p = pages / "README.md"
    p.write_text(p.read_text(encoding="utf-8").replace(old, new).replace("+22.3 |", "+32.3 |"), encoding="utf-8")
    assert B.check()


def test_build_never_deletes_a_folder_it_did_not_make(tmp_path):
    mine = tmp_path / "docs"
    mine.mkdir()
    (mine / "notes.md").write_text("keep", encoding="utf-8")
    with pytest.raises(SystemExit):
        B.build(mine)
    assert (mine / "notes.md").read_text(encoding="utf-8") == "keep"
    site = tmp_path / "site"
    B.build(site)
    assert B.build(site)
    (site / "CNAME").write_text("mine", encoding="utf-8")
    with pytest.raises(SystemExit):
        B.build(site)
    assert (site / "CNAME").exists() and (site / "index.html").exists()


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
