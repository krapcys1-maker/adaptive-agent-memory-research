#!/usr/bin/env python3
"""Independent CPU re-check of the ALFWORLD-LADDER-R4-V6-W2 package (issue #289).

Recomputes, from ``per_unit.csv`` and the aggregates stored in ``knowledge.jsonl``
and ``sensitivity.json`` alone, every headline number of the package README:

  1. solved rates per arm and the three paired contrasts (Wald interval, z = 1.96);
  2. the per-step measurement-check rates per arm;
  3. the process-balance differences with their seeded bootstrap intervals
     (seed 20261116, 2000 replicates, percentile interval, tolerance 0.03) and
     the balanced / unresolved / imbalanced / not_computable states;
  4. the per-episode means;
  5. the erratum of 2026-12-01 (PR #285): ``sources_parity`` and
     ``matched_block_tokens`` per step and per episode, side by side, plus a
     scan of the remaining registry rates for the same unit mixing;
  6. the internal consistency of the instrument-sensitivity certificate.

This is a separate implementation (standard library only); the algorithms are
the published ones: ``scripts/verify_autolab_packages.py`` (the lab's stated
constants and formulas) and the erratum text. Every recomputed value is
compared with the published one at the precision the package stores.

Usage, from the repository root:

    python data/contrib/kangtegong-w2-package-recheck-2026-12/recheck.py

or with an explicit package folder:

    python .../recheck.py --package data/lab/autolab-alfworld-ladder-r4-v6-w2
"""

import argparse
import csv
import json
import math
import random
import re
import sys
from pathlib import Path
from statistics import NormalDist

# Lab constants (labelled "lab default" in scripts/verify_autolab_packages.py;
# none is stated inside the package itself).
BOOT_SEED = 20261116
BOOT_N = 2000
PROCESS_TOL = 0.03
Z = NormalDist().inv_cdf(1 - 0.05 / 2)   # family k = 1 for W2 -> 1.959964
SESOI = 0.12

ARMS = ("experience_memory", "none", "placebo")
EM, NONE, PLACEBO = ARMS

checks = {"pass": 0, "fail": []}


def report(name, ok, detail=""):
    print("%s  %s%s" % ("PASS " if ok else "DIFFER", name, "  | " + detail if detail else ""))
    if ok:
        checks["pass"] += 1
    else:
        checks["fail"].append(name)


def parse_cell(cell):
    cell = cell.strip()
    if cell == "":
        return None
    if re.fullmatch(r"-?\d+", cell):
        return int(cell)
    try:
        return float(cell)
    except ValueError:
        return cell


def decimals(x):
    """Number of decimal places the published JSON/README value states."""
    s = repr(float(x))
    return len(s.split(".")[1]) if "." in s and "e" not in s else 0


def matches(mine, published):
    """True when the recomputed number rounds to the published one at the
    published value's own precision (the comparison the lab's verifier uses)."""
    if mine is None or published is None:
        return mine is None and published is None
    dp = min(decimals(published), 10)
    return abs(round(mine, dp) - published) < 10 ** (-dp) * 1e-6 + 1e-12


def fmt(x, dp=6):
    return "None" if x is None else ("%.*f" % (dp, x)).rstrip("0").rstrip(".")


