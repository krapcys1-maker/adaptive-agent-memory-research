"""docs/FACTS.yaml is the one source of the project's public facts.

These tests check that:
- the file parses and every entry has the fields it needs;
- every fact names source documents that exist and still contain the quoted text, so a fact cannot drift away from
  its documents unnoticed;
- no tracked Markdown document (outside data/ and tests/fixtures/) and no issue template contains a forbidden
  (retired) wording, and neither do the facts themselves.
"""
from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
FACTS = ROOT / "docs" / "FACTS.yaml"
# Frozen result packages, contributed cells and test fixtures are records, not sources of the project's rules.
EXCLUDED_PREFIXES = ("data/", "tests/fixtures/")
ISSUE_TEMPLATES = ".github/ISSUE_TEMPLATE/"

FACT_KEYS = {"id", "statement", "sources", "reference"}
SOURCE_KEYS = {"path", "quote"}
FORBIDDEN_KEYS = {"key", "label", "pattern", "ignore_case", "line_based", "prose_only", "use_instead"}


def _load() -> dict:
    data = yaml.safe_load(FACTS.read_text(encoding="utf-8"))
    assert isinstance(data, dict), "docs/FACTS.yaml must be a mapping"
    return data


def _norm(text: str) -> str:
    return " ".join(text.split())


# ----------------------------------------------------------------------------------------------- matching rules
# The same rules as the header of docs/FACTS.yaml: fenced code blocks and `>` quotes are skipped, the line breaks
# inside a wrapped paragraph are joined into one space, and `line_based` patterns are matched on the raw lines.
_FENCE_OPEN = re.compile(r"^[ ]{0,3}(`{3,}|~{3,})(.*)$")
_QUOTE = re.compile(r"^[ \t]*>.*$", re.M)
# A line break is joined unless the next line starts a Markdown block: a blank line, a list item, a quote, a heading,
# a table row, a fence or a thematic break.
_WRAP = re.compile(r"(?<=[^\s])[ \t]*\n(?![ \t]*(?:$|[-*+][ \t]|\d+[.)][ \t]|[>|]|#{1,6}(?:[ \t]|$)|`{3}|~{3}"
                   r"|(?:[-*_][ \t]*){3,}$))[ \t]*", re.M)


def _blank(m: re.Match) -> str:
    return re.sub(r"[^\n]", " ", m.group(0))          # keeps line numbers


def _strip_fences(text: str) -> str:
    """Blank closed fenced code blocks (CommonMark). An unclosed fence is not stripped, so the text after it is
    still checked."""
    lines, i = text.split("\n"), 0
    while i < len(lines):
        m = _FENCE_OPEN.match(lines[i])
        if m and not (m.group(1)[0] == "`" and "`" in m.group(2)):
            close = re.compile(r"^[ ]{0,3}" + re.escape(m.group(1)[0]) + "{" + str(len(m.group(1))) + r",}[ \t]*$")
            j = next((k for k in range(i + 1, len(lines)) if close.match(lines[k])), None)
            if j is not None:
                for k in range(i, j + 1):
                    lines[k] = " " * len(lines[k])
                i = j
        i += 1
    return "\n".join(lines)


def _compile(entries: list[dict]) -> list[tuple[dict, re.Pattern]]:
    return [(e, re.compile(e["pattern"], re.M | (re.I if e["ignore_case"] else 0))) for e in entries]


def find_forbidden(text: str, rules: list[tuple[dict, re.Pattern]]) -> list[tuple[int, str, str]]:
    """(line, key, matched text) for every forbidden wording in `text`."""
    t = _QUOTE.sub(_blank, _strip_fences(text.replace("\r\n", "\n")))
    parts, pos, last = [], [], 0
    for m in _WRAP.finditer(t):
        parts += [t[last:m.start()], " "]
        pos += [*range(last, m.start()), m.start()]
        last = m.end()
    parts.append(t[last:])
    pos += [*range(last, len(t)), len(t)]
    joined = "".join(parts)
    out = set()
    for e, rx in rules:
        line_based = bool(e.get("line_based"))
        src = t if line_based else joined
        for m in rx.finditer(src):
            s0 = m.start() + len(m.group(0)) - len(m.group(0).lstrip())     # the sentence starts after the space
            start = s0 if line_based else pos[s0]
            out.add((t.count("\n", 0, start) + 1, e["key"], " ".join(m.group(0).split())))
    return sorted(out)


