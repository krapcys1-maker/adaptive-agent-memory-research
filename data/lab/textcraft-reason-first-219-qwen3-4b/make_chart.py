"""Draw chart-light.svg and chart-dark.svg from the data. Standard library only:

    python -B data/lab/textcraft-reason-first-219-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("reason_first_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da", "soft": "#9ec8f5"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff", "soft": "#27507f"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
ROWS = {"inna": "copies an unrelated recipe first", "odrazu": "answers at once", "mysl": "reasons first", "przepis": "copies the right recipe first"}
TITLE = "Reasoning helps it name the cause, the right recipe helps more"


def levels(n):
    """All versions on the 157 places that have all four of them."""
    line = ", places with the right line"
    return {v: tuple(n["level"][m + line if v in ("odrazu", "mysl") else m][v][0] for m in ("named", "clean")) for v in ROWS}


def chart(theme, shares):
    t, bars, desc, x0, scale, y = THEMES[theme], [], [], 260, 6.6, 116
    top = y - 6
    for v, name in ROWS.items():
        named, clean = shares[v]
        a, b = round(scale * clean, 1), round(scale * named, 1)
        bars += [f'<text x="28" y="{y + 16}" font-size="14" fill="{t["mut"]}">{name}</text>',
                 f'<path d="M{x0} {y + 2}h{a - 1:.1f}v18h-{a - 1:.1f}z" fill="{t["acc"]}"/>',
                 f'<path d="M{x0 + a + 1:.1f} {y + 2}h{b - a - 5:.1f}a4 4 0 0 1 4 4v10a4 4 0 0 1 -4 4h-{b - a - 5:.1f}z" fill="{t["soft"]}"/>',
                 f'<text x="{x0 + b + 8:.1f}" y="{y + 17}" font-size="14" fill="{t["ink"]}">{named:.0f}% <tspan fill="{t["mut"]}">({clean:.0f}%)</tspan></text>']
        desc.append(f"{name}: {named:.1f}%, without anything false {clean:.1f}%.")
        y += 32
    grid = [f'<path d="M{x0 + scale * v:.0f} {top}V{y}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 18}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 20, 40, 60)]
    h = y + 36
    key = (f'<rect x="28" y="76" width="12" height="12" rx="2" fill="{t["acc"]}"/><text x="46" y="87" font-size="13" fill="{t["mut"]}">names a true cause and says nothing false (in brackets)</text>'
           f'<rect x="410" y="76" width="12" height="12" rx="2" fill="{t["soft"]}"/><text x="428" y="87" font-size="13" fill="{t["mut"]}">names a true cause, but also says something false</text>')
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of explanations that name a true cause of the refusal. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Why was the command refused? 157 places in lost TextCraft games, three answers each; Qwen3-4B</text>\n{key}\n'
            + "\n".join(grid + bars) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    d = check.load()
    shares = levels(check.numbers(d, check.check(d)))
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, shares).encode("utf-8"))
