"""Generate the chart and the buttons at the top of the README (standard library only).

Every value is counted from the published per-episode files: a win counts when it came within 20 steps. The README table
"The numbers behind the chart" uses the same rows; tests/test_front_chart.py keeps the files, the table and the data in step.

Usage: python scripts/make_front_chart.py
"""
from __future__ import annotations

import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/promo"
STEPS = 20
ARMS = ("none", "placebo", "random_same_type", "matching")
MATCHING = {"retrieved_task", "full"}             # the place-or-procedure study calls its two full examples `full`
GROUPS = (
    ("285 games kept out of our earlier studies", (
        ("Qwen3.5-9B", "", "data/lab/alfworld-confirm-285-qwen35-9b/per_episode.csv", 285),
        ("Qwen3-4B", "", "data/lab/alfworld-confirm-285-qwen3-4b/per_episode.csv", 285),
        ("Llama-3.1-8B-Instruct", "run by @Hoyant-Su", "data/contrib/confirm-llama31-8b-hoyant-su/per_episode.csv", 285))),
    ("134 games in four rooms the example bank never saw", (
        ("Qwen3.5-9B", "", "data/lab/alfworld-unseen-134-qwen35-9b/per_episode.csv", 134),
        ("Qwen3-4B", "", "data/lab/alfworld-unseen-134-qwen3-4b/per_episode.csv", 134),
        ("gpt-6-luna", "second use of these games", "data/lab/alfworld-place-or-procedure-134-luna/records.jsonl", 134))),
)
THEMES = {
    "light": {"bg": "#ffffff", "edge": "#d1d9e0", "ink": "#1f2328", "mut": "#59636e", "grid": "#e6e9ed", "acc": "#0969da", "base": "#6e7781"},
    "dark": {"bg": "#0d1117", "edge": "#3d444d", "ink": "#f0f6fc", "mut": "#9198a1", "grid": "#262c36", "acc": "#58a6ff", "base": "#9198a1"},
}
BUTTONS = (("check", "Check a result in your browser", "#0969da"), ("task", "Pick a task", "#59636e"),
           ("gpu", "Lend a GPU", "#59636e"), ("results", "Read the results", "#59636e"))
FONT = "system-ui, -apple-system, Segoe UI, Helvetica, Arial, sans-serif"


def plays(path: Path):
    """(game, repeat, arm, winning step or None) of every play."""
    if path.suffix == ".jsonl":
        # each repeat has its own prefix, such as `pp1~`, before the name of the game
        for line in path.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            yield row["unit"].split("~", 1)[1], str(row["repeat"]), row["arm"], row["metrics"]["won_step"] if row["metrics"]["won"] else None
        return
    with path.open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            yield row["task"], row["repeat"], row["arm"], float(row["won_step"]) if row["won"].lower() in ("1", "true") else None


def shares(name: str, games: int) -> dict[str, float | None]:
    """Percent of plays won within STEPS, by arm; None for an arm the study did not run."""
    won, seen = dict.fromkeys(ARMS, 0), {arm: [] for arm in ARMS}
    for unit, repeat, arm, step in plays(ROOT / name):
        arm = "matching" if arm in MATCHING else arm
        if arm in seen:
            seen[arm].append((unit, repeat))
            won[arm] += step is not None and step <= STEPS
    for arm, units in seen.items():
        names = {unit for unit, _ in units}
        if units and (len(units) != 3 * games or set(units) != {(u, r) for u in names for r in "123"} or len(names) != games):
            raise ValueError(f"{name}: {arm} has {len(units)} plays of {len(names)} games, expected repeats 1 to 3 of {games}")
        if not units and arm != "random_same_type":
            raise ValueError(f"{name}: no plays of {arm}")
    return {arm: 100 * won[arm] / len(units) if units else None for arm, units in seen.items()}


def rows():
    return [(title, [(model, note, name, shares(name, games)) for model, note, name, games in studies])
            for title, studies in GROUPS]


def x(value: float) -> float:
    return round(215 + 5.8 * value, 1)


def dot(cx, cy, r, color, bg, hollow=False) -> str:
    return f'<circle cx="{cx}" cy="{cy}" r="{r}" fill="{bg if hollow else color}" stroke="{color if hollow else bg}" stroke-width="2"/>'


