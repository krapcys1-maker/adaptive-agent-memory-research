"""Draw chart-light.svg and chart-dark.svg from plays.jsonl.gz. Standard library only:

    python data/lab/alfworld-note-order-180-qwen3-4b/make_chart.py"""
import gzip
import json
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = (("undated_mixed", "no dates, mixed"), ("undated_oldest_first", "no dates, oldest first"), ("order_said_newest_first", "newest first, and it says so"),
        ("order_said_oldest_first", "oldest first, and it says so"), ("latest_marked_mixed", "mixed, latest note marked"), ("dated_mixed", "dates, mixed"),
        ("dated_oldest_first", "dates, oldest first"), ("dated_mixed_no_warning", "dates, mixed, no warning"))
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
TITLE = "What tells the agent which note is the latest?"


def shares():
    plays = [json.loads(x) for x in gzip.decompress((HERE / "plays.jsonl.gz").read_bytes()).decode("utf-8").splitlines()]
    n, hit = Counter(p["version"] for p in plays), Counter(p["version"] for p in plays if p["result"] == "current")
    if set(n.values()) != {360} or set(n) != {v for v, _ in ROWS}:
        raise SystemExit("expected 360 plays in each version")
    return {v: 100 * hit[v] / n[v] for v in n}


def chart(theme):
    t, s, body, desc, y, x0, scale = THEMES[theme], shares(), [], [], 96, 250, 4.7
    for version, label in ROWS:
        v = s[version]
        w = round(scale * v, 1)
        body.append(f'<text x="{x0 - 12}" y="{y + 15}" font-size="14" text-anchor="end" fill="{t["ink"]}">{label}</text>')
        body.append(f'<path d="M{x0} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v12a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>')
        body.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 15}" font-size="14" fill="{t["ink"]}">{v:.0f}%</text>')
        desc.append(f"{label}: {v:.1f}%.")
        y += 30
    grid = "".join(f'<path d="M{x0 + scale * v:.0f} 86V{y - 2}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 16}" font-size="13" '
                   f'text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 25, 50, 75, 100))
    h = y + 32
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of plays in which the first place visited is the current place: 180 ALFWorld games, two plays each, '
            f'five notes about each object, one of them current. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">First place visited is the current one; five notes per object, one current; 180 games × 2, Qwen3-4B</text>\n'
            + grid + "\n" + "\n".join(body) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name).encode("utf-8"))
