#!/usr/bin/env python3
"""Recompute the published numbers of every autolab result package from the package alone, offline.

An autolab package (``data/lab/autolab-*``, written by the private laboratory through ``scripts/aamr_export.py``) holds
a README, ``knowledge.jsonl`` (the laboratory's objects: program, protocol, run, result, audits, findings, decisions,
report), ``PROVENANCE.json``, ``PUBLISHED_FILES.json`` and ``per_unit.csv`` (one row per task x arm x seed). This
script never sees the laboratory's database or the raw episode logs. From ``per_unit.csv`` it recomputes, with the
laboratory's own rules (cited below by the lab function that applies them):

* per-arm solved rates and every primary contrast (variant - placebo) and secondary contrast (arm - baseline): pairs,
  gains, losses, difference, discordance and the paired Wald interval (``rulecheck.paired_ci``: se = 1/n when the
  variance is 0); the lab analyses the first seed of the protocol only (``experiment.analyze``), and so does this script;
* the interval z: the fixed-sample normal quantile 1 - 0.025/k with k = max(family_size, number of treatments), or, when
  the result says ``z_sequential``, the pre-registered sequential threshold stated in the run or the protocol;
* the interval state in the lab's order (``Rule.label``: practical, positive, negative, equivalent, else inconclusive);
* the per-step process counters (``experiment.process_balance``): step-weighted rates per arm, the difference
  variant - placebo, its bootstrap interval, the state balanced / imbalanced / unresolved / not_computable and the
  pre-registered format criterion with the package's format rule; the bootstrap uses the LAB'S DEFAULT resampling
  parameters (seed 20261116, 2000 replicates), which the packages do not state;
* the per-episode metric means by arm (``Per-episode metrics (mean by arm)``): arithmetic mean over reporting episodes
  of the audited cycle, first seed and analysed units (``—`` when an arm has no numeric readings);
* the measurement-sensitivity problems that follow from the table (placebo rate range, error excess, memory delivery,
  placebo block length, metric coverage, process problems) and their copies in findings and report;
* finding verdicts (``program._s_conclude``: invalid / supported / refuted / inconclusive / disputed), Brier scores,
  ``negative_result`` and the per-direction ``measurement_problem`` status;

and compares each with the number declared in ``knowledge.jsonl`` and the README, to the precision it is declared with
(rounding only). The README is accounted line by line: every line is either checked against the objects and the
recomputation, or listed as ``N/V``. It also checks the export manifest digests (required), ``PROVENANCE.json``
(required) and the provenance hashes of the objects.

Anything the package states that cannot be recomputed from the package is printed as ``N/V`` ("not verifiable from the
package") with the reason. The set of N/V fields of each package is pinned in
``scripts/verify_autolab_packages.baseline.json`` and the check fails closed: a missing or malformed baseline, a package
without an entry, a new N/V field and a stale entry all FAIL (``--update-baseline`` rewrites the entries of the checked
packages, refuses a package with a FAIL, and prints the fields it adds and removes). A package with no entry there may
carry its own entry, ``NV_BASELINE.json`` (written by the laboratory's export with ``--write-package-baseline``, refused
for a package with a FAIL, pinned by ``PUBLISHED_FILES.json`` and shown in the export pull request's diff); an entry in the
shared baseline file always wins over it. ``WARN`` marks two
statements of the package that disagree with each other where the package does not say which one rules; it does not
change the exit status.

Properties: standard library only, no network, reads only files inside the package folders and the baseline, writes
nothing unless ``--update-baseline`` is given.

Exit status: 0 every verifiable check passed in every package; 1 at least one recomputed or declared number differs,
or a package's N/V set differs from its baseline entry (the per-field list is printed at the end); 2 usage error, or a package folder
lacks a required file or holds unreadable JSON.

Usage: python scripts/verify_autolab_packages.py [--repo PATH] [--package DIR ...] [--baseline FILE] [--update-baseline]
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import random
import re
import sys
import traceback
from pathlib import Path
from statistics import NormalDist
from typing import Any, Callable, Dict, List, Optional, Sequence, Set, Tuple

PACKAGE_GLOB = "data/lab/autolab-*"
BASELINE_NAME = "verify_autolab_packages.baseline.json"
PACKAGE_BASELINE_NAME = "NV_BASELINE.json"     # the package's own N/V entry (export of 2026-11-19 on)
REQUIRED_FILES = ("README.md", "knowledge.jsonl", "per_unit.csv", "PUBLISHED_FILES.json", "PROVENANCE.json")
KEY_COLUMNS = ("cycle", "unit", "arm", "seed")
OUTCOME = "solved"
STEPS = "steps"
# columns the exporter derives itself (not lab metrics): they never enter the process balance
EXPORTER_COLUMNS = ("n_memory_sources", "error")

# ---- laboratory constants, copied from the lab code that applies them (aamr_coord/autolab/experiment.py, program.py,
# export.py, lab/rulecheck.py); none of them is stated in the packages, so every use is labelled "lab default"
LAB_BOOT_SEED = 20261116            # experiment.process_balance(seed=20261116)
LAB_BOOT_N = 2000                   # experiment.process_balance(n_boot=2000)
LAB_PROCESS_TOL = 0.03              # experiment.PROCESS_TOL
LAB_PROCESS_SKIP = {"steps", "max_steps", "max_tokens", "memory_tokens", "tokens", "seconds"}
FORMAT_MARKERS = ("empty", "no_action_tag", "untagged", "unparsed", "parse")
PER_STEP_COUNTERS = frozenset({
    "empty_retries",
    "invalid_actions",
    "invalid_no_action_tag",
    "truncated",
    "untagged_not_truncated",
    # export.PER_STEP_COUNTERS since 2026-12-01 (action-tag variant detector, action_tag.ResponseLog): one counter per
    # variant of the action tag in a step without a valid action, and the invalid responses not kept in the record
    "tag_variant_canonical",
    "tag_variant_spanish",
    "tag_variant_case",
    "tag_variant_lookalike",
    "tag_variant_prefixed",
    "tag_variant_half",
    "tag_variant_other_tag",
    "tag_variant_none",
    "invalid_responses_dropped",
})
SETTING_METRICS = frozenset({
    "max_steps",
    "max_tokens",
    "min_tokens",
    "min_steps",
    "max_new_tokens",
    "temperature",
    "top_p",
    "top_k",
    "min_p",
    "repetition_penalty",
    "presence_penalty",
    "frequency_penalty",
})
PLACEBO_RANGE = (0.10, 0.90)
ERROR_EXCESS_MAX = 0.05
PLACEBO_LENGTH_MIN_RATIO = 0.8
METRICS_COVERAGE_MIN = 0.95
PER_EPISODE_HEADING = "## Per-episode metrics (mean by arm)"
PER_EPISODE_CELL = re.compile(r"^-?\d+\.\d{3}$")    # export.per_episode_table: fixed 3 decimals or an em dash
# export._CSV_NON_METRIC_COLUMNS + EPISODE_METRIC_SKIP: structural columns, never per-episode metrics
PER_UNIT_ID_COLUMNS = {"cycle", "unit", "arm", "seed", "solved", "n_memory_sources", "error", "seconds"}
SUPPORT = {"practical", "positive"}
CLOSE = {"equivalent", "negative"}
SUPPORT_UNDERMINING = ("b\u0142\u0119dy ramienia", "proces:", "kontrakt ramienia", "placebo niedopasowane", "przeciek niesprawdzalny")
LEVEL_EN = {"rozwojowy": "developmental", "zreplikowany": "replicated", "historyczny": "historical",
            "opisowy": "descriptive (instrument check)"}
# instrument check (lab step 0, 2026-12-01; program.py, instrument_check.py): a frozen protocol with tier
# "instrument_check" and a copy of the "instrument_check" block. Its primary measure is the pre-registered counters;
# the success contrast at the registered n is only descriptive, so its findings have level "opisowy", leave the arm's
# status unchanged and defer every forecast with this reason
INSTRUMENT_CHECK = "instrument_check"
INSTRUMENT_CHECK_DEFERRAL = "kontrola instrumentu: skuteczność opisowo"
# result_audit.py (lab, 2026-12-14): the audit of a finished result by a model of another family, made from the raw records
# after the program ended. It is an object of kind audit, but not the program's Auditor
RESULT_AUDIT_BY = "refuter"
RESULT_AUDIT_CAVEATS_MAX = 8
# instrument_check.result: the primary measure of an instrument check (contrast names "a − b", bootstrap defaults, rule ops)
IC_SEP = " − "
IC_N_BOOT, IC_SEED = 10000, 20261201
IC_OPS = {"<": lambda x, v: x < v, "<=": lambda x, v: x <= v, ">": lambda x, v: x > v, ">=": lambda x, v: x >= v}
ACTION_EN = {
    "stop_program": "program finished", "continue": "next cycle", "rules": "rules applied to the results",
    "halt": "halted", "run_despite_power_block": "measured despite a power-only objection",
    "resume_after_export_halt": "export retried", "requeue_after_deadline": "measurement resumed after the time limit",
    "resume_after_infrastructure_failure": "measurement resumed after an infrastructure failure",
    "requeue_after_task_failures": "measurement resumed after tasks without a result",
    "instrument_hold": "instrument objections recorded", "post_hoc_annotation": "annotation added after the result",
    "veto": "owner veto", "resume_program": "owner resumed the program",
    "resume_accept_stop": "owner accepted the director's stop request",
    "ideate": "new variants proposed", "no_rivals": "fewer than two rival hypotheses",
    "sensitivity_fail": "positive control of the instrument failed — halted before the measurement",
    "sensitivity_invalidated": "positive-control certificate invalid (command files changed) — halted",
    "protocol_mismatch_hold": "measurement blocked: designer stated change contradicts recorded protocol",
    "protocol_mismatch_revise": "measurement blocked: designer stated change contradicts recorded protocol — "
                                "automatic extra revision",
    "protocol_mismatch_skip": "measurement skipped: designer stated change still contradicts recorded protocol — "
                              "cycle closed without a decisive test",
}
CAVEAT_EN = {
    "run_despite_power_block": "Measured although the reviewers' only remaining objection was statistical power "
                               "(risk of an inconclusive result).",
    "instrument_hold": "Measured despite objections from the instrument review; the instrument files are pinned to "
                       "the reviewed versions.",
    "measurement_hold": "Placebo success rate outside the range in which an effect can be detected; results carry a "
                        "measurement-problem flag.",
    "dispute_hold": "A second auditor dispute about this direction; the lab continued with replication instead of "
                    "waiting.",
    "director_stop_request": "The director role asked to stop; the code rules decided to continue.",
    "requeue_after_deadline": "The measurement hit the cycle time limit and was resumed from the saved records with a "
                              "longer limit.",
    "resume_after_export_halt": "The export was retried after an incomplete copy; no data were lost.",
    "resume_after_infrastructure_failure": "The measurement was interrupted by an infrastructure failure (a batch "
                                           "orphaned by a killed worker blocked the output file); the saved records "
                                           "were kept and only the missing tasks were run again.",
    "requeue_after_task_failures": "Some tasks returned no valid result (an infrastructure failure); the saved records "
                                   "were kept and only the missing tasks were run again.",
}
MINUS = "\u2212"
NUMBER = r"[+\-\u2212]?\d+(?:\.\d+)?"


def audit_problems(code: Optional[Dict[str, Any]], arm: Any) -> List[str]:
    """The code audit's measurement problems of one arm; a missing or malformed node gives none."""
    node: Any = code
    for key in ("payload", "checks", "measurement_sensitivity", "per_arm", arm, "problems"):
        node = node.get(key) if isinstance(node, dict) else None
    return [x for x in node if isinstance(x, str)] if isinstance(node, list) else []


def is_role_audit(o: Dict[str, Any]) -> bool:
    """An audit by a model role of the program (Auditor, instrument reviewer): not the code audit, and not the later audit of
    the finished result by another model, which no verdict of the program was computed from."""
    by = str(o["payload"].get("by") or "")
    return not by.startswith("code") and by != RESULT_AUDIT_BY


def is_instrument_check(protocol: Any) -> bool:
    """instrument_check.is_protocol: the frozen protocol of an instrument check (tier and a copy of the block). The
    block must have the fields the lab's analysis reads (instrument_check.problems requires them before the protocol is
    frozen), so a stub block cannot claim the instrument-check rules."""
    if not (isinstance(protocol, dict) and protocol.get("tier") == INSTRUMENT_CHECK):
        return False
    b = protocol.get(INSTRUMENT_CHECK)
    return (isinstance(b, dict) and isinstance(b.get("registered_n"), int) and not isinstance(b.get("registered_n"), bool)
            and isinstance(b.get("counters"), list) and bool(b["counters"]) and all(isinstance(c, str) for c in b["counters"])
            and isinstance(b.get("contrasts"), list) and bool(b["contrasts"])
            and all(isinstance(c, list) and len(c) == 2 and all(isinstance(x, str) for x in c) for c in b["contrasts"])
            and isinstance(b.get("rules"), list) and bool(b["rules"])
            and all(isinstance(r, dict) and isinstance(r.get("when"), list) for r in b["rules"])
            and isinstance(b.get("decisions"), dict)
            # instrument_check.problems: n_boot 1000..50000 and an integer seed (else the lab refuses the block)
            and ("n_boot" not in b or (isinstance(b["n_boot"], int) and not isinstance(b["n_boot"], bool) and 1000 <= b["n_boot"] <= 50000))
            and ("seed" not in b or (isinstance(b["seed"], int) and not isinstance(b["seed"], bool))))


def _ic_finite(v: Any) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(float(v))


def _ic_count(v: Any) -> Any:
    """instrument_check._count: a finite number >= 0, else no reading."""
    return v if _ic_finite(v) and v >= 0 else None


def instrument_check_result(b: Dict[str, Any], rows: Dict[str, Dict[str, Dict[str, Any]]], units: List[str],
                            record_seed: Any) -> Dict[str, Any]:
    """instrument_check.result over per_unit.csv: ``rows`` = arm -> unit -> row of the first seed, the run's units,
    without errors and with steps > 0 (the records the lab reads). Per-step rates per arm, contrasts a - b over the units
    with both readings, the percentile bootstrap (n_boot and seed of the frozen block, one generator per contrast and
    counter seeded "<seed>:<a − b>:<counter>"), the rule table read in order, status incomplete (no decision) when a rule
    cell has fewer pairs than the expected units."""
    reg = b.get("registered_n") if isinstance(b.get("registered_n"), int) and not isinstance(b.get("registered_n"), bool) else 0
    expected = max(len(set(units)), reg) or None
    by = {a: dict(ms) for a, ms in sorted(rows.items()) if ms}
    counters = list(b["counters"])

    def rate(ms: Dict[str, Dict[str, Any]], keys: List[str], k: str) -> Optional[float]:
        st = sum(float(ms[u][STEPS]) for u in keys)
        return sum(float(_ic_count(ms[u].get(k)) or 0) for u in keys) / st if st else None

    rates = {a: {"units": len(ms), "steps": int(sum(float(m[STEPS]) for m in ms.values())),
                 **{k: (round(rate(ms, [u for u in ms if _ic_count(ms[u].get(k)) is not None], k), 6)
                        if any(_ic_count(m.get(k)) is not None for m in ms.values()) else None) for k in counters}}
             for a, ms in by.items()}
    n_boot = int(b.get("n_boot", IC_N_BOOT))
    seed = int(b.get("seed", IC_SEED))
    lo_i = int(0.025 * n_boot)
    hi_i = n_boot - 1 - lo_i
    contrasts: Dict[str, Any] = {}
    for a, c in b["contrasts"]:
        name = a + IC_SEP + c
        out = {}
        for k in counters:
            ma, mc = by.get(a, {}), by.get(c, {})
            paired = sorted(u for u in set(ma) & set(mc) if _ic_count(ma[u].get(k)) is not None and _ic_count(mc[u].get(k)) is not None)
            if not paired:
                out[k] = {"pairs": 0, "diff": None, "lo": None, "hi": None}
                continue
            data = [(float(ma[u][k]), float(ma[u][STEPS]), float(mc[u][k]), float(mc[u][STEPS])) for u in paired]
            m = len(data)

            def diff(idx: Any) -> float:
                ka = sa = kc = sc = 0.0
                for i in idx:
                    x = data[i]
                    ka += x[0]
                    sa += x[1]
                    kc += x[2]
                    sc += x[3]
                return ka / sa - kc / sc

            rng = random.Random("%d:%s:%s" % (seed, name, k))
            bs = sorted(diff([rng.randrange(m) for _ in range(m)]) for _ in range(n_boot))
            out[k] = {"pairs": m, "diff": diff(range(m)), "lo": bs[lo_i], "hi": bs[hi_i]}
        contrasts[name] = out
    used = sorted({(w.get("contrast"), w.get("counter")) for r in b["rules"] for w in r["when"] if isinstance(w, dict)})
    unread = [{"contrast": cn, "counter": k, "pairs": (contrasts.get(cn) or {}).get(k, {}).get("pairs", 0)} for cn, k in used
              if (contrasts.get(cn) or {}).get(k, {}).get("diff") is None
              or (expected is not None and (contrasts.get(cn) or {}).get(k, {}).get("pairs", 0) < expected)]
    trace: List[Dict[str, Any]] = []
    decision = None
    if not unread:
        for i, r in enumerate(b["rules"]):
            checks = []
            for w in r["when"]:
                x = (contrasts.get(w.get("contrast")) or {}).get(w.get("counter"), {}).get(w.get("bound"))
                op = IC_OPS.get(w.get("op"))
                checks.append({**w, "observed": x, "met": x is not None and op is not None and _ic_finite(w.get("value"))
                               and op(x, float(w["value"]))})
            met = all(ch["met"] for ch in checks)
            trace.append({"rule": i, "decision": r.get("decision"), "met": met, "checks": checks})
            if met:
                decision = r.get("decision")
                break
    return {"status": "incomplete" if unread else "complete", "unread": unread, "expected_units": expected, "registered_n": reg,
            "rates_per_step": rates, "contrasts": contrasts, "decision": decision,
            "decision_text": str((b.get("decisions") or {}).get(decision) or "") if decision else "", "trace": trace,
            "n_boot": n_boot, "seed": seed, "record_seed": record_seed, "duplicates": 0,
            "units_per_arm": {a: len(ms) for a, ms in by.items()}}


def ic_mismatches(path: str, want: Any, got: Any) -> List[str]:
    """Paths where the declared value differs from the recomputed one: numbers to 6 places (as the lab's other rates),
    integers, booleans, text and None exactly, dicts by their keys, lists element by element."""
    if isinstance(want, bool) or isinstance(got, bool) or want is None or got is None or isinstance(want, str):
        return [] if (type(want) is type(got) and want == got) else ["%s: declared %r, recomputed %r" % (path, got, want)]
    if isinstance(want, (int, float)):
        if isinstance(want, int) and isinstance(got, int):
            ok = want == got
        else:
            ok = isinstance(got, (int, float)) and agrees(float(want), float(got), 6)
        return [] if ok else ["%s: declared %r, recomputed %r" % (path, got, want)]
    if isinstance(want, dict):
        if not isinstance(got, dict) or set(want) != set(got):
            return ["%s: declared keys %s, recomputed %s" % (path, sorted(got) if isinstance(got, dict) else type(got).__name__, sorted(want))]
        return [x for k in sorted(want) for x in ic_mismatches("%s.%s" % (path, k), want[k], got[k])]
    if isinstance(want, list):
        if not isinstance(got, list) or len(want) != len(got):
            return ["%s: declared %d item(s), recomputed %d" % (path, len(got) if isinstance(got, list) else -1, len(want))]
        return [x for i, (w, g) in enumerate(zip(want, got)) for x in ic_mismatches("%s[%d]" % (path, i), w, g)]
    return [] if want == got else ["%s: declared %r, recomputed %r" % (path, got, want)]


def _ic_num(x: Any) -> str:
    return "%+.4f" % x if isinstance(x, (int, float)) and not isinstance(x, bool) else "n/a"


def instrument_check_readme(cycle: Any, ic: Dict[str, Any], entry: Dict[str, Any]) -> List[str]:
    """export.instrument_check_section: the README section of an instrument check (contrasts of the result, the rule
    trace, and the decision that binds after the audit, from the report entry)."""
    lines = ["## Instrument check (cycle %s, primary measure)" % cycle, "",
             "Pre-registered counters per step (sum of the counter / sum of steps), contrasts a − b over the units with "
             "both arms, 95%% percentile bootstrap over units (n_boot %s, seed %s); the decision comes from the rule table "
             "frozen in the protocol (the first rule met wins)." % (ic.get("n_boot"), ic.get("seed")), "",
             "| contrast | counter | pairs | difference | 95% interval |", "|---|---|---|---|---|"]
    contrasts = ic.get("contrasts") or {}
    for name in sorted(contrasts):
        for k in sorted(contrasts[name] or {}):
            c = contrasts[name][k] or {}
            lines.append("| %s | `%s` | %s | %s | [%s, %s] |" % (name, k, c.get("pairs"), _ic_num(c.get("diff")), _ic_num(c.get("lo")), _ic_num(c.get("hi"))))
    lines += ["", "Rules (in order):", ""]
    for t in ic.get("trace") or []:
        cond = "; ".join("%s `%s` %s %s %s %s" % (ch.get("contrast"), ch.get("counter"), ch.get("bound"), _ic_num(ch.get("observed")),
                                                  ch.get("op"), ch.get("value")) for ch in t.get("checks") or []) or "default (no condition)"
        lines.append("- rule %s `%s`: %s — %s" % (t.get("rule"), t.get("decision"), cond, "met" if t.get("met") else "not met"))
    for u in ic.get("unread") or []:
        lines.append("- not evaluated: %s `%s` has %s pair(s) of %s expected" % (u.get("contrast"), u.get("counter"), u.get("pairs"),
                                                                                ic.get("expected_units")))
    if entry.get("decision") is not None:
        lines += ["", "**Decision: `%s`** — %s" % (entry["decision"], " ".join(str(entry.get("decision_text") or "").split()))]
    else:
        raw = "; the analysis gave `%s`, voided" % entry["decision_raw"] if entry.get("decision_raw") is not None else ""
        lines += ["", "**Decision: none** — status `%s`%s." % (entry.get("status"), raw)]
    lines += ["", "Audit of this check: %s (a decision binds only after a valid code audit and an identical recomputation)."
              % (entry.get("audit") or "not yet audited"), ""]
    return lines


def brier_deferral(audit_valid: bool, disputed: bool, state: Any, problems: List[str],
                   descriptive: bool = False) -> Optional[str]:
    """Lab rule (program._s_conclude since 2026-11-19): why a forecast is not scored, None = it is scored. The first
    matching reason wins; for a supporting state only the problems that undermine support defer it. ``descriptive``:
    a finding of an instrument check (level "opisowy", checked against the protocol by the caller), deferred first
    (since 2026-12-01)."""
    if descriptive:
        return INSTRUMENT_CHECK_DEFERRAL
    if not audit_valid:
        return "audyt kodu nie dał valid"
    if disputed:
        return "spór Audytora"
    if state not in SUPPORT and state not in CLOSE:
        return "wynik nierozstrzygnięty"
    if any(state not in SUPPORT or x.startswith(SUPPORT_UNDERMINING) for x in problems):
        return "problem pomiaru"
    return None


