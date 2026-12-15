#!/usr/bin/env python3
"""Build the small website from docs/questions/*.md.

    python scripts/build_site.py --check        verify the pages, write nothing
    python scripts/build_site.py --out _site    verify, then write the HTML files and sitemap.xml

The pages are ordinary Markdown that also reads well on GitHub. Each starts with a title and a description between two
`---` lines. `check` compares every row of a "Change" table with the results table of the package it links to, so a
number on the site cannot drift away from the published result. Relative links must point to existing files; on the site
links between pages become .html links and all others open the file on GitHub.
"""
from __future__ import annotations

import argparse
import html
import posixpath
import re
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PAGES = ROOT / "docs" / "questions"
REPO = "https://github.com/krapcys1-maker/adaptive-agent-memory-research"
SITE = "https://krapcys1-maker.github.io/adaptive-agent-memory-research/"
PREVIEW = ROOT / "assets" / "promo" / "social-preview.png"
LINK = re.compile(r"\]\(([^)\s]+)\)")
CELLS = (r"\[[^\]]+\]\((?P<href>[^)]+/README\.md)\) · [^|]+ · (?P<n>\d+) games · `(?P<arm>[\w-]+)`[^|]*",
         r"(?P<diff>[+−]\d+\.\d)", r"(?P<lo>[+−]\d+\.\d) to (?P<hi>[+−]\d+\.\d)(?: [¹²³⁴⁵])?")
HEAD = ["Study and examples", "Change", "Interval"]
MARK = ".built-by-build_site"
RESULT = re.compile(r"^\| (?P<name>[\w-]+)(?: − placebo \(primary\))? \| (?P<diff>[+-]\d\.\d+) "
                    r"\| \[(?P<lo>[+-]\d\.\d+), (?P<hi>[+-]\d\.\d+)\] \| \d+ / \d+ \| \w+ \|$", re.M)

CSS = """
:root{color-scheme:light dark;--bg:#fff;--fg:#1c2430;--soft:#5a6675;--line:#d9dee5;--link:#0b5cad}
@media(prefers-color-scheme:dark){:root{--bg:#12161c;--fg:#e4e8ee;--soft:#a3aebb;--line:#333c47;--link:#7fb8f5}}
body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.6 system-ui,"Segoe UI",Helvetica,Arial,sans-serif}
main,header,footer{max-width:46rem;margin:0 auto;padding:0 1.2rem}
header{padding-top:1.2rem;font-size:.95rem}footer{padding:2rem 1.2rem;color:var(--soft);font-size:.9rem}
h1{font-size:1.9rem;line-height:1.25}h2{margin-top:2.2rem;font-size:1.3rem}a{color:var(--link)}
.t{overflow-x:auto}table{border-collapse:collapse;font-size:.92rem;width:100%}
th,td{padding:.45rem .6rem;border-bottom:1px solid var(--line);text-align:left;vertical-align:top}code{font-size:.9em;overflow-wrap:anywhere}
@media(max-width:32rem){th,td{padding:.45rem .3rem}table{font-size:.9rem}}
"""


def pp(x: str) -> str:
    """'-0.033' -> '−3.3' (percentage points, the typographic minus used on the pages)."""
    return f"{float(x) * 100:+.1f}".replace("-", "−")


def parse(path: Path) -> tuple[dict, str]:
    m = re.match(r'---\ntitle: "(?P<title>[^"\n]+)"\ndescription: "(?P<description>[^"\n]+)"\n---\n', path.read_text(encoding="utf-8"))
    if not m:
        raise ValueError(f"{path.name}: the page must start with title and description")
    return m.groupdict(), path.read_text(encoding="utf-8")[m.end():]


def tables(body: str) -> list[list[list[str]]]:
    """Every table of a page as rows of cells, read by the same parser that draws it."""
    out, row = [], None
    for t in _md().parse(body):
        if t.type == "table_open":
            out.append([])
        elif t.type == "tr_open":
            out[-1].append(row := [])
        elif t.type == "inline" and row is not None:
            row.append(t.content.strip())
        elif t.type == "table_close":
            row = None
    return out


def result_row(cells: list[str]) -> dict | None:
    ms = [re.fullmatch(rx, c) for rx, c in zip(CELLS, cells)]
    return {k: v for m in ms for k, v in m.groupdict().items()} if len(cells) == len(CELLS) and all(ms) else None