@pytest.fixture(scope="module")
def facts() -> dict:
    return _load()


@pytest.fixture(scope="module")
def rules(facts) -> list[tuple[dict, re.Pattern]]:
    return _compile(facts["forbidden"])


# ------------------------------------------------------------------------------------------------- the file itself
def test_facts_file_parses_and_every_entry_is_complete(facts):
    assert facts.get("schema") == 1
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(facts.get("updated")))
    items = facts.get("facts")
    assert isinstance(items, list) and items
    ids = [f.get("id") for f in items]
    assert len(ids) == len(set(ids)), "fact ids must be unique"
    for f in items:
        assert set(f) <= FACT_KEYS, (f.get("id"), set(f) - FACT_KEYS)
        assert isinstance(f["id"], str) and re.fullmatch(r"[a-z0-9_]+", f["id"])
        assert isinstance(f.get("statement"), str) and f["statement"].strip(), f["id"]
        if "reference" in f:
            assert isinstance(f["reference"], str) and "#" in f["reference"], f["id"]
        assert isinstance(f.get("sources"), list) and f["sources"], f"{f['id']}: a fact needs at least one source"
        for s in f["sources"]:
            assert isinstance(s, dict) and set(s) == SOURCE_KEYS, (f["id"], s)
            assert isinstance(s["path"], str) and isinstance(s["quote"], str) and s["quote"].strip(), (f["id"], s)
    entries = facts.get("forbidden")
    assert isinstance(entries, list) and entries
    keys = [e.get("key") for e in entries]
    assert len(keys) == len(set(keys)), "forbidden keys must be unique"
    for e in entries:
        assert set(e) <= FORBIDDEN_KEYS and {"key", "label", "pattern", "ignore_case", "use_instead"} <= set(e), e
        assert isinstance(e["ignore_case"], bool)
        assert all(isinstance(e.get(k, False), bool) for k in ("line_based", "prose_only")), e["key"]
        assert e["label"].strip() and e["use_instead"].strip(), e["key"]
        re.compile(e["pattern"])


def test_every_fact_source_exists_and_still_contains_its_quote(facts):
    missing = []
    for f in facts["facts"]:
        for s in f["sources"]:
            p = ROOT / s["path"]
            if not p.is_file():
                missing.append(f"{f['id']}: source file {s['path']} does not exist")
            elif _norm(s["quote"]) not in _norm(p.read_text(encoding="utf-8")):
                missing.append(f"{f['id']}: {s['path']} no longer contains: {s['quote']}")
    assert not missing, "\n".join(missing)


def _slug(heading: str) -> str:
    """GitHub's anchor for a Markdown heading."""
    return re.sub(r"[^\w\- ]", "", heading.strip().lower()).replace(" ", "-")


def test_fact_references_point_to_an_existing_heading(facts):
    for f in facts["facts"]:
        if "reference" not in f:
            continue
        path, _, anchor = f["reference"].partition("#")
        text = _strip_fences((ROOT / path).read_text(encoding="utf-8").replace("\r\n", "\n"))
        anchors = {_slug(m.group(1)) for m in re.finditer(r"^#{1,6}[ \t]+(.+?)[ \t]*$", text, re.M)}
        assert anchor in anchors, (f["id"], f["reference"], sorted(anchors))


def test_facts_and_replacement_wordings_contain_no_forbidden_wording(facts, rules):
    texts = [(f"fact {f['id']}", f["statement"]) for f in facts["facts"]]
    texts += [(f"use_instead of {e['key']}", e["use_instead"]) for e in facts["forbidden"]]
    bad = [f"{where}: {hits}" for where, t in texts if (hits := find_forbidden(t, rules))]
    assert not bad, "\n".join(bad)