def main():
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    here = Path(__file__).resolve()
    default_pkg = here.parents[2] / "lab" / "autolab-alfworld-ladder-r4-v6-w2"
    ap.add_argument("--package", default=str(default_pkg))
    args = ap.parse_args()
    pkg = Path(args.package)

    # ---------------------------------------------------------------- inputs
    with open(pkg / "per_unit.csv", encoding="utf-8-sig", newline="") as f:
        raw_rows = list(csv.DictReader(f))
    rows = {}
    for r in raw_rows:
        key = (int(r["cycle"]), r["unit"], r["arm"], int(r["seed"]))
        rows[key] = {c: (r[c] if c in ("unit", "arm") else parse_cell(r[c])) for c in r}

    objects = [json.loads(line) for line in open(pkg / "knowledge.jsonl", encoding="utf-8")]
    by_kind = {}
    for o in objects:
        by_kind.setdefault(o["kind"], []).append(o)

    run = by_kind["run"][-1]["payload"]
    units = sorted(run["units"])
    seed0 = run["seeds"][0]
    protocol = by_kind["protocol"][-1]["payload"]
    result = by_kind["result"][-1]["payload"]
    audit_ms, audit_id = None, None
    for o in by_kind["audit"]:
        ms = (o["payload"].get("checks") or {}).get("measurement_sensitivity") or {}
        if "process_balance" in ms:
            audit_ms, audit_id = ms, o["id"]
    pb_pub = audit_ms["process_balance"]
    sens = json.load(open(pkg / "sensitivity.json", encoding="utf-8"))

    print("== independent re-check of %s ==" % pkg.name)
    print("units in the run: %d; seed %d; z = %.6f; SESOI = %s; bootstrap seed %d, %d replicates, tolerance %s"
          % (len(units), seed0, Z, SESOI, BOOT_SEED, BOOT_N, PROCESS_TOL))
    report("protocol: n_units = number of run units = 206",
           protocol["n_units"] == len(units) == 206)

    # Rows of the analysed seed, keyed arm -> unit (steps numeric, as the lab reads them).
    by = {}
    for (cyc, unit, arm, seed), v in rows.items():
        if seed == seed0 and unit in set(units) and isinstance(v.get("steps"), (int, float)):
            by.setdefault(arm, {})[unit] = v
    report("per_unit.csv: 206 analysed rows in each of the three arms",
           all(len(by[a]) == 206 for a in ARMS), " / ".join("%s %d" % (a, len(by[a])) for a in ARMS))

    # ------------------------------------------------- 1. solved and contrasts
    print("\n-- 1. headline solved rates and paired contrasts (Wald, z = 1.96, SESOI 0.12)")
    README_SOLVED = {EM: 0.56, NONE: 0.58, PLACEBO: 0.51}   # README results table
    solved = {a: sum(v["solved"] for v in by[a].values()) for a in ARMS}
    for a in ARMS:
        rate = solved[a] / len(by[a])
        report("solved rate %s = %.2f (README)" % (a, README_SOLVED[a]),
               matches(rate, README_SOLVED[a]), "%d/206 = %.6f" % (solved[a], rate))

    def contrast(a, b):
        keys = [u for u in units if u in by[a] and u in by[b]]
        n = len(keys)
        gains = sum(1 for u in keys if by[a][u]["solved"] == 1 and by[b][u]["solved"] == 0)
        losses = sum(1 for u in keys if by[a][u]["solved"] == 0 and by[b][u]["solved"] == 1)
        d = (gains - losses) / n
        var = max(((gains + losses) / n - d * d) / n, 0.0)
        se = math.sqrt(var) if var > 0 else 1.0 / n
        lo, hi = d - Z * se, d + Z * se
        if lo >= SESOI:
            state = "practical"
        elif lo > 0:
            state = "positive"
        elif hi < 0:
            state = "negative"
        elif lo > -SESOI and hi < SESOI:
            state = "equivalent"
        else:
            state = "inconclusive"
        return {"n": n, "gains": gains, "losses": losses, "diff": d,
                "ci": [lo, hi], "state": state,
                "discordance": (gains + losses) / n}

    published_contrasts = {
        (EM, PLACEBO): result["primary"]["experience_memory"],
        (EM, NONE): result["secondary"]["experience_memory-none"],
        (PLACEBO, NONE): result["secondary"]["placebo-none"],
    }
    for (a, b), pub in published_contrasts.items():
        mine = contrast(a, b)
        ok = (mine["n"] == pub["n"] and mine["gains"] == pub["gains"]
              and mine["losses"] == pub["losses"] and mine["state"] == pub["state"]
              and matches(mine["diff"], pub["diff"])
              and matches(mine["ci"][0], pub["ci"][0]) and matches(mine["ci"][1], pub["ci"][1])
              and matches(mine["discordance"], pub.get("discordance")))
        report("contrast %s - %s" % (a, b), ok,
               "diff %+.6f [%+.6f, %+.6f], %d gains / %d losses of n %d, state %s"
               % (mine["diff"], mine["ci"][0], mine["ci"][1],
                  mine["gains"], mine["losses"], mine["n"], mine["state"]))

    # --------------------------------------- 2. measurement checks per step
    print("\n-- 2. measurement checks per step by arm (sum of counter / sum of steps)")
    README_MEASUREMENT = {   # README 'Measurement checks per step by arm' table, 3 decimals
        EM: {"empty_retries": 0.000, "invalid_actions": 0.358, "invalid_no_action_tag": 0.166,
             "truncated": 0.116, "untagged_not_truncated": 0.052},
        NONE: {"empty_retries": 0.000, "invalid_actions": 0.236, "invalid_no_action_tag": 0.100,
               "truncated": 0.090, "untagged_not_truncated": 0.011},
        PLACEBO: {"empty_retries": 0.000, "invalid_actions": 0.278, "invalid_no_action_tag": 0.153,
                  "truncated": 0.099, "untagged_not_truncated": 0.056},
    }

    def step_rate(arm_rows, use, k):
        st = sum(float(arm_rows[u].get("steps") or 0) for u in use)
        return sum(float(arm_rows[u].get(k) or 0) for u in use) / st if st else 0.0

    keys = sorted(pb_pub["rates"][EM])        # the 12 registry metrics, as declared
    for a in ARMS:
        for k in sorted(README_MEASUREMENT[a]):
            mine = step_rate(by[a], list(by[a]), k)
            report("README rate %s.%s = %.3f" % (a, k, README_MEASUREMENT[a][k]),
                   matches(mine, README_MEASUREMENT[a][k]), "recomputed %.6f" % mine)
    for a, pub_rates in sorted(pb_pub["rates"].items()):
        for k in keys:
            mine = step_rate(by[a], list(by[a]), k)
            report("registry rates.%s.%s = %s" % (a, k, pub_rates[k]),
                   matches(mine, pub_rates[k]), "recomputed %.6f" % mine)

    # ------------------------------------ 3. process balance with bootstrap
    print("\n-- 3. process balance (%s): variant - placebo per step, seeded bootstrap interval" % audit_id)
    crit = pb_pub["criteria"]                      # {'empty_retries': 0.03, 'untagged_not_truncated': 0.03}
    behaviour = set(pb_pub["behaviour_counters"])  # {'invalid_no_action_tag'}
    fmt_markers = ("empty", "no_action_tag", "untagged", "unparsed", "parse")
    ms, pl = by[EM], by[PLACEBO]
    pair_units = sorted(set(ms) & set(pl))
    rng = random.Random(BOOT_SEED)
    samples = [[rng.choice(pair_units) for _ in pair_units] for _ in range(BOOT_N)]
    mine_pb = {}
    for k in keys:
        tol = crit.get(k, PROCESS_TOL)
        is_fmt = k in crit or (k not in behaviour and any(x in k for x in fmt_markers))
        cu = [u for u in pair_units
              if isinstance(ms[u].get(k), (int, float)) and isinstance(pl[u].get(k), (int, float))]
        cov = {"variant": sum(1 for u in pair_units if isinstance(ms[u].get(k), (int, float))),
               "placebo": sum(1 for u in pair_units if isinstance(pl[u].get(k), (int, float))),
               "complete_pairs": len(cu), "pairs": len(pair_units)}
        if not cu:
            one = ("variant" if cov["variant"] and not cov["placebo"] else
                   "placebo" if cov["placebo"] and not cov["variant"] else None)
            mine_pb[k] = {"diff": None, "ci": None, "tolerance": tol, "preregistered": k in crit,
                          "format_counter": k in crit or is_fmt, "imbalanced": False,
                          "state": "not_computable", "coverage": cov, "one_sided": one}
            continue
        if len(cu) == len(pair_units):
            use, smp = pair_units, samples
        else:
            r2 = random.Random("%d:%s:%s" % (BOOT_SEED, EM, k))
            use, smp = cu, [[r2.choice(cu) for _ in cu] for _ in range(BOOT_N)]
        d = step_rate(ms, use, k) - step_rate(pl, use, k)
        bs = sorted(step_rate(ms, s, k) - step_rate(pl, s, k) for s in smp)
        lo, hi = bs[int(0.025 * BOOT_N)], bs[int(0.975 * BOOT_N) - 1]
        imb = abs(d) > tol and not lo <= 0 <= hi
        state = "imbalanced" if imb else "balanced" if (-tol <= lo and hi <= tol) else "unresolved"
        mine_pb[k] = {"diff": d, "ci": [lo, hi], "tolerance": tol, "preregistered": k in crit,
                      "format_counter": is_fmt, "imbalanced": imb, "state": state}

    for k in keys:
        pub, mine = pb_pub["per_arm"][EM][k], mine_pb[k]
        flags_ok = all(pub.get(f) == mine.get(f) for f in
                       ("preregistered", "format_counter", "imbalanced", "state", "tolerance", "one_sided"))
        if pub.get("ci") is None or mine.get("ci") is None:
            num_ok = pub.get("ci") is None and mine.get("ci") is None and pub.get("diff") is None and mine.get("diff") is None
            detail = "state %s (coverage %s)" % (mine["state"], mine.get("coverage"))
        else:
            num_ok = (matches(mine["diff"], pub["diff"])
                      and matches(mine["ci"][0], pub["ci"][0]) and matches(mine["ci"][1], pub["ci"][1]))
            detail = "diff %+.6f [%+.6f, %+.6f], %s%s" % (
                mine["diff"], mine["ci"][0], mine["ci"][1], mine["state"],
                ", format counter under imbalance_only" if mine["format_counter"] else "")
        report("process_balance %s" % k, flags_ok and num_ok, detail)

    # ------------------------------------------------- 4. per-episode means
    print("\n-- 4. per-episode means (README table, 3 decimals)")
    README_MEANS = {
        EM: {"steps": 31.675, "memory_tokens": 899.534, "content_tokens": 819.534,
             "matched_block_tokens": 899.534, "sources_parity": 1.000,
             "top1_similarity": 0.698, "memory_similarity": 0.618, "tokens": 90637.699},
        PLACEBO: {"steps": 35.068, "memory_tokens": 899.869, "tokens": 100131.432},
        NONE: {"steps": 34.646, "tokens": 68639.490},
    }
    means = {}
    for a, cols in README_MEANS.items():
        for k, pub in sorted(cols.items()):
            vals = [by[a][u].get(k) for u in by[a]]
            nums = [v for v in vals if isinstance(v, (int, float))]
            mine = sum(nums) / len(nums) if nums else None
            means[(a, k)] = mine
            report("per-episode mean %s.%s = %.3f over %d values" % (a, k, pub, len(nums)),
                   matches(mine, pub), "recomputed %.6f" % mine)

    # ------------------------- 5. erratum (PR #285): per step vs per episode
    print("\n-- 5. erratum 2026-12-01: per-step registry values vs per-episode values")
    steps_em = sum(by[EM][u]["steps"] for u in by[EM])
    steps_pl = sum(by[PLACEBO][u]["steps"] for u in by[PLACEBO])
    print("total steps: experience_memory %d, placebo %d (means %.3f vs %.3f per episode)"
          % (steps_em, steps_pl, steps_em / 206, steps_pl / 206))
    report("sources_parity: registry rate 0.0316 = 206 episode values of 1.0 / %d steps" % steps_em,
           matches(206 / steps_em, 0.0316) and all(by[EM][u]["sources_parity"] == 1 for u in by[EM]),
           "206/%d = %.6f; per episode the value is 1.0 in every episode" % (steps_em, 206 / steps_em))
    mbt_d = [by[EM][u]["matched_block_tokens"] - by[PLACEBO][u]["matched_block_tokens"] for u in pair_units]
    mem_d = [by[PLACEBO][u]["memory_tokens"] - by[EM][u]["memory_tokens"] for u in pair_units]
    rel = max(abs(x) / by[EM][u]["memory_tokens"] for x, u in zip(mem_d, pair_units))
    bld = [abs(by[a][u].get("block_length_diff") or 0) for a in (EM, PLACEBO) for u in by[a]]
    report("matched_block_tokens: erratum numbers (28.3991 vs 25.6512 per step, +2.7479; "
           "per episode identical in both arms; placebo length-matched: per-game "
           "memory_tokens diff -4..+5, mean +0.335, max relative gap 0.8%)",
           matches(step_rate(ms, pair_units, "matched_block_tokens"), 28.3991)
           and matches(step_rate(pl, pair_units, "matched_block_tokens"), 25.6512)
           and matches(mine_pb["matched_block_tokens"]["diff"], 2.7479)
           and all(x == 0 for x in mbt_d)
           and min(mem_d) == -4 and max(mem_d) == 5
           and matches(sum(mem_d) / len(mem_d), 0.335)
           and matches(rel, 0.008) and max(bld) <= 0.008
           and matches(means[(EM, "memory_tokens")], 899.534)
           and matches(means[(PLACEBO, "memory_tokens")], 899.869),
           "matched_block_tokens per-game diff all 0; memory_tokens placebo - em %+d..%+d, "
           "mean %+.6f, max relative gap %.6f; max block_length_diff %.4f"
           % (min(mem_d), max(mem_d), sum(mem_d) / len(mem_d), rel, max(bld)))

    print("\nscan of all 12 registry metrics: per-step rate difference vs per-episode difference")
    print("%-28s %12s %12s %10s  %-14s %14s  %s" % ("metric", "em/step", "placebo/step",
                                                    "diff/step", "state", "diff/episode", "kind"))
    per_episode_quantities = []
    for k in keys:
        em_r = step_rate(ms, pair_units, k)
        pl_r = step_rate(pl, pair_units, k)
        ep = None
        em_vals = [ms[u].get(k) for u in pair_units]
        pl_vals = [pl[u].get(k) for u in pair_units]
        if all(isinstance(v, (int, float)) for v in em_vals + pl_vals):
            ep = sum(em_vals) / len(em_vals) - sum(pl_vals) / len(pl_vals)
        # A per-episode quantity divided by steps imports the arms' step
        # difference; step-event counters are the ones that grow with steps.
        per_episode = k in ("sources_parity", "min_tokens", "content_tokens",
                            "matched_block_tokens", "package_excluded_items")
        kind = "per-episode quantity" if per_episode else "step-event counter"
        if k == "prompt_parity_steps":
            kind = "equals steps itself" if all(by[a][u][k] == by[a][u]["steps"] for a in ARMS for u in by[a]) else kind
        if per_episode:
            per_episode_quantities.append(k)
        print("%-28s %12.4f %12.4f %+10.4f  %-14s %14s  %s"
              % (k, em_r, pl_r, mine_pb[k]["diff"] if mine_pb[k]["diff"] is not None else float("nan"),
                 mine_pb[k]["state"], fmt(ep, 4) if ep is not None else "n/a (one-sided)", kind))
    report("min_tokens is a third per-episode constant divided by steps "
           "(8 in every row of every arm; per-episode difference exactly 0; "
           "registry shows +0.0244 [0.0112, 0.0397] 'unresolved', not covered by the erratum)",
           all(v.get("min_tokens") == 8 for a in ARMS for v in by[a].values())
           and matches(mine_pb["min_tokens"]["diff"], 0.0244)
           and mine_pb["min_tokens"]["state"] == "unresolved")
    report("content_tokens also mixes units (episode-level 819.534 vs 0 divided by steps); "
           "its imbalance is real per episode, the per-step magnitude is not interpretable",
           matches(means[(EM, "content_tokens")], 819.534)
           and all(v.get("content_tokens") == 0 for v in by[PLACEBO].values())
           and mine_pb["content_tokens"]["state"] == "imbalanced")

    # ---------------------------- 6. instrument sensitivity (positive control)
    print("\n-- 6. instrument-sensitivity certificate: internal consistency of the aggregates")
    certs = {c["payload"]["verdict"]: c for c in sens["certificates"]}
    oracle = certs["pass"]["payload"]["rungs"]["oracle"]
    settings = certs["pass"]["payload"]["settings"]
    n, g, l = oracle["n"], oracle["gains"], oracle["losses"]
    sr_o, sr_p = oracle["solve_rate"]["oracle_self"], oracle["solve_rate"]["placebo"]
    p_sign = sum(math.comb(g + l, i) for i in range(g, g + l + 1)) / 2 ** (g + l)
    report("oracle - placebo diff 0.366667 = (gains - losses)/n and README '+0.367, n = 30'",
           matches((g - l) / n, oracle["diff"]) and matches((g - l) / n, 0.367)
           and n == 30, "(%d - %d)/%d = %.6f" % (g, l, n, (g - l) / n))
    so, sp = round(sr_o * n), round(sr_p * n)
    report("solve rates 0.8333 / 0.4667 are whole counts that agree with gains - losses",
           matches(so / n, sr_o) and matches(sp / n, sr_p) and so - sp == g - l,
           "oracle %d/30, placebo %d/30, %d - %d = gains - losses = %d" % (so, sp, so, sp, g - l))
    report("p_sign 0.00170898 = one-sided sign test P(X >= %d | %d, 1/2)" % (g, g + l),
           matches(p_sign, oracle["p_sign"]), "recomputed %.8f" % p_sign)
    report("verdict pass: diff >= min_diff %s at the first look (n_first %s)"
           % (settings["min_diff"], settings["n_first"]),
           oracle["diff"] >= settings["min_diff"] and n == settings["n_first"]
           and oracle["verdict"] == "pass" and certs["pass"]["payload"]["verdict"] == "pass")
    fail = certs.get("fail")
    report("earlier certificate: verdict 'fail' is reason_code 'not_evaluated' "
           "(environment failure before the oracle rung), not a measurement failure",
           bool(fail) and fail["payload"]["reason_code"] == "not_evaluated"
           and "oracle" not in (fail["payload"]["rungs"] or {}))

    # ------------------------------------------------------------- summary
    print("\n== summary: %d comparisons passed, %d differ ==" % (checks["pass"], len(checks["fail"])))
    for name in checks["fail"]:
        print("  DIFFER: " + name)
    return 1 if checks["fail"] else 0


if __name__ == "__main__":
    sys.exit(main())
