"""Draw chart-light.svg and chart-dark.svg from the data. Standard library only:

    python data/lab/alfworld-old-lesson-121-qwen3-4b/make_chart.py"""
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("old_lesson_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
LABELS = {"whole_history": "whole history kept", "lesson_only": "old places deleted, lesson kept", "deleted": "old places and event deleted",
          "neutral_history": "control: history, no lesson", "neutral_only": "control: event, no lesson"}
PANELS = (("cool", "Cooling games: the lesson works"), ("clean", "Cleaning games: the lesson does not work"))
TITLE = "Delete the old memory, and the lesson in it is gone too"


def chart(theme, steps):
    t, body, desc, x0, scale, y = THEMES[theme], [], [], 262, 4.6, 82
    for step, head in PANELS:
        games, table, _ = steps[step]
        body.append(f'<text x="28" y="{y + 14}" font-size="15" font-weight="600" fill="{t["ink"]}">{head} ({games} games)</text>')
        top = y = y + 28
        bars = []
        for version, label in LABELS.items():
            v = table[version]["won"]
            w = round(scale * v, 1)
            bars.append(f'<text x="{x0 - 12}" y="{y + 15}" font-size="14" text-anchor="end" fill="{t["ink"]}">{label}</text>')
            if w >= 4:
                bars.append(f'<path d="M{x0} {y}h{w - 4:.1f}a4 4 0 0 1 4 4v12a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>')
            bars.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 15}" font-size="14" fill="{t["ink"]}">{v:.0f}%</text>')
            desc.append(f"{step}, {label}: {v:.1f}%.")
            y += 28
        for v in (0, 25, 50, 75, 100):
            body.append(f'<path d="M{x0 + scale * v:.0f} {top - 6}V{y - 2}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y + 15}" font-size="13" '
                        f'text-anchor="middle" fill="{t["mut"]}">{v}%</text>')
        body += bars
        y += 34
    h = y + 2
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of plays won. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Games won within 20 steps; two plays per game and version, Qwen3-4B, ALFWorld</text>\n'
            + "\n".join(body) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    _, notes, records, _ = check.load()
    steps = check.numbers(notes, records)["steps"]
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, steps).encode("utf-8"))