# ----------------------------------------------------------------------------- documents and issue templates
def _checked_files() -> list[str]:
    try:
        out = subprocess.run(["git", "-C", str(ROOT), "ls-files", "-z"], capture_output=True, check=True).stdout
    except (OSError, subprocess.CalledProcessError) as exc:      # never report "clean" without having looked
        pytest.fail(f"git ls-files failed: {exc}")
    names = [n for n in out.decode("utf-8").split("\0") if n]
    return sorted(n for n in names
                  if n.startswith(ISSUE_TEMPLATES)
                  or (n.endswith(".md") and not n.startswith(EXCLUDED_PREFIXES)))


@pytest.mark.requires_git_history
def test_documents_and_issue_templates_contain_no_forbidden_wording(facts, rules):
    files = _checked_files()
    assert any(n.startswith(ISSUE_TEMPLATES) for n in files) and "README.md" in files and len(files) > 50
    bad = []
    for name in files:
        p = ROOT / name
        if not p.is_file():                                     # deleted in the working copy
            continue
        text = p.read_text(encoding="utf-8", errors="replace")
        by_key = {e["key"]: e for e, _ in rules}
        for line, key, hit in find_forbidden(text, rules):
            bad.append(f"{name}:{line}: [{key}] \"{hit}\" -> write instead: \"{by_key[key]['use_instead']}\"")
    assert not bad, "forbidden wordings (see docs/FACTS.yaml):\n" + "\n".join(bad)


# --------------------------------------------------------------------------------------- the matcher itself
def test_matcher_joins_wrapped_lines_and_skips_quotes_and_code(rules):
    keys = lambda t: {k for _, k, _ in find_forbidden(t, rules)}       # noqa: E731
    assert keys("Thanks for running the placebo\n  challenge on your GPU.") == {"placebo_challenge"}
    assert find_forbidden("intro\n\nThanks for the placebo\nchallenge.", rules)[0][0] == 3
    assert keys("> I ran the placebo challenge.\n\nThanks, see the placebo check.") == set()
    assert keys("```\nplacebo challenge\n```\nok") == set()
    assert keys("```python\nx = 1\nthe placebo challenge") == {"placebo_challenge"}    # unclosed fence
    assert keys("Ask for a placebo-check cell on #179; it is assigned to you at random.") == set()
    assert find_forbidden("ok\nWhy the lab does not test it itself: None\n", rules) == [
        (2, "python_none_value", ": None")]                                        # a line-based pattern


