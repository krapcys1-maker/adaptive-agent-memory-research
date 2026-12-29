#!/usr/bin/env python3
"""Check the relative links and ``#anchors`` of Markdown documents.

``scripts/audit_repository_claims.py`` checks that link targets under ``docs/`` exist. This
command covers the documents a reader opens first (README.md, START_HERE.md and
CONTRIBUTING.md, the files you name, or with ``--all`` every tracked one) and also checks that an ``#anchor`` names a heading
or an ``id`` of the file it points to.

A link is broken when its file or folder does not exist with the same letter case (GitHub
is case-sensitive, a Windows checkout is not), or when no heading has that anchor. Anchors
follow GitHub's rule: lower case, punctuation removed, spaces as hyphens, ``-1``, ``-2`` for
repeated headings. Not checked: external URLs (no network is used), links that leave the
repository, such as ``../../labels/kernel``, which GitHub serves as pages of the site, and
anchors into files that are not Markdown, such as ``#L10``.

``--all`` leaves out ``data/lab/``: its packages are records of finished runs, and
manifests pin many of their files by SHA-256 (``scripts/pinned_files.py --under data/lab``
lists them), so a link there cannot be mended without breaking a declared digest.

It uses only the standard library and writes nothing. Exit codes: 0 all links resolve,
1 at least one is broken, 2 a named document does not exist.

Usage::

    python scripts/check_md_links.py
    python scripts/check_md_links.py ROADMAP.md docs/README.md
    python scripts/check_md_links.py --all
"""

from __future__ import annotations

import argparse
import html
import os
import re
import subprocess
import sys
import unicodedata
from pathlib import Path
from urllib.parse import unquote

ROOT = Path(__file__).resolve().parents[1]
ENTRY_DOCUMENTS = ("README.md", "START_HERE.md", "CONTRIBUTING.md")
MARKDOWN_SUFFIXES = {".md", ".markdown"}
RECORDS = "data/lab/"

FENCE = re.compile(r"^(?:[ \t>]|[-*+] |\d+[.)] )*(`{3,}|~{3,})(.*)$")
COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
CODE_SPAN = re.compile(r"(?<![`\\])(`+)(?!`)((?:(?!\n[ \t]*\n).)+?)(?<!`)\1(?!`)", re.DOTALL)
INLINE_LINK = re.compile(r"\]\(\s*(?:<([^<>\n]*)>|((?:[^\s()\\]|\\.|\([^\s()]*\))+))(?:\s+(?:\"[^\"]*\"|'[^']*'|\([^()]*\)))?\s*\)")
REFERENCE_LINK = re.compile(r"^ {0,3}\[(?!\^)[^\]\n]+\]:[ \t]*(?:<([^<>\n]*)>|(\S+))", re.MULTILINE)
HTML_LINK = re.compile(r"<[a-zA-Z][^<>]*?\s(?:href|src)\s*=\s*(?:\"([^\"]*)\"|'([^']*)')", re.DOTALL)
HTML_TAG = re.compile(r"<[a-zA-Z][^<>]*")
HTML_ANCHOR = re.compile(r"\s(?:id|name)\s*=\s*[\"']([^\"']+)[\"']")
HTML_HEADING = re.compile(r"<h([1-6])\b[^>]*>(.*?)</h\1\s*>", re.DOTALL | re.IGNORECASE)
ATX_HEADING = re.compile(r"^ {0,3}#{1,6}(?:[ \t]+(.*?))?(?:[ \t]+#+)?[ \t]*$")
SETEXT_UNDERLINE = re.compile(r"^ {0,3}(?:=+|-+)[ \t]*$")
NOT_A_PARAGRAPH = re.compile(r"^(?:\s*$| {4}|\t| {0,3}(?:#{1,6}\s|>|[-*+] |\d+[.)] |\||<))")
EXTERNAL = re.compile(r"^(?:[a-zA-Z][a-zA-Z0-9+.-]*:|//)")


def _blank(match: re.Match[str]) -> str:
    """Spaces in place of the match, with its line breaks, so that line numbers stay right."""
    return re.sub(r"[^\n]", " ", match.group(0))


def without_code_blocks(text: str) -> str:
    """The text with fenced code blocks and HTML comments blanked out."""
    lines: list[str] = []
    fence = ""
    for line in text.splitlines():
        match = FENCE.match(line)
        if fence:
            if match and match.group(1).startswith(fence) and not match.group(2).strip():
                fence = ""
            lines.append("")
        elif match and not (match.group(1)[0] == "`" and "`" in match.group(2)):
            fence = match.group(1)
            lines.append("")
        else:
            lines.append(line)
    return COMMENT.sub(_blank, "\n".join(lines))


def links(text: str) -> list[tuple[int, str]]:
    """Every link target in a document with its line number, in the order of the text."""
    body = CODE_SPAN.sub(_blank, without_code_blocks(text))
    found: list[tuple[int, str]] = []
    for pattern in (INLINE_LINK, REFERENCE_LINK, HTML_LINK):
        for match in pattern.finditer(body):
            target = match.group(match.lastindex)
            start = match.start(match.lastindex)
            if pattern is not HTML_LINK:
                target = re.sub(r"\\([!-/:-@\[-`{-~])", r"\1", target)
            found.append((start, html.unescape(target.strip())))
    return [(body.count("\n", 0, start) + 1, target) for start, target in sorted(found)]