def chart(theme: str) -> str:
    t, body, desc, y = THEMES[theme], [], [], 124
    for title, studies in rows():
        body.append(f'<text x="28" y="{y + 4}" font-size="14" font-weight="600" fill="{t["mut"]}">{escape(title)}</text>')
        desc.append(f"{title}.")
        y += 40
        for model, note, _, v in studies:
            low = min(v["none"], v["placebo"])
            body.append(f'<text x="28" y="{y + (0 if note else 5)}" font-size="15" fill="{t["ink"]}">{escape(model)}</text>')
            if note:
                body.append(f'<text x="28" y="{y + 16}" font-size="12" fill="{t["mut"]}">{escape(note)}</text>')
            body.append(f'<path d="M{x(low)} {y}H{x(v["matching"])}" stroke="{t["acc"]}" stroke-opacity=".35" stroke-width="4"/>')
            body.append(dot(x(v["placebo"]), y, 6, t["base"], t["bg"], True))
            if v["random_same_type"] is not None:
                body.append(dot(x(v["random_same_type"]), y, 7, t["acc"], t["bg"], True))
            body.append(f'<circle cx="{x(v["none"])}" cy="{y}" r="5" fill="{t["base"]}"/>')     # on top: may equal the ring below
            body.append(dot(x(v["matching"]), y, 8, t["acc"], t["bg"]))
            body.append(f'<text x="{x(v["matching"]) + 15}" y="{y + 6}" font-size="16" font-weight="700" fill="{t["ink"]}">{v["matching"]:.0f}%</text>')
            body.append(f'<text x="{x(v["none"])}" y="{y - 11}" font-size="13" text-anchor="middle" fill="{t["mut"]}">{v["none"]:.0f}%</text>')
            rand = "not run" if v["random_same_type"] is None else f'{v["random_same_type"]:.1f}%'
            desc.append(f'{model}: no memory {v["none"]:.1f}%, filler {v["placebo"]:.1f}%, random examples {rand}, '
                        f'similar examples {v["matching"]:.1f}%.')
            y += 42
        y += 8
    grid = "".join(f'<path d="M{x(v)} 106V{y - 22}" stroke="{t["grid"]}"/><text x="{x(v)}" y="{y}" font-size="13" '
                   f'text-anchor="middle" fill="{t["mut"]}">{v}%</text>' for v in (0, 25, 50, 75, 100))
    legend = "".join(dot(cx, 82, 8 if big else 7 if hollow and c == "acc" else 6 if hollow else 5, t[c], t["bg"], hollow) + f'<text x="{cx + 14}" y="87" font-size="14" fill="{t["ink"]}">{s}</text>'
                     for cx, c, hollow, big, s in ((36, "base", False, False, "no memory"), (144, "base", True, False, "filler, similar length"),
                                                   (314, "acc", True, False, "two random examples, same task type"),
                                                   (584, "acc", False, True, "two examples, similar goal")))
    h = y + 20
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="860" height="{h}" viewBox="0 0 860 {h}" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">Two solved examples with a similar goal win more games</title>\n'
            f'<desc id="desc">{escape(f"Share of ALFWorld games won within {STEPS} steps, three plays per game. " + " ".join(desc))}</desc>\n'
            f'<rect x=".5" y=".5" width="859" height="{h - 1}" rx="12" fill="{t["bg"]}" stroke="{t["edge"]}"/>\n<g font-family="{FONT}">\n'
            f'<text x="28" y="38" font-size="21" font-weight="700" fill="{t["ink"]}">Two solved examples with a similar goal win more ALFWorld games</text>\n'
            f'<text x="28" y="60" font-size="14" fill="{t["mut"]}">Share of plays won within {STEPS} steps, three plays per game. Grey numbers: no memory</text>\n'
            + legend + "\n" + grid + "\n" + "\n".join(body) + "\n</g>\n</svg>\n")


def button(label: str, color: str) -> str:
    w = round(len(label) * 7.6 + 34)
    return (f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="36" viewBox="0 0 {w} 36" role="img" aria-labelledby="title desc">\n'
            f'<title id="title">{label}</title>\n<desc id="desc">Button: {label}</desc>\n<rect width="{w}" height="36" rx="7" fill="{color}"/>\n'
            f'<text x="{w / 2}" y="23" font-family="{FONT}" font-size="14" font-weight="600" text-anchor="middle" fill="#ffffff">{label}</text>\n</svg>\n')


def files() -> dict[Path, str]:
    out = {OUT / f"front-{theme}.svg": chart(theme) for theme in THEMES}
    return out | {OUT / f"button-{name}.svg": button(label, color) for name, label, color in BUTTONS}


def table() -> str:
    """The rows of the README table behind the chart."""
    lines = []
    for (_, studies), games in zip(rows(), ("285 unused `train` games", "134 `valid_unseen` games, four new rooms"), strict=True):
        for model, note, name, v in studies:
            cells = ["not run" if v[a] is None else f"{v[a]:.1f}%" for a in ARMS]
            cells[-1] = f"**{cells[-1]}**"
            lines.append(f"| {games} | [{model}]({name.rsplit('/', 1)[0]}/README.md){', ' + note if note else ''} | " + " | ".join(cells) + " |")
    return "\n".join(lines)


if __name__ == "__main__":
    for path, text in files().items():
        path.write_bytes(text.encode("utf-8"))
    print(table())