def test_sentence_rules_respect_negation_assignment_and_file_names(rules):
    keys = lambda t: {k for _, k, _ in find_forbidden(t, rules)}       # noqa: E731
    use = {e["key"]: e["use_instead"] for e, _ in rules}
    clean = [
        use["cell_runner_missing"] + ". " + use["rung0_run_now"],
        "The other open GPU jobs are building the bank (#181) and rung 0 on the 140 `valid_seen` games (#172), which "
        "runs only on the block assigned to you on #172 (all 3 of its replicates on one machine); run nothing for it before that assignment.",
        "No volunteer can run rung 0 now without an assignment on #172.",
        "The lab cannot run placebo_check.py to re-run games on its own GPU.",
        "A check that needs a GPU re-run on the lab's GPU waits until the lab can run it.",
        "The open GPU jobs are building the bank (#181) and rung 0 (pool valid_seen in pools.json), which runs only "
        "on the block assigned to you on #172 (all 3 of its replicates on one machine).",
        "Open GPU jobs include rung 0 (e.g., the 140 valid_seen games), which is assigned on #172.",
        "The lab re-runs your games on its own GPU (e.g., volunteer cells) - this is paused.",
        "No volunteer (i.e., without an assignment on #172) can run rung 0 now.",
        "Nobody using ./placebo_check.py can run rung 0 now.",
        # "?" and "!=" in links and code do not end the sentence; a negation or state in _italics_ counts
        "Open GPU jobs include rung 0 (see https://github.com/org/repo/issues?q=1), which is assigned on #172.",
        "Spot-checks on the lab's GPU (see https://example.com?id=1) are paused.",
        "The lab _cannot_ re-run your games on its own GPU.",
        "Spot-checks on the lab's GPU are _paused_.",
        "Open GPU jobs include rung 0, which is _assigned_ on #172.",
        # snake_case names are identifiers, not words
        "The coordinator runs verify_state.py on its machine.",
        "The lab verifies results on our gpu_status page.",
        "You can run rung 0 with now_utc.",
    ]
    for text in clean:
        assert keys(text) == set(), text
    caught = [
        ("lab_gpu_rerun", "The lab re-runs placebo_check.py on its own GPU."),
        ("lab_gpu_rerun", "The lab re-runs the no-memory arm on its own GPU."),     # "no-memory" is not a negation
        ("rung0_run_now", "You can run rung 0 now."),
        ("rung0_run_now", "Open GPU jobs include rung 0! Do not forget to open a PR."),
        ("rung0_run_now", "Rung 0 (the no-memory arm) can be run now."),
        ("rung0_run_now", "Open GPU jobs include rung 0 (the no-memory arm)."),
        ("rung0_run_now", "What can be run now:\n- rung 0 (the no-memory arm)"),
        ("rung0_run_now", "Without an assignment, you can run rung 0 now."),
        ("rung0_run_now", "Rung 0 (with placebo_check.py) can be run now."),
        ("rung0_run_now", "You can run rung 0 with placebo_check.py now."),
        ("rung0_run_now", "Open GPU jobs (see VOLUNTEER_COMPUTE.md) include rung 0."),
        ("rung0_run_now", "Jobs that can be run now (see pools.json):\n- rung 0 (#172)"),
        # a closing mark after the full stop ends the sentence: a negation in the previous sentence does not hide the
        # wording, and the check for "paused" / "assigned" does not run on into the next sentence
        ("lab_gpu_rerun", "**The lab runs no GPU measurements at present.** The lab re-runs a random sample of your "
                          "games on its own GPU."),
        ("rung0_run_now", 'The contributor asked "can we not wait?" You can run rung 0 now.'),
        ("lab_gpu_rerun", "**The lab re-runs your games on its own GPU.** Spot-checks are paused."),
        ("lab_gpu_rerun", 'He wrote "the lab re-runs your games on its own GPU." Spot-checks are paused.'),
        ("rung0_run_now", '"Open GPU jobs include rung 0." The blocks are assigned on #172.'),
        ("lab_gpu_rerun", "The lab re-runs 0.5 of your games on its own GPU."),
        ("rung0_run_now", "Well... you can run rung 0 now."),
        # italics with underscores end the sentence the same way as "** "; "e.g.," and "./" stay inside it
        ("lab_gpu_rerun", "_The lab runs no GPU measurements at present._ The lab re-runs a random sample of your "
                          "games on its own GPU."),
        ("rung0_run_now", "_Can we not wait?_ You can run rung 0 now."),
        ("lab_gpu_rerun", "_The lab re-runs your games on its own GPU._ Spot-checks are paused."),
        ("rung0_run_now", "_Open GPU jobs include rung 0._ The blocks are assigned on #172."),
        ("rung0_run_now", "You can run rung 0 with ./placebo_check.py now."),
        ("lab_gpu_rerun", "The lab re-runs (e.g., 10%) of your games on its own GPU."),
        ("rung0_run_now", "Jobs that can be run now (e.g., tier 1):\n- rung 0 (#172)"),
        ("rung0_run_now", "See https://github.com/org/repo/issues?q=is%3Aopen - you can run rung 0 now."),
        ("lab_gpu_rerun", "For `mode != 'none'`, the lab re-runs your games on its own GPU."),
        ("lab_gpu_rerun", "_The lab re-runs your games on its own GPU_."),
        ("rung0_run_now", "_Open GPU jobs include rung 0_."),
        ("lab_gpu_rerun", "The lab _re-runs_ your games on its own GPU."),
        ("lab_gpu_rerun", "The lab re-runs your games _on its own GPU_."),
        ("rung0_run_now", "_You can run rung 0 now_."),
        ("lab_gpu_rerun", "The lab re-runs the no_memory arm on its own GPU."),     # no_memory is a name, not "no"
    ]
    assert keys("The lab cannot re-run 0.5 of your games on its own GPU.") == set()
    assert find_forbidden("First line here.\nThe lab re-runs\n5 games on its own hardware.", rules)[0][:2] == (
        2, "lab_gpu_rerun")
    for key, text in caught:
        assert keys(text) == {key}, text
