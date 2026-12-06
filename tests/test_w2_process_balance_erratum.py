"""Erratum of 2026-12-01 on the ALFWORLD-LADDER-R4-V6-W2 process-balance values.

Recomputes every number on docs/11-research-laboratory/errata/2026-12-01-alfworld-ladder-r4-v6-w2-process-balance.md from
the package's per_unit.csv and checks the quoted registry values against its knowledge.jsonl."""

from __future__ import annotations

import csv
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "data" / "lab" / "autolab-alfworld-ladder-r4-v6-w2"
PAGE = ROOT / "docs" / "11-research-laboratory" / "errata" / "2026-12-01-alfworld-ladder-r4-v6-w2-process-balance.md"


def _rows() -> dict:
    with (PKG / "per_unit.csv").open(encoding="utf-8-sig", newline="") as f:
        return {(r["unit"], r["arm"]): r for r in csv.DictReader(f)}


def _registry() -> dict:
    out = {}
    for line in (PKG / "knowledge.jsonl").read_text(encoding="utf-8").splitlines():
        if line.strip():
            obj = json.loads(line)
            out[obj.get("id")] = obj
    return out


def _page() -> str:
    return re.sub(r"\s+", " ", PAGE.read_text(encoding="utf-8"))


def test_registry_values_quoted_on_the_page():
    reg = _registry()
    pb = reg["audit:f6da43feb3ce7e99"]["payload"]["checks"]["measurement_sensitivity"]["process_balance"]
    mbt = pb["per_arm"]["experience_memory"]["matched_block_tokens"]
    assert pb["rates"]["experience_memory"]["sources_parity"] == 0.0316
    assert (mbt["diff"], mbt["ci"], mbt["imbalanced"]) == (2.7479, [1.2662, 4.4506], True)
    assert (pb["rates"]["experience_memory"]["matched_block_tokens"], pb["rates"]["placebo"]["matched_block_tokens"]) == (28.3991, 25.6512)
    for oid in ("audit:1e89554652b99734", "report:4fa9f6059c745723"):
        assert "10% krótszy" in json.dumps(reg[oid], ensure_ascii=False), oid
    text = _page()
    for needle in ("= 0.0316", "+2.7479 per step", "[1.2662, 4.4506]", "28.3991 − 25.6512", "audit:f6da43feb3ce7e99",
                   "audit:1e89554652b99734", "report:4fa9f6059c745723"):
        assert needle in text, needle


def test_the_values_are_per_step_artefacts_of_per_episode_constants():
    rows = _rows()
    units = sorted({u for u, _ in rows})
    assert len(units) == 206
    mem = [rows[(u, "experience_memory")] for u in units]
    pla = [rows[(u, "placebo")] for u in units]
    steps_m, steps_p = sum(int(r["steps"]) for r in mem), sum(int(r["steps"]) for r in pla)
    assert (round(steps_m / 206, 3), round(steps_p / 206, 3)) == (31.675, 35.068)
    # sources_parity: 1 in every memory episode; its per-step rate is 206 / steps
    assert [float(r["sources_parity"]) for r in mem] == [1.0] * 206
    assert all(r["sources_parity"] == "" for r in pla)
    assert round(206 / steps_m, 4) == 0.0316
    # matched_block_tokens: identical in both arms game by game; the per-step difference comes from the step counts
    assert all(float(a["matched_block_tokens"]) == float(b["matched_block_tokens"]) for a, b in zip(mem, pla))
    total = sum(float(r["matched_block_tokens"]) for r in mem)
    assert round(total / 206, 3) == 899.534
    rate_m, rate_p = total / steps_m, total / steps_p
    assert (round(rate_m, 4), round(rate_p, 4), round(rate_m - rate_p, 4)) == (28.3991, 25.6512, 2.7479)
    text = _page()
    assert "206 / 6,525 steps" in text and steps_m == 6525


def test_the_placebo_block_is_length_matched():
    rows = _rows()
    units = sorted({u for u, _ in rows})
    d = [float(rows[(u, "placebo")]["memory_tokens"]) - float(rows[(u, "experience_memory")]["memory_tokens"]) for u in units]
    rel = max(abs(x) / float(rows[(u, "experience_memory")]["memory_tokens"]) for x, u in zip(d, units))
    assert (min(d), max(d), round(sum(d) / len(d), 3), round(rel, 3)) == (-4.0, 5.0, 0.335, 0.008)
    means = [round(sum(float(rows[(u, a)]["memory_tokens"]) for u in units) / len(units), 3)
             for a in ("experience_memory", "placebo")]
    assert means == [899.534, 899.869]
    assert max(float(rows[(u, "placebo")]["block_length_diff"]) for u in units) == 0.008
    text = _page()
    for needle in ("between −4 and +5 tokens", "mean of +0.335", "0.8%", "899.534 (`experience_memory`) and 899.869",
                   "largest `block_length_diff` is 0.008"):
        assert needle in text, needle


def test_package_results_quoted_unchanged():
    readme = (PKG / "README.md").read_text(encoding="utf-8")
    assert "| experience_memory − placebo (primary) | +0.044 | [-0.025, +0.113] | 31 / 22 | equivalent |" in readme
    assert "+0.044 [−0.025, +0.113], 31 / 22, state `equivalent`" in _page()


def test_addendum_min_tokens_is_a_third_per_step_artefact():
    pb = _registry()["audit:f6da43feb3ce7e99"]["payload"]["checks"]["measurement_sensitivity"]["process_balance"]
    mt = pb["per_arm"]["experience_memory"]["min_tokens"]
    assert (mt["diff"], mt["ci"], mt["state"], mt["imbalanced"], mt["preregistered"]) == (0.0244, [0.0112, 0.0397], "unresolved", False, False)
    assert (pb["rates"]["experience_memory"]["min_tokens"], pb["rates"]["placebo"]["min_tokens"]) == (0.2526, 0.2281)
    rows = _rows()
    assert len(rows) == 618 and {r["min_tokens"] for r in rows.values()} == {"8"}
    units = sorted({u for u, _ in rows})
    steps_m = sum(int(rows[(u, "experience_memory")]["steps"]) for u in units)
    steps_p = sum(int(rows[(u, "placebo")]["steps"]) for u in units)
    assert (steps_m, steps_p) == (6525, 7224)
    rate_m, rate_p = 8 * 206 / steps_m, 8 * 206 / steps_p
    assert (round(rate_m, 4), round(rate_p, 4), round(rate_m - rate_p, 4)) == (0.2526, 0.2281, 0.0244)
    text = _page()
    for needle in ("Addendum 2026-12-06", "+0.0244 per step [0.0112, 0.0397]", "8 × 206 / 6,525 − 8 × 206 / 7,224 = 0.2526 − 0.2281",
                   "all 618 rows", "`preregistered: false`"):
        assert needle in text, needle