class InputError(Exception):
    """A required file is missing, outside the package, or cannot be parsed at all."""


# --------------------------------------------------------------------------- reporting
class Report:
    def __init__(self, package: str) -> None:
        self.package = package
        self.failures: List[str] = []
        self.unverifiable: List[str] = []
        self.warnings: List[str] = []
        self.passed = 0

    def check(self, field: str, ok: bool, detail: str = "") -> bool:
        print(("PASS  " if ok else "FAIL  ") + field + (("  | " + detail) if detail else ""))
        if ok:
            self.passed += 1
        else:
            self.failures.append(field + (("  | " + detail) if detail else ""))
        return ok

    def nv(self, field: str, why: str) -> None:
        print("N/V   " + field + "  | not verifiable from the package: " + why)
        if field not in self.unverifiable:
            self.unverifiable.append(field)

    def warn(self, field: str, why: str) -> None:
        print("WARN  " + field + "  | " + why)
        self.warnings.append(field)

    @staticmethod
    def note(text: str) -> None:
        print("NOTE  " + text)


def number(text: str) -> float:
    return float(text.replace(MINUS, "-").replace("+", ""))


def places(text: str) -> int:
    text = text.strip()
    return len(text.split(".", 1)[1]) if "." in text else 0


def agrees(recomputed: Optional[float], declared: Any, decimals: Optional[int] = None) -> bool:
    """True when ``recomputed`` rounds to ``declared``: a string keeps its own number of decimals, a JSON number is
    compared at ``decimals`` places (the precision the laboratory stores), an int without ``decimals`` must be equal."""
    if recomputed is None or isinstance(declared, bool) or declared is None:
        return recomputed is None and declared is None
    if isinstance(recomputed, float) and math.isnan(recomputed):
        return False
    if isinstance(declared, str):
        try:
            value, dp = number(declared), places(declared)
        except ValueError:
            return False
    elif isinstance(declared, int) and decimals is None:
        return recomputed == declared
    elif isinstance(declared, (int, float)):
        value, dp = float(declared), (6 if decimals is None else decimals)
    else:
        return False
    return abs(recomputed - value) <= 0.5 * 10 ** (-dp) + 1e-9


def r4(x: float) -> float:
    """The lab stores process rates at 4 places and formats the stored value."""
    return round(x, 4)


def r6(x: float) -> float:
    """The lab stores rates, differences and intervals at 6 places and formats the stored value."""
    return round(x, 6)


def show(ci: Optional[Sequence[float]]) -> str:
    return "n/a" if ci is None else "[%.4f, %.4f]" % (ci[0], ci[1])


def short(text: str, n: int = 60) -> str:
    text = " ".join(text.split())
    return text if len(text) <= n else text[:n] + "..."


# --------------------------------------------------------------------------- reading the package
def read_bytes(package: Path, name: str) -> bytes:
    path = (package / name).resolve()
    try:
        path.relative_to(package.resolve())
    except ValueError:
        raise InputError("refusing to read outside the package: " + str(path))
    try:
        return path.read_bytes()
    except OSError as exc:
        raise InputError("cannot read %s/%s: %s" % (package.name, name, exc))


def read_text(package: Path, name: str) -> str:
    try:
        return read_bytes(package, name).decode("utf-8")
    except UnicodeDecodeError as exc:
        raise InputError("%s/%s is not UTF-8: %s" % (package.name, name, exc))


def read_json(package: Path, name: str) -> Any:
    try:
        return json.loads(read_text(package, name))
    except ValueError as exc:
        raise InputError("%s/%s is not valid JSON: %s" % (package.name, name, exc))


def load_objects(package: Path) -> List[Dict[str, Any]]:
    objects = []
    for i, line in enumerate(read_text(package, "knowledge.jsonl").splitlines(), 1):
        if line.strip():
            try:
                obj = json.loads(line)
            except ValueError as exc:
                raise InputError("knowledge.jsonl line %d is not JSON: %s" % (i, exc))
            if not isinstance(obj, dict) or not all(k in obj for k in ("id", "kind", "payload", "parents")):
                raise InputError("knowledge.jsonl line %d is not a laboratory object (id, kind, payload, parents)" % i)
            objects.append(obj)
    return objects


class Knowledge:
    def __init__(self, objects: List[Dict[str, Any]]) -> None:
        self.objects = objects
        self.by_id = {o["id"]: o for o in objects}

    def kind(self, kind: str) -> List[Dict[str, Any]]:
        return [o for o in self.objects if o["kind"] == kind]

    def one(self, kind: str) -> Optional[Dict[str, Any]]:
        found = self.kind(kind)
        return found[-1] if found else None

    def parent(self, obj: Dict[str, Any], kind: str, where: Optional[Callable[[Dict[str, Any]], bool]] = None) -> Optional[Dict[str, Any]]:
        for pid in obj.get("parents", []):
            o = self.by_id.get(pid)
            if o is not None and o["kind"] == kind and (where is None or where(o)):
                return o
        return None


def parse_cell(cell: str) -> Any:
    cell = cell.strip()
    if cell == "":
        return None
    if re.fullmatch(r"-?\d+", cell):
        return int(cell)
    try:
        return float(cell)
    except ValueError:
        return cell


class Table:
    """per_unit.csv keyed by (cycle, unit, arm, seed). Only the key columns and ``solved`` must be integers; any other
    cell may be an integer, a float or empty (the exporter writes floats as floats and a missing metric as an empty
    cell). A column the verifier computes from is checked for numeric values where it is used."""

    def __init__(self, text: str, rep: Report) -> None:
        reader = csv.DictReader(io.StringIO(text))
        self.columns = list(reader.fieldnames or [])
        missing = [c for c in KEY_COLUMNS + (OUTCOME,) if c not in self.columns]
        if missing:
            raise InputError("per_unit.csv lacks the column(s) %s" % ", ".join(missing))
        self.rows: Dict[Tuple[int, str, str, int], Dict[str, Any]] = {}
        self.n_rows = 0
        bad: List[str] = []
        duplicates: List[str] = []
        for line, raw in enumerate(reader, 2):
            self.n_rows += 1
            values = {c: parse_cell(raw.get(c) or "") for c in self.columns if c not in ("unit", "arm")}
            for c in ("cycle", "seed"):
                if not isinstance(values[c], int):
                    bad.append("line %d %s=%r" % (line, c, raw.get(c)))
                    values[c] = -1
            if values[OUTCOME] not in (0, 1):
                bad.append("line %d solved=%r" % (line, raw.get(OUTCOME)))
                values[OUTCOME] = 0
            if not raw.get("unit") or not raw.get("arm"):
                bad.append("line %d has an empty unit or arm" % line)
            key = (values["cycle"], raw.get("unit") or "", raw.get("arm") or "", values["seed"])
            if key in self.rows:
                duplicates.append("line %d repeats cycle %s / %s / %s / seed %s" % ((line,) + key))
                continue
            self.rows[key] = values
        rep.check("per_unit.csv: cycle and seed are integers, solved is 0 or 1, unit and arm are named", not bad,
                  "; ".join(bad[:5]) + (" ..." if len(bad) > 5 else ""))
        rep.check("per_unit.csv: one row per (cycle, unit, arm, seed)", not duplicates,
                  "; ".join(duplicates[:5]) + (" ..." if len(duplicates) > 5 else "") if duplicates else "%d rows" % self.n_rows)

    def cycles(self) -> List[int]:
        return sorted({k[0] for k in self.rows})

    def units(self, cycle: Optional[int] = None, seed: Optional[int] = None) -> List[str]:
        return sorted({k[1] for k in self.rows if (cycle is None or k[0] == cycle) and (seed is None or k[3] == seed)})

    def arms(self, cycle: Optional[int] = None) -> List[str]:
        return sorted({k[2] for k in self.rows if cycle is None or k[0] == cycle})

    def seeds(self, cycle: Optional[int] = None) -> List[int]:
        return sorted({k[3] for k in self.rows if cycle is None or k[0] == cycle})

    def arm_rows(self, cycle: int, arm: str, seed: int) -> Dict[str, Dict[str, Any]]:
        return {k[1]: v for k, v in self.rows.items() if k[0] == cycle and k[2] == arm and k[3] == seed}

    def is_number(self, value: Any) -> bool:
        return isinstance(value, (int, float)) and not isinstance(value, bool)


# --------------------------------------------------------------------------- statistics (the lab's rules)
def family(protocol: Dict[str, Any]) -> int:
    """experiment.family: max(family_size, number of treatments, 1)."""
    return max(int(protocol.get("family_size") or 0), len(protocol.get("treatments") or []), 1)


def family_z(k: int) -> float:
    return NormalDist().inv_cdf(1 - 0.05 / (2 * max(k, 1)))


def paired_ci(gains: int, losses: int, n: int, z: float) -> Tuple[float, float]:
    """rulecheck.paired_ci (deff 1): Wald for paired proportions; se = 1/n when the variance is 0."""
    d = (gains - losses) / n
    var = max(((gains + losses) / n - d * d) / n, 0.0)
    se = math.sqrt(var) if var > 0 else 1.0 / n
    return d - z * se, d + z * se


def exact_confirms(gains: int, losses: int, z: float) -> bool:
    """rulecheck.exact_confirms: the exact two-sided McNemar p is at most the level of the interval (0.05 / k for
    z = family_z(k))."""
    m = gains + losses
    p = min(1.0, 2.0 * sum(math.comb(m, i) for i in range(max(gains, losses), m + 1)) / 2 ** m)
    return p <= math.erfc(z / math.sqrt(2)) * (1 + 1e-9)


def interval_state(lo: float, hi: float, sesoi: float, sure: bool = True) -> str:
    """rulecheck.Rule.label, kind ci_states, in the lab's order. ``sure`` is False when the protocol has
    ``state_rule`` >= 2 and the exact McNemar test does not confirm the sign: then no decisive state is declared."""
    if sure:
        if lo >= sesoi:
            return "practical"
        if lo > 0:
            return "positive"
        if hi < 0:
            return "negative"
    if lo > -sesoi and hi < sesoi:
        return "equivalent"
    return "inconclusive"


EXPECTED_STATES = ("practical", "positive", "positive_below_sesoi", "equivalent", "negative")


def expected_state_verdict(hyp: dict, state: str, ci, sesoi: float) -> Tuple[str, str]:
    """program.hypothesis_verdict (lab code from 2026-11-19, findings that carry ``verdict_rule``): a hypothesis with
    ``expected_state`` is judged against that state, not only against its predicted direction (erratum V4 H3)."""
    if state not in SUPPORT and state not in CLOSE:
        return "inconclusive", "stan nierozstrzygnięty"
    raw = hyp.get("expected_state")
    exp = str(raw).strip().lower().replace("-", "_").replace(" ", "_") if raw not in (None, "") else None
    hi = float(ci[1]) if ci is not None and ci[1] is not None else None
    below = bool(sesoi) and hi is not None and hi < sesoi
    if exp in EXPECTED_STATES:
        rule = "expected_state=%s" % exp
        if exp == "practical":
            if state == "practical":
                return "supported", rule
            if state == "positive":
                return ("refuted" if below else "inconclusive"), rule
            return "refuted", rule
        if exp == "positive_below_sesoi":
            if state == "positive":
                return ("supported" if below else "inconclusive"), rule
            if state == "equivalent":
                return "inconclusive", rule
            return "refuted", rule
        if exp == "positive":
            return ("supported" if state in SUPPORT else "refuted"), rule
        if exp == "equivalent":
            if state == "negative":
                lo = float(ci[0]) if ci is not None and ci[0] is not None else None
                if sesoi and hi is not None and hi <= -sesoi:
                    return "refuted", rule
                if sesoi and lo is not None and lo > -sesoi:
                    return "supported", rule
                return "inconclusive", rule
            return ("supported" if state in CLOSE else "refuted"), rule
        if state == "negative":
            return "supported", rule
        return ("refuted" if state in SUPPORT else "inconclusive"), rule
    rule = "kierunek predicted" + ((" (nieznany expected_state %r)" % str(raw)[:40]) if exp else "")
    if state in SUPPORT:
        return ("supported" if hyp.get("predicted") == "positive" else "refuted"), rule
    return ("refuted" if hyp.get("predicted") == "positive" else "supported"), rule


def lab_verdict(predicted: Optional[str], state: str, audit_valid: bool, disputed: bool,
                hyp: Optional[dict] = None, ci=None, sesoi: float = 0.0) -> Optional[str]:
    """program._s_conclude. With ``hyp`` (a finding written by lab code that records ``verdict_rule``): the
    expected_state rule of program.hypothesis_verdict; without it: the predicted direction only (older packages)."""
    if not audit_valid:
        return "invalid"
    if hyp is not None:
        verdict = expected_state_verdict(hyp, state, ci, sesoi)[0]
    elif state in SUPPORT:
        verdict = "supported" if predicted == "positive" else "refuted"
    elif state in CLOSE:
        verdict = "refuted" if predicted == "positive" else "supported"
    else:
        verdict = "inconclusive"
    return "disputed" if disputed else verdict


# --------------------------------------------------------------------------- README helpers
def split_sections(lines: List[str]) -> Tuple[Tuple[int, int], Dict[str, Tuple[int, int, int]]]:
    """(head range, {title: (heading line, body start, body end)})."""
    heads = [i for i, ln in enumerate(lines) if ln.startswith("## ")]
    sections = {}
    for j, i in enumerate(heads):
        end = heads[j + 1] if j + 1 < len(heads) else len(lines)
        sections[lines[i][3:].strip()] = (i, i + 1, end)
    return (0, heads[0] if heads else len(lines)), sections


def md_tables(lines: List[str], start: int, end: int) -> List[List[Tuple[int, List[str]]]]:
    """Tables in lines[start:end], each a list of (line index, cells); separator rows are included as cells too."""
    tables: List[List[Tuple[int, List[str]]]] = []
    current: List[Tuple[int, List[str]]] = []
    for i in range(start, end):
        line = lines[i]
        if line.strip().startswith("|"):
            current.append((i, [c.strip() for c in line.strip().strip("|").split("|")]))
        elif current:
            tables.append(current)
            current = []
    if current:
        tables.append(current)
    return tables


def is_separator(cells: List[str]) -> bool:
    return all(re.fullmatch(r":?-{3,}:?", c) for c in cells)


INTERVAL_HEAD = re.compile(r"\d+\.\d% interval \(z = \d+\.\d{3}\)")
INTERVAL = re.compile(r"\[(" + NUMBER + r")[,;] (" + NUMBER + r")\]")
PROCESS_EN = re.compile(r"process: (\S+) per step, arm \u2212 placebo (" + NUMBER + r") \[(" + NUMBER + r"), (" + NUMBER + r")\]")
PROCESS_PL = re.compile(r"proces: (\S+)(?: na krok wariant \u2212 placebo)? (" + NUMBER + r") \[(" + NUMBER + r"); (" + NUMBER + r")\]")


_PRE = r"( \(kryterium ustalone przed pomiarem\))?"
_NUM = r"([+-]?[\d.]+)"


def _pre(g: Optional[str]) -> str:
    return " (pre-registered criterion)" if g else ""


# sentences of experiment.process_problems on counters that some episodes do not report; the named groups are the figures of
# the counter's coverage (pairs = compared pairs, variant / placebo = episodes of each arm with a reading)
COVERAGE_PL = [re.compile(x) for x in (
    r"proces: kryterium (?P<k>\S+)" + _PRE + r" niepoliczalne — licznik nieobecny w rekordach polecenia"
    r"(?: \(zgłoszony w (?P<variant>\d+)/(?P<pairs>\d+) rekordach wariantu i (?P<placebo>\d+)/(?P<pairs2>\d+) placebo\))?; "
    r"neutralność placebo niesprawdzona",
    r"proces: kryterium (?P<k>\S+)" + _PRE + r" policzone tylko na (?P<complete_pairs>\d+)/(?P<pairs>\d+) parach z licznikiem w obu "
    r"ramionach — brakujące odczyty mogą skrywać artefakt",
    r"proces: licznik formatu (?P<k>\S+)" + _PRE + r" zgłaszany tylko przez jedno ramię \((?P<side>wariant|placebo): (?P<one>\d+)/"
    r"(?P<pairs>\d+) rekordów, drugie ramię: 0\) — brak odczytu w drugim ramieniu może skrywać artefakt dekodowania; treść i format "
    r"nie są rozdzielone",
    r"proces: licznik formatu (?P<k>\S+) zgłaszany tylko czasem — (?P<complete_pairs>\d+)/(?P<pairs>\d+) par z odczytem w obu ramionach "
    r"\(wariant (?P<variant>\d+)/(?P<pairs2>\d+), placebo (?P<placebo>\d+)/(?P<pairs3>\d+)\) — brakujące odczyty mogą skrywać artefakt "
    r"dekodowania",
)]

# export.PROBLEM_EN: the English README wording of the lab's measurement problems
PROBLEM_EN: List[Tuple[Any, Callable[[Any], str]]] = [
    (re.compile(r"kontrakt ramienia (\S+): (\S+) (.+?) złamany w (\d+)/(\d+) rekordach \(np\. (.+)\)"),
     lambda m: "arm contract of %s: %s %s broken in %s/%s records (e.g. %s) — the arm did not do what its pre-registered description "
               "says" % m.groups()),
    (re.compile(r"proces: (\S+) na krok wariant − placebo " + _NUM + r" \[" + _NUM + "; " + _NUM + r"\] > " + _NUM + _PRE +
                r" — treść i format/proces nie są rozdzielone"),
     lambda m: "process: %s per step, arm − placebo %s [%s, %s] > %s%s — content and format/process effects are not separated"
               % (m[1], m[2], m[3], m[4], m[5], _pre(m[6]))),
    (re.compile(r"proces: (\S+) na krok wariant − placebo " + _NUM + r" \[" + _NUM + "; " + _NUM + r"\] nierozstrzygnięty — przedział "
                r"nie mieści się w ±" + _NUM + _PRE + r"; neutralność placebo niewykazana"),
     lambda m: "process: %s per step, arm − placebo %s [%s, %s] unresolved — the interval is not within ±%s%s; placebo neutrality not "
               "shown" % (m[1], m[2], m[3], m[4], m[5], _pre(m[6]))),
    (COVERAGE_PL[0],
     lambda m: "process: criterion %s%s cannot be computed — the counter is absent from the command's records%s; placebo neutrality not "
               "checked" % (m["k"], _pre(m[2]), " (reported in %s/%s arm records and %s/%s placebo records)"
                            % (m["variant"], m["pairs"], m["placebo"], m["pairs"]) if m["variant"] else "")),
    (COVERAGE_PL[1],
     lambda m: "process: criterion %s%s computed on %s/%s pairs only (the counter is missing in the other records) — missing readings may "
               "hide an artefact" % (m["k"], _pre(m[2]), m["complete_pairs"], m["pairs"])),
    (COVERAGE_PL[2],
     lambda m: "process: format counter %s%s reported by one compared arm only (%s: %s/%s records, the other arm: 0) — the missing readings "
               "may hide a decoding artefact; content and format are not separated"
               % (m["k"], _pre(m[2]), "arm" if m["side"] == "wariant" else "placebo", m["one"], m["pairs"])),
    (COVERAGE_PL[3],
     lambda m: "process: format counter %s reported only sometimes — %s/%s pairs with a reading in both arms (arm %s/%s, placebo %s/%s) — the "
               "missing readings may hide a decoding artefact"
               % (m["k"], m["complete_pairs"], m["pairs"], m["variant"], m["pairs"], m["placebo"], m["pairs"])),
]


REVIEW_COVERAGE_PL = re.compile(r"recenzja instrumentu objęła (\d+) z (\d+) znaków kodu; tylko w części: (.+?)(?: i (\d+) in\.)?$")


def review_coverage_en(text: Any) -> Optional[str]:
    """experiment.coverage_caveat_en: the caveat on a partly read instrument in English, with bare file names (programs from before
    2026-12-14 stored full paths and no English text). None = another caveat."""
    m = REVIEW_COVERAGE_PL.match(str(text or ""))
    if m is None:
        return None
    return ("Before the measurement the instrument reviewers saw %s of %s characters of the instrument code; seen only in part: %s%s"
            % (m[1], m[2], ", ".join(re.split(r"[\\/]", f)[-1] for f in m[3].split(", ")), " and %s more" % m[4] if m[4] else ""))


def problem_en(x: str) -> str:
    """export._problem_en: the English README wording of a measurement problem; an unknown text stays as it is."""
    for rx, english in PROBLEM_EN:
        m = rx.fullmatch(x)
        if m:
            return english(m)
    return x


def problem_kind(text: str) -> Optional[Tuple[str, str]]:
    """A measurement-sensitivity problem text -> (kind, detail); None = a problem this script cannot recompute."""
    if text.startswith("proces: metryki tylko w"):
        return ("coverage", "")
    if text.startswith("proces: kryteria "):
        return ("criteria_not_computed", "")
    m = re.match(r"proces: (?:kryterium|licznik formatu) (\S+)", text) or re.match(r"proces: (\S+)", text)
    if m:
        return ("process", m.group(1))
    if text.startswith("skuteczno\u015b\u0107 placebo"):
        return ("placebo_range", "")
    if text.startswith("b\u0142\u0119dy ramienia"):
        return ("errors", "")
    if text.startswith("rami\u0119 nie dosta\u0142o pami\u0119ci"):
        return ("no_memory", "")
    if text.startswith("placebo niedopasowane"):
        return ("placebo_length", "")
    return None


