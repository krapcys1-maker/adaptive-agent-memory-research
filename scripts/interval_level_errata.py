"""Errata for the interval label of seven packages (issue #231).

Their results tables head the intervals "95% interval", but the bounds use the Bonferroni cutoff z stored in
`knowledge.jsonl`, which is larger than 1.96. Each erratum states the true level. No number, state or verdict changes.

    python scripts/interval_level_errata.py            # write the files
    python scripts/interval_level_errata.py --check    # compare the files with the packages
"""
from __future__ import annotations

import json
import sys
from pathlib import Path
from statistics import NormalDist

ROOT = Path(__file__).resolve().parents[1]
ERRATA = ROOT / "docs" / "11-research-laboratory" / "errata"
HEAD = "| comparison | difference | 95% interval |"
PROGRAMS = ("ALFWORLD-API-HAIKU-HARD-V1", "ALFWORLD-API-HAIKU-REP-T20-V1B", "ALFWORLD-API-HAIKU-RULE-V2",
            "ALFWORLD-API-HAIKU-SELFBANK-V1", "TEXTCRAFT-API-HAIKU-COMPOUND-V1B", "TEXTCRAFT-API-HAIKU-RT-SWAP-V1",
            "TEXTCRAFT-M5-EM7")
# intervals of these packages that come from another method and keep their own label
OTHER = {
    "TEXTCRAFT-API-HAIKU-COMPOUND-V1B": "The registered intervals clustered by target are in their own "
        "[addendum](2026-12-13-textcraft-api-haiku-compound-v1b-target-clustering.md). They are not affected.",
    "TEXTCRAFT-API-HAIKU-RT-SWAP-V1": "The registered intervals clustered by target are in their own "
        "[addendum](2026-12-13-textcraft-api-haiku-rt-swap-v1-target-clustering.md). They are not affected.",
    "TEXTCRAFT-M5-EM7": "The binding result of this package is the registered analysis. Its intervals are 95% bootstrap "
        "intervals and their label is correct. Only the automatic table is affected.",
}


def package(program: str) -> Path:
    return ROOT / "data" / "lab" / f"autolab-{program.lower()}"


def erratum(program: str) -> Path:
    return ERRATA / f"2026-12-14-{program.lower()}-interval-level.md"


def text(program: str) -> str:
    folder = package(program)
    rows = [json.loads(x) for x in (folder / "knowledge.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    result = [r["payload"] for r in rows if r["kind"] == "result"][-1]
    if HEAD not in (folder / "README.md").read_text(encoding="utf-8"):
        raise ValueError(f"{program}: the README does not carry the label this erratum corrects")
    z = float(result["z"])
    one = 2 * NormalDist().cdf(z) - 1
    primary = round(0.05 / (1 - one))
    extra = f"\n{OTHER[program]}\n" if program in OTHER else ""
    return f"""# Erratum: the "95% interval" column of {program} is a {one:.1%} interval

Added 2026-12-14. Package: [`{folder.name}`](../../../data/lab/{folder.name}/README.md). Its published bytes are unchanged.
Reported by moxclaw in [#231](https://github.com/krapcys1-maker/adaptive-agent-memory-research/issues/231).

The results table of the package README heads its intervals "95% interval". The bounds are difference ± z · SE with
z = {z:.3f}, not 1.96, because the lab divides the 5% error rate by the {primary} primary comparisons of this program. One
interval alone therefore has a level of **{one:.1%}**.

This corrects a label. No number, state, verdict or direction status changes.

- The primary comparisons together keep the 5% error rate. Comparisons with `none` use the same z but are not part of it.
- For an ordinary 95% interval, keep the difference and multiply the half-width by {NormalDist().inv_cdf(0.975) / z:.3f}. It is only for
  reading and does not change a registered state.
- The intervals under "Measurement checks" are 95% bootstrap intervals. Their label is correct.
{extra}"""


def main() -> int:
    bad = []
    for program in PROGRAMS:
        path, want = erratum(program), text(program)
        if "--check" in sys.argv[1:]:
            if not path.is_file() or path.read_text(encoding="utf-8") != want:
                bad.append(path.name)
        else:
            path.write_text(want, encoding="utf-8", newline="\n")
    print("differs from the package: " + ", ".join(bad) if bad else f"{len(PROGRAMS)} errata match their packages")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
