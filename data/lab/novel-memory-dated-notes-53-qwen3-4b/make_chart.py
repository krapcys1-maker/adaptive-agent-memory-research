"""Draw chart-light.svg and chart-dark.svg from the data. Standard library only:

    python -B data/lab/novel-memory-dated-notes-53-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("dated_notes_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da", "soft": "#9ec8f5"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff", "soft": "#27507f"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
ROWS = {"zapisano": "day written down", "zrodlo": "+ who and how they know", "obie_same": "+ month, read by the model", "obie_daty": "+ month, set with care"}
TITLE = "The month of origin helps when it is set with care"


def levels(d):
    rows = check.rows_of(d)
    return {v: tuple(check.mean(check.shares(rows, v, sort)) for sort in (check.TRAP, check.CHANGE)) for v in ROWS}


def chart(theme, shares):
    t, bars, desc, x0, scale, y = THEMES[theme], [], [], 250, 6.0, 116
    top = y - 6
    for v, name in ROWS.items():
        bars.append(f'<text x="28" y="{y + 23}" font-size="14" fill="{t["mut"]}">{name}</text>')
        for share, colour, dy in zip(shares[v], (t["acc"], t["soft"]), (0, 18)):
            w = round(scale * share, 1)
            bars += [f'<path d="M{x0} {y + dy}h{w - 4:.1f}a4 4 0 0 1 4 4v8a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{colour}"/>',
                     f'<text x="{x0 + w + 8:.1f}" y="{y + dy + 13}" font-size="13" fill="{t["ink"]}">{share:.0f}%</text>']
        desc.append(f"{name}: traps {shares[v][0]:.1f}%, real changes {shares[v][1]:.1f}%.")
        y += 48
    y -= 8
    grid = [f'<path d="M{x0 + scale * v:.0f} {top}V{y}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 18}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 20, 40, 60, 80)]
    h = y + 36
    key = (f'<rect x="28" y="76" width="12" height="12" rx="2" fill="{t["acc"]}"/><text x="46" y="87" font-size="13" fill="{t["mut"]}">trap: the newest note is old information (28)</text>'
           f'<rect x="350" y="76" width="12" height="12" rx="2" fill="{t["soft"]}"/><text x="368" y="87" font-size="13" fill="{t["mut"]}">real change: the newest note is true (25)</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Right answers by what stands before each note. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Right answers; 53 questions about two books, five answers each; Qwen3-4B</text>\n{key}\n' + "\n".join(grid + bars) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    shares = levels(check.load())
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, shares).encode("utf-8"))
