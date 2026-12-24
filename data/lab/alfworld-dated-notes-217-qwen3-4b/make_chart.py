"""Draw chart-light.svg and chart-dark.svg from per_play.csv. Standard library only:

    python data/lab/alfworld-dated-notes-217-qwen3-4b/make_chart.py"""
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROWS = (("none", 0, "no notes"), ("undated_mixed", 4, "no dates, mixed"), ("undated_oldest_first", 4, "no dates, oldest first"),
        ("undated_newest_first", 4, "no dates, newest first"), ("dated_mixed", 4, "dates, mixed"), ("dated_oldest_first", 4, "dates, oldest first"),
        ("dated_newest_first", 4, "dates, newest first"), ("current_only", 4, "only the current notes"))
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
TITLE = "Does the agent go to where the object is now?"


def shares():
    hit, n = Counter(), Counter()
    with (HERE / "per_play.csv").open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            if "look_at_obj" not in r["task"]:
                n[r["version"], int(r["moves"])] += 1
                hit[r["version"], int(r["moves"])] += r["result"] == "current"
    if set(n.values()) != {180}:
        raise SystemExit("expected 180 games in each cell")
    return {k: 100 * hit[k] / n[k] for k in n}


def chart(theme):
    t, s, body, desc, y, x0, scale = THEMES[theme], shares(), [], [], 96, 220, 5.0
    for version, moves, label in ROWS:
        v = s[version, moves]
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
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of 180 ALFWorld games in which the first place visited is the current place, '
            f'after four moves of the object. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">First place visited is the current one; the object was moved four times; 180 games, Qwen3-4B</text>\n'
            + grid + "\n" + "\n".join(body) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name).encode("utf-8"))