# --------------------------------------------------------------------------- verification of one package
class Verifier:
    def __init__(self, package: Path, rep: Report) -> None:
        self.package = package
        self.rep = rep
        self.k = Knowledge(load_objects(package))
        self.readme_lines = read_text(package, "README.md").splitlines()
        self.used: Set[int] = set()
        self.table = Table(read_text(package, "per_unit.csv"), rep)
        self.cycles: Dict[Any, Dict[str, Any]] = {}       # cycle -> recomputed result
        self.process: Dict[str, Dict[str, Any]] = {}      # audit id -> recomputed process balance + problems
        self.findings: List[Dict[str, Any]] = []

    # ---------------------------------------------------------------- the program's settings
    def program(self) -> Dict[str, Any]:
        prog = self.k.one("program")
        return prog["payload"] if prog else {}

    def domain_params(self) -> Dict[str, Any]:
        return self.program().get("domain_params") or {}

    def placebo(self) -> str:
        return self.domain_params().get("placebo") or "placebo"

    def baseline(self) -> str:
        return self.domain_params().get("baseline") or "none"

    def protocol_of(self, run: Optional[Dict[str, Any]]) -> Dict[str, Any]:
        proto = self.k.parent(run, "protocol") if run else None
        proto = proto or self.k.one("protocol")
        return proto["payload"] if proto else {}

    def run_of(self, obj: Dict[str, Any]) -> Optional[Dict[str, Any]]:
        run = self.k.parent(obj, "run")
        if run is None:
            res = self.k.parent(obj, "result")
            run = self.k.parent(res, "run") if res else None
        return run

    # ---------------------------------------------------------------- package integrity
    def integrity(self) -> None:
        rep, pkg = self.rep, self.package
        manifest = read_json(pkg, "PUBLISHED_FILES.json")
        prog = self.program()
        rep.check("PUBLISHED_FILES.json: task = 'autolab %s'" % prog.get("id"), manifest.get("task") == "autolab %s" % prog.get("id"),
                  "manifest says %r" % manifest.get("task"))
        listed = set()
        for entry in manifest.get("published", []):
            name = entry.get("path")
            listed.add(name)
            if not name or not (pkg / name).is_file():
                rep.check("PUBLISHED_FILES.json: %s exists" % name, False, "listed in the manifest but missing")
                continue
            data = read_bytes(pkg, name)
            digest = hashlib.sha256(data).hexdigest()
            rep.check("PUBLISHED_FILES.json: sha256 and size of %s" % name,
                      digest == entry.get("sha256") and len(data) == entry.get("bytes"),
                      "file %s / %d bytes, manifest %s / %s bytes" % (digest[:12], len(data), str(entry.get("sha256"))[:12], entry.get("bytes")))
        for name in sorted(p.name for p in pkg.iterdir() if p.is_file()):
            if name == PACKAGE_BASELINE_NAME and name not in listed:
                rep.check("PUBLISHED_FILES.json: %s is pinned by the export manifest" % name, False,
                          "a package-local N/V baseline must be listed in the manifest, so its bytes are the exported ones")
                continue
            if name not in listed and name != "PUBLISHED_FILES.json":
                rep.nv("PUBLISHED_FILES.json: %s" % name, "the file is in the package folder but not in its export manifest, so its bytes "
                       "are not pinned by the export; its numbers are still recomputed")
        if manifest.get("private"):
            rep.nv("PUBLISHED_FILES.json: private area (%d item(s))" % len(manifest["private"]), "the withheld files are private by design")
        bad = []
        seen: Set[str] = set()
        for o in self.k.objects:
            body = {"kind": o["kind"], "program": o.get("program"), "payload": o["payload"], "parents": sorted(set(o["parents"]))}
            sha = hashlib.sha256(json.dumps(body, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
            if o.get("redacted"):
                if sha != o.get("sha256_redacted"):
                    bad.append(o["id"] + " (redacted copy)")
            elif sha != o.get("sha256") or not o["id"].endswith(sha[:16]):
                bad.append(o["id"])
            bad += [o["id"] + " parent " + p for p in o["parents"] if p not in seen]
            seen.add(o["id"])
        rep.check("knowledge.jsonl: object hashes and parent order (as verify_provenance.py)", not bad, "; ".join(bad[:4]) or "%d objects" % len(self.k.objects))
        redacted = sum(1 for o in self.k.objects if o.get("redacted"))
        if redacted:
            rep.nv("knowledge.jsonl: original hashes of the redacted objects", "machine-local paths were replaced in %d object(s); only the "
                   "redacted copy's hash can be recomputed, the id is the hash of the private original" % redacted)
        prov = read_json(pkg, "PROVENANCE.json")
        digest = hashlib.sha256(read_bytes(pkg, "knowledge.jsonl")).hexdigest()
        rep.check("PROVENANCE.json: knowledge_sha256", prov.get("knowledge_sha256") == digest, "knowledge.jsonl %s" % digest[:12])
        rep.check("PROVENANCE.json: objects = %s" % prov.get("objects"), prov.get("objects") == len(self.k.objects), "knowledge.jsonl has %d" % len(self.k.objects))
        for key in ("program", "goal", "domain"):
            want = prog.get("id") if key == "program" else prog.get(key)
            rep.check("PROVENANCE.json: %s = program %s" % (key, key), prov.get(key) == want, "PROVENANCE %r" % short(str(prov.get(key))))
        rep.check("PROVENANCE.json: integrity_problems is empty", prov.get("integrity_problems") == [],
                  "declared %r" % (prov.get("integrity_problems"),))
        runs = {r["id"]: r["payload"] for r in self.k.kind("run")}
        listed_runs = []
        for raw in prov.get("raw", []):
            listed_runs.append(raw.get("run"))
            run = runs.get(raw.get("run"), {})
            rep.check("PROVENANCE.json: raw of %s = run object (records %s, sha256)" % (raw.get("run"), raw.get("records")),
                      raw.get("records") == run.get("records") and raw.get("raw_sha256") == run.get("raw_sha256"),
                      "run object: %s records, raw %s" % (run.get("records"), str(run.get("raw_sha256"))[:12]))
        rep.check("PROVENANCE.json: every run object has a raw entry", sorted(listed_runs) == sorted(runs), "PROVENANCE %s, runs %s" % (listed_runs, sorted(runs)))
        rep.nv("PROVENANCE.json: raw_sha256 and location of each run %s" % [(r.get("raw_sha256", "")[:16], r.get("location")) for r in prov.get("raw", [])],
               "the raw episode logs are private")
        rep.nv("PROVENANCE.json: generated_by %r, exported_at %r, note" % (prov.get("generated_by"), prov.get("exported_at")), "export metadata, not a result")

    # ---------------------------------------------------------------- per_unit.csv against the run objects
    def structure(self) -> None:
        rep, t = self.rep, self.table
        cycles_seen = set()
        for run in self.k.kind("run"):
            cycle = run.get("cycle")
            cycles_seen.add(cycle)
            p = run["payload"]
            proto = self.protocol_of(run)
            seeds = list(p.get("seeds") or proto.get("seeds") or [])
            arms = list(p.get("arms") or proto.get("arms") or [])
            tag = "cycle %s %s" % (cycle, run["id"])
            rep.check("%s: arms = protocol arms %s" % (tag, proto.get("arms")), arms == list(proto.get("arms") or []), "run %s" % arms)
            rep.check("%s: seeds = protocol seeds %s" % (tag, proto.get("seeds")), seeds == list(proto.get("seeds") or []), "run %s" % seeds)
            rep.check("%s: per_unit.csv arms = run arms" % tag, t.arms(cycle) == sorted(arms), "table %s" % t.arms(cycle))
            rep.check("%s: per_unit.csv seeds = run seeds" % tag, t.seeds(cycle) == sorted(seeds), "table %s" % t.seeds(cycle))
            if len(seeds) > 1:
                rep.nv("%s: rows of seeds %s" % (tag, seeds[1:]), "the lab analyses only the first seed of the protocol (%s; "
                       "experiment.analyze); the other seeds enter no published number" % seeds[0])
            units = list(p.get("units") or [])
            have = t.units(cycle)
            missing, extra = sorted(set(units) - set(have)), sorted(set(have) - set(units))
            early = bool(p.get("sequential"))
            rep.check("%s: every unit of the run has rows" % tag, not missing, "missing %s" % missing[:3] if missing else "%d units" % len(units))
            if extra and early:
                rep.nv("%s: %d unit(s) outside the run's units" % (tag, len(extra)), "the run stopped early at a sequential look; the lab "
                       "analysed only the run's units")
            else:
                rep.check("%s: no rows outside the run's units" % tag, not extra, "not in the run: %s" % extra[:3] if extra else "")
            grid_missing = ["%s/%s/seed %d" % (u, a, s) for u in units for a in arms for s in seeds if (cycle, u, a, s) not in t.rows]
            rep.check("%s: complete unit x arm x seed grid (completeness)" % tag, not grid_missing,
                      "missing %d row(s): %s" % (len(grid_missing), "; ".join(grid_missing[:3])) if grid_missing else
                      "%d units x %d arms x %d seed(s)" % (len(units), len(arms), len(seeds)))
            rows = sum(1 for k in t.rows if k[0] == cycle and k[1] in set(units))
            lines = t.n_rows if len(self.k.kind("run")) == 1 and not early else rows
            rep.check("%s: rows of the run's units = run.records %s" % (tag, p.get("records")), rows == p.get("records") and lines == p.get("records"),
                      "%d distinct rows, %d lines" % (rows, lines))
            if early:
                self.check_early_stop(tag, run, proto)
            errors = sum(1 for k, v in t.rows.items() if k[0] == cycle and v.get("error"))
            measured = (p.get("measurement") or {}).get("errors_counted_as_unsolved")
            if measured is None:
                rep.nv("%s: errors counted as unsolved" % tag, "the run object does not state it")
            else:
                rep.check("%s: rows with error = run.measurement.errors_counted_as_unsolved %s" % (tag, measured), errors == measured, "table %d" % errors)
            rep.nv("%s: units_sha256 %s, raw_sha256 %s, runner pins, lab_code" % (tag, str(p.get("units_sha256"))[:16], str(p.get("raw_sha256"))[:16]),
                   "they hash or name private files and code")
        for cycle in t.cycles():
            if cycle not in cycles_seen:
                rep.check("per_unit.csv: cycle %s has a run object" % cycle, False)
        ep_cols = self.per_episode_readme_columns()
        for col in t.columns:
            if col in KEY_COLUMNS + (OUTCOME,) or col in EXPORTER_COLUMNS:
                continue
            values = [v.get(col) for v in t.rows.values()]
            kinds = sorted({type(x).__name__ for x in values})
            if any(isinstance(x, str) for x in values):
                rep.nv("per_unit.csv column %s" % col, "it holds text values; no rule here computes from it")
            elif col in (STEPS, "memory_tokens") or col in ep_cols or self.is_process_column(col):
                continue              # used by the process balance, sensitivity or per-episode checks below
            else:
                rep.nv("per_unit.csv column %s" % col, "no published number is computed from it by a lab rule this script mirrors (values: %s)"
                       % "/".join(k.replace("NoneType", "empty") for k in kinds))
        rep.nv("per_unit.csv column n_memory_sources", "the number of memory items per episode; no published number is computed from it")

    def run_units(self, cycle: Any) -> Set[str]:
        """The units the lab analysed in a cycle: the run's units (an early-stopped run keeps only the units of its stop look)."""
        return {u for r in self.k.kind("run") if r.get("cycle") == cycle for u in r["payload"].get("units") or []}

    def check_early_stop(self, tag: str, run: Dict[str, Any], proto: Dict[str, Any]) -> None:
        """program._early_stop_run: the run keeps the first n complete units of the stop look, with that look's threshold."""
        rep = self.rep
        seq = run["payload"].get("sequential") or {}
        looks = list((proto.get("sequential") or {}).get("looks") or [])
        zs = list((proto.get("sequential") or {}).get("z") or [])
        j = int(seq.get("look") or 0) - 1
        planned = int(seq.get("planned_units") or proto.get("n_units") or 0)
        rep.check("%s: stopped at look %s of %d pre-registered" % (tag, seq.get("look"), len(looks)), 0 <= j < len(looks), "looks %s" % looks)
        if 0 <= j < len(looks):
            need = math.ceil(looks[j] * planned)
            rep.check("%s: %d units = ceil(look %s x planned %d)" % (tag, len(run["payload"].get("units") or []), looks[j], planned),
                      len(run["payload"].get("units") or []) == need, "expected %d" % need)
            rep.check("%s: stop threshold z %s = protocol z[%d]" % (tag, seq.get("z"), j), j < len(zs) and agrees(float(zs[j]), seq.get("z"), 6),
                      "protocol %s" % zs)
        rep.check("%s: planned_units %s = protocol n_units %s" % (tag, seq.get("planned_units"), proto.get("n_units")), seq.get("planned_units") == proto.get("n_units"))
        d = self.k.by_id.get(seq.get("decision") or "")
        rep.check("%s: stop decision %s is an interim look that stopped" % (tag, seq.get("decision")),
                  bool(d) and d["payload"].get("action") == "interim_look" and d["payload"].get("stop") is True
                  and d["payload"].get("look") == seq.get("look") and d["payload"].get("n") == len(run["payload"].get("units") or [])
                  and agrees(float(seq.get("z") or 0), d["payload"].get("z"), 6))
        rep.nv("%s: choice of the first %d complete units (look %s, planned %s)" % (tag, len(run["payload"].get("units") or []), seq.get("look"), planned),
               "the order of the lab's unit list and which units were complete at the look are not in the package")

    def is_process_column(self, col: str) -> bool:
        """A lab metric that enters the process balance: an integer value in some row, not a size or a time
        (experiment.process_balance keys), or any pre-registered criterion counter."""
        if col in KEY_COLUMNS + (OUTCOME,) or col in EXPORTER_COLUMNS or col in LAB_PROCESS_SKIP or col.startswith("max_"):
            return col in self.all_criteria()
        return any(isinstance(v.get(col), int) for v in self.table.rows.values()) or col in self.all_criteria()

    def all_criteria(self) -> Dict[str, Any]:
        crit = dict(self.domain_params().get("format_criteria") or {})
        for a in self.k.kind("audit"):
            pb = (((a["payload"].get("checks") or {}).get("measurement_sensitivity") or {}).get("process_balance") or {})
            crit.update(pb.get("criteria") or {})
        return crit

    def contract_metrics(self) -> Set[str]:
        contracts = self.domain_params().get("arm_contracts") or {}
        return {m for rules in contracts.values() if isinstance(rules, dict) for m in rules if m != "_share"}

    def is_per_step_counter(self, name: str, pb: Optional[Dict[str, Any]] = None) -> bool:
        """export.is_per_step_counter: true per-step event counter (format criterion, behaviour counter, format marker or known counter)."""
        dp = self.domain_params()
        pb = pb or {}
        crit = set(dp.get("format_criteria") or {}) | set(pb.get("criteria") or {})
        beh = set(dp.get("behaviour_counters") or []) | set(pb.get("behaviour_counters") or [])
        if name in crit or name in beh or name in PER_STEP_COUNTERS:
            return True
        low = name.lower()
        return any(m in low for m in FORMAT_MARKERS)

    @staticmethod
    def is_setting_metric(name: str) -> bool:
        return name in SETTING_METRICS or (name.startswith(("max_", "min_")) and name.endswith(("_tokens", "_steps")))

    def is_constant_setting(self, name: str, by_arm: Dict[str, List[Dict[str, Any]]]) -> bool:
        """export._is_constant_setting: setting metric constant across every arm (and not in arm_contracts)."""
        if not self.is_setting_metric(name) or name in self.contract_metrics():
            return False
        if name not in self.table.columns:
            return True
        vals: List[float] = []
        for arm, rs in by_arm.items():
            av = [float(r[name]) for r in rs if self.table.is_number(r.get(name))]
            if not av:
                return False
            vals.extend(av)
        return bool(vals) and len(set(vals)) == 1

    def per_episode_readme_columns(self) -> Set[str]:
        """Columns listed in the README 'Per-episode metrics (mean by arm)' table, if present."""
        _, sections = split_sections(self.readme_lines)
        rng = sections.get("Per-episode metrics (mean by arm)")
        if not rng:
            return set()
        tables = md_tables(self.readme_lines, rng[1], rng[2])
        if not tables:
            return set()
        header = tables[0][0][1]
        return set(header[1:]) if len(header) >= 2 and header[0] == "arm" else set()

    # ---------------------------------------------------------------- result objects
    def results(self) -> None:
        rep, t = self.rep, self.table
        placebo, baseline = self.placebo(), self.baseline()
        for res in self.k.kind("result"):
            p = res["payload"]
            run = self.k.parent(res, "run")
            proto = self.protocol_of(run)
            cycle = res.get("cycle")
            tag = "cycle %s %s" % (cycle, res["id"])
            if run is None:
                rep.check("%s: has a run parent" % tag, False)
                continue
            units = list(run["payload"].get("units") or [])
            seed0 = (proto.get("seeds") or [0])[0]
            arms = list(proto.get("arms") or [])
            treatments = list(proto.get("treatments") or [])
            sesoi = float(proto.get("sesoi", self.program().get("sesoi")))
            if proto.get("sesoi") != self.program().get("sesoi"):
                rep.nv("%s: SESOI protocol %s, program %s" % (tag, proto.get("sesoi"), self.program().get("sesoi")),
                       "the protocol's value is used, as the lab does")
            k = family(proto)
            rep.check("%s: family_size = %s (max(family_size, treatments))" % (tag, p.get("family_size")), p.get("family_size") == k, "recomputed %d" % k)
            rep.check("%s: seed = %s (first protocol seed)" % (tag, p.get("seed")), p.get("seed") == seed0, "protocol seeds %s" % proto.get("seeds"))
            rep.check("%s: n_units = %s" % (tag, p.get("n_units")), p.get("n_units") == len(units), "run has %d units" % len(units))
            z = self.result_z(tag, p, run, proto, k)
            rec: Dict[str, Any] = {"z": z, "rates": {}, "contrasts": {}, "k": k, "sesoi": sesoi, "seed": seed0, "units": units,
                                   "result": res, "treatments": treatments}
            declared_rates = p.get("success_rate") or {}
            rep.check("%s: success_rate lists the protocol arms %s" % (tag, arms), sorted(declared_rates) == sorted(arms), "declared %s" % sorted(declared_rates))
            for arm in arms:
                rows = t.arm_rows(cycle, arm, seed0)
                solved = sum(rows[u][OUTCOME] for u in units if u in rows)
                rate = solved / len(units) if units else float("nan")
                rec["rates"][arm] = rate
                rep.check("%s: success_rate[%s] = %s" % (tag, arm, declared_rates.get(arm)), agrees(rate, declared_rates.get(arm), 6),
                          "recomputed %d solved / %d = %.6f" % (solved, len(units), rate))
            want_primary = {a: (a, placebo) for a in treatments}
            want_secondary = {"%s-%s" % (a, baseline): (a, baseline) for a in treatments + [placebo]}
            for group, want, body in (("primary", want_primary, p.get("primary") or {}), ("secondary", want_secondary, p.get("secondary") or {})):
                rep.check("%s: %s contrasts = %s" % (tag, group, sorted(want)), sorted(body) == sorted(want), "declared %s" % sorted(body))
                for name, (a, b) in want.items():
                    c = self.contrast(cycle, units, seed0, a, b, z)
                    c["sure"] = int(proto.get("state_rule") or 0) < 2 or exact_confirms(c["gains"], c["losses"], z)
                    rec["contrasts"][(group, name)] = c
                    if name in body:
                        self.check_contrast("%s: %s.%s (%s - %s)" % (tag, group, name, a, b), c, body[name], sesoi)
            estimand = "wariant \u2212 %s (efekt tre\u015bci)" % placebo
            rep.check("%s: estimand" % tag, p.get("estimand") == estimand, "declared %r" % p.get("estimand"))
            rep.check("%s: raw_sha256 = run raw_sha256" % tag, p.get("raw_sha256") == run["payload"].get("raw_sha256"))
            if INSTRUMENT_CHECK in p or is_instrument_check(proto):
                rec["ic"] = self.instrument_check(tag, p, proto, cycle, seed0, units)
            for key in sorted(set(p) - {"z", "z_sequential", "n_units", "family_size", "success_rate", "primary", "secondary", "estimand", "raw_sha256",
                                        "seed", INSTRUMENT_CHECK}):
                rep.nv("%s: %s" % (tag, key), "a field no lab rule mirrored here computes")
            self.cycles[cycle] = rec

    def instrument_check(self, tag: str, p: Dict[str, Any], proto: Dict[str, Any], cycle: Any, seed0: Any,
                         units: List[str]) -> Optional[Dict[str, Any]]:
        """program._s_analyze on an instrument-check protocol: result.instrument_check = instrument_check.result(the
        frozen block, the run's records of the first seed, the run's units). Recomputed from per_unit.csv with the
        block's n_boot and seed and compared field by field; returns the recomputed object (None when not computable)."""
        rep, t = self.rep, self.table
        declared = p.get(INSTRUMENT_CHECK)
        field = "%s: instrument_check" % tag
        if not rep.check("%s: the result carries instrument_check iff the run's protocol is an instrument check" % tag,
                         isinstance(declared, dict) and is_instrument_check(proto),
                         "result block %s, protocol tier %r with a complete block %s" % (type(declared).__name__, proto.get("tier"), is_instrument_check(proto))):
            return None
        block = proto[INSTRUMENT_CHECK]
        registered = self.program().get(INSTRUMENT_CHECK)
        rep.check("%s: the protocol's frozen block = the program's registered block" % field, block == registered,
                  "" if block == registered else "the program object has %s" % ("no block" if registered is None else "a different block"))
        try:
            seed = int(seed0)
        except (TypeError, ValueError):
            seed = seed0
        allowed = {str(u) for u in units}
        rows: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for (cyc, unit, arm, s), v in t.rows.items():
            if cyc != cycle or s != seed or unit not in allowed or v.get("error"):
                continue
            if _ic_finite(v.get(STEPS)) and v[STEPS] > 0:
                rows.setdefault(arm, {})[unit] = v
        want = instrument_check_result(block, rows, list(units), seed)
        boot = "n_boot %s, seed %s of the frozen block" % (want["n_boot"], want["seed"])
        parts = [("rates_per_step[%s]" % a, ("rates_per_step", a)) for a in sorted(set(want["rates_per_step"]) | set(declared.get("rates_per_step") or {}))]
        parts += [("contrasts[%s][%s] (pairs, diff, 95%% percentile bootstrap lo/hi; %s)" % (cn, k, boot), ("contrasts", cn, k))
                  for cn in sorted(want["contrasts"]) for k in sorted(want["contrasts"][cn])]
        for label, path in parts:
            w: Any = want
            d: Any = declared
            for key in path:
                w = w.get(key) if isinstance(w, dict) else None
                d = d.get(key) if isinstance(d, dict) else None
            bad = ic_mismatches(label, w, d)
            rep.check("%s.%s" % (field, label), not bad, "; ".join(bad[:3]))
        if isinstance(declared.get("contrasts"), dict):
            extra = sorted(set(declared["contrasts"]) - set(want["contrasts"])) + sorted(
                "%s/%s" % (cn, k) for cn, v in declared["contrasts"].items() if cn in want["contrasts"] and isinstance(v, dict)
                for k in set(v) - set(want["contrasts"][cn]))
            rep.check("%s.contrasts: only the block's contrasts and counters" % field, not extra and len(declared["contrasts"]) == len(want["contrasts"]),
                      "not in the block: %s" % extra[:3] if extra else "")
        else:
            rep.check("%s.contrasts: only the block's contrasts and counters" % field, False, "no contrasts object")
        for label, keys in (("status, unread, expected_units, registered_n (cells read by the rules)", ("status", "unread", "expected_units", "registered_n")),
                            ("decision = %r, decision_text, trace (the frozen rule table, first rule met)" % want["decision"], ("decision", "decision_text", "trace")),
                            ("n_boot, seed, record_seed, duplicates, units_per_arm", ("n_boot", "seed", "record_seed", "duplicates", "units_per_arm"))):
            bad = [x for key in keys for x in ic_mismatches(key, want[key], declared.get(key))]
            rep.check("%s.%s" % (field, label), not bad, "; ".join(bad[:3]))
        extra = sorted(set(declared) - set(want))
        rep.check("%s: no fields beyond instrument_check.result" % field, not extra, "extra %s" % extra[:5] if extra else "")
        return want

    def result_z(self, tag: str, p: Dict[str, Any], run: Dict[str, Any], proto: Dict[str, Any], k: int) -> float:
        rep = self.rep
        seq_proto = (proto.get("sequential") or {}).get("z") or []
        if p.get("z_sequential"):
            seq_run = (run["payload"].get("sequential") or {}).get("z")
            want = seq_run if seq_run is not None else (seq_proto[-1] if seq_proto else None)
            if want is None:
                rep.nv("%s: z = %s (sequential)" % (tag, p.get("z")), "the result says z_sequential but neither the run nor the protocol "
                       "states the sequential thresholds; the declared z is used for the intervals")
                return float(p.get("z"))
            rep.check("%s: z = %s (sequential threshold %s)" % (tag, p.get("z"), "of the run's look" if seq_run is not None else "of the final analysis"),
                      agrees(float(want), p.get("z"), 6), "pre-registered %s" % want)
            rep.check("%s: the sequential threshold is one of the protocol's %s" % (tag, seq_proto), any(abs(float(want) - float(x)) < 1e-9 for x in seq_proto))
            rep.nv("%s: the sequential thresholds themselves %s at looks %s" % (tag, seq_proto, (proto.get("sequential") or {}).get("looks")),
                   "O'Brien-Fleming thresholds from a lab simulation (experiment.sequential_z); "
                   "taken as pre-registered in the protocol")
            return float(want)
        if seq_proto:
            rep.check("%s: a sequential protocol gives a sequential z" % tag, False, "the protocol has sequential looks but the result has no z_sequential")
        z = family_z(k)
        rep.check("%s: z = %s (normal quantile 1 - 0.025/k, k = %d)" % (tag, p.get("z"), k), agrees(z, p.get("z"), 6), "recomputed %.6f" % z)
        return z

    def contrast(self, cycle: Any, units: List[str], seed: int, a: str, b: str, z: float) -> Dict[str, Any]:
        ra, rb = self.table.arm_rows(cycle, a, seed), self.table.arm_rows(cycle, b, seed)
        keys = [u for u in units if u in ra and u in rb]
        n = len(keys)
        gains = sum(1 for u in keys if ra[u][OUTCOME] == 1 and rb[u][OUTCOME] == 0)
        losses = sum(1 for u in keys if ra[u][OUTCOME] == 0 and rb[u][OUTCOME] == 1)
        if n == 0:
            return {"n": 0, "gains": 0, "losses": 0, "diff": float("nan"), "discordance": float("nan"), "ci": (float("nan"),) * 2}
        return {"n": n, "gains": gains, "losses": losses, "diff": (gains - losses) / n, "discordance": (gains + losses) / n,
                "ci": paired_ci(gains, losses, n, z)}

    def check_contrast(self, where: str, c: Dict[str, Any], body: Dict[str, Any], sesoi: float) -> None:
        rep = self.rep
        for key in ("n", "gains", "losses"):
            rep.check("%s %s = %s" % (where, key, body.get(key)), c[key] == body.get(key), "recomputed %d" % c[key])
        for key in ("diff", "discordance"):
            rep.check("%s %s = %s" % (where, key, body.get(key)), agrees(c[key], body.get(key), 6), "recomputed %.6f" % c[key])
        ci = body.get("ci") or [None, None]
        rep.check("%s ci = %s (paired Wald)" % (where, ci), agrees(c["ci"][0], ci[0], 6) and agrees(c["ci"][1], ci[1], 6),
                  "recomputed [%.6f, %.6f]" % c["ci"])
        self.check_state("%s state" % where, c["ci"], sesoi, body.get("state"), c["sure"])
        for key in sorted(set(body) - {"n", "gains", "losses", "diff", "discordance", "ci", "state"}):
            rep.nv("%s %s" % (where, key), "a field no lab rule mirrored here computes")

    def check_state(self, field: str, ci: Sequence[float], sesoi: float, declared: Any, sure: bool = True) -> None:
        near = [b for b in (sesoi, -sesoi, 0.0) for x in ci if abs(x - b) < 1e-6]
        if near:
            self.rep.nv(field, "an interval end lies within rounding of a state boundary (%s), so the state depends on digits the "
                        "package does not publish" % near)
            return
        want = interval_state(ci[0], ci[1], sesoi, sure)
        self.rep.check("%s = %s" % (field, declared), declared == want, "lab rule (practical, positive, negative, equivalent, else "
                       "inconclusive) gives %s at SESOI %s for [%.6f, %.6f]" % (want, sesoi, ci[0], ci[1]))

    # ---------------------------------------------------------------- process balance and sensitivity (lab rules)
    def criteria_for(self, pb: Dict[str, Any], tag: str) -> Tuple[Dict[str, Any], set, str]:
        dp = self.domain_params()
        if "format_criteria" in dp:
            crit = dict(dp.get("format_criteria") or {})
            self.rep.check("%s: process_balance.criteria = program format_criteria" % tag, (pb.get("criteria") or {}) == crit,
                           "audit %s, program %s" % (pb.get("criteria"), crit))
        else:
            crit = dict(pb.get("criteria") or {})
            if crit:
                self.rep.nv("%s: format criteria %s fixed before the run" % (tag, sorted(crit)), "the program in the package states no "
                            "format_criteria; the criteria are taken from the audit object")
        behaviour = set(dp.get("behaviour_counters") or pb.get("behaviour_counters") or []) - set(crit)
        rule = dp.get("format_rule") or pb.get("format_rule") or "equivalence"
        if behaviour or "behaviour_counters" in pb:
            self.rep.check("%s: process_balance.behaviour_counters = %s" % (tag, sorted(behaviour)), sorted(pb.get("behaviour_counters") or []) == sorted(behaviour))
        if rule != "equivalence" or "format_rule" in pb:
            self.rep.check("%s: process_balance.format_rule = %s" % (tag, rule), pb.get("format_rule", "equivalence") == rule)
        return crit, behaviour, rule

    def balance(self, cycle: Any, seed0: int, treatments: List[str], crit: Dict[str, Any], behaviour: set, rule: str,
                keys: List[str], pair_coverage: bool = False, per_episode: Optional[Set[str]] = None) -> Dict[str, Any]:
        """experiment.process_balance over per_unit.csv (records of the first seed with numeric steps).

        ``per_episode`` None = the lab's rule until 2026-12-14: every counter is divided by the steps, and in the rates an
        episode without a reading counts as zero. A set = the rule since then: these metrics are means per episode, with a
        tolerance relative to the placebo's mean, and only episodes with a reading count."""
        t = self.table
        analysed = self.run_units(cycle)
        rows = {k: v for k, v in t.rows.items() if k[0] == cycle and k[3] == seed0 and k[1] in analysed}
        by: Dict[str, Dict[str, Dict[str, Any]]] = {}
        for (cyc, unit, arm, seed), v in rows.items():
            if t.is_number(v.get(STEPS)):
                by.setdefault(arm, {})[unit] = v
        present = {c for c in t.columns if any(v.get(c) is not None for k, v in t.rows.items() if k[0] == cycle and k[1] in analysed)}
        missing = sorted(k for k in crit if k not in present)
        pl = by.get(self.placebo()) or {}

        def ratio(ms: Dict[str, Dict[str, Any]], units: Sequence[str], k: str) -> float:
            """Sum of the metric over the episodes divided by their steps, or by their number."""
            if per_episode is not None:
                units = [u for u in units if t.is_number(ms[u].get(k))]
            den = float(len(units)) if k in (per_episode or ()) else sum(float(ms[u].get(STEPS) or 0) for u in units)
            return sum(float(ms[u].get(k) or 0) for u in units) / den if den else 0.0

        # since 2026-12-14 a counter that an arm never reports has no rate there (it was 0)
        rates = {a: {k: ratio(ms, list(ms), k) for k in keys if per_episode is None or any(t.is_number(m.get(k)) for m in ms.values())}
                 for a, ms in by.items()}
        rng = random.Random(LAB_BOOT_SEED)
        per_arm: Dict[str, Dict[str, Any]] = {}
        for a in treatments:
            ms = by.get(a) or {}
            units = sorted(set(ms) & set(pl))
            if not units or not pl:
                continue
            samples = [[rng.choice(units) for _ in units] for _ in range(LAB_BOOT_N)]
            out = {}
            for k in keys:
                tol = crit.get(k, LAB_PROCESS_TOL)
                fmt = k in crit or (k not in behaviour and any(x in k.lower() for x in FORMAT_MARKERS))
                cov = None
                if pair_coverage:
                    cu = [u for u in units if t.is_number(ms[u].get(k)) and t.is_number(pl[u].get(k))]
                    cov = {
                        "variant": sum(1 for u in units if t.is_number(ms[u].get(k))),
                        "placebo": sum(1 for u in units if t.is_number(pl[u].get(k))),
                        "complete_pairs": len(cu),
                        "pairs": len(units),
                    }
                    if k in missing or not cu:
                        one = ("variant" if cov["variant"] and not cov["placebo"] else
                               "placebo" if cov["placebo"] and not cov["variant"] else None)
                        out[k] = {"diff": None, "ci": None, "tolerance": tol, "preregistered": k in crit,
                                  "format_counter": k in crit or fmt, "imbalanced": False, "state": "not_computable",
                                  "coverage": cov}
                        if one:
                            out[k]["one_sided"] = one
                        continue
                    if len(cu) == len(units):
                        use, smp = units, samples
                    else:
                        r2 = random.Random("%d:%s:%s" % (LAB_BOOT_SEED, a, k))
                        use, smp = cu, [[r2.choice(cu) for _ in cu] for _ in range(LAB_BOOT_N)]
                else:
                    if k in missing:
                        out[k] = {"diff": None, "ci": None, "tolerance": tol, "preregistered": True, "format_counter": True,
                                  "imbalanced": False, "state": "not_computable"}
                        continue
                    use, smp = units, samples
                base = ratio(pl, use, k)
                per_ep = per_episode is not None and k in per_episode
                if per_ep and base:
                    tol = round(tol * abs(base), 4)
                d = ratio(ms, use, k) - base
                bs = sorted(ratio(ms, s, k) - ratio(pl, s, k) for s in smp)
                lo, hi = bs[int(0.025 * LAB_BOOT_N)], bs[int(0.975 * LAB_BOOT_N) - 1]
                imb = abs(d) > tol and not lo <= 0 <= hi
                state = "imbalanced" if imb else "balanced" if (-tol <= lo and hi <= tol) else "unresolved"
                entry: Dict[str, Any] = {"diff": d, "ci": (lo, hi), "tolerance": tol, "preregistered": k in crit,
                                         "format_counter": fmt, "imbalanced": imb, "state": state,
                                         "per": "episode" if per_ep else None,
                                         "rule": rule if k in crit and rule != "equivalence" else None}
                if cov is not None and len(use) < len(units):
                    entry["coverage"] = cov
                out[k] = entry
            per_arm[a] = out
        covered = sum(len(ms) for ms in by.values())
        not_comp = (sorted(set(missing) | {k for out_ in per_arm.values() for k, v in out_.items()
                                           if k in crit and v["state"] == "not_computable"})
                    if pair_coverage else missing)
        return {"rates": rates, "per_arm": per_arm, "missing": missing, "not_computable": not_comp,
                "coverage": covered / len(rows) if rows else None, "has_placebo": bool(pl), "by": by}

    @staticmethod
    def process_problem(v: Dict[str, Any]) -> bool:
        """experiment.process_problems: does this counter raise a measurement problem."""
        st = v.get("state") or ("imbalanced" if v.get("imbalanced") else "balanced")
        if st == "imbalanced" and v.get("format_counter"):
            return True
        if st == "unresolved" and v.get("preregistered") and v.get("rule") != "imbalance_only":
            return True
        cov = v.get("coverage") or {}
        if st == "not_computable" and v.get("format_counter") and v.get("one_sided"):
            return True
        if st == "not_computable" and v.get("preregistered"):
            return True
        if v.get("preregistered") and cov.get("pairs") and cov["complete_pairs"] / cov["pairs"] < METRICS_COVERAGE_MIN:
            return True
        if (v.get("format_counter") and cov.get("pairs") and (cov.get("variant") or cov.get("placebo"))
                and cov["complete_pairs"] / cov["pairs"] < METRICS_COVERAGE_MIN):
            return True
        return False

    def sensitivity(self) -> None:
        rep, t = self.rep, self.table
        for audit in self.k.kind("audit"):
            ms = (audit["payload"].get("checks") or {}).get("measurement_sensitivity")
            if not ms:
                continue
            run = self.run_of(audit)
            cycle = audit.get("cycle")
            proto = self.protocol_of(run)
            seed0 = (proto.get("seeds") or [0])[0]
            treatments = list(proto.get("treatments") or [])
            placebo = self.placebo()
            tag = "cycle %s %s (%s)" % (cycle, audit["id"], audit["payload"].get("by"))
            analysed = self.run_units(cycle)
            recs = {k: v for k, v in t.rows.items() if k[0] == cycle and k[3] == seed0 and k[1] in analysed}
            by_arm: Dict[str, List[Dict[str, Any]]] = {}
            for k, v in recs.items():
                by_arm.setdefault(k[2], []).append(v)
            pl = by_arm.get(placebo) or []
            pl_rate = sum(r[OUTCOME] for r in pl) / len(pl) if pl else None
            pl_err = sum(1 for r in pl if r.get("error")) / len(pl) if pl else 0.0
            has_tokens = "memory_tokens" in t.columns and any(t.is_number(r.get("memory_tokens")) for r in recs.values())
            expected: Dict[str, List[Tuple[str, str]]] = {a: [] for a in treatments}
            if "placebo_rate" in ms:
                rep.check("%s: placebo_rate = %s" % (tag, ms["placebo_rate"]), agrees(pl_rate, ms["placebo_rate"], 4),
                          "recomputed %s" % (None if pl_rate is None else "%.4f" % pl_rate))
            if "placebo_problem" in ms:
                want = pl_rate is not None and not PLACEBO_RANGE[0] <= pl_rate <= PLACEBO_RANGE[1]
                rep.check("%s: placebo_problem = %s" % (tag, ms["placebo_problem"]), ms["placebo_problem"] == want, "placebo rate outside %s: %s" % (PLACEBO_RANGE, want))
            if "tokens_reported" in ms:
                rep.check("%s: tokens_reported = %s" % (tag, ms["tokens_reported"]), ms["tokens_reported"] == has_tokens, "memory_tokens cells: %s" % has_tokens)
            if "memory_delivery_checked" in ms:
                rep.check("%s: memory_delivery_checked = %s" % (tag, ms["memory_delivery_checked"]), ms["memory_delivery_checked"] == has_tokens)
            tokens = {a: [float(r["memory_tokens"]) for r in rs if t.is_number(r.get("memory_tokens"))] for a, rs in by_arm.items()}
            pl_vals = tokens.get(placebo) or []
            length_checked = bool(pl_vals) and has_tokens
            if "placebo_length_checked" in ms:
                rep.check("%s: placebo_length_checked = %s" % (tag, ms["placebo_length_checked"]), ms["placebo_length_checked"] == length_checked)
            means = {a: (sum(v) / len(v) if v else None) for a, v in tokens.items()}
            if pl_vals and "placebo_length_checked" not in ms:
                # export/experiment G09: the placebo block must average at least 0.8 of each memory arm's block; this audit predates
                # the lab's check, so it is applied here directly to the table
                for a in treatments:
                    m = means.get(a)
                    if m:
                        ratio = means[placebo] / m
                        rep.check("%s: placebo memory tokens >= %.1f x %s (lab rule, applied to per_unit.csv)" % (tag, PLACEBO_LENGTH_MIN_RATIO, a),
                                  ratio >= PLACEBO_LENGTH_MIN_RATIO, "placebo %.1f, %s %.1f, ratio %.3f" % (means[placebo], a, m, ratio))
            rep.note("%s: mean memory tokens per arm (episodes that report them): %s" % (tag, ", ".join(
                "%s %s" % (a, "-" if m is None else "%.1f" % m) for a, m in sorted(means.items()))))
            for a in treatments:
                rs = by_arm.get(a) or []
                if pl_rate is not None and not PLACEBO_RANGE[0] <= pl_rate <= PLACEBO_RANGE[1]:
                    expected[a].append(("placebo_range", ""))
                err = sum(1 for r in rs if r.get("error")) / len(rs) if rs else 0.0
                n_a, n_p = max(len(rs), 1), max(len(pl), 1)
                pool = (err * n_a + pl_err * n_p) / (n_a + n_p)
                se = (max(pool * (1 - pool), 1e-9) * (1 / n_a + 1 / n_p)) ** 0.5
                if abs(err - pl_err) > ERROR_EXCESS_MAX and abs(err - pl_err) / se > 2.576:
                    expected[a].append(("errors", ""))
                body = (ms.get("per_arm") or {}).get(a) or {}
                if "error_rate" in body:
                    rep.check("%s: per_arm[%s].error_rate = %s" % (tag, a, body["error_rate"]), agrees(err, body["error_rate"], 4), "recomputed %.4f" % err)
                if has_tokens and rs:
                    tok = [float(r.get("memory_tokens") or 0) for r in rs]
                    if sum(tok) / len(tok) == 0:
                        expected[a].append(("no_memory", ""))
                if length_checked:
                    vals = tokens.get(a) or []
                    mean = sum(vals) / len(vals) if vals else 0.0
                    if mean > 0 and sum(pl_vals) / len(pl_vals) < PLACEBO_LENGTH_MIN_RATIO * mean:
                        expected[a].append(("placebo_length", ""))
            pb = ms.get("process_balance")
            if pb:
                self.process_balance_checks(tag, audit, pb, cycle, seed0, treatments, expected)
            self.process[audit["id"]] = {"expected": expected, "ms": ms, "has_pb": bool(pb), "has_length": "placebo_length_checked" in ms,
                                         "has_memory": bool(ms.get("memory_delivery_checked")), "cycle": cycle, "tag": tag}
            for a in treatments:
                declared = list(((ms.get("per_arm") or {}).get(a) or {}).get("problems") or [])
                self.compare_problems("%s: per_arm[%s].problems" % (tag, a), declared, expected[a], self.process[audit["id"]], a, cycle)

    def process_balance_checks(self, tag: str, audit: Dict[str, Any], pb: Dict[str, Any], cycle: Any, seed0: int,
                               treatments: List[str], expected: Dict[str, List[Tuple[str, str]]]) -> None:
        rep, t = self.rep, self.table
        crit, behaviour, rule = self.criteria_for(pb, tag)
        declared_keys = sorted({k for v in (pb.get("rates") or {}).values() for k in v} | {k for v in (pb.get("per_arm") or {}).values() for k in v} | set(crit))
        keys = [k for k in declared_keys if k in t.columns]
        for k in declared_keys:
            if k not in t.columns:
                rep.nv("%s: process counter %s" % (tag, k), "%s is not a column of per_unit.csv (the exporter does not publish it); its rates, "
                       "difference, interval and state are the lab's" % k)
        for col in t.columns:
            if self.is_process_column(col) and col not in declared_keys and col not in (STEPS,):
                rep.check("%s: process_balance covers the integer counter %s" % (tag, col), False,
                          "per_unit.csv has integer values in %s, which the lab's process balance would include" % col)
        # pair mode (missing field = no reading) is mandatory for every package in the new README format; the declared
        # audit cannot switch the verifier back to the legacy computation by omitting its `coverage` keys (review I4)
        has_pair_coverage = (any("coverage" in b for per in (pb.get("per_arm") or {}).values() for b in per.values())
                             or PER_EPISODE_HEADING in self.readme_lines)

        def balance(per_episode: Optional[Set[str]], pairs: bool) -> Dict[str, Any]:
            return self.balance(cycle, seed0, treatments, crit, behaviour, rule, keys, pair_coverage=pairs, per_episode=per_episode)

        not_per_step = {k for k in declared_keys if not self.is_per_step_counter(k, pb)}
        bal = None
        if "per_episode" in pb:
            bal = balance(not_per_step, True)
        elif has_pair_coverage and not not_per_step:
            # without a per-episode metric the audit does not say which rule counted its missing readings (see
            # ``balance``): the newer rule is taken only when it gives every declared rate
            newer = balance(set(), True)
            if self.same_rates(pb, newer, keys):
                bal = newer
        current = bal is not None
        if bal is None:
            bal = balance(None, has_pair_coverage)
        if "per_episode" in pb:
            rep.check("%s: process_balance.per_episode = the metrics that are not events per step %s" % (tag, sorted(not_per_step)),
                      pb.get("per_episode") == sorted(not_per_step), "declared %s" % pb.get("per_episode"))
        if current:
            rep.check("%s: process_balance.rates lists for each arm exactly the counters it reports" % tag, self.same_counters(pb, bal, keys),
                      "a counter without a reading in an arm has no rate there, not zero")
        for arm, values in (pb.get("rates") or {}).items():
            for k, declared in values.items():
                if k not in keys:
                    continue
                got = bal["rates"].get(arm, {}).get(k)
                how = "mean per episode" if current and k in not_per_step else "step-weighted"
                rep.check("%s: process_balance.rates[%s][%s] = %s (%s)" % (tag, arm, k, declared, how), agrees(got, declared, 4),
                          "recomputed %s" % (None if got is None else "%.4f" % got))
        rep.check("%s: process_balance.rates lists the arms with steps" % tag, sorted(pb.get("rates") or {}) == sorted(bal["rates"]),
                  "declared %s, recomputed %s" % (sorted(pb.get("rates") or {}), sorted(bal["rates"])))
        if "not_computable" in pb:
            rep.check("%s: process_balance.not_computable = %s" % (tag, pb["not_computable"]), sorted(pb["not_computable"]) == bal["not_computable"],
                      "criteria not computable from per_unit.csv: %s" % bal["not_computable"])
        if "metrics_coverage" in pb:
            rep.check("%s: process_balance.metrics_coverage = %s" % (tag, pb["metrics_coverage"]), agrees(bal["coverage"], pb["metrics_coverage"], 4),
                      "rows with steps / rows of the first seed: %s" % bal["coverage"])
            if crit and bal["coverage"] is not None and bal["coverage"] < METRICS_COVERAGE_MIN:
                for a in expected:
                    expected[a].append(("coverage", ""))
        if crit:
            for a in expected:
                if a not in bal["per_arm"]:
                    expected[a].append(("criteria_not_computed", ""))
        rep.check("%s: process_balance.per_arm lists %s" % (tag, sorted(bal["per_arm"])), sorted(pb.get("per_arm") or {}) == sorted(bal["per_arm"]),
                  "declared %s" % sorted(pb.get("per_arm") or {}))
        for arm, per in (pb.get("per_arm") or {}).items():
            for k, body in per.items():
                field = "%s: process_balance.per_arm[%s][%s]" % (tag, arm, k)
                v = bal["per_arm"].get(arm, {}).get(k)
                if v is None:
                    continue
                self.check_counter(field, body, v)
                if self.process_problem(v):
                    expected.setdefault(arm, []).append(("process", k))
        self.process.setdefault("_balance", {})[audit["id"]] = bal

    @staticmethod
    def same_counters(pb: Dict[str, Any], bal: Dict[str, Any], keys: List[str]) -> bool:
        declared = {a: {k for k in v if k in keys} for a, v in (pb.get("rates") or {}).items()}
        return declared == {a: set(v) for a, v in bal["rates"].items()}

    def same_rates(self, pb: Dict[str, Any], bal: Dict[str, Any], keys: List[str]) -> bool:
        return self.same_counters(pb, bal, keys) and all(
            agrees(bal["rates"][a][k], x, 4) for a, v in (pb.get("rates") or {}).items() for k, x in v.items() if k in keys)

    def check_counter(self, field: str, body: Dict[str, Any], v: Dict[str, Any]) -> None:
        rep = self.rep
        boot = "lab default bootstrap: seed %d, %d replicates, units resampled with replacement; the package does not state them" % (LAB_BOOT_SEED, LAB_BOOT_N)
        if v["state"] == "not_computable":
            rep.check("%s.diff = %s (not computable)" % (field, body.get("diff")), body.get("diff") is None and body.get("ci") is None,
                      "the counter has no value in per_unit.csv")
        else:
            how = "mean per episode" if v.get("per") else "step-weighted"
            rep.check("%s.diff = %s (variant - placebo, %s)" % (field, body.get("diff"), how), agrees(v["diff"], body.get("diff"), 4), "recomputed %.4f" % v["diff"])
            dci = body.get("ci") or [None, None]
            exact = agrees(v["ci"][0], dci[0], 4) and agrees(v["ci"][1], dci[1], 4)
            if exact:
                rep.check("%s.ci = %s" % (field, dci), True, "recomputed %s (%s)" % (show(v["ci"]), boot))
            else:
                margin = 0.25 * (v["ci"][1] - v["ci"][0]) / 2 + 0.5e-4
                near = all(isinstance(x, (int, float)) for x in dci) and abs(v["ci"][0] - dci[0]) <= margin and abs(v["ci"][1] - dci[1]) <= margin
                if near:
                    rep.nv("%s.ci (exact digits)" % field, "does not reproduce exactly with the %s; it agrees within Monte Carlo error "
                           "(recomputed %s)" % (boot, show(v["ci"])))
                else:
                    rep.check("%s.ci = %s" % (field, dci), False, "recomputed %s with the %s" % (show(v["ci"]), boot))
        for key in ("tolerance", "preregistered", "format_counter", "imbalanced", "state"):
            if key in body:
                ok = agrees(float(v[key]), body[key], 4) if key == "tolerance" and isinstance(body[key], (int, float)) else body[key] == v[key]
                why = {"tolerance": "the criterion's tolerance, else the lab default %s%s" % (LAB_PROCESS_TOL, " of the placebo's mean" if v.get("per") else ""),
                       "preregistered": "the counter is a format criterion of the program",
                       "format_counter": "criterion, or a name with a format marker %s and not a behaviour counter" % (FORMAT_MARKERS,),
                       "imbalanced": "|diff| > tolerance and the interval excludes 0",
                       "state": "balanced: interval within +-tolerance; imbalanced: as above; else unresolved"}[key]
                rep.check("%s.%s = %s" % (field, key, body[key]), ok, "recomputed %s (%s)" % (v[key], why))
        if "rule" in body or v.get("rule"):
            rep.check("%s.rule = %s" % (field, body.get("rule")), body.get("rule") == v.get("rule"), "recomputed %s" % v.get("rule"))
        if "coverage" in body or v.get("coverage"):
            rep.check("%s.coverage = %s" % (field, body.get("coverage")), body.get("coverage") == v.get("coverage"),
                      "recomputed %s" % (v.get("coverage"),))
        if "per" in body or v.get("per"):
            rep.check("%s.per = %s" % (field, body.get("per")), body.get("per") == v.get("per"), "recomputed %s" % v.get("per"))
        if "one_sided" in body or v.get("one_sided"):
            rep.check("%s.one_sided = %s" % (field, body.get("one_sided")), body.get("one_sided") == v.get("one_sided"),
                      "recomputed %s" % (v.get("one_sided"),))
        for key in sorted(set(body) - {"diff", "ci", "tolerance", "preregistered", "format_counter", "imbalanced",
                                       "state", "rule", "coverage", "one_sided", "per"}):
            rep.nv("%s.%s" % (field, key), "a field no lab rule mirrored here computes")

    def compare_problems(self, field: str, declared: List[str], expected: List[Tuple[str, str]], info: Dict[str, Any], arm: str,
                         cycle: Any, support_filter: bool = False) -> None:
        """Declared measurement problems against the ones recomputed from the table, for the checks the audit ran."""
        rep = self.rep
        gate = {"process": info["has_pb"], "coverage": info["has_pb"], "criteria_not_computed": info["has_pb"],
                "placebo_length": info["has_length"], "no_memory": info["has_memory"], "placebo_range": True, "errors": True}
        want = [x for x in expected if gate[x[0]]]
        got: List[Tuple[str, str]] = []
        for text in declared:
            kind = problem_kind(text)
            if kind is None:
                rep.nv("%s: %r" % (field, short(text)), "an arm-contract or leakage problem; it needs the raw records or the private family file")
                continue
            if kind[0] == "process":
                self.claim("%s: %r" % (field, short(text, 40)), text, cycle, arm)
            got.append(kind)
        if support_filter:
            want = [x for x in want if x[0] in ("process", "coverage", "criteria_not_computed", "errors", "placebo_length")]
        rep.check("%s: recomputable problems %s" % (field, sorted("%s %s" % x for x in want) or "none"), sorted(got) == sorted(want),
                  "declared %s" % (sorted("%s %s" % x for x in got) or "none"))
        if not info["has_pb"]:
            rep.nv("%s: process problems" % field, "this audit predates the lab's process-balance check, so it makes no statement about them")

    def claim(self, field: str, text: str, cycle: Any, arm: str) -> bool:
        """Check the '<counter> +d [lo, hi]' figures of a process sentence (Polish or English) against the recomputation."""
        m = PROCESS_PL.search(text) or PROCESS_EN.search(text)
        if not m:
            return self.claim_coverage(field, text, cycle, arm)
        counter, d, lo, hi = m.groups()
        bal = self.balance_for(cycle)
        v = (bal or {}).get("per_arm", {}).get(arm, {}).get(counter) if bal else None
        if v is None or v["state"] == "not_computable":
            self.rep.nv("%s: %s %s [%s, %s]" % (field, counter, d, lo, hi), "%s is not a column of per_unit.csv, or not computable" % counter)
            return True
        # the lab formats the stored 4-place values (experiment.process_problems), so round to 4 places first
        self.rep.check("%s: %s %s [%s, %s]" % (field, counter, d, lo, hi), agrees(r4(v["diff"]), d) and agrees(r4(v["ci"][0]), lo) and agrees(r4(v["ci"][1]), hi),
                       "recomputed %.4f %s (lab default bootstrap)" % (v["diff"], show(v["ci"])))
        return True

    def claim_coverage(self, field: str, text: str, cycle: Any, arm: str) -> bool:
        """The counts in a sentence on missing readings (Polish) against the recomputed coverage of the counter."""
        m = next((x for x in (rx.fullmatch(text) for rx in COVERAGE_PL) if x), None)
        v = ((self.balance_for(cycle) or {}).get("per_arm", {}).get(arm, {}).get(m["k"])) if m else None
        if m is None or v is None:
            return False
        cov = v.get("coverage") or {}
        one = "variant" if m.groupdict().get("side") == "wariant" else "placebo"
        said = [(one if g == "one" else g.rstrip("23"), int(x)) for g, x in m.groupdict().items() if x and x.isdigit()]
        ok = all(cov.get(g) == x for g, x in said) and ("side" not in m.groupdict() or v.get("one_sided") == one)
        self.rep.check("%s: %s readings %s" % (field, m["k"], dict(said)), ok, "recomputed %s" % cov)
        return True

    def balance_for(self, cycle: Any) -> Optional[Dict[str, Any]]:
        bals = self.process.get("_balance", {})
        audits = [a for a in self.k.kind("audit") if a["id"] in bals and a.get("cycle") == cycle]
        return bals[audits[-1]["id"]] if audits else None

    @staticmethod
    def format_criterion_detail(counter: str, v: Dict[str, Any]) -> str:
        """One-line summary of a recomputed pre-registered format criterion counter."""
        state = v.get("state")
        if state == "not_computable":
            return "%s not_computable, absent from per_unit.csv records" % counter
        diff, ci, tol = v["diff"], v["ci"], v["tolerance"]
        if state == "imbalanced":
            return "%s diff %+.4f [%+.4f, %+.4f], |diff| > %s" % (counter, diff, ci[0], ci[1], tol)
        if state == "unresolved":
            return "%s diff %+.4f [%+.4f, %+.4f], unresolved at \u00b1%s" % (counter, diff, ci[0], ci[1], tol)
        return "%s diff %+.4f [%+.4f, %+.4f], %s at \u00b1%s" % (counter, diff, ci[0], ci[1], state, tol)

    def format_criteria_balance(self, cycle: Any, arm: Optional[str], code: Optional[Dict[str, Any]],
                                rec: Optional[Dict[str, Any]]) -> Tuple[Dict[str, Any], Optional[Dict[str, Dict[str, Any]]]]:
        """Pre-registered format criteria from program.domain_params and their recomputed per_unit.csv entries for ``arm``."""
        dp = self.domain_params()
        crit = dict(dp.get("format_criteria") or {})
        if not crit or not arm:
            return crit, None
        bal = (self.process.get("_balance") or {}).get(code["id"]) if code is not None and code.get("cycle") == cycle else None
        if bal is None and rec is not None:
            behaviour = set(dp.get("behaviour_counters") or []) - set(crit)
            rule = dp.get("format_rule") or "equivalence"
            keys = [k for k in sorted(crit) if k in self.table.columns]
            bal = self.balance(cycle, rec["seed"], rec["treatments"], crit, behaviour, rule, keys)
        if bal is None:
            return crit, None
        per_arm = (bal.get("per_arm") or {}).get(arm)
        return crit, (per_arm if isinstance(per_arm, dict) else None)

    def check_finding_brier(self, tag: str, label: str, p: Dict[str, Any], hp: Dict[str, Any], state: Any,
                            cycle: Any, code: Optional[Dict[str, Any]], rec: Optional[Dict[str, Any]]) -> Tuple[float, bool]:
        """Check a finding's Brier score. Accept ``brier: null`` only when the finding marks ``measurement_problem`` AND
        independent recomputation from ``per_unit.csv`` confirms a pre-registered format criterion failed for that arm.
        Returns ``(recomputed_brier, excluded_from_mean)``."""
        rep = self.rep
        brier = (float(hp["p_positive"]) - (1.0 if state in SUPPORT else 0.0)) ** 2
        if p["brier"] is not None:
            rep.check("%s (%s): brier = %s ((p_positive %s - [state in practical/positive])^2)" % (tag, label, p["brier"], hp["p_positive"]),
                      agrees(brier, p["brier"], 6), "recomputed %.6f" % brier)
            return brier, False
        raw_mp = p.get("measurement_problem")
        marked = [x for x in raw_mp if isinstance(x, str) and x.strip()] if isinstance(raw_mp, list) else []
        if not marked:
            rep.check("%s (%s): brier = %s ((p_positive %s - [state in practical/positive])^2)" % (tag, label, p["brier"], hp["p_positive"]),
                      False, "recomputed %.6f (brier is null without a measurement_problem mark)" % brier)
            return brier, False
        crit, per_arm = self.format_criteria_balance(cycle, p.get("arm"), code, rec)
        if not crit or per_arm is None:
            why = "no pre-registered format_criteria in program.domain_params" if not crit else "format criteria could not be recomputed from per_unit.csv"
            rep.check("%s (%s): brier = None (measurement_problem claimed, but format criterion not confirmed)" % (tag, label),
                      False, "recomputed %.6f; %s" % (brier, why))
            return brier, False
        failed = [(k, per_arm[k]) for k in sorted(crit) if k in per_arm and per_arm[k].get("preregistered") and self.process_problem(per_arm[k])]
        marked_kinds = {problem_kind(x) for x in marked}
        confirmed = [(k, v) for k, v in failed if ("process", k) in marked_kinds]
        if confirmed:
            summary = "; ".join(self.format_criterion_detail(k, v) for k, v in confirmed)
            rep.check("%s (%s): brier not scored: measurement_problem confirmed (%s)" % (tag, label, summary),
                      True, "excluded from brier_mean (would be %.6f if scored)" % brier)
            return brier, True
        if failed:
            summary = "; ".join(self.format_criterion_detail(k, v) for k, v in failed)
            rep.check("%s (%s): brier = None (measurement_problem does not name the failing format criterion)" % (tag, label),
                      False, "recomputed %.6f; failing format criteria in per_unit.csv: %s" % (brier, summary))
            return brier, False
        passed = [self.format_criterion_detail(k, per_arm[k]) for k in sorted(crit) if k in per_arm]
        missing = [k for k in sorted(crit) if k not in per_arm]
        parts = []
        if passed:
            parts.append("per_unit.csv format criteria passed: " + "; ".join(passed))
        if missing:
            parts.append("not in per_unit.csv: " + ", ".join(missing))
        rep.check("%s (%s): brier = None (measurement_problem claimed, but pre-registered format criteria passed)" % (tag, label),
                  False, "recomputed %.6f; %s" % (brier, "; ".join(parts) or "no failing format criterion"))
        return brier, False

    def check_scored_brier(self, tag: str, label: str, p: Dict[str, Any], hp: Dict[str, Any], state: Any,
                           deferral: Optional[str], basis: str) -> Tuple[float, bool]:
        """Lab rule since 2026-11-19 (packages with ``brier_basis`` or a report ``brier`` summary): a forecast is
        scored only on a valid, undisputed, decisive observation without a measurement problem; otherwise ``brier``
        is null, ``brier_deferred`` names the reason (see ``brier_deferral``) and the finding is excluded from
        ``brier_mean``. The finding's ``measurement_problem`` list is compared with the audit separately.
        Returns ``(recomputed_brier, excluded_from_mean)``."""
        rep = self.rep
        brier = (float(hp["p_positive"]) - (1.0 if state in SUPPORT else 0.0)) ** 2
        rep.check("%s (%s): brier_basis = result and arm" % (tag, label), p.get("brier_basis") == basis, "recomputed %s" % basis)
        got, why = p.get("brier"), p.get("brier_deferred")
        if deferral is not None:
            ok = got is None and why == deferral
            rep.check("%s (%s): brier deferred (%s)" % (tag, label, deferral), ok,
                      "excluded from brier_mean (would be %.6f if scored)" % brier if ok
                      else "lab rule defers this forecast; finding has brier %r, brier_deferred %r" % (got, why))
            return brier, ok
        scored = isinstance(got, (int, float)) and not isinstance(got, bool)
        rep.check("%s (%s): brier = %s ((p_positive %s - [state in practical/positive])^2)" % (tag, label, got, hp["p_positive"]),
                  scored and agrees(brier, got, 6) and why is None,
                  "recomputed %.6f%s" % (brier, "" if why is None else "; brier_deferred %r although nothing defers it" % why))
        return brier, False

    # ---------------------------------------------------------------- findings and report
    def findings_checks(self) -> None:
        rep = self.rep
        # the scoring regime is a property of the package, not of one finding: a finding cannot opt out of the newer
        # rule by leaving its keys out
        report = self.k.one("report")
        deferring = (any("brier_basis" in f["payload"] for f in self.k.kind("finding"))
                     or isinstance(((report or {}).get("payload") or {}).get("brier"), dict))
        for i, f in enumerate(self.k.kind("finding"), 1):
            p, cycle = f["payload"], f.get("cycle")
            tag = "cycle %s %s" % (cycle, f["id"])
            res = self.k.parent(f, "result")
            rec = self.cycles.get(cycle)
            hyp = self.k.parent(f, "hypothesis")
            hp = hyp["payload"] if hyp else {}
            label = hp.get("id") or "H%d" % i
            c = rec["contrasts"].get(("primary", p.get("arm"))) if rec else None
            if c is None or res is None:
                rep.check("%s: has a result parent with a primary contrast for %s" % (tag, p.get("arm")), False)
                continue
            for key in ("n",):
                rep.check("%s (%s): %s = %s" % (tag, label, key, p.get(key)), c[key] == p.get(key), "recomputed %d" % c[key])
            for key in ("diff", "discordance"):
                rep.check("%s (%s): %s = %s" % (tag, label, key, p.get(key)), agrees(c[key], p.get(key), 6), "recomputed %.6f" % c[key])
            ci = p.get("ci") or [None, None]
            rep.check("%s (%s): ci = %s" % (tag, label, ci), agrees(c["ci"][0], ci[0], 6) and agrees(c["ci"][1], ci[1], 6), "recomputed [%.6f, %.6f]" % c["ci"])
            rep.check("%s (%s): k = %s" % (tag, label, p.get("k")), p.get("k") == rec["k"], "family %d" % rec["k"])
            state = p.get("state")
            self.check_state("%s (%s): state" % (tag, label), c["ci"], rec["sesoi"], state, c["sure"])
            if hyp is None:
                rep.nv("%s: verdict, predicted, brier" % tag, "the finding has no hypothesis parent")
                self.findings.append({"obj": f, "index": i, "label": label, "c": c})
                continue
            rep.check("%s (%s): predicted = hypothesis.predicted %s" % (tag, label, hp.get("predicted")), p.get("predicted") == hp.get("predicted"))
            rep.check("%s (%s): hypothesis = hypothesis.statement" % (tag, label), p.get("hypothesis") == hp.get("statement"))
            code = self.k.parent(f, "audit", lambda o: str(o["payload"].get("by", "")).startswith("code"))
            role = self.k.parent(f, "audit", is_role_audit)
            audit_valid = bool(code) and code["payload"].get("verdict") == "valid"
            rp = role["payload"] if role else {}
            disputed_arms = {cl.get("arm") for cl in rp.get("claims") or [] if isinstance(cl, dict) and cl.get("arm")}
            disputed = bool(rp.get("verdict") == "dispute" and rp.get("claims")) and audit_valid and (not disputed_arms or p.get("arm") in disputed_arms)
            new_rule = "verdict_rule" in p
            want = lab_verdict(hp.get("predicted"), state, audit_valid, disputed,
                               hyp=hp if new_rule else None, ci=c["ci"], sesoi=float(rec["sesoi"] or 0.0))
            if new_rule:
                rule = expected_state_verdict(hp, state, c["ci"], float(rec["sesoi"] or 0.0))[1] if audit_valid else "audyt kodu"
                undermining = [x for x in audit_problems(code, p.get("arm")) if state not in SUPPORT or x.startswith(SUPPORT_UNDERMINING)]
                # program._s_conclude since 2026-12-08: a measurement problem suspends the verdict; older findings name the plain rule
                if undermining and want in ("supported", "refuted") and str(p.get("verdict_rule")).startswith("problem pomiaru"):
                    want, rule = "inconclusive", "problem pomiaru (werdykt reguły: %s)" % want
                rep.check("%s (%s): verdict = %s" % (tag, label, p.get("verdict")), p.get("verdict") == want,
                          "lab rule (program.hypothesis_verdict: code audit %s, role audit %s, predicted %s, expected_state %s, state %s) -> %s"
                          % (code["payload"].get("verdict") if code else None, rp.get("verdict"), hp.get("predicted"),
                             hp.get("expected_state"), state, want))
                rep.check("%s (%s): verdict_rule = %s" % (tag, label, p.get("verdict_rule")), p.get("verdict_rule") == rule,
                          "recomputed %r" % rule)
            else:
                rep.check("%s (%s): verdict = %s" % (tag, label, p.get("verdict")), p.get("verdict") == want,
                          "lab rule (program._s_conclude before 2026-11-19: code audit %s, role audit %s, predicted %s, state %s; the predicted "
                          "direction only, not expected_state or the falsification text) -> %s" % (code["payload"].get("verdict") if code else None,
                                                                                                    rp.get("verdict"), hp.get("predicted"), state, want))
            expected_state = hp.get("expected_state")
            if not new_rule and expected_state and state != expected_state and p.get("verdict") == "supported":
                text = str(hp.get("falsification") or "")
                mention = (" Its falsification text names '%s' among the refuting states: %r." % (state, short(text, 150))) if state in text else ""
                rep.warn("%s (%s): verdict supported with state %s, hypothesis expected_state %s" % (tag, label, state, expected_state),
                         "the lab's verdict rule reads only the predicted direction (%s); the hypothesis pre-registered a narrower expected "
                         "state.%s The package does not say which of the two decides." % (hp.get("predicted"), mention))
            if "negative_result" in p:
                neg = p.get("verdict") == "refuted" or state in CLOSE
                rep.check("%s (%s): negative_result = %s" % (tag, label, p["negative_result"]), p["negative_result"] == neg, "refuted or a closing state: %s" % neg)
            brier_recomputed: Optional[float] = None
            brier_excluded = False
            instrument = is_instrument_check(self.protocol_of(self.run_of(f)))
            descriptive = instrument and p.get("level") == "opisowy"
            if "p_positive" in hp and deferring:
                if rep.check("%s (%s): brier, brier_basis and a numeric hypothesis p_positive present" % (tag, label),
                             "brier" in p and "brier_basis" in p and isinstance(hp["p_positive"], (int, float))):
                    deferral = brier_deferral(audit_valid, disputed, state, audit_problems(code, p.get("arm")), descriptive)
                    brier_recomputed, brier_excluded = self.check_scored_brier(
                        tag, label, p, hp, state, deferral, "%s:%s" % (res["id"], p.get("arm")))
            elif "p_positive" in hp and "brier" in p:
                brier_recomputed, brier_excluded = self.check_finding_brier(tag, label, p, hp, state, cycle, code, rec)
            if instrument or p.get("level") == "opisowy":
                # the level defers the forecast and keeps the arm's status, so it is checked, not listed as N/V. Lab:
                # "historyczny" for a historical domain wins over "opisowy", but a historical domain has fixed units and
                # instrument_check.protocol_n refuses those (no measurement, no finding), so an instrument-check finding
                # is always "opisowy"
                rep.check("%s (%s): level %s, protocol of the run is an instrument check (%s)" % (tag, label, p.get("level"), instrument),
                          instrument and p.get("level") == "opisowy",
                          "lab rule: level opisowy only on a protocol with tier %s and a complete %s block, and such a protocol gives only "
                          "opisowy (a historical domain cannot run an instrument check)" % (INSTRUMENT_CHECK, INSTRUMENT_CHECK))
            elif p.get("level") not in LEVEL_EN:
                rep.nv("%s (%s): level = %s" % (tag, label, p.get("level")), "an evidence level the lab's exporter does not name")
            else:
                rep.nv("%s (%s): level %s" % (tag, label, p.get("level")), "developmental / replicated depends on earlier findings of the program and sealed "
                       "confirmations, a rule over the program history")
            problems = list(p.get("measurement_problem") or [])
            if code is not None:
                ms = (code["payload"].get("checks") or {}).get("measurement_sensitivity") or {}
                source = list(((ms.get("per_arm") or {}).get(p.get("arm")) or {}).get("problems") or [])
                if state in SUPPORT:
                    source = [x for x in source if x.startswith(SUPPORT_UNDERMINING)]
                rep.check("%s (%s): measurement_problem = the code audit's problems%s" % (tag, label, " that undermine support" if state in SUPPORT else ""),
                          problems == source, "audit %d, finding %d" % (len(source), len(problems)))
            self.findings.append({"obj": f, "index": i, "label": label, "c": c, "verdict_ok": p.get("verdict") == want,
                                  "brier_recomputed": brier_recomputed, "brier_excluded": brier_excluded,
                                  "descriptive": descriptive})

    def report_checks(self) -> None:
        rep = self.rep
        obj = self.k.one("report")
        if obj is None:
            rep.nv("report", "the package has no report object")
            return
        p = obj["payload"]
        # program: units_used grows by the cycle's planned units when the run starts; an early stop keeps fewer for the analysis
        units = sum(int((r["payload"].get("sequential") or {}).get("planned_units") or len(r["payload"].get("units") or []))
                    for r in self.k.kind("run"))
        rep.check("report: units_used = %s" % p.get("units_used"), p.get("units_used") == units,
                  "units the runs consumed (planned units of an early-stopped run): %d" % units)
        # a program may stop in a cycle that measured nothing: no number of units passed the calibration of the rule
        measured = max([c for c in self.cycles if isinstance(c, int)] or [0])
        refused = {d.get("cycle") for d in self.k.kind("decision") if d["payload"].get("action") == "no_decisive_test"}
        rep.check("report: cycles = %s" % p.get("cycles"),
                  p.get("cycles") == measured or p.get("cycles") == measured + 1 and measured + 1 in refused,
                  "result cycles %s, cycles without a decisive test %s" % (sorted(self.cycles), sorted(refused, key=str)))
        rep.check("report: program and goal", p.get("program") == self.program().get("id") and p.get("goal") == self.program().get("goal"))
        briers: List[float] = []
        excluded = 0
        for f in self.findings:
            fp = f["obj"]["payload"]
            if f.get("brier_excluded"):
                excluded += 1
                continue
            if f.get("brier_recomputed") is not None:
                briers.append(f["brier_recomputed"])
            elif isinstance(fp.get("brier"), (int, float)) and not isinstance(fp.get("brier"), bool):
                briers.append(float(fp["brier"]))
        if "brier_mean" in p:
            if briers:
                mean = sum(briers) / len(briers)
                detail = ("mean of %d scored finding Brier scores %.4f (%d unscored excluded)" % (len(briers), mean, excluded)
                          if excluded else "mean of %d finding Brier scores %.4f" % (len(briers), mean))
                rep.check("report: brier_mean = %s" % p["brier_mean"], agrees(mean, p["brier_mean"], 4), detail)
            else:
                detail = ("all %d finding Brier scores unscored (expected None)" % excluded
                          if excluded else "no scored finding Brier scores (expected None)")
                rep.check("report: brier_mean = %s" % p["brier_mean"], p["brier_mean"] is None, detail)
        fobj = {f["obj"]["id"]: f["obj"]["payload"] for f in self.findings}
        for item in p.get("findings") or []:
            f = fobj.get(item.get("id"))
            ok = f is not None and all(item.get(k) == f.get(k) for k in ("arm", "state", "verdict", "level", "diff", "ci"))
            rep.check("report.findings %s = the finding object" % item.get("id"), ok)
        rep.check("report.findings lists every finding", sorted(x.get("id") for x in p.get("findings") or []) == sorted(fobj))
        order = [o["id"] for o in self.k.objects]
        first = self.replaced_report(obj)
        later = [d["id"] for d in self.k.kind("decision") if order.index(d["id"]) > order.index(first["id"])]
        rep.check("report.decisions = every decision made before the report", sorted(p.get("decisions") or []) ==
                  sorted(d["id"] for d in self.k.kind("decision") if d["id"] not in later), "decisions after the report: %s" % later)
        for arm, body in (p.get("arms") or {}).items():
            entries = [f for f in self.findings if f["obj"]["payload"].get("arm") == arm]
            fs = [f["obj"] for f in entries]
            last = fs[-1]["payload"] if fs else {}
            # lab _rules: a descriptive finding of an instrument check (level "opisowy" on an instrument-check protocol)
            # leaves the arm's status as it was
            descriptive = bool(entries and entries[-1].get("descriptive"))
            mp = bool(last.get("measurement_problem")) and last.get("verdict") != "invalid" and not descriptive
            rep.check("report.arms[%s].findings are findings of the arm" % arm, set(body.get("findings") or []) <= {f["id"] for f in fs})
            if mp or body.get("status") == "measurement_problem":
                rep.check("report.arms[%s].status = %s" % (arm, body.get("status")), (body.get("status") == "measurement_problem") == mp,
                          "lab rule: measurement_problem iff the arm's last finding has measurement problems and is neither invalid nor descriptive (%s)" % mp)
            else:
                rep.nv("report.arms[%s].status = %s" % (arm, body.get("status")), "without a measurement problem the status follows decision rules "
                       "over the program history (replication, retries, disputes, vetoes)")
        mps = {a: v for a, v in (p.get("measurement_problems") or {}).items()}
        want = {a: (fs[-1]["payload"].get("measurement_problem")) for a in (p.get("arms") or {})
                for fs in [[f["obj"] for f in self.findings if f["obj"]["payload"].get("arm") == a]] if fs
                and (p.get("arms") or {})[a].get("status") == "measurement_problem"}
        if "measurement_problems" in p:
            rep.check("report.measurement_problems = the problems of the arms with that status", mps == want, "declared %d arm(s), expected %d" % (len(mps), len(want)))
        self.report_instrument_check(p)
        for key in ("role_calls", "model_calls", "provenance", "role_notes", "role_blocks", "ideation", "new_variants"):
            if key in p:
                value = p[key]
                shown = value if isinstance(value, (int, float, str)) or value is None else (
                    "%d item(s), sha256 %s" % (len(value), hashlib.sha256(json.dumps(value, sort_keys=True, ensure_ascii=False).encode("utf-8")).hexdigest()[:12]))
                rep.nv("report: %s = %s" % (key, shown), "model-role activity and lab code provenance are not part of the published tables")

    def replaced_report(self, obj: Dict[str, Any]) -> Dict[str, Any]:
        """The program's own report. An audit of the finished result files a replacement report (result_audit._record) that may
        only add caveats; every number, verdict and status must be the one of the report it replaces."""
        rep = self.rep
        own = {"caveats", "superseded_by_audit"}

        def key(c: Dict[str, Any]) -> Tuple[Any, Any, Any]:
            return c.get("cycle"), c.get("decision"), c.get("text")

        while "superseded_by_audit" in obj["payload"]:
            p, old = obj["payload"], self.k.parent(obj, "report")
            audit = self.k.by_id.get(p["superseded_by_audit"] or "")
            rep.check("%s: replaces a report because of %s, an audit of the result" % (obj["id"], p["superseded_by_audit"]),
                      old is not None and audit is not None and audit["kind"] == "audit" and audit["payload"].get("by") == RESULT_AUDIT_BY)
            if old is None:
                break
            q = old["payload"]
            changed = sorted(k for k in (set(p) | set(q)) - own if k not in p or k not in q or p[k] != q[k])
            rep.check("%s: only the caveats differ from %s" % (obj["id"], old["id"]), not changed, "changed: %s" % changed[:5] if changed else "")
            kept = [key(c) for c in p.get("caveats") or []]
            lost = [c for c in q.get("caveats") or [] if key(c) not in kept]
            rep.check("%s: keeps every caveat of %s" % (obj["id"], old["id"]), not lost, "lost: %r" % short(str(lost[0].get("text"))) if lost else "")
            obj = old
        return obj

    def result_audits(self) -> None:
        """Audits of a finished result by another model (result_audit.py): the parts that per_unit.csv decides (the splits and
        the causes of the failures must add up to the table), and that its objections reached the report. Its reasons stay a
        model's opinion."""
        rep = self.rep
        report = self.k.one("report")
        for a in self.k.kind("audit"):
            p = a["payload"]
            if p.get("by") != RESULT_AUDIT_BY:
                continue
            tag = "cycle %s %s (audit of the result)" % (a.get("cycle"), a["id"])
            res = self.k.parent(a, "result")
            if not rep.check("%s: audits a result of the package" % tag,
                             res is not None and p.get("result") == res["id"] and res.get("cycle") == a.get("cycle"), "result %s" % p.get("result")):
                continue
            r = p.get("refutation") if isinstance(p.get("refutation"), dict) else {}
            problems = [q for q in r.get("problems") or [] if isinstance(q, dict)]
            critical = sum(1 for q in problems if q.get("severity") == "critical")
            invalid = r.get("verdict") == "invalid"
            rep.check("%s: verdict %s, %s" % (tag, p.get("verdict"), r.get("verdict")),
                      r.get("verdict") in ("valid", "valid_with_caveats", "invalid") and (critical > 0) == invalid
                      and p.get("verdict") == ("dispute" if invalid else "confirm") and bool(p.get("claims")) == invalid,
                      "lab rule: invalid = dispute = at least one critical objection (%d)" % critical)
            rows = {k: v for k, v in self.table.rows.items() if k[0] == a.get("cycle")}
            solved: Dict[str, int] = {}
            failed: Dict[str, int] = {}
            for k, v in rows.items():
                solved[k[2]] = solved.get(k[2], 0) + v[OUTCOME]
                failed[k[2]] = failed.get(k[2], 0) + 1 - v[OUTCOME]
            splits: Dict[str, Dict[str, int]] = {}
            for g in r.get("where") or []:
                s = splits.setdefault(str(g.get("split")), {"tasks": 0})
                s["tasks"] += g.get("n") or 0
                for arm, n in (g.get("solved") or {}).items():
                    s[arm] = s.get(arm, 0) + n
            want = {"tasks": len({k[1] for k in rows}), **solved}
            for name, s in sorted(splits.items()):
                rep.check("%s: the groups of split %r add up to the table" % (tag, short(name)), s == want, "groups %s, table %s" % (s, want))
            for x in r.get("losses") or []:
                n = sum(c.get("count") or 0 for c in x.get("causes") or [])
                rep.check("%s: the causes cover %s unsolved episodes of %s" % (tag, n, x.get("arm")), n == failed.get(x.get("arm")),
                          "per_unit.csv %s" % failed.get(x.get("arm")))
            if report is None:
                continue
            mine = {c.get("text"): c for c in report["payload"].get("caveats") or [] if c.get("decision") == a["id"]}
            texts = ["audyt wyniku (%s): %s" % (q.get("severity"), str(q.get("text") or "")[:500]) for q in problems if q.get("severity") != "minor"]
            lost = [x for x in texts[:RESULT_AUDIT_CAVEATS_MAX] if x not in mine]
            rep.check("%s: its objections are caveats of the last report, in English" % tag,
                      bool(mine) and not lost and all(str(c.get("text_en") or "").startswith("Independent audit") for c in mine.values()),
                      "missing %r" % short(lost[0]) if lost else "%d caveat(s) of this audit" % len(mine))

    def report_instrument_check(self, p: Dict[str, Any]) -> None:
        """program state instrument_check (copied into the report): one entry per instrument-check result, its audit
        verdict, status and decision derived from the package as the lab derives them (program._instrument_check_audit,
        _apply_veto): a binding decision is the recomputed one; a voided one has none and keeps it as decision_raw."""
        rep = self.rep
        entries = p.get(INSTRUMENT_CHECK)
        expected = {rec["result"]["id"]: rec for rec in self.cycles.values() if rec.get("ic") is not None}
        if entries is None and not expected:
            return
        entries = entries if isinstance(entries, list) else []
        ids = [e.get("result") for e in entries if isinstance(e, dict)]
        rep.check("report.instrument_check: one entry per instrument-check result", sorted(ids) == sorted(expected) and len(ids) == len(entries),
                  "entries %s, results %s" % (ids, sorted(expected)))
        vetoed = [self.k.by_id.get(v) for v in p.get("vetoed_decisions") or []]
        vetoed = [d for d in vetoed if d is not None and d["kind"] == "decision" and d["payload"].get("action") == "rules"]
        for e in entries:
            if not isinstance(e, dict) or e.get("result") not in expected:
                continue
            rec = expected[e["result"]]
            ic, cyc = rec["ic"], rec["result"].get("cycle")
            audits = [a for a in self.k.kind("audit") if a.get("cycle") == cyc]
            codes = [a for a in audits if str(a["payload"].get("by", "")).startswith("code") and (a["payload"].get("checks") or {}).get("measurement_sensitivity")]
            roles = [a["payload"] for a in audits if is_role_audit(a)]
            code_valid = bool(codes) and codes[-1]["payload"].get("verdict") == "valid"      # the cycle's latest code audit
            disputed = bool(roles) and roles[-1].get("verdict") == "dispute" and bool(roles[-1].get("claims"))
            # _instrument_check_audit: invalid (code audit, or the lab's own recomputation differed), else disputed, else
            # valid; a verdict other than valid voids a decision; an owner veto of the cycle's rules decision voids it too
            audit = "invalid" if not code_valid or e.get("recompute_mismatch") else "disputed" if disputed else "valid"
            veto = any(d.get("cycle") == cyc or e["result"] in (d["payload"].get("basis") or []) for d in vetoed)
            voided = veto or (audit != "valid" and ic["decision"] is not None)
            want = {"cycle": cyc, "audit": audit, "status": "vetoed" if veto else audit if voided else ic["status"],
                    "decision": None if voided else ic["decision"], "decision_text": "" if voided else ic["decision_text"],
                    "decision_raw": ic["decision"] if voided else None}
            bad = ["%s %r (expected %r)" % (k, e.get(k), v) for k, v in want.items() if e.get(k) != v]
            rep.check("report.instrument_check[cycle %s]: status %r, decision %r, audit %r = the lab's rule" % (e.get("cycle"), e.get("status"), e.get("decision"), e.get("audit")),
                      not bad, "; ".join(bad) if bad else "recomputed decision %r, code audit valid %s, Auditor dispute %s, owner veto %s"
                      % (ic["decision"], code_valid, disputed, veto))

    def noise_checks(self) -> None:
        rep = self.rep
        for audit in self.k.kind("audit"):
            checks = audit["payload"].get("checks") or {}
            cycle = audit.get("cycle")
            rec = self.cycles.get(cycle)
            if rec is None:
                continue
            tag = "cycle %s %s" % (cycle, audit["id"])
            nv = checks.get("noise_vs_calibration")
            proto = self.protocol_of(self.run_of(audit))
            if nv:
                # experiment.audit: per primary arm, the Wald lower bound of its stored (6-place) discordance at z = 1 - 0.025/k
                # with k = number of primary arms and n = protocol n_units; the largest bound is published
                prim = {name: c for (g, name), c in rec["contrasts"].items() if g == "primary"}
                k_arms = max(len(prim), 1)
                z_noise = NormalDist().inv_cdf(1 - 0.025 / k_arms)
                n_obs = max(int(proto.get("n_units") or len(rec["units"])), 1)
                bounds = {}
                for name, c in prim.items():
                    o = round(c["discordance"], 6)
                    bounds[name] = o - z_noise * (max(o * (1 - o), 0.0) / n_obs) ** 0.5
                worst = max(c["discordance"] for c in prim.values())
                lower = max(bounds.values())
                rep.check("%s: noise_vs_calibration.observed_max = %s" % (tag, nv.get("observed_max")), agrees(worst, nv.get("observed_max"), 6),
                          "largest primary discordance %.6f" % worst)
                rep.check("%s: noise_vs_calibration.observed_lower_bound = %s" % (tag, nv.get("observed_lower_bound")), agrees(lower, nv.get("observed_lower_bound"), 6),
                          "largest Wald lower bound of the stored discordances at z %.4f (k = %d), n %d: %.7f" % (z_noise, k_arms, n_obs, lower))
                rep.check("%s: noise_vs_calibration.assumed = %s (protocol discordance_assumed)" % (tag, nv.get("assumed")), nv.get("assumed") == proto.get("discordance_assumed"))
                above = sorted(a for a, b in bounds.items() if b > float(proto.get("discordance_assumed") or 0))
                rep.check("%s: noise_vs_calibration.significant_arms = %s" % (tag, sorted(nv.get("significant_arms") or {})),
                          sorted(nv.get("significant_arms") or {}) == above, "arms whose lower bound exceeds the assumed noise: %s" % above)
                if not above:
                    rep.check("%s: noise_vs_calibration.ok = %s" % (tag, nv.get("ok")), nv.get("ok") is True, "no lower bound above the assumed noise, so the rule cannot fire")
                else:
                    rep.nv("%s: noise_vs_calibration.ok" % tag, "the rule also needs the power at the observed noise, a simulation not in the package")
            comp = checks.get("completeness")
            if comp:
                run = self.run_of(audit)
                want = len(rec["units"]) * len((run or {}).get("payload", {}).get("arms") or []) * len((run or {}).get("payload", {}).get("seeds") or [])
                rows = sum(1 for k in self.table.rows if k[0] == cycle and k[1] in set(rec["units"]))
                rep.check("%s: completeness records %s of expected %s" % (tag, comp.get("records"), comp.get("expected")),
                          comp.get("records") == rows and comp.get("expected") == want, "per_unit.csv: %d rows, grid %d" % (rows, want))
            why = {"leakage": "needs the private family file and the memory sources of each episode",
                   "fresh_units": "needs the laboratory's ledger of used units", "raw_integrity": "hashes the private raw log",
                   "rule_null_calibration": "a simulation whose specification is not in the package",
                   "recompute": "the lab's own recomputation from the raw log; this script's recomputation from per_unit.csv is the public counterpart"}
            for name in sorted(set(checks) - {"noise_vs_calibration", "completeness", "measurement_sensitivity"}):
                c = checks[name] if isinstance(checks[name], dict) else {}
                rep.nv("%s: checks.%s (ok = %s%s)" % (tag, name, c.get("ok"), ", severity %s" % c["severity"] if "severity" in c else ""),
                       why.get(name, "a check this script does not mirror"))
            if audit["payload"].get("by") == "code" and checks:
                # experiment.audit: blocking = checks not ok whose severity is not warning/info; verdict invalid iff any is blocking
                blocking = [n for n, c in checks.items() if isinstance(c, dict) and not c.get("ok") and c.get("severity") not in ("warning", "info")]
                warnings = [n for n, c in checks.items() if isinstance(c, dict) and not c.get("ok") and c.get("severity") == "warning"]
                pa = audit["payload"]
                rep.check("%s: verdict %s, blocking %s, warnings %s follow the checks' ok and severity" % (tag, pa.get("verdict"), pa.get("blocking"), pa.get("warnings")),
                          pa.get("verdict") == ("invalid" if blocking else "valid") and sorted(pa.get("blocking") or []) == sorted(blocking)
                          and sorted(pa.get("warnings") or []) == sorted(warnings), "recomputed blocking %s, warnings %s" % (blocking, warnings))
        for cal in self.k.kind("calibration"):
            cp = cal["payload"]
            rep.nv("%s (ok %s, power_at_sesoi %s, alpha_at_null %s, false_close_at_sesoi %s, close_power_at_zero %s)" % (
                cal["id"], cp.get("ok"), cp.get("power_at_sesoi"), cp.get("alpha_at_null"), cp.get("false_close_at_sesoi"), cp.get("close_power_at_zero")),
                "Monte Carlo calibration of the design before the run; its simulation specification is private")
        for d in self.k.kind("decision"):
            if d["payload"].get("action") != "interim_look":
                continue
            stop_run = next((r for r in self.k.kind("run") if (r["payload"].get("sequential") or {}).get("decision") == d["id"]), None)
            rec = self.cycles.get(d.get("cycle"))
            if stop_run is not None and rec is not None:
                states = {name: interval_state(c["ci"][0], c["ci"][1], rec["sesoi"], c["sure"]) for (g, name), c in rec["contrasts"].items() if g == "primary"}
                rep.check("%s: states of the stop look = recomputed primary states" % d["id"], d["payload"].get("states") == states, "recomputed %s" % states)
                rep.check("%s: stop = every primary contrast decided" % d["id"], d["payload"].get("stop") is True and "inconclusive" not in states.values())
            else:
                rep.nv("%s: interim look %s (n %s, z %s, states %s, stop %s)" % (d["id"], d["payload"].get("look"), d["payload"].get("n"), d["payload"].get("z"),
                                                                            d["payload"].get("states"), d["payload"].get("stop")),
                       "a look that did not stop: it used the first n complete units in the order of the lab's unit list, which the package does not publish")

    # ---------------------------------------------------------------- README, line by line
    def cells_ok(self, cells: List[str], header: List[str], i: int) -> bool:
        """A table row must have exactly the header's cells: an extra or a missing cell is not passed silently."""
        ok = len(cells) == len(header)
        if not ok:
            self.rep.check("README table row %r has the %d cells of its header" % (short(self.readme_lines[i], 60), len(header)), False,
                           "%d cells" % len(cells))
        return ok

    def use(self, i: int) -> None:
        self.used.add(i)

    def find_line(self, text: str, start: int = 0, end: Optional[int] = None) -> Optional[int]:
        lines = self.readme_lines
        for i in range(start, len(lines) if end is None else end):
            if lines[i] == text:
                return i
        return None

    def expect_line(self, field: str, text: str, start: int = 0, end: Optional[int] = None) -> Optional[int]:
        i = self.find_line(text, start, end)
        self.rep.check(field, i is not None, "expected line %r" % short(text, 100) if i is None else "")
        if i is not None:
            self.use(i)
        return i

    def readme(self) -> None:
        rep, lines = self.rep, self.readme_lines
        (h0, h1), sections = split_sections(lines)
        prog = self.program()
        report = (self.k.one("report") or {}).get("payload") or {}
        # head
        m = re.match(r"\*\*Status:\*\* (\S+)( \u2014 .*)?$", lines[0]) if lines else None
        if not m:
            rep.check("README: first line '**Status:** ...'", False, "found %r" % (lines[0] if lines else ""))
        else:
            self.use(0)
            finished = any(d["payload"].get("action") == "stop_program" for d in self.k.kind("decision"))
            if finished:
                rep.check("README: status %s (the program has a stop_program decision)" % m.group(1), m.group(1) == "completed")
            else:
                rep.nv("README: status %s" % m.group(1), "without a stop_program decision the export status is the lab's choice")
            if m.group(2):
                rep.nv("README: status note %r" % short(m.group(2)), "free text of the envelope")
        self.expect_line("README: title '# Lab program %s'" % prog.get("id"), "# Lab program %s" % prog.get("id"), h0, h1)
        for i in range(h0, h1):
            if lines[i].startswith("> "):
                self.use(i)
                rep.nv("README: note %r" % short(lines[i][2:]), "a note of the envelope, free text")
        self.expect_line("README: question = program goal", "**Question (owner):** %s" % prog.get("goal"), h0, h1)
        dom = "Domain: `%s`" % prog.get("domain") + (" \u2014 synthetic world with a known truth (a lab test, not a scientific result)"
                                                     if str(prog.get("domain", "")).startswith("synthetic") else "")
        self.expect_line("README: domain line", dom, h0, h1)
        self.expect_line("README: cycles, role calls, units = report %s / %s / %s" % (report.get("cycles"), report.get("role_calls"), report.get("units_used")),
                         "Cycles: %s; role calls: %s; units: %s." % (report.get("cycles"), report.get("role_calls"), report.get("units_used")), h0, h1)
        prior = report.get("prior_analyses_of_dataset") or []
        if prior:
            self.expect_line("README: earlier analyses = %d" % len(prior), "Earlier analyses of this data set in the lab: %d \u2014 multiplicity at the "
                             "data-set level." % len(prior), h0, h1)
        handled: Set[str] = set()
        for res in self.k.kind("result"):
            if not res["payload"].get("success_rate"):
                continue
            title = next((s for s in sections if s.startswith("Results (cycle %s," % res.get("cycle"))), None)
            if not rep.check("README: section 'Results (cycle %s, ...)' present" % res.get("cycle"), title is not None):
                continue
            handled.add(title)
            self.readme_results(res, title, sections[title])
        for e in report.get(INSTRUMENT_CHECK) or []:
            res = self.k.by_id.get(e.get("result")) if isinstance(e, dict) else None
            ic = (res or {}).get("payload", {}).get(INSTRUMENT_CHECK)
            if not isinstance(ic, dict):
                continue                     # the report check above fails such an entry
            want = instrument_check_readme(e.get("cycle"), ic, e)
            title = want[0][3:]
            if title not in sections:
                rep.note("README: no section '%s' (exported before 2026-12-02); the instrument check is still recomputed in "
                         "knowledge.jsonl" % title)
                continue
            handled.add(title)
            hi, start, end = sections[title]
            got = lines[hi:end]
            while got and not got[-1].strip():
                got = got[:-1]
            body = want[:]
            while body and not body[-1].strip():
                body = body[:-1]
            diff = next((i for i, (a, b) in enumerate(zip(body, got)) if a != b), None if len(body) == len(got) else min(len(body), len(got)))
            if rep.check("README section '%s' = result.instrument_check and the report entry (%d lines)" % (title, len(body)), diff is None,
                         "" if diff is None else "line %d: expected %r, found %r" % (diff + 1, short(body[diff], 90) if diff < len(body) else "",
                                                                                     short(got[diff], 90) if diff < len(got) else "")):
                for i in range(hi, hi + len(got)):
                    self.use(i)
        title = next((s for s in sections if s == "Findings (negative ones included)"), None)
        if rep.check("README: section 'Findings (negative ones included)' present", title is not None):
            handled.add(title)
            self.readme_findings(sections[title])
        audits = [a for a in self.k.kind("audit") if (a["payload"].get("checks") or {}).get("measurement_sensitivity")]
        pbal = ((audits[-1]["payload"]["checks"]["measurement_sensitivity"].get("process_balance") or {}) if audits else {})
        probs = sorted({x for f in self.k.kind("finding") for x in (f["payload"].get("measurement_problem") or [])})
        caveats = list(report.get("caveats") or [])
        rule_notes = self.rule_notes(pbal)
        if "Caveats" in sections:
            handled.add("Caveats")
            self.readme_caveats(sections["Caveats"], caveats, probs, rule_notes)
        else:
            rep.check("README: section 'Caveats' present when there are caveats, measurement problems or rule notes",
                      not (caveats or probs or rule_notes), "%d caveat(s), %d problem(s), %d rule note(s)" % (len(caveats), len(probs), len(rule_notes)))
        per_ep_title = "Per-episode metrics (mean by arm)"
        has_per_ep = per_ep_title in sections
        if audits:
            title = "Measurement checks (per step, by arm)"
            rates = pbal.get("rates") or {}
            per_step = sorted({k for v in rates.values() for k in v if self.is_per_step_counter(k, pbal)})
            if (rates and (per_step or not has_per_ep)) or title in sections:
                if rep.check("README: section '%s' present" % title, title in sections):
                    handled.add(title)
                    self.readme_measurement(sections[title], audits[-1], pbal, has_per_episode=has_per_ep)
            else:
                self.expect_line("README: code audit verdict line", "Code audit verdict: **%s** (completeness, recomputation, leakage, raw-data integrity)."
                                 % audits[-1]["payload"].get("verdict"))
        if has_per_ep:
            handled.add(per_ep_title)
            self.readme_per_episode(sections[per_ep_title], audits[-1] if audits else None, pbal)
        vetoed = list(report.get("vetoed_decisions") or [])
        if vetoed:
            self.expect_line("README: vetoed decisions line", "> **The owner VETOED %d decision(s)** \u2014 their conclusions are not applied: %s"
                             % (len(vetoed), ", ".join("`%s`" % v for v in sorted(vetoed))))
        if rep.check("README: section 'Decisions' present", "Decisions" in sections):
            handled.add("Decisions")
            self.readme_decisions(sections["Decisions"], set(vetoed))
        if report.get("arms") or "Status of each direction" in sections:
            if rep.check("README: section 'Status of each direction' present", "Status of each direction" in sections):
                handled.add("Status of each direction")
                self.readme_status(sections["Status of each direction"], report)
        if report.get("scope") or "Scope of the conclusions" in sections:
            if rep.check("README: section 'Scope of the conclusions' present", "Scope of the conclusions" in sections):
                handled.add("Scope of the conclusions")
                self.readme_scope(sections["Scope of the conclusions"], report)
        for title, (hi, _, _) in sections.items():
            if title not in handled:
                self.use(hi)
                rep.nv("README section '%s'" % title, "a section the lab's exporter does not write")
            else:
                self.use(hi)
        # the closing lines, wherever they are
        notes = report.get("role_notes") or []
        if notes:
            self.expect_line("README: %d reviewer and auditor notes = report.role_notes" % len(notes),
                             "Reviewer and auditor notes that did not change the protocol: %d (in `knowledge.jsonl`, kind `discussion`)." % len(notes))
        # the exporter's sentence before and after 2026-11-19 (the protocol's counters; "an empty cell = not reported")
        per_units = ("Per-task records (one row per task \u00d7 arm \u00d7 seed: solved, steps, empty and untagged answers, memory tokens): "
                     "`per_unit.csv`. The raw episode logs stay private.",
                     "Per-task records (one row per task \u00d7 arm \u00d7 seed: solved, steps, empty and untagged answers, memory tokens, "
                     "the counters required by the protocol; an empty cell = not reported, not zero): `per_unit.csv`. The raw episode "
                     "logs stay private.")
        i = next((j for j in (self.find_line(x) for x in per_units) if j is not None), None)
        if i is None:
            rep.nv("README: the per_unit.csv sentence", "the README does not name per_unit.csv (the package predates that sentence)")
        else:
            self.use(i)
            rep.check("README: the per_unit.csv sentence", True)
        self.expect_line("README: closing line on who computed the numbers",
                         "All numbers were computed by the lab's code from the raw data; model roles only proposed and criticised.")
        self.expect_line("README: provenance line", "Provenance: `knowledge.jsonl` + `PROVENANCE.json`; check with `python verify_provenance.py knowledge.jsonl`.")
        for i, line in enumerate(lines):
            if i not in self.used and line.strip():
                rep.nv("README text %r" % short(line, 70), "free text no rule here checks")

    def readme_results(self, res: Dict[str, Any], title: str, rng: Tuple[int, int, int]) -> None:
        rep = self.rep
        cycle = res.get("cycle")
        rec = self.cycles.get(cycle)
        p = res["payload"]
        tag = "README Results cycle %s" % cycle
        m = re.fullmatch(r"Results \(cycle (\S+), n = (\d+) units, (\d+) arms\)", title)
        rep.check("%s: heading n = %s units, %s arms" % (tag, m.group(2) if m else "?", m.group(3) if m else "?"),
                  bool(m) and rec is not None and int(m.group(2)) == len(rec["units"]) and int(m.group(3)) == len(p.get("success_rate") or {}),
                  "recomputed %s units, %d arms" % (len(rec["units"]) if rec else "?", len(p.get("success_rate") or {})))
        if rec is None:
            return
        tables = md_tables(self.readme_lines, rng[1], rng[2])
        arm_table = next((tb for tb in tables if tb[0][1][:2] == ["arm", "solved"]), None)
        comp_table = next((tb for tb in tables if tb[0][1][:1] == ["comparison"]), None)
        if rep.check("%s: solved table present" % tag, arm_table is not None):
            seen = []
            for i, cells in arm_table:
                self.use(i)
                if is_separator(cells) or cells[:2] == ["arm", "solved"]:
                    continue
                arm = cells[0]
                seen.append(arm)
                rate = rec["rates"].get(arm)
                rep.check("%s: solved[%s] = %s" % (tag, arm, cells[1] if len(cells) > 1 else None), rate is not None and len(cells) == 2 and agrees(r6(rate), cells[1]),
                          "recomputed %s" % ("%.4f" % rate if rate is not None else "no such arm"))
            # export.render_readme_en renders the objects as the lab stores them (canonical JSON, keys sorted)
            rep.check("%s: solved table lists the arms of the result in order" % tag, seen == list(p.get("success_rate") or {}), "README %s" % seen)
        if rep.check("%s: comparison table present" % tag, comp_table is not None):
            header = [h.lower() for h in comp_table[0][1]]
            # export.interval_head: packages since 2026-12 name the level of the cutoff really used; older ones say "95% interval"
            col = next((h for h in header if h == "95% interval" or INTERVAL_HEAD.fullmatch(h)), "95% interval")
            if col != "95% interval":
                z, level = float(p.get("z") or 0), "%.1f" % (100 * (2 * NormalDist().cdf(float(p.get("z") or 0)) - 1))
                rep.check("%s: interval column %r" % (tag, col), col == "%s%% interval (z = %.3f)" % (level, z),
                          "z = %s of the result is a %s%% interval for one comparison" % (p.get("z"), level))
                k = int(p.get("family_size") or len(p.get("primary") or {}))
                self.expect_line("%s: the sentence on the interval level" % tag,
                                 "Each interval is the difference \u00b1 %.3f standard errors, which is %s%% for one comparison. The cutoff is wider "
                                 "than 1.96 so that the program's %d primary comparison%s together%s keep a 5%% error rate; secondary comparisons "
                                 "use the same cutoff but are not part of that family."
                                 % (z, level, k, "" if k == 1 else "s", " and every planned look at the data" if p.get("z_sequential") else ""),
                                 rng[1], rng[2])
            listed = []
            for i, cells in comp_table:
                self.use(i)
                if is_separator(cells) or cells[0] == "comparison":
                    continue
                self.cells_ok(cells, header, i)
                c = dict(zip(header, cells))
                label = c.get("comparison", "")
                mp = re.fullmatch(r"(\S+) \u2212 placebo \(primary\)", label)
                key = ("primary", mp.group(1)) if mp else ("secondary", label)
                listed.append(key)
                cc = rec["contrasts"].get(key)
                field = "%s: %s" % (tag, label)
                if not rep.check("%s is a contrast of the result" % field, cc is not None):
                    continue
                rep.check("%s difference %s" % (field, c.get("difference")), agrees(r6(cc["diff"]), c.get("difference", "")), "recomputed %.4f" % cc["diff"])
                mi = INTERVAL.fullmatch(c.get(col, ""))
                rep.check("%s interval %s" % (field, c.get(col)), bool(mi) and agrees(r6(cc["ci"][0]), mi.group(1)) and agrees(r6(cc["ci"][1]), mi.group(2)),
                          "recomputed [%.4f, %.4f]" % cc["ci"])
                mg = re.fullmatch(r"(\d+) / (\d+)", c.get("gains / losses", ""))
                rep.check("%s gains / losses %s" % (field, c.get("gains / losses")), bool(mg) and (int(mg.group(1)), int(mg.group(2))) == (cc["gains"], cc["losses"]),
                          "recomputed %d / %d" % (cc["gains"], cc["losses"]))
                self.check_state("%s state" % field, cc["ci"], rec["sesoi"], c.get("state"), cc["sure"])
            # export.render_readme_en: primary, then secondary contrasts, in the key order of the stored result object
            want = [("primary", a) for a in (p.get("primary") or {})] + [("secondary", x) for x in (p.get("secondary") or {})]
            rep.check("%s: comparison table lists every contrast of the result in order" % tag, listed == want, "README %s" % [x[1] for x in listed])

    def readme_findings(self, rng: Tuple[int, int, int]) -> None:
        rep = self.rep
        tables = md_tables(self.readme_lines, rng[1], rng[2])
        if not rep.check("README Findings: table present", bool(tables)):
            return
        table = tables[0]
        header = [h.lower() for h in table[0][1]]
        rows = []
        for i, cells in table:
            self.use(i)
            if is_separator(cells) or cells[0] == "arm":
                continue
            self.cells_ok(cells, header, i)
            rows.append(dict(zip(header, cells)))
        rep.check("README Findings: one row per finding object, in order", [r.get("id", "").strip("`") for r in rows] == [f["obj"]["id"] for f in self.findings],
                  "README %d rows, knowledge.jsonl %d findings" % (len(rows), len(self.findings)))
        for row, f in zip(rows, self.findings):
            p = f["obj"]["payload"]
            tag = "README Findings %s" % f["obj"]["id"]
            # export.render_readme_en labels findings H1, H2, ... by their running index, not by the hypothesis id
            rep.check("%s: hypothesis %s" % (tag, row.get("hypothesis")), row.get("hypothesis") == "H%d (predicted %s)" % (f["index"], p.get("predicted")),
                      "exporter label: H%d (predicted %s)" % (f["index"], p.get("predicted")))
            rep.check("%s: arm %s, cycle %s" % (tag, row.get("arm"), row.get("cycle")), row.get("arm") == p.get("arm") and row.get("cycle") == str(f["obj"].get("cycle")))
            rep.check("%s: state %s, verdict %s" % (tag, row.get("state"), row.get("verdict")), (row.get("state"), row.get("verdict")) == (p.get("state"), p.get("verdict")),
                      "finding: %s, %s" % (p.get("state"), p.get("verdict")))
            rep.check("%s: level %s" % (tag, row.get("level")), row.get("level") == LEVEL_EN.get(p.get("level"), p.get("level")), "knowledge.jsonl %s" % p.get("level"))
            rep.check("%s: difference %s" % (tag, row.get("difference")), agrees(r6(f["c"]["diff"]), row.get("difference", "")), "recomputed %.4f" % f["c"]["diff"])
            mi = INTERVAL.fullmatch(row.get("interval", ""))
            rep.check("%s: interval %s" % (tag, row.get("interval")), bool(mi) and agrees(r6(f["c"]["ci"][0]), mi.group(1)) and agrees(r6(f["c"]["ci"][1]), mi.group(2)),
                      "recomputed [%.4f, %.4f]" % f["c"]["ci"])

    @staticmethod
    def rule_notes(pb: Dict[str, Any]) -> List[str]:
        """export.process_rule_notes."""
        out = []
        if pb.get("format_rule") == "imbalance_only":
            out.append("Format criteria used the pre-registered rule `imbalance_only`: a counter fails only if the arm \u2212 placebo difference "
                       "exceeds its tolerance AND the 95% interval excludes 0. Under this rule an `unresolved` state means placebo neutrality "
                       "was not shown, only not refuted.")
            for arm, ks in sorted((pb.get("per_arm") or {}).items()):
                for k, v in sorted(ks.items()):
                    if v.get("preregistered") and v.get("state") == "unresolved" and v.get("ci"):
                        out.append("%s: `%s` unresolved \u2014 arm \u2212 placebo %+.3f [%+.3f, %+.3f], tolerance \u00b1%s: placebo neutrality not shown for this "
                                   "counter." % (arm, k, v["diff"], v["ci"][0], v["ci"][1], v["tolerance"]))
        if pb.get("behaviour_counters"):
            out.append("Counters pre-registered as behaviour, not as format failures (their imbalance does not flag a measurement problem): "
                       + ", ".join("`%s`" % x for x in pb["behaviour_counters"]) + "; see the process criteria table below.")
        return out

    def caveat_text(self, c: Dict[str, Any]) -> str:
        """export._caveat_en_safe."""
        if c.get("text_en"):
            return c["text_en"]
        d = self.k.by_id.get(c.get("decision") or "")
        act = ((d or {}).get("payload") or {}).get("action")
        return CAVEAT_EN.get(act) or ((d or {}).get("payload") or {}).get("text_en") \
            or review_coverage_en(c.get("text")) or c.get("text") or ""

    def readme_caveats(self, rng: Tuple[int, int, int], caveats: List[Dict[str, Any]], probs: List[str], rule_notes: List[str]) -> None:
        rep, lines = self.rep, self.readme_lines
        start, end = rng[1], rng[2]
        sub = next((i for i in range(start, end) if lines[i].startswith("### ")), end)
        for c in caveats:
            text = self.caveat_text(c)
            i = self.expect_line("README Caveats: %r (report caveat)" % short(text), "- " + text, start, sub)
            by = (self.k.by_id.get(c.get("decision") or "") or {}).get("payload", {}).get("by")
            if i is not None and by == RESULT_AUDIT_BY:
                if re.search(r"\d", text):
                    rep.nv("README Caveats: figures of '%s'" % short(text).replace("'", "\u2019"),
                           "an audit of the result by another model; its figures come from the private raw records")
            elif i is not None and re.search(r"first chunk|early check", text, flags=re.I):
                rep.nv("README Caveats: figures of %r" % short(text), "a check on the first chunk of the run; per_unit.csv does not record the chunks")
            elif i is not None and re.search(r"\d\.\d", text):
                self.readme_sentence_numbers("README Caveats", text)
        for x in probs:
            text = "- Measurement problem: " + problem_en(x)
            i = self.expect_line("README Caveats: measurement problem %r" % short(problem_en(x), 50), text, start, sub)
            if i is not None:
                cycle, arm = self.problem_owner(x)
                if not (self.claim("README Caveats: measurement problem", problem_en(x), cycle, arm)
                        or self.claim("README Caveats: measurement problem", x, cycle, arm)):
                    rep.nv("README Caveats: figures of %r" % short(x), "a problem without per-step figures")
        for x in rule_notes:
            self.expect_line("README Caveats: rule note %r" % short(x, 50), "- " + x, start, sub)
        decisions = self.k.kind("decision")
        for i in range(start, sub):
            line = lines[i]
            if i in self.used or not line.startswith("- "):
                continue
            text = line[2:]
            match = next((d for d in decisions if text in (CAVEAT_EN.get(d["payload"].get("action")), d["payload"].get("text_en"))), None)
            if match is not None:
                self.use(i)
                rep.check("README Caveats: %r = text of %s (%s)" % (short(text), match["id"], match["payload"].get("action")), True)
                self.readme_sentence_numbers("README Caveats", text)
        if sub < end:
            self.use(sub)
            report = (self.k.one("report") or {}).get("payload") or {}
            objections = list(report.get("instrument_objections") or [])
            bullets = [i for i in range(sub, end) if lines[i].startswith("- ")]
            rep.check("README Caveats: %d instrument objection(s) = report.instrument_objections" % len(bullets), len(bullets) == len(objections),
                      "report has %d" % len(objections))
            for i in bullets:
                self.use(i)
                if lines[i][2:] in objections:
                    rep.check("README Caveats: objection %r is in the report" % short(lines[i][2:], 40), True)
                else:
                    rep.nv("README Caveats: objection %r" % short(lines[i][2:], 40), "redacted reviewer text, not found verbatim in the report")

    def problem_owner(self, text: str) -> Tuple[Any, Optional[str]]:
        for f in self.k.kind("finding"):
            if text in (f["payload"].get("measurement_problem") or []):
                return f.get("cycle"), f["payload"].get("arm")
        return None, None

    def readme_sentence_numbers(self, where: str, text: str) -> None:
        """Figures in the V3 post-hoc annotation: 'empty retries per step: placebo a, memory b, no memory c' and the untagged criterion."""
        rep = self.rep
        cycle = self.table.cycles()[-1] if self.table.cycles() else None
        bal = self.balance_for(cycle)
        treatments = list((self.cycles.get(cycle) or {}).get("treatments") or [])
        arm = treatments[0] if len(treatments) == 1 else None
        found = False
        m = re.search(r"empty retries per step: placebo (" + NUMBER + r"), memory (" + NUMBER + r"), no memory (" + NUMBER + r")", text)
        if m and bal and arm:
            found = True
            for name, value, a in (("placebo", m.group(1), self.placebo()), ("memory", m.group(2), arm), ("no memory", m.group(3), self.baseline())):
                got = bal["rates"].get(a, {}).get("empty_retries")
                rep.check("%s: empty retries per step, %s = %s" % (where, name, value), got is not None and agrees(r4(got), value), "recomputed %s" % got)
        m = re.search(r"untagged answers per step, memory \u2212 placebo \u2264 (" + NUMBER + r")[^)]*\) (FAILED|PASSED): (" + NUMBER + r") \[(" + NUMBER + r"), ("
                      + NUMBER + r")\]", text)
        if m and bal and arm:
            found = True
            v = bal["per_arm"].get(arm, {}).get("invalid_no_action_tag")
            if v and v["state"] != "not_computable":
                rep.check("%s: untagged answers %s [%s, %s]" % (where, m.group(3), m.group(4), m.group(5)),
                          agrees(r4(v["diff"]), m.group(3)) and agrees(r4(v["ci"][0]), m.group(4)) and agrees(r4(v["ci"][1]), m.group(5)),
                          "recomputed %.4f %s (lab default bootstrap)" % (v["diff"], show(v["ci"])))
                tol = number(m.group(1))
                fails = abs(v["diff"]) > tol and not v["ci"][0] <= 0 <= v["ci"][1]
                rep.check("%s: untagged criterion %s" % (where, m.group(2)), (m.group(2) == "FAILED") == fails, "recomputed: %s" % ("fails" if fails else "passes"))
        if not found and re.search(r"\d\.\d", text):
            rep.nv("%s: figures in %r" % (where, short(text)), "figures in a sentence no rule here recomputes")

    def _audited_rows_by_arm(self, audit: Optional[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """per_unit.csv rows for the audited cycle, first protocol seed and analysed run units, grouped by arm."""
        run = self.run_of(audit) if audit is not None else (self.k.kind("run")[-1] if self.k.kind("run") else None)
        cycle = (audit.get("cycle") if audit is not None else
                 (run.get("cycle") if run is not None else (self.table.cycles()[-1] if self.table.cycles() else None)))
        proto = self.protocol_of(run)
        seed0 = (proto.get("seeds") or [0])[0]
        analysed = self.run_units(cycle) if run is not None else set()
        by_arm: Dict[str, List[Dict[str, Any]]] = {}
        for (cyc, unit, arm, seed), v in self.table.rows.items():
            if cyc == cycle and seed == seed0 and (not analysed or unit in analysed):
                by_arm.setdefault(arm, []).append(v)
        return by_arm

    def readme_measurement(self, rng: Tuple[int, int, int], audit: Dict[str, Any], pb: Dict[str, Any],
                           has_per_episode: bool = False) -> None:
        rep, lines = self.rep, self.readme_lines
        start, end = rng[1], rng[2]
        sub = next((i for i in range(start, end) if lines[i].startswith("### ")), end)
        bal = (self.process.get("_balance") or {}).get(audit["id"])
        rates = pb.get("rates") or {}
        all_keys = sorted({k for v in rates.values() for k in v})
        per_step_keys = sorted(k for k in all_keys if self.is_per_step_counter(k, pb))
        tables = md_tables(lines, start, sub)
        if rep.check("README Measurement checks: rates table present", bool(tables)):
            table = tables[0]
            header = table[0][1]
            if has_per_episode:
                keys = per_step_keys
            else:
                dropped = [k for k in all_keys if k not in per_step_keys]
                by_arm = self._audited_rows_by_arm(audit) if dropped else {}
                if header == ["arm"] + per_step_keys and all(self.is_constant_setting(k, by_arm) for k in dropped):
                    keys = per_step_keys
                else:
                    keys = all_keys
            rep.check("README Measurement checks: columns = the audit's counters %s" % keys, header == ["arm"] + keys, "README %s" % header[1:])
            seen = []
            for i, cells in table:
                self.use(i)
                if is_separator(cells) or cells[0] == "arm":
                    continue
                self.cells_ok(cells, header, i)
                arm = cells[0]
                seen.append(arm)
                for col, value in zip(header[1:], cells[1:]):
                    field = "README Measurement checks: %s per step [%s] = %s" % (col, arm, value)
                    declared = (rates.get(arm) or {}).get(col, 0)
                    if value == "\u2014":
                        rep.check(field + " (the arm does not report the counter)", col not in (rates.get(arm) or {}), "audit %s" % declared)
                    elif col not in self.table.columns:
                        rep.check(field + " (= audit rate)", agrees(float(declared), value), "audit %s" % declared)
                        rep.nv("README Measurement checks: %s per step [%s]" % (col, arm), "%s is not a column of per_unit.csv" % col)
                    else:
                        got = (bal or {}).get("rates", {}).get(arm, {}).get(col)
                        rep.check(field + " (step-weighted)", got is not None and agrees(r4(got), value), "recomputed %s" % (None if got is None else "%.4f" % got))
            rep.check("README Measurement checks: one row per arm of the audit, in order", seen == list(rates), "README %s" % seen)
        if sub < end:
            self.use(sub)
        self.readme_process_table(lines, sub, end, pb, bal)
        self.expect_line("README: code audit verdict = %s" % audit["payload"].get("verdict"),
                         "Code audit verdict: **%s** (completeness, recomputation, leakage, raw-data integrity)." % audit["payload"].get("verdict"), start, end)

    def readme_per_episode(self, rng: Tuple[int, int, int], audit: Optional[Dict[str, Any]], pb: Dict[str, Any]) -> None:
        """export.per_episode_table: recompute every per-episode mean by arm directly from per_unit.csv."""
        rep, lines = self.rep, self.readme_lines
        tables = md_tables(lines, rng[1], rng[2])
        if not rep.check("README Per-episode metrics: table present", bool(tables)):
            return
        table = tables[0]
        header = table[0][1]
        if not rep.check("README Per-episode metrics: header starts with 'arm' and lists metrics",
                         len(header) >= 2 and header[0] == "arm", "header %s" % header):
            return
        cols = header[1:]
        rep.check("README Per-episode metrics: columns are unique and sorted", cols == sorted(set(cols)), "README %s" % cols)
        bad_step = [c for c in cols if self.is_per_step_counter(c, pb)]
        rep.check("README Per-episode metrics: contains no per-step event counters", not bad_step, "per-step counters %s" % bad_step)
        missing_cols = [c for c in cols if c not in self.table.columns]
        rep.check("README Per-episode metrics: every column is in per_unit.csv", not missing_cols,
                  "missing from per_unit.csv: %s" % missing_cols)
        by_arm = self._audited_rows_by_arm(audit)
        rates = (pb or {}).get("rates") or {}
        for k in sorted({k for v in rates.values() for k in v if not self.is_per_step_counter(k, pb)}):
            if not self.is_constant_setting(k, by_arm):
                rep.check("README Per-episode metrics: covers non-per-step audit metric %s" % k, k in cols,
                          "present in audit.process_balance.rates but omitted from Per-episode metrics table")
        # review I2: a numeric per_unit.csv column with readings (float metrics too, e.g. similarities) may not be
        # silently dropped from the table — the rates of the process audit list only integer counters
        for k in sorted(self.table.columns):
            if k in PER_UNIT_ID_COLUMNS or self.is_per_step_counter(k, pb):
                continue
            has_values = any(self.table.is_number(r.get(k)) for rs in by_arm.values() for r in rs)
            if has_values and not self.is_constant_setting(k, by_arm):
                rep.check("README Per-episode metrics: covers per_unit.csv metric %s" % k, k in cols,
                          "per_unit.csv has readings in %s but the Per-episode metrics table omits it" % k)
        expected_arms = sorted(by_arm)
        seen: List[str] = []
        for i, cells in table:
            self.use(i)
            if is_separator(cells) or cells[0] == "arm":
                continue
            self.cells_ok(cells, header, i)
            arm = cells[0]
            seen.append(arm)
            rs = by_arm.get(arm) or []
            for col, value in zip(cols, cells[1:]):
                field = "README Per-episode metrics: %s [%s] = %s" % (col, arm, value)
                if col not in self.table.columns:
                    rep.check(field, False, "%s is not a column of per_unit.csv" % col)
                    continue
                vals = [float(r[col]) for r in rs if self.table.is_number(r.get(col))]
                if value != "—" and not PER_EPISODE_CELL.match(value):
                    rep.check(field + " (format)", False, "expected a number with exactly 3 decimals or '—' "
                              "(export.per_episode_table); a coarser cell would hide the recomputed mean")
                    continue
                if not vals:
                    rep.check(field + " (no readings)", value == "\u2014",
                              "no numeric values in per_unit.csv for arm %s; expected '\u2014'" % arm)
                else:
                    mean = sum(vals) / len(vals)
                    rep.check(field + " (mean of %d)" % len(vals), agrees(mean, value), "recomputed %.4f" % mean)
        rep.check("README Per-episode metrics: one row per arm, in order", seen == expected_arms,
                  "README %s, expected %s" % (seen, expected_arms))

    def readme_process_table(self, lines: List[str], sub: int, end: int, pb: Dict[str, Any], bal: Optional[Dict[str, Any]]) -> None:
        """export.process_criteria_table: one row per pre-registered or behaviour counter, checked against the recomputation."""
        rep = self.rep
        beh = set(pb.get("behaviour_counters") or [])
        want = [(arm, k) for arm, ks in sorted((pb.get("per_arm") or {}).items()) for k, v in sorted(ks.items()) if v.get("preregistered") or k in beh]
        tables = md_tables(lines, sub, end) if sub < end else []
        if not want:
            rep.check("README Measurement checks: no process criteria table without criteria or behaviour counters", not tables)
            return
        if not (sub < end and lines[sub] == "### Process criteria (arm \u2212 placebo, per step)" and tables):
            rep.nv("README Measurement checks: the process criteria table", "the README has no 'Process criteria' table (the package predates it); "
                   "the criteria are checked in the audit object above")
            return
        table = tables[0]
        header = [h.lower() for h in table[0][1]]
        seen = []
        for i, cells in table:
            self.use(i)
            if is_separator(cells) or cells[0] == "arm":
                continue
            self.cells_ok(cells, header, i)
            row = dict(zip(header, cells))
            arm, k = row.get("arm"), row.get("counter", "").strip("`")
            seen.append((arm, k))
            field = "README Process criteria %s / %s" % (arm, k)
            body = ((pb.get("per_arm") or {}).get(arm) or {}).get(k)
            v = ((bal or {}).get("per_arm") or {}).get(arm, {}).get(k)
            if body is None:
                rep.check("%s is a counter of the audit" % field, False)
                continue
            kind = "behaviour" if k in beh else "criterion (%s)" % (body.get("rule") or pb.get("format_rule") or "equivalence")
            rep.check("%s: kind %s, tolerance %s, state %s" % (field, row.get("kind"), row.get("tolerance"), row.get("state")),
                      (row.get("kind"), row.get("tolerance"), row.get("state")) == (kind, str(body.get("tolerance")), str(body.get("state"))),
                      "audit: %s, %s, %s" % (kind, body.get("tolerance"), body.get("state")))
            if v is None:
                rep.nv("%s: difference and interval" % field, "%s is not a column of per_unit.csv" % k)
                continue
            if v["state"] == "not_computable":
                rep.check("%s: difference and interval are empty (not computable)" % field, row.get("difference") == "\u2014" and row.get("95% interval") == "\u2014")
            else:
                mi = INTERVAL.fullmatch(row.get("95% interval", ""))
                rep.check("%s: difference %s, interval %s" % (field, row.get("difference"), row.get("95% interval")),
                          agrees(r4(v["diff"]), row.get("difference", "")) and bool(mi) and agrees(r4(v["ci"][0]), mi.group(1)) and agrees(r4(v["ci"][1]), mi.group(2)),
                          "recomputed %.4f %s (lab default bootstrap)" % (v["diff"], show(v["ci"])))
            rep.check("%s: state %s = recomputed" % (field, row.get("state")), row.get("state") == v["state"], "recomputed %s" % v["state"])
        rep.check("README Process criteria: one row per criterion and behaviour counter", seen == want, "README %d rows, expected %d" % (len(seen), len(want)))

    def readme_decisions(self, rng: Tuple[int, int, int], vetoed: Set[str]) -> None:
        rep = self.rep
        for d in self.k.kind("decision"):
            a = d["payload"].get("action")
            text = ("- `%s` (cycle %s): %s" % (d["id"], d.get("cycle"), ACTION_EN.get(a, a))
                    + (" \u2014 %s" % d["payload"]["text_en"] if d["payload"].get("text_en") else "")
                    + (" \u2014 **VETOED by the owner**" if d["id"] in vetoed else ""))
            i = self.expect_line("README Decisions: %s (%s)" % (d["id"], a), text, rng[1], rng[2])
            if i is not None and d["payload"].get("text_en"):
                self.readme_sentence_numbers("README Decisions %s" % d["id"], d["payload"]["text_en"])
        listed = [ln for ln in self.readme_lines[rng[1]:rng[2]] if ln.startswith("- `decision:")]
        rep.check("README Decisions: one line per decision object", len(listed) == len(self.k.kind("decision")), "README %d, knowledge.jsonl %d" % (len(listed), len(self.k.kind("decision"))))

    def readme_status(self, rng: Tuple[int, int, int], report: Dict[str, Any]) -> None:
        rep = self.rep
        posthoc = {}
        for d in self.k.kind("decision"):
            if d["payload"].get("action") == "post_hoc_annotation" and d["payload"].get("measurement_problem"):
                for aid in d["payload"].get("basis") or []:
                    info = self.process.get(aid)
                    if info:
                        for arm, exp in info["expected"].items():
                            counters = {x[1] for x in exp if x[0] == "process"}
                            if counters & set(d["payload"]["measurement_problem"]):
                                posthoc[arm] = d["id"]
        for arm, v in sorted((report.get("arms") or {}).items()):
            status = v.get("status")
            if arm in posthoc and status != "measurement_problem":
                rep.note("README Status: report status of %s is %s; %s records a measurement problem after the result (recomputed from "
                         "per_unit.csv), so the README must say measurement_problem" % (arm, status, posthoc[arm]))
                status = "measurement_problem"
            line = ("- %s: %s" % (arm, status) + (" (vetoed; was %s)" % v.get("vetoed_status") if status == "vetoed" else "")
                    + (" \u2014 closed despite an auditor dispute; an owner veto would reopen it" if v.get("closed_despite_dispute") else "")
                    + (" \u2014 measurement problem, so neither established nor closed" if status == "measurement_problem" else "")
                    + (" \u2014 replicated positive result, but measured despite open instrument review objections (see Caveats), so not plainly "
                       "established" if status == "established_instrument_disputed" else ""))
            self.expect_line("README Status: %s = %s" % (arm, status), line, rng[1], rng[2])
        listed = [ln for ln in self.readme_lines[rng[1]:rng[2]] if ln.startswith("- ")]
        rep.check("README Status: one line per arm of the report", len(listed) == len(report.get("arms") or {}), "README %d" % len(listed))

    def readme_scope(self, rng: Tuple[int, int, int], report: Dict[str, Any]) -> None:
        scope = report.get("scope") or {}
        runs = self.k.kind("run")
        dp = self.domain_params()
        population = "%s:%s" % (self.program().get("domain"), dp["experiment"]) if dp.get("experiment") else None
        domains = {r["payload"]["domain"] for r in runs if r["payload"].get("domain")}
        self.rep.check("report.scope: data = run domain = program domain:experiment, units_tested = analysed units, runs = run objects, placebo, sesoi",
                       domains <= {scope.get("data")} and (population is None or population == scope.get("data")) and (domains or population)
                       and scope.get("units_tested") == sum(len(c["units"]) for c in self.cycles.values())
                       and scope.get("runs") == len(runs) and scope.get("placebo") == self.placebo() and scope.get("sesoi") == self.program().get("sesoi"),
                       "scope %s / %s / %s" % (scope.get("data"), scope.get("units_tested"), scope.get("runs")))
        # the lab wrote the arms as a Python list (packages published until 2026-12-06) and writes them as a
        # comma-separated list of code spans since then (coordinator B221); both render the same report.scope
        arms = scope.get("arms_tested")
        shown = ["%s" % (arms,)] + ([", ".join("`%s`" % a for a in arms)] if isinstance(arms, list) else [])
        texts = [("The conclusions apply only to the task population `%s`, the arms %s against the placebo `%s`, the measurement "
                  "conditions of the envelope and the scale of %s units in %s run(s). Do not generalise to other tasks, models, "
                  "prompts or scales." % (scope.get("data"), a, scope.get("placebo"), scope.get("units_tested"), scope.get("runs")))
                 for a in shown]
        text = next((x for x in texts[1:] if self.find_line(x, rng[1], rng[2]) is not None), texts[0])
        self.expect_line("README Scope: the scope sentence = report.scope", text, rng[1], rng[2])

    # ---------------------------------------------------------------- run all
    def run(self) -> None:
        phases = [("package files, manifest and provenance", self.integrity), ("per_unit.csv against the run objects", self.structure),
                  ("result objects (solved rates, contrasts, intervals, states)", self.results),
                  ("measurement sensitivity and process balance (lab rules)", self.sensitivity),
                  ("findings", self.findings_checks), ("audits: noise, completeness", self.noise_checks), ("report", self.report_checks),
                  ("audits of the results by another model", self.result_audits),
                  ("README, line by line", self.readme)]
        for title, phase in phases:
            print("-- " + title)
            try:
                phase()
            except InputError:
                raise
            except Exception as exc:   # a structure this script does not expect: report it, keep checking the rest
                where = traceback.extract_tb(exc.__traceback__)[-1]
                self.rep.check("phase '%s' completed" % title, False, "%s: %s (verify_autolab_packages.py line %d); the package has a structure this "
                               "verifier does not understand, or the verifier has a bug" % (type(exc).__name__, exc, where.lineno))


# --------------------------------------------------------------------------- baseline of N/V fields (fails closed)
def load_baseline(path: Path) -> Tuple[Dict[str, List[str]], Optional[str]]:
    """(entries, problem). A missing, empty or malformed baseline is a problem, never an empty baseline."""
    if not path.is_file():
        return {}, "the N/V baseline %s does not exist" % path.name
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return {}, "the N/V baseline %s is not valid JSON (%s)" % (path.name, exc)
    packages = data.get("packages") if isinstance(data, dict) else None
    if not isinstance(packages, dict) or not packages:
        return {}, "the N/V baseline %s has no 'packages' object with entries" % path.name
    bad = [k for k, v in packages.items() if not isinstance(v, list) or not all(isinstance(x, str) for x in v)]
    if bad:
        return {}, "the N/V baseline %s has entries that are not lists of strings: %s" % (path.name, bad[:3])
    return packages, None


def add_command(package: Path) -> str:
    return "python scripts/verify_autolab_packages.py --package %s --update-baseline" % package.as_posix()


def load_package_baseline(package: Path) -> Tuple[Optional[List[str]], Optional[str]]:
    """(fields, problem) of the package's own NV_BASELINE.json; (None, None) when the file is absent."""
    f = package / PACKAGE_BASELINE_NAME
    if not f.is_file():
        return None, None
    try:
        doc = json.loads(f.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return None, "%s is not valid JSON (%s)" % (PACKAGE_BASELINE_NAME, exc)
    fields = doc.get("fields") if isinstance(doc, dict) else None
    if not isinstance(doc, dict) or doc.get("package") != package.name or not isinstance(fields, list) \
            or not all(isinstance(x, str) for x in fields):
        return None, "%s must be {\"package\": \"%s\", \"fields\": [strings]}" % (PACKAGE_BASELINE_NAME, package.name)
    return list(fields), None


def compare_baseline(rep: Report, package: Path, baseline: Dict[str, List[str]], problem: Optional[str], baseline_path: Path) -> None:
    """The N/V set of the package must EQUAL its baseline entry: a new N/V field fails, and so does a stale entry, so the
    baseline cannot be pre-loaded with fields that would hide a later change. The entry comes from the shared baseline
    file, or, for a package without one there, from the package's own NV_BASELINE.json."""
    print("-- N/V baseline")
    local, local_problem = load_package_baseline(package)
    if local_problem:
        rep.check("N/V baseline: %s" % local_problem, False, "rewrite it with: python scripts/verify_autolab_packages.py "
                  "--package %s --write-package-baseline" % package.as_posix())
        return
    if problem and local is None:
        rep.check("N/V baseline: %s" % problem, False, "the baseline is required; restore it, or create it with: %s" % add_command(package))
        return
    if rep.package not in baseline and local is None:
        rep.check("N/V baseline: entry for %s in %s" % (rep.package, baseline_path.name), False,
                  "every package needs an entry; review its %d N/V line(s) above, then add it in the same pull request with: %s"
                  % (len(rep.unverifiable), add_command(package)))
        return
    if rep.package in baseline:
        pinned = list(baseline[rep.package])
    else:
        pinned = local or []
        print("(entry from the package's own %s)" % PACKAGE_BASELINE_NAME)
    new = [f for f in rep.unverifiable if f not in set(pinned)]
    stale = [f for f in pinned if f not in set(rep.unverifiable)]
    for field in new:
        rep.check("N/V baseline: %s" % field, False, "not verifiable now, but not in the baseline: coverage dropped or the package changed")
    for field in stale:
        rep.check("N/V baseline: stale entry %s" % field, False, "in the baseline, but the package no longer has this N/V field "
                  "(now checked, or the package changed); the baseline must list exactly the N/V fields")
    if not new and not stale:
        rep.check("N/V baseline: the N/V fields equal the baseline entry (%d)" % len(pinned), True)


def write_baseline(path: Path, reports: List[Report], packages: List[Path]) -> int:
    current, problem = load_baseline(path)
    if problem and path.is_file():
        print("refusing to update: %s; fix or delete the file first" % problem, file=sys.stderr)
        return 2
    refused = [r for r in reports if r.failures]
    for r in refused:
        print("refusing to update the baseline entry of %s: it has %d FAIL line(s); a baseline is written only for a package "
              "whose every verifiable number matches" % (r.package, len(r.failures)), file=sys.stderr)
    if refused:
        return 1
    for r in reports:
        old = set(current.get(r.package) or [])
        new = set(r.unverifiable)
        print("baseline entry %s: %s" % (r.package, "new entry" if r.package not in current else "updated"))
        for field in sorted(new - old):
            print("  + " + field)
        for field in sorted(old - new):
            print("  - " + field)
        if new == old and r.package in current:
            print("  (no change)")
        current[r.package] = sorted(new)
    doc = {"comment": "N/V (not verifiable from the package) fields per autolab package. The verifier fails unless a package's "
                      "N/V fields equal its entry, and every package needs an entry. An export pull request adds its package's "
                      "entry, written with scripts/verify_autolab_packages.py --package <dir> --update-baseline, so that the "
                      "reviewer sees the N/V list in the diff.",
           "packages": {k: current[k] for k in sorted(current)}}
    path.write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    print("baseline written: %s" % path)
    return 0


def write_package_baseline(reports: List[Report], packages: List[Path]) -> int:
    """NV_BASELINE.json in each package folder (the export writes it before its pull request); refused for a FAIL."""
    refused = [r for r in reports if r.failures]
    for r in refused:
        print("refusing to write %s for %s: it has %d FAIL line(s)" % (PACKAGE_BASELINE_NAME, r.package, len(r.failures)), file=sys.stderr)
    if refused:
        return 1
    for r, package in zip(reports, packages):
        doc = {"package": r.package, "fields": sorted(set(r.unverifiable)),
               "comment": "N/V (not verifiable from the package) fields of this package, written by "
                          "scripts/verify_autolab_packages.py --write-package-baseline when every verifiable number matched. "
                          "The verifier fails unless the package's N/V fields equal this list."}
        (package / PACKAGE_BASELINE_NAME).write_text(json.dumps(doc, indent=1, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        print("written %s (%d field(s))" % (package / PACKAGE_BASELINE_NAME, len(doc["fields"])))
    return 0


# --------------------------------------------------------------------------- entry point
def verify_package(package: Path) -> Report:
    rep = Report(package.name)
    print("== %s ==" % package.name)
    for name in REQUIRED_FILES:
        if not (package / name).is_file():
            raise InputError("%s has no %s (a published autolab package must have %s)" % (package.name, name, ", ".join(REQUIRED_FILES)))
    Verifier(package, rep).run()
    return rep


def discover(repo: Path) -> List[Path]:
    return sorted(p for p in repo.glob(PACKAGE_GLOB) if p.is_dir())


def main(argv: Optional[List[str]] = None) -> int:
    parser = argparse.ArgumentParser(
        description="Recompute, offline and from the package alone, the published numbers of autolab result packages "
                    "(per_unit.csv + README + knowledge.jsonl). Exit 0 = all verifiable checks pass and every package's N/V "
                    "fields equal its baseline entry, 1 = a number differs or the N/V set differs from the baseline, "
                    "2 = usage error or a required file is missing or unreadable.")
    parser.add_argument("--repo", default=str(Path(__file__).resolve().parents[1]), help="repository root (default: the checkout this script is in)")
    parser.add_argument("--package", action="append", default=[], metavar="DIR",
                        help="check only this package folder (repeatable); default: every %s folder of the repository" % PACKAGE_GLOB)
    parser.add_argument("--baseline", default=str(Path(__file__).resolve().parent / BASELINE_NAME), help="the N/V baseline file")
    parser.add_argument("--update-baseline", action="store_true", help="write the N/V fields of the checked packages into the baseline "
                        "(refused when a package has a FAIL); prints the added and removed fields")
    parser.add_argument("--write-package-baseline", action="store_true", help="write each checked package's own %s "
                        "(refused when a package has a FAIL); used by the laboratory's export" % PACKAGE_BASELINE_NAME)
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[union-attr]
    repo = Path(args.repo).resolve()
    packages = [Path(p).resolve() for p in args.package] if args.package else discover(repo)
    if not packages:
        print("no autolab package found under %s/%s" % (repo, PACKAGE_GLOB), file=sys.stderr)
        return 2
    baseline_path = Path(args.baseline).resolve()
    baseline, problem = load_baseline(baseline_path)
    reports = []
    try:
        for package in packages:
            if not package.is_dir():
                raise InputError("not a folder: %s" % package)
            rep = verify_package(package)
            if not args.update_baseline and not args.write_package_baseline:
                compare_baseline(rep, package, baseline, problem, baseline_path)
            print("%s: %d passed, %d FAILED, %d not verifiable from the package, %d warning(s)" % (
                rep.package, rep.passed, len(rep.failures), len(rep.unverifiable), len(rep.warnings)))
            print("")
            reports.append(rep)
    except InputError as exc:
        print("input error: " + str(exc), file=sys.stderr)
        return 2
    if args.update_baseline:
        return write_baseline(baseline_path, reports, packages)
    if args.write_package_baseline:
        return write_package_baseline(reports, packages)
    failed = [r for r in reports if r.failures]
    for r in reports:
        if r.failures:
            print("MISMATCHES in %s:" % r.package)
            for field in r.failures:
                print("  - " + field)
    for r in reports:
        if r.warnings:
            print("WARNINGS in %s (statements of the package that disagree with each other):" % r.package)
            for field in r.warnings:
                print("  - " + field)
    if failed:
        print("%d of %d package(s) FAILED verification." % (len(failed), len(reports)))
        return 1
    print("all %d package(s) verified: every number recomputable from the package matches, and the %d field(s) not verifiable from the "
          "package (listed as N/V) equal the baseline." % (len(reports), sum(len(r.unverifiable) for r in reports)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