def _plain(heading: str) -> str:
    """The text of a heading as it is shown: no markup, but the content of code spans as it stands."""
    parts: list[str] = []
    end = 0
    for match in [*CODE_SPAN.finditer(heading), None]:
        piece = heading[end : match.start() if match else len(heading)]
        piece = re.sub(r"<[^<>]+>", "", piece)
        piece = re.sub(r"(?<!\w)(_{1,3})(?=\S)(.+?)(?<=\S)\1(?!\w)", r"\2", piece)
        parts.append(html.unescape(piece))
        if match:
            parts.append(match.group(2))
            end = match.end()
    return "".join(parts)


def slug(heading: str) -> str:
    """The anchor GitHub gives a heading, before a number for a repeated one."""
    heading = re.sub(r"!\[[^\]]*\]\([^)]*\)", "", heading)
    heading = re.sub(r"\[([^\]]*)\](?:\([^)]*\)|\[[^\]]*\])", r"\1", heading)
    kept = (
        char
        for char in _plain(heading).strip().lower()
        if char in "- " or unicodedata.category(char)[0] in "LM" or unicodedata.category(char) in ("Nd", "Pc")
    )
    return "".join(kept).replace(" ", "-")


def anchors(text: str) -> set[str]:
    """Every anchor of a Markdown document: its headings, and the ``id`` and ``name`` of its HTML."""
    body = without_code_blocks(text)
    headings: list[tuple[int, str]] = [
        (body.count("\n", 0, match.start()), match.group(2)) for match in HTML_HEADING.finditer(body)
    ]
    lines = body.split("\n")
    for number, line in enumerate(lines):
        match = ATX_HEADING.match(line)
        if match:
            headings.append((number, match.group(1) or ""))
        elif number and SETEXT_UNDERLINE.match(line) and not NOT_A_PARAGRAPH.match(lines[number - 1]):
            headings.append((number, lines[number - 1]))
    tags = HTML_TAG.findall(CODE_SPAN.sub(_blank, body))
    found = {name for tag in tags for name in HTML_ANCHOR.findall(tag)}
    seen: dict[str, int] = {}
    for _, heading in sorted(headings):
        name = slug(heading)
        count = seen.get(name, 0)
        seen[name] = count + 1
        found.add(f"{name}-{count}" if count else name)
    return found


def exists_with_case(path: Path, root: Path) -> bool:
    """Whether the path exists below root with exactly these letters, on any file system."""
    current = root
    for part in path.relative_to(root).parts:
        if not current.is_dir() or part not in os.listdir(current):
            return False
        current = current / part
    return True


def problem(document: Path, target: str, root: Path, known: dict[Path, set[str]]) -> str | None:
    """Why a relative link is broken, or None."""
    address, _, fragment = target.partition("#")
    address, fragment = unquote(address.partition("?")[0]), unquote(fragment)
    base = root if address.startswith("/") else document.parent
    path = Path(os.path.normpath(base / address.lstrip("/"))) if address else document
    if not exists_with_case(path, root):
        return "no such file or folder"
    if path.is_dir():
        path = path / "README.md"
    if fragment in ("", "top") or path.suffix.lower() not in MARKDOWN_SUFFIXES or not path.is_file():
        return None
    if path not in known:
        known[path] = anchors(path.read_text(encoding="utf-8-sig"))
    return None if fragment in known[path] else f"no heading with the anchor '#{fragment}'"


def leaves_repository(document: Path, target: str, root: Path) -> bool:
    address = unquote(re.split(r"[?#]", target, maxsplit=1)[0])
    if address.startswith("/"):
        return False
    return not Path(os.path.normpath(document.parent / address)).is_relative_to(root)


def check(documents: list[Path], root: Path) -> tuple[list[str], int, int]:
    """The broken links as printable lines, the number checked, and the number that leave the repository."""
    broken: list[str] = []
    checked = outside = 0
    known: dict[Path, set[str]] = {}
    for document in documents:
        for line, target in links(document.read_text(encoding="utf-8-sig")):
            if EXTERNAL.match(target):
                continue
            if leaves_repository(document, target, root):
                outside += 1
                continue
            checked += 1
            reason = problem(document, target, root, known)
            if reason:
                broken.append(f"{document.relative_to(root).as_posix()}:{line}: {target}: {reason}")
    return broken, checked, outside


def tracked_documents(root: Path) -> list[str]:
    """Every Markdown file that Git tracks, but for the experiment records."""
    listed = subprocess.run(["git", "-C", str(root), "ls-files", "-z"], check=True, capture_output=True).stdout
    names = listed.decode("utf-8").split("\0")
    return [name for name in names if Path(name).suffix.lower() in MARKDOWN_SUFFIXES and not name.startswith(RECORDS)]


def main(argv: list[str] | None = None, root: Path = ROOT) -> int:
    parser = argparse.ArgumentParser(description="Check relative links and #anchors in Markdown documents.")
    parser.add_argument("documents", nargs="*", help="paths from the repository root (default: the entry documents)")
    parser.add_argument("--all", action="store_true", help=f"every tracked Markdown file outside {RECORDS}")
    options = parser.parse_args(argv)
    if options.all and options.documents:
        parser.error("name documents or give --all, not both")
    root = root.resolve()
    names = tracked_documents(root) if options.all else options.documents or list(ENTRY_DOCUMENTS)
    documents = [Path(os.path.normpath(root / name)) for name in names]
    missing = [name for name, path in zip(names, documents) if not path.is_file() or not path.is_relative_to(root)]
    if missing:
        print(f"not a document of this repository: {', '.join(missing)}", file=sys.stderr)
        return 2
    broken, checked, outside = check(documents, root)
    for line in broken:
        print(line)
    print(
        f"{len(broken)} broken of {checked} relative links in {len(documents)} documents; "
        f"{outside} to pages of the GitHub site not checked"
    )
    return 1 if broken else 0


if __name__ == "__main__":
    raise SystemExit(main())
