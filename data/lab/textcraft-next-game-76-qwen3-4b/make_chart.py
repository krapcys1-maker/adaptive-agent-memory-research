"""Draw chart-light.svg and chart-dark.svg from the data. Standard library only:

    python -B data/lab/textcraft-next-game-76-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("next_game_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
ROWS = {"brak": "no note", "obojetna": "note, neutral sentence", "falszywa": "note, false cause", "prawdziwa": "note, true cause", "regula": "note, bare rule"}
TITLE = "The bare rule beat a neutral sentence; for the true cause it is open"


def won(d):
    return {v: sum(g["won"] for g in d["games"] if g["version"] == v) for v in ROWS}


def chart(theme, wins):
    t, bars, desc, x0, scale, y = THEMES[theme], [], [], 220, 9.6, 90
    top = y - 6
    for v, name in ROWS.items():
        share = 100 * wins[v] / 228
        w = round(scale * share, 1)
        bars += [f'<text x="28" y="{y + 16}" font-size="14" fill="{t["mut"]}">{name}</text>',
                 f'<path d="M{x0} {y + 2}h{w - 4:.1f}a4 4 0 0 1 4 4v10a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>',
                 f'<text x="{x0 + w + 8:.1f}" y="{y + 17}" font-size="14" fill="{t["ink"]}">{share:.0f}% <tspan fill="{t["mut"]}">({wins[v]})</tspan></text>']
        desc.append(f"{name}: {wins[v]} of 228, {share:.1f}%.")
        y += 32
    grid = [f'<path d="M{x0 + scale * v:.0f} {top}V{y}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 18}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 10, 20, 30, 40, 50)]
    h = y + 36
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Games won with each note. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Games won of 228 in each version; TextCraft, 76 tasks, Qwen3-4B</text>\n' + "\n".join(grid + bars) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    wins = won(check.load())
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, wins).encode("utf-8"))
