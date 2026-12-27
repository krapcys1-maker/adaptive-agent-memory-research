"""Draw chart-light.svg and chart-dark.svg from the data. Standard library only:

    python data/lab/alfworld-lesson-parts-90-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lesson_parts_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
LABELS = {"whole_note": ("Whole note", "... another game and did not solve it. Task: ... Note: always cool ..."), "with_the_game": ("With the game", "... another game and did not solve it. Note: always cool ..."),
          "with_the_task": ("With the task", "Task: put a cool mug in sidetable. Note: always cool ..."), "labelled_advice": ("Labelled advice", "Note: always cool the mug in the fridge first, ..."),
          "bare_advice": ("Bare advice", "always cool the mug in the fridge first, ..."), "control": ("Control", "... another game and did not solve it. Task: ... no advice")}
TITLE = "A lesson helps more when the note says where it comes from"


def chart(theme, table):
    t, body, desc, x0, scale, y = THEMES[theme], [], [], 500, 2.35, 92
    bars, top = [], y
    for version, (name, words) in LABELS.items():
        v = table[version]["won"]
        w = round(scale * v, 1)
        bars.append(f'<text x="28" y="{y + 11}" font-size="15" font-weight="600" fill="{t["ink"]}">{name}</text><text x="28" y="{y + 29}" font-size="13" fill="{t["mut"]}">“{words}”</text>')
        if w >= 4:
            bars.append(f'<path d="M{x0} {y + 4}h{w - 4:.1f}a4 4 0 0 1 4 4v14a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>')
        bars.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 20}" font-size="15" fill="{t["ink"]}">{v:.0f}%</text>')
        desc.append(f"{name}: {v:.1f}%.")
        y += 46
    for v in (0, 25, 50, 75, 100):
        body.append(f'<path d="M{x0 + scale * v:.0f} {top - 6}V{y - 8}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 9}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>')
    h = y + 26
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of plays won. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">90 cooling games, four plays each within 20 steps; Qwen3-4B, ALFWorld</text>\n'
            + "\n".join(body + bars) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    table = check.numbers(*check.load())["table"]
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, table).encode("utf-8"))
