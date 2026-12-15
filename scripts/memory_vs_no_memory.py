"""Examples against no memory at all, from the published per-game tables (standard library only).

Prints the rows of the README table "The same games against no memory". Intervals are plain paired 95% intervals that
treat games as independent: no correction for several comparisons, interim looks or shared targets. Descriptive only.

Usage: python scripts/memory_vs_no_memory.py
"""

from __future__ import annotations

import csv
import math
from collections import defaultdict
from pathlib import Path

LAB = Path(__file__).resolve().parents[1] / "data" / "lab"
STUDIES = [
    ("V5B", "autolab-alfworld-ladder-r4-v5b", "retrieved_task"),
    ("V6", "autolab-alfworld-ladder-r4-v6", "retrieved_task"),
    ("V6-W2", "autolab-alfworld-ladder-r4-v6-w2", "experience_memory"),
    ("HARD", "autolab-alfworld-api-haiku-hard-v1", "retrieved_task"),
    ("REP", "autolab-alfworld-api-haiku-rep-t20-v1b", "retrieved_task"),
    ("SELFBANK", "autolab-alfworld-api-haiku-selfbank-v1", "retrieved_task"),
    ("RULE-V2", "autolab-alfworld-api-haiku-rule-v2", "retrieved_task"),
    ("COMPOUND", "autolab-textcraft-api-haiku-compound-v1b", "experience_memory"),
    ("RT-SWAP", "autolab-textcraft-api-haiku-rt-swap-v1", "retrieved_task"),
]
# Scored before the game was over: `solved` = by the scoring step (step 20 in ALFWorld, 1.25 times the length of the
# expert solution, rounded up, in RT-SWAP); `won_step` = the step of a win at any time up to the last allowed step.
SCORED_EARLY = {"HARD", "REP", "SELFBANK", "RULE-V2", "RT-SWAP"}
CUT_SHORT = {"COMPOUND"}  # the game itself ended at 1.25 times the length of the expert solution, rounded up


def outcomes(folder: str, early: bool) -> dict[str, dict[str, dict[str, bool]]]:
    games: dict[str, dict[str, dict[str, bool]]] = defaultdict(dict)
    with (LAB / folder / "per_unit.csv").open(encoding="utf-8", newline="") as handle:
        for row in csv.DictReader(handle):
            solved = row["solved"].strip().lower() in ("1", "true", "1.0")
            won = row["won_step"].strip() != "" if early else solved
            if not early and row.get("won_step", "").strip():
                raise ValueError(f"{folder}: has winning steps; list the study in SCORED_EARLY")
            if solved and not won:
                raise ValueError(f"{folder}: solved without a winning step: {row['unit']} {row['arm']}")
            if (row["cycle"], row["seed"]) != ("1", "0") or row["arm"] in games[row["unit"]]:
                raise ValueError(f"{folder}: expected one row per game and arm: {row['unit']} {row['arm']}")
            games[row["unit"]][row["arm"]] = {"solved": solved, "won": won}
    return games


def difference(games: dict, arm: str, control: str, key: str) -> tuple[float, float, float]:
    diffs = [int(game[arm][key]) - int(game[control][key]) for game in games.values()]
    mean = sum(diffs) / len(diffs)
    half = 1.96 * math.sqrt(sum((d - mean) ** 2 for d in diffs) / (len(diffs) - 1) / len(diffs))
    return 100 * mean, 100 * (mean - half), 100 * (mean + half)


def fmt(values: tuple[float, float, float]) -> str:
    mean, low, high = (f"{v:+.1f}".replace("-", "−") for v in values)
    return f"{mean} ({low} to {high})"


def main() -> None:
    print("| Study | As scored, over placebo | As scored, over no memory | Whole game, over no memory |")
    print("| --- | --- | --- | --- |")
    for name, folder, arm in STUDIES:
        games = outcomes(folder, name in SCORED_EARLY)
        if name in SCORED_EARLY:
            whole = fmt(difference(games, arm, "none", "won"))
        else:
            whole = "not measured" if name in CUT_SHORT else "same"
        over_placebo = f"{difference(games, arm, 'placebo', 'solved')[0]:+.1f}".replace("-", "−")
        print(f"| {name} | {over_placebo} | {fmt(difference(games, arm, 'none', 'solved'))} | {whole} |")


if __name__ == "__main__":
    main()
