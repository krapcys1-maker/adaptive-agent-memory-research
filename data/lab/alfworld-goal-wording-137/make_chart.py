"""Draw chart-light.svg and chart-dark.svg from per_episode.csv. Standard library only:

    python data/lab/alfworld-goal-wording-137/make_chart.py"""
import csv
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ARMS = (("none", "no memory"), ("placebo", "filler of the same length"), ("type_rule", "short rule card"),
        ("retrieved_task", "two similar examples"))
THEMES = {"light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da", "low": "#6e7781"},
          "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff", "low": "#9198a1"}}
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"


def shares():
    won, n = Counter(), Counter()
    for r in csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")):
        key = r["model"], r["arm"], r["wording"]
        n[key] += 1
        won[key] += int(r["won"])
    if len(n) != 16 or set(n.values()) != {411}:
        raise SystemExit("expected 411 episodes in each of 16 cells")
    return {k: 100 * won[k] / n[k] for k in n}


def x(v):
    return round(250 + 6.2 * v, 1)


def chart(theme):
    t, s, body, desc, y = THEMES[theme], shares(), [], [], 142
    for model in ("Qwen3-4B", "Qwen3.5-9B"):
        body.append(f'<text x="28" y="{y}" font-size="15" font-weight="700" fill="{t["ink"]}">{model}</text>')
        y += 32
        for arm, label in ARMS:
            a, n = s[model, arm, "adjective"], s[model, arm, "named"]
            left, right = (a, n) if a <= n else (n, a)
            ink = {a: t["mut"], n: t["ink"]}
            body.append(f'<text x="44" y="{y + 5}" font-size="14" fill="{t["ink"]}">{label}</text>')
            body.append(f'<path d="M{x(left)} {y}H{x(right)}" stroke="{t["acc"]}" stroke-opacity=".35" stroke-width="4"/>')
            body.append(f'<circle cx="{x(n)}" cy="{y}" r="7" fill="{t["acc"]}" stroke="{t["bg"]}" stroke-width="2"/>')
            body.append(f'<circle cx="{x(a)}" cy="{y}" r="6" fill="{t["bg"]}" stroke="{t["low"]}" stroke-width="2.5"/>')
            body.append(f'<text x="{x(left) - 13}" y="{y + 5}" font-size="13" text-anchor="end" fill="{ink[left]}">{left:.0f}%</text>')
            body.append(f'<text x="{x(right) + 13}" y="{y + 5}" font-size="13" fill="{ink[right]}">{right:.0f}%</text>')
            desc.append(f"{model}, {label}: named action {n:.1f}%, adjective {a:.1f}%.")
            y += 32
        y += 14
    grid = "".join(f'<path d="M{x(v)} 118V{y - 24}" stroke="{t["grid"]}"/><text x="{x(v)}" y="{y - 4}" font-size="13" text-anchor="middle" '
                   f'fill="{t["mut"]}">{v}%</text>' for v in (0, 25, 50, 75))
    h = y + 14
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="800" height="{h}" viewBox="0 0 800 {h}" role="img" aria-labelledby="title desc">\n'
            '<title id="title">The same games, two ways to state the goal</title>\n'
            f'<desc id="desc">Share of 137 ALFWorld games won within 50 steps, three plays per game. {" ".join(desc)}</desc>\n'
            f'<rect x=".5" y=".5" width="799" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="20" font-weight="700" fill="{t["ink"]}">The same games, two ways to state the goal</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Share of plays won within 50 steps; 137 games that need cleaning, heating or cooling, three plays each</text>\n'
            f'<circle cx="35" cy="88" r="7" fill="{t["acc"]}"/><text x="50" y="93" font-size="14" fill="{t["ink"]}">“clean some mug and put it in cabinet”</text>\n'
            f'<circle cx="345" cy="88" r="6" fill="{t["bg"]}" stroke="{t["low"]}" stroke-width="2.5"/><text x="360" y="93" font-size="14" fill="{t["ink"]}">“put a clean mug in cabinet”</text>\n'
            + grid + "\n" + "\n".join(body) + "\n</g>\n</svg>\n")


if __name__ == "__main__":
    for name in THEMES:
        (HERE / f"chart-{name}.svg").write_bytes(chart(name).encode("utf-8"))
