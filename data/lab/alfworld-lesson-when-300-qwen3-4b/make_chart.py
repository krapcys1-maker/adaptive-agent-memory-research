"""Draw chart-light.svg and chart-dark.svg from the data. Needs numpy, like check.py:

    python data/lab/alfworld-lesson-when-300-qwen3-4b/make_chart.py"""
import collections
import importlib.util
from pathlib import Path

HERE = Path(__file__).resolve().parent
spec = importlib.util.spec_from_file_location("lesson_when_check", HERE / "check.py")
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
LABELS = {"when": "“when the task asks for a {} object: …”", "words": "“some tasks ask you for a {} object: …”", "neutral": "“this is what was written down that day: …”", "lesson": "Lesson alone", "control": "No lesson"}
PANELS = (("cleaning", "clean", "Cleaning tasks, lesson about cleaning: it fits"), ("heating", "clean", "Heating tasks, lesson about cleaning: it does not fit"), ("heating", "cool", "Heating tasks, lesson about cooling: it does not fit"))
TITLE = "Saying when a lesson applies helped where the lesson fits"


def won(data):
    """Share of plays won in percent, by kind of game, lesson and version."""
    kind, out = {g["task"]: g["kind"] for g in data["games"]}, collections.defaultdict(list)
    for p in data["plays"]:
        out[kind[p["task"]], p["lesson"], p["version"]].append(p["won"])
    return {k: 100 * sum(v) / len(v) for k, v in out.items()}


def chart(theme, shares):
    t, grid, bars, desc, x0, scale, y = THEMES[theme], [], [], [], 340, 3.9, 100
    for kind, lesson, heading in PANELS:
        bars.append(f'<text x="28" y="{y}" font-size="15" font-weight="600" fill="{t["ink"]}">{heading}</text>')
        y += 12
        rows = [(name.format(lesson), shares[kind, lesson, v]) for v, name in LABELS.items() if (kind, lesson, v) in shares]
        grid += [f'<path d="M{x0 + scale * v:.0f} {y}V{y + 25 * len(rows)}" stroke="{t["grid"]}"/>' for v in (0, 25, 50, 75, 100)]
        for name, v in rows:
            w = round(scale * v, 1)
            bars.append(f'<text x="28" y="{y + 16}" font-size="14" fill="{t["mut"]}">{name}</text>')
            if w >= 4:
                bars.append(f'<path d="M{x0} {y + 2}h{w - 4:.1f}a4 4 0 0 1 4 4v10a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"]}"/>')
            bars.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 17}" font-size="14" fill="{t["ink"]}">{v:.0f}%</text>')
            desc.append(f"{heading}. {name}: {v:.1f}%.")
            y += 25
        y += 30
    y -= 24
    grid += [f'<text x="{x0 + scale * v:.0f}" y="{y + 9}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 25, 50, 75, 100)]
    h = y + 26
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of plays won. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Share of plays won within 20 steps: 150 cleaning and 150 heating games; Qwen3-4B, ALFWorld</text>\n'
            + "\n".join(grid + bars) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    shares = won(check.load())
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name, shares).encode("utf-8"))
