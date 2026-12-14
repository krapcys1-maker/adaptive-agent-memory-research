"""Generate the README forest plot from the published contrasts. Run with Python 3."""
from decimal import Decimal
from pathlib import Path
import re
from xml.sax.saxutils import escape

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "assets/promo/results.svg"
ERRATA = ROOT / "docs/11-research-laboratory/errata"
GROUPS = (
    ("ALFWorld", "Qwen3-4B", (
        ("V5B*", "ladder-r4-v5b", "retrieved_task"),
        ("V6*", "ladder-r4-v6", "retrieved_task"),
        ("V6-W2", "ladder-r4-v6-w2", "experience_memory"),
    )),
    ("ALFWorld", "Claude Haiku 5.5", (
        ("HARD", "api-haiku-hard-v1", "retrieved_task"),
        ("REP", "api-haiku-rep-t20-v1b", "retrieved_task"),
        ("SELFBANK", "api-haiku-selfbank-v1", "retrieved_task"),
        ("RULE-V2", "api-haiku-rule-v2", "retrieved_task"),
    )),
    ("TextCraft", "Claude Haiku 5.5", (
        ("COMPOUND", "api-haiku-compound-v1b", "experience_memory"),
        ("RT-SWAP", "api-haiku-rt-swap-v1", "retrieved_task"),
    )),
)


def contrast(path, prefix):
    raw = path.read_text(encoding="utf-8")
    number = r"([+−-]0\.\d{3})"
    pattern = re.escape(prefix) + rf" \| {number} \| \[{number}, {number}\] \|"
    matches = re.findall("^" + pattern, raw, re.M)
    if len(matches) != 1:
        raise ValueError(f"Expected one {prefix} row in {path}, got {len(matches)}")
    # Convert the printed thousandths exactly to tenths of a percentage point.
    return tuple(Decimal(x.replace("−", "-")) * 100 for x in matches[0])


def read_row(domain, study, arm):
    slug = f"{domain.lower()}-{study}"
    package = ROOT / f"data/lab/autolab-{slug}/README.md"
    values = contrast(package, f"| {arm} − placebo (primary)")
    if domain == "TextCraft":
        addendum = ERRATA / f"2026-12-13-{slug}-target-clustering.md"
        binding = contrast(addendum, f"Binding: `{arm}` − `placebo`")
        if binding[0] != values[0]:
            raise ValueError(f"Point estimates disagree for {slug}")
        values = binding
    diff, lo, hi = values
    if not -5 <= lo <= diff <= hi <= 40:
        raise ValueError(f"Check axis or interval for {slug}")
    return values


def x(value):
    return f"{266 + 9 * value:.1f}"


def generate():
    lines = []
    description = ["Solve rate minus placebo in percentage points. Asterisks mark wider sequential intervals.",
                   "Taken alone, the other intervals are 98.3% in HARD, REP and RULE-V2, 97.5% in SELFBANK and 95% in V6-W2 "
                   "and TextCraft. TextCraft intervals cluster by target. Games overlap across studies."]
    y = 110
    for domain, model, studies in GROUPS:
        description.append(f"{domain}, {model}.")
        lines.append(f'<rect y="{y - 36}" width="740" height="50" fill="#1e3049"/>')
        lines.append(f'<text x="26" y="{y}" fill="#b9dfff" font-weight="600">{domain} · {model}</text>')
        bottom = y + 14 + len(studies) * 52
        for tick in range(0, 41, 10):
            color = "#cbd5e1" if tick == 0 else "#42546c"
            lines.append(f'<path d="M{x(tick)} {y+14}V{bottom}" stroke="{color}" stroke-width="2"/>')
        for name, study, arm in studies:
            diff, lo, hi = read_row(domain, study, arm)
            description.append(f"{name} {diff:+.1f} ({lo:+.1f} to {hi:+.1f}).")
            y += 52
            a, b = x(lo), x(hi)
            lines.extend([
                f'<text x="26" y="{y-2}">{name}</text>',
                f'<path d="M{a} {y-12}H{b} M{a} {y-22}v20 M{b} {y-22}v20" stroke="#93c5fd" stroke-width="5"/>',
                f'<circle cx="{x(diff)}" cy="{y-12}" r="11" fill="#fbbf24" stroke="#0f172a" stroke-width="3"/>',
                f'<text x="716" y="{y-2}" text-anchor="end" font-weight="600">{diff:+.1f}</text>',
            ])
        y += 50
    for tick in range(0, 41, 10):
        label = f"+{tick}" if tick else "0"
        lines.append(f'<text x="{x(tick)}" y="{y}" text-anchor="middle">{label}</text>')
    plot = "\n    ".join(lines)
    return f"""<svg xmlns="http://www.w3.org/2000/svg" width="740" height="{y+28}" viewBox="0 0 740 {y+28}" role="img" aria-labelledby="title desc">
  <title id="title">Difference in solve rate over placebo</title>
  <desc id="desc">{escape(" ".join(description))}</desc>
  <rect width="740" height="{y+28}" rx="24" fill="#0f172a"/>
  <g font-family="system-ui, -apple-system, Segoe UI, sans-serif" font-size="28" fill="#f8fafc">
    <text x="26" y="48" font-weight="700" font-size="32">Solve rate over placebo</text>
    <text x="716" y="48" text-anchor="end" fill="#cbd5e1">Percentage points</text>
    {plot}
    <text x="26" y="{y}" fill="#cbd5e1">* Sequential</text>
  </g>
</svg>
"""


if __name__ == "__main__":
    OUT.write_bytes(generate().encode("utf-8"))
