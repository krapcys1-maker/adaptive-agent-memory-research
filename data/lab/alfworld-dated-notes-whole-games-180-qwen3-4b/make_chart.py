"""Draw chart-light.svg and chart-dark.svg from records.jsonl. Standard library only:

    python data/lab/alfworld-dated-notes-whole-games-180-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("dated_whole_games_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
LABELS = {"none": "no notes", "undated_mixed": "no dates", "dated_mixed": "dates", "current_only": "only the current notes"}
PANELS = (("won", "Game won within 20 steps"), ("first_current", "First place visited is the current one"))
TITLE = "A date helps the agent find the object, and a little to win"


def chart(theme, table):
    t, body, desc, x0, scale, y = THEMES[theme], [], [], 220, 5.0, 82
    for key, head in PANELS:
        body.append(f'<text x="28" y="{y + 14}" font-size="15" font-weight="600" fill="{t["ink"]}">{head}</text>')
        top = y = y + 28
        bars = []
        for version, label in LABELS.items():
            v = table[version][key]
            w = round(scale * v, 1)
            bars.append(f'<text x="{x0 - 12}" y="{y + 15}" font-size="14" text-anchor="end" fill="{t["ink"]}">{label}</text>')
            bars.append(f'<path d="M{x0} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v12a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>')
            bars.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 15}" font-size="14" fill="{t["ink"]}">{v:.0f}%</text>')
            desc.append(f"{head}, {label}: {v:.1f}%.")
            y += 28
        for v in (0, 25, 50, 75, 100):
            body.append(f'<path d="M{x0 + scale * v:.0f} {top - 6}V{y - 2}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 15}" font-size="13" '
                        f'text-anchor="middle" fill="{t["mut"]}">{v}%</text>')
        body += bars
        y += 34
    h = y + 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">{" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Five notes about each object, one of them current; 180 games, two plays each, Qwen3-4B</text>\n'
            + "\n".join(body) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    _, notes, records = check.load()
    shares = check.numbers(notes, records)[0]
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, shares).encode("utf-8"))
