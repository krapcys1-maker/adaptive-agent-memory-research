"""Draw chart-light.svg and chart-dark.svg from the data. Standard library only:

    python data/lab/alfworld-lesson-misfit-302-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lesson_misfit_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
LABELS = {"with_condition": "Lesson with its condition", "lesson": "Lesson", "always_advice": "“Always clean it first”", "control": "Control, no lesson"}
PANELS = {"cleaning": "Tasks where the lesson fits: put a clean mug in cabinet", "heating": "Tasks where it does not fit: put a hot mug in cabinet", "plain": "Tasks where it does not fit: put a mug in cabinet"}
TITLE = "Say when a lesson applies: far more wins where it fits"


def chart(theme, tables):
    t, bars, desc, x0, scale, y = THEMES[theme], [], [], 260, 4.7, 100
    top = y
    for kind, heading in PANELS.items():
        bars.append(f'<text x="28" y="{y}" font-size="15" font-weight="600" fill="{t["ink"]}">{heading}</text>')
        y += 12
        for version, name in LABELS.items():
            v = tables[kind][version]["won"]
            w = round(scale * v, 1)
            bars.append(f'<text x="28" y="{y + 16}" font-size="14" fill="{t["mut"]}">{name}</text>')
            if w >= 4:
                bars.append(f'<path d="M{x0} {y + 2}h{w - 4:.1f}a4 4 0 0 1 4 4v10a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>')
            bars.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 17}" font-size="14" fill="{t["ink"]}">{v:.0f}%</text>')
            desc.append(f"{kind}, {name}: {v:.1f}%.")
            y += 25
        y += 30
    y -= 24
    grid = [f'<text x="{x0 + scale * v:.0f}" y="{y + 9}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 25, 50, 75, 100)]
    for i in range(3):
        a = top + 12 + i * 142
        grid += [f'<path d="M{x0 + scale * v:.0f} {a}V{a + 100}" stroke="{t["grid"]}"/>' for v in (0, 25, 50, 75, 100)]
    h = y + 26
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of plays won. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Share of plays won: 108, 147 and 47 games, two plays each within 20 steps; Qwen3-4B, ALFWorld</text>\n'
            + "\n".join(grid + bars) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    tables = check.numbers(*check.load())["table"]
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, tables).encode("utf-8"))
