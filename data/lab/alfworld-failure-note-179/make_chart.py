"""Draw chart-light.svg and chart-dark.svg from per_episode.csv. Standard library only:

    python data/lab/alfworld-failure-note-179/make_chart.py"""
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = (("placebo", "Filler, no note", ""), ("note_fact", "Fact", "the fork was put in the sidetable without being cleaned ..."), ("note_ban", "Ban", "never put the fork in the sidetable without cleaning it ..."),
        ("note_advice", "Advice", "always clean the fork in the sinkbasin first, before ..."), ("type_rule", "Card with all steps of the task", ""))
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da", "low": "#8c959f"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff", "low": "#6e7681"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"
TITLE = "One mistake, written down in three ways"


def shares():
    won, n = Counter(), Counter()
    for r in csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")):
        n[r["model"], r["arm"]] += 1
        won[r["model"], r["arm"]] += int(r["won"])
    if len(n) != 10 or set(n.values()) != {537}:
        raise SystemExit("expected 537 episodes in each of 10 cells")
    return {k: 100 * won[k] / n[k] for k in n}


def chart(theme):
    t, s, body, desc, y, x0, scale = THEMES[theme], shares(), [], [], 100, 420, 3.8
    top = y - 12
    for model in ("Qwen3-4B", "Qwen3.5-9B"):
        body.append(f'<text x="28" y="{y}" font-size="15" font-weight="700" fill="{t["ink"]}">{model}</text>')
        y += 16
        for arm, name, words in ARMS:
            v, note = s[model, arm], bool(words)
            w = round(scale * v, 1)
            body.append(f'<text x="44" y="{y + (12 if note else 20)}" font-size="14" fill="{t["ink"]}">{name}</text>')
            if note:
                body.append(f'<text x="44" y="{y + 28}" font-size="12" fill="{t["mut"]}">“{words}”</text>')
            if w >= 4:
                body.append(f'<path d="M{x0} {y + 5}h{w - 4:.1f}a4 4 0 0 1 4 4v12a4 4 0 0 1 -4 4h-{w - 4:.1f}z" fill="{t["acc"] if note else t["low"]}"/>')
            body.append(f'<text x="{x0 + w + 8:.1f}" y="{y + 20}" font-size="14" fill="{t["ink"]}">{v:.0f}%</text>')
            desc.append(f"{model}, {name}: {v:.1f}%.")
            y += 38
        y += 22
    grid = "".join(f'<path d="M{x0 + scale * v:.0f} {top}V{y - 24}" stroke="{t["grid"]}"/><text x="{x0 + scale * v:.0f}" y="{y - 6}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 25, 50, 75))
    h = y + 12
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{TITLE}</title>\n<desc id="desc">Share of plays won within 50 steps. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">{TITLE}</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Share of plays won within 50 steps; 179 new ALFWorld games that need cleaning or cooling, three plays each</text>\n'
            + grid + "\n" + "\n".join(body) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name).encode("utf-8"))