def check() -> list[str]:
    bad = []
    if not (PAGES / "README.md").exists() or len(list(PAGES.glob("*.md"))) < 2:
        return [f"{PAGES}: the start page or the question pages are missing"]
    for path in sorted(PAGES.glob("*.md")):
        meta, body = parse(path)
        if len(meta["description"]) > 165:
            bad.append(f"{path.name}: description longer than 165 characters")
        for href in LINK.findall(body):
            if not href.startswith(("https://", "#")) and not (path.parent / href.split("#")[0]).exists():
                bad.append(f"{path.name}: missing file {href}")
        linked = len(re.findall(r"^\s*\|?\s*\[[^\]]+\]\([^)]*/(?:autolab|alfworld-relevance)-[^)]*\)", body, re.M))
        rows = [r for t in tables(body) if t[0] == HEAD for r in t[1:]]
        if len(rows) != linked:
            bad.append(f"{path.name}: {linked} rows link to a lab package, {len(rows)} stand in a results table")
        for row in rows:
            m = result_row(row)
            if m is None:
                bad.append(f"{path.name}: a result row is not in the checked format: {row}")
                continue
            if m["arm"].endswith("-none") != (path.name == "placebo-control.md"):
                bad.append(f"{path.name}: the row compares with another baseline than the page says: {row}")
            text = (path.parent / m["href"]).read_text(encoding="utf-8")
            got = {(r["name"], pp(r["diff"]), pp(r["lo"]), pp(r["hi"])) for r in RESULT.finditer(text)}
            if (m["arm"], m["diff"], m["lo"], m["hi"]) not in got or f"n = {m['n']} units" not in text:
                bad.append(f"{path.name}: row differs from its package: {row}")
    return bad


def page_name(path: Path) -> str:
    return "index.html" if path.name == "README.md" else path.stem + ".html"


def site_link(href: str) -> str:
    if href.startswith(("https://", "#")):
        return href
    file, _, anchor = href.partition("#")
    if "/" not in file:
        return ("./" if file == "README.md" else file[:-3] + ".html") + (f"#{anchor}" if anchor else "")
    target = posixpath.normpath(posixpath.join("docs/questions", file))
    return f"{REPO}/blob/main/{target}" + (f"#{anchor}" if anchor else "")


def _md():
    from markdown_it import MarkdownIt
    return MarkdownIt("commonmark").enable("table")


def build(out: Path) -> list[str]:
    md = _md()
    old = (out / MARK).read_text(encoding="utf-8").split("\n") if (out / MARK).exists() else []
    foreign = [p.name for p in out.iterdir() if p.name not in {*old, MARK}] if out.exists() else []
    if foreign:
        raise SystemExit(f"{out} holds files this script did not make ({', '.join(foreign[:3])}); choose another --out")
    out.mkdir(parents=True, exist_ok=True)
    for name in filter(None, old):
        (out / name).unlink(missing_ok=True)
    urls = []
    for path in sorted(PAGES.glob("*.md")):
        meta, body = parse(path)
        name = page_name(path)
        url = SITE + ("" if name == "index.html" else name)
        urls.append(url)
        body = LINK.sub(lambda m: f"]({site_link(m[1])})", body)
        text = md.render(body).replace("<table>", '<div class="t"><table>').replace("</table>", "</table></div>")
        title, desc = html.escape(meta["title"]), html.escape(meta["description"])
        image = f'<meta property="og:image" content="{SITE}preview.png">\n<meta name="twitter:card" content="summary_large_image">\n'
        (out / name).write_text(
            f'<!doctype html>\n<html lang="en">\n<head>\n<meta charset="utf-8">\n<title>{title}</title>\n'
            f'<meta name="description" content="{desc}">\n<meta name="viewport" content="width=device-width,initial-scale=1">\n'
            f'<link rel="canonical" href="{url}">\n<meta property="og:title" content="{title}">\n'
            f'<meta property="og:description" content="{desc}">\n<meta property="og:url" content="{url}">\n'
            f'<meta property="og:type" content="article">\n{image if PREVIEW.exists() else ""}<style>{CSS}</style>\n</head>\n<body>\n'
            f'<header><a href="./">Adaptive Agent Memory Research</a> · <a href="{REPO}">code and data on GitHub</a></header>\n'
            f'<main>\n{text}</main>\n<footer>Text and data: CC BY 4.0. Found an error? '
            f'<a href="{REPO}/issues">Open an issue</a>.</footer>\n</body>\n</html>\n', encoding="utf-8", newline="\n")
    if PREVIEW.exists():
        shutil.copyfile(PREVIEW, out / "preview.png")
    (out / "sitemap.xml").write_text(
        '<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n'
        + "".join(f"<url><loc>{u}</loc></url>\n" for u in urls) + "</urlset>\n", encoding="utf-8", newline="\n")
    (out / ".nojekyll").write_text("", encoding="utf-8")
    (out / MARK).write_text("\n".join(sorted(p.name for p in out.iterdir())), encoding="utf-8")
    return urls


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--out", type=Path, default=ROOT / "_site")
    a = ap.parse_args()
    bad = check()
    print("\n".join(bad) or "pages: ok")
    if bad or a.check:
        return bool(bad)
    print("\n".join(build(a.out)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
