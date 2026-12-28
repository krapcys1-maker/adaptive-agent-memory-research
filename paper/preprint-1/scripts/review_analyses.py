"""Analyses added in response to the six reviewer roles (registers/review_log.md).

Called from build_evidence.main(); every value it returns becomes an \\ev{} macro. It reads only public files
(data/lab/<package>/per_unit.csv and data/lab/side-runs-2026-11/*.csv). All results here are descriptive
or sensitivity analyses; none is a registered analysis.
"""
from __future__ import annotations

import collections
import csv
import math
import os

# The lab's own split, fixed in the seed-1 rule of the V6 addendum (2026-11-21) before those data:
# "transform" goals need an appliance step (clean, cool, heat). Used everywhere in the paper.
TRANSFORM = ("pick_clean_then_place_in_recep", "pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep")


def _norm_p(z: float) -> float:
    return math.erfc(abs(z) / math.sqrt(2))


def _rows(path):
    return list(csv.DictReader(open(path, encoding="utf-8")))


def _f3(x):
    return "--" if x is None else f"{x:+.3f}"


def _ci(lo, hi):
    return f"[{lo:+.3f}, {hi:+.3f}]"


def _p(p):
    if p is None:
        return "--"
    if p < 0.001:
        return f"{p:.1e}".replace("e-0", "e-")
    return f"{p:.3f}"


def run(be, progs, cells) -> dict:
    out = {}
    P = {p["key"]: p for p in progs}
    Z = be.Z95

    def mainarm(p):
        return "experience_memory" if p["key"] == "WtwoQ" else "retrieved_task"

    # ---------------------------------------------------------------- 1. type heterogeneity and transform split
    for key in ("VfiveB", "VsixQ", "WtwoQ", "HardA", "RepB", "SelfC", "RuleD"):
        p = P.get(key)
        if not p or p["status"] == be.PENDING:
            continue
        units = p["_units"]
        for a, b, tag in [(mainarm(p), "placebo", "main"), ("placebo", "none", "plnone")]:
            # transform vs other (independent strata)
            st = {}
            for name, sel in (("tr", lambda t: t in TRANSFORM), ("ot", lambda t: t not in TRANSFORM)):
                sub = {u: x for u, x in units.items() if sel(be.task_type(u))}
                c = be.contrast(sub, a, b, clusters=False)
                if c:
                    st[name] = c
            if len(st) == 2:
                dd = st["tr"]["diff"] - st["ot"]["diff"]
                se = math.sqrt(st["tr"]["se"] ** 2 + st["ot"]["se"] ** 2)
                out[f"{key}/{tag}/transform/diff"] = _f3(st["tr"]["diff"])
                out[f"{key}/{tag}/transform/n"] = str(st["tr"]["n"])
                out[f"{key}/{tag}/other/diff"] = _f3(st["ot"]["diff"])
                out[f"{key}/{tag}/other/n"] = str(st["ot"]["n"])
                out[f"{key}/{tag}/trminusot/diff"] = _f3(dd)
                out[f"{key}/{tag}/trminusot/ci"] = _ci(dd - Z * se, dd + Z * se)
                out[f"{key}/{tag}/trminusot/p"] = _p(_norm_p(dd / se) if se else None)
            # Cochran's Q across the task types (inverse-variance; types with zero SE dropped)
            ests = []
            for t, r in (p.get("by_type") or {}).items():
                sub = {u: x for u, x in units.items() if be.task_type(u) == t}
                c = be.contrast(sub, a, b, clusters=False)
                if c and c["se"] > 0:
                    ests.append((c["diff"], c["se"]))
            if len(ests) >= 2:
                w = [1 / s ** 2 for _, s in ests]
                dbar = sum(wi * d for wi, (d, _) in zip(w, ests)) / sum(w)
                q = sum(wi * (d - dbar) ** 2 for wi, (d, _) in zip(w, ests))
                df = len(ests) - 1
                out[f"{key}/{tag}/cochranQ"] = f"{q:.2f}"
                out[f"{key}/{tag}/cochranQ/df"] = str(df)
                out[f"{key}/{tag}/cochranQ/p"] = _p(_chi2_sf(q, df))

    # ---------------------------------------------------------------- 2. per-type p for the Haiku heating subgroup
    p = P.get("HardA")
    if p and p["status"] != be.PENDING:
        bt = p["by_type"]
        heat = bt["pick_heat_then_place_in_recep"]["placebo-none"]
        out["HardA/type/heat/placebo-none/pmcnemar"] = _p(heat["p_mcnemar"])
        ps = sorted(r["placebo-none"]["p_mcnemar"] for r in bt.values() if "placebo-none" in r)
        m = len(ps)
        holm = min(1.0, heat["p_mcnemar"] * (m - ps.index(heat["p_mcnemar"])))
        out["HardA/type/heat/placebo-none/pholm"] = _p(holm)
        out["HardA/type/heat/retrieved_task-none/diff"] = _f3(bt["pick_heat_then_place_in_recep"]["retrieved_task-none"]["diff"])
        # A/A: experience_memory and retrieved_task gave byte-identical prompts in this program
        aa = [(t, r["experience_memory-retrieved_task"]) for t, r in bt.items() if "experience_memory-retrieved_task" in r]
        t_max, r_max = max(aa, key=lambda x: abs(x[1]["diff"]))
        out["HardA/aa/maxtype"] = be.TYPE_SHORT[t_max]
        out["HardA/aa/maxtype/diff"] = _f3(r_max["diff"])
        out["HardA/aa/maxtype/wl"] = f"{r_max['wins']}/{r_max['losses']}"
        out["HardA/aa/maxtype/p"] = _p(r_max["p_mcnemar"])
        # input length of the first step, per arm, in the subject model's own tokens
        rows = _rows(os.path.join(be.REPO, p["source"]["per_unit"]))
        tok = collections.defaultdict(list)
        for r in rows:
            if r.get("api_step0_input_tokens"):
                tok[r["arm"]].append(float(r["api_step0_input_tokens"]))
        mean = {a: sum(v) / len(v) for a, v in tok.items()}
        for a in ("none", "placebo", "retrieved_task"):
            out[f"HardA/step0tokens/{a}"] = f"{mean[a]:.0f}"
        bp, br = mean["placebo"] - mean["none"], mean["retrieved_task"] - mean["none"]
        out["HardA/step0tokens/blockratio"] = f"{100 * (bp / br - 1):+.0f}"
        # T*=20 versus T=50 shrinkage, paired difference of differences
        u50 = collections.defaultdict(dict)
        for r in rows:
            u50[r["unit"]][r["arm"]] = 1 if r["won_step"] not in ("", None) else 0
        u20 = p["_units"]
        for a, b in (("retrieved_task", "placebo"), ("retrieved_task", "none")):
            ds = [(u20[u][a] - u20[u][b]) - (u50[u][a] - u50[u][b]) for u in u20 if a in u20[u] and b in u20[u]]
            m_, se_, ci_ = be.wald(ds, Z)
            out[f"HardA/T20minusT50/{a}-{b}/diff"] = _f3(m_)
            out[f"HardA/T20minusT50/{a}-{b}/ci"] = _ci(*ci_)

    # the same difference for the lead over no memory in every Haiku run in ALFWorld (computed after the results)
    for tag, name in (("a", "hard-v1"), ("b", "rep-t20-v1b"), ("c", "selfbank-v1"), ("d", "rule-v2")):
        p = next(x for x in progs if x.get("package") == f"autolab-alfworld-api-haiku-{name}")
        won = collections.defaultdict(dict)
        for r in _rows(os.path.join(be.REPO, p["source"]["per_unit"])):
            won[r["unit"]][r["arm"]] = int(r["solved"]) - int(r["won_step"] not in ("", None))
        ds = [x["retrieved_task"] - x["none"] for x in won.values()]
        m_, se_, ci_ = be.wald(ds, Z)
        out[f"HaikuFall/{tag}/diff"], out[f"HaikuFall/{tag}/ci"] = _f3(m_), _ci(*ci_)

    # ---------------------------------------------------------------- 3. format counters against `none` (Qwen)
    for key in ("VfiveB", "VsixQ", "WtwoQ", "HardA"):
        p = P.get(key)
        if not p or p["status"] == be.PENDING:
            continue
        rows = _rows(os.path.join(be.REPO, p["source"]["per_unit"]))
        if key == "VfiveB":
            rows = [r for r in rows if r.get("seed", "0") == "0"]
        tot = collections.defaultdict(lambda: [0, 0])
        per = collections.defaultdict(dict)
        for r in rows:
            s = int(float(r["steps"] or 0))
            k = int(float(r["untagged_not_truncated"] or 0))
            tot[r["arm"]][0] += k
            tot[r["arm"]][1] += s
            if s:
                per[r["unit"]][r["arm"]] = k / s
        for a, (k, s) in tot.items():
            out[f"{key}/untagged/{a}"] = f"{k / s:.3f}" if s else "--"
        for a in ("placebo", mainarm(p)):
            if tot[a][1] and tot["none"][1]:
                # per-step rate difference (pooled over steps), as in the packages' process tables
                out[f"{key}/untagged/{a}-none/diff"] = _f3(tot[a][0] / tot[a][1] - tot["none"][0] / tot["none"][1])

    # V6 under the V4 format rule (invalid_no_action_tag per step vs placebo, tolerance 0.03)
    p = P.get("VsixQ")
    if p and p["status"] != be.PENDING:
        rows = _rows(os.path.join(be.REPO, p["source"]["per_unit"]))
        agg = collections.defaultdict(lambda: [0, 0])
        for r in rows:
            agg[r["arm"]][0] += int(float(r["invalid_no_action_tag"] or 0))
            agg[r["arm"]][1] += int(float(r["steps"] or 0))
        for a in ("retrieved_task", "retrieved_steps", "retrieved_plan"):
            d = agg[a][0] / agg[a][1] - agg["placebo"][0] / agg["placebo"][1]
            out[f"VsixQ/v4rule/{a}/diff"] = _f3(d)
        c = be.contrast(p["_units"], "retrieved_steps", "retrieved_task", z_lab=p.get("z_lab"), clusters=False)
        out["VsixQ/retrieved_steps-retrieved_task/diff"] = _f3(c["diff"])
        out["VsixQ/retrieved_steps-retrieved_task/ci"] = _ci(*c["ci95"])

    # ---------------------------------------------------------------- 4. same-goal split (top-1 goal similarity = 1)
    for key in ("VfiveB", "VsixQ", "WtwoQ", "HardA"):
        p = P.get(key)
        if not p or p["status"] == be.PENDING:
            continue
        a = mainarm(p)
        rows = _rows(os.path.join(be.REPO, p["source"]["per_unit"]))
        exact = {}
        for r in rows:
            if r["arm"] == a and r.get("top1_similarity") not in ("", None):
                exact[r["unit"]] = float(r["top1_similarity"]) >= 0.999999
        units = p["_units"]
        n_ex = sum(1 for u in units if exact.get(u))
        out[f"{key}/samegoal/n"] = str(n_ex)
        out[f"{key}/samegoal/N"] = str(len(units))
        for name, flag in (("exact", True), ("nonexact", False)):
            sub = {u: x for u, x in units.items() if exact.get(u) is flag}
            c = be.contrast(sub, a, "placebo", clusters=False)
            if c:
                out[f"{key}/samegoal/{name}/diff"] = _f3(c["diff"])
                out[f"{key}/samegoal/{name}/ci"] = _ci(*c["ci95"])
        # within the transform / other split: exact minus non-exact, averaged over the two strata (weights = n)
        dd, wsum = 0.0, 0
        for sel in (lambda t: t in TRANSFORM, lambda t: t not in TRANSFORM):
            ce = be.contrast({u: x for u, x in units.items() if sel(be.task_type(u)) and exact.get(u)}, a, "placebo", clusters=False)
            cn = be.contrast({u: x for u, x in units.items() if sel(be.task_type(u)) and exact.get(u) is False}, a, "placebo", clusters=False)
            if ce and cn:
                w = ce["n"] + cn["n"]
                dd += w * (ce["diff"] - cn["diff"])
                wsum += w
        if wsum:
            out[f"{key}/samegoal/stratified/diff"] = _f3(dd / wsum)

    # ---------------------------------------------------------------- 5. W2 against V6 by task type
    v6, w2 = P.get("VsixQ"), P.get("WtwoQ")
    if v6 and w2 and v6["status"] != be.PENDING and w2["status"] != be.PENDING:
        mix = {t: r["n"] for t, r in w2["by_type"].items()}
        tot = sum(mix.values())
        est, var = 0.0, 0.0
        for t, n in mix.items():
            sub = {u: x for u, x in v6["_units"].items() if be.task_type(u) == t}
            c = be.contrast(sub, "retrieved_task", "placebo", clusters=False)
            est += n / tot * c["diff"]
            var += (n / tot) ** 2 * c["se"] ** 2
            cw = be.contrast({u: x for u, x in w2["_units"].items() if be.task_type(u) == t},
                             "experience_memory", "placebo", clusters=False)
            short = be.TYPE_SHORT[t]
            out[f"Wtwo/match/{short}/v6"] = _f3(c["diff"])
            out[f"Wtwo/match/{short}/w2"] = _f3(cw["diff"])
        se = math.sqrt(var)
        out["Wtwo/v6weighted/ci"] = _ci(est - Z * se, est + Z * se)
        c6 = v6["contrasts"]["retrieved_task-placebo"]
        cw = w2["contrasts"]["experience_memory-placebo"]
        d = c6["diff"] - cw["diff"]
        s = math.sqrt(c6["se"] ** 2 + cw["se"] ** 2)
        out["V6minusW2/diff"] = _f3(d)
        out["V6minusW2/p"] = _p(_norm_p(d / s))

    # ---------------------------------------------------------------- 6. TextCraft: design-effect thresholds
    p = P.get("TCB")
    if p and p["status"] != be.PENDING:
        c = p["contrasts"]["experience_memory-placebo"]
        m_, se_ = c["diff"], c["se"]
        out["TCB/deff/practical"] = f"{((m_ - 0.12) / (Z * se_)) ** 2:.1f}"
        out["TCB/deff/positive"] = f"{(m_ / (Z * se_)) ** 2:.1f}"
        rows = _rows(os.path.join(be.REPO, p["source"]["per_unit"]))
        nt = sum(int(float(r.get("no_think_answers") or 0)) for r in rows)
        na = sum(int(float(r.get("api_answers") or 0)) for r in rows)
        out["TCB/nothink"] = f"{nt:,}".replace(",", "{,}")
        out["TCB/answers"] = f"{na:,}".replace(",", "{,}")
    p = P.get("TCS")
    if p and p["status"] != be.PENDING:
        for key in ("retrieved_task-placebo", "retrieved_task-mismatched_target"):
            c = p["contrasts"][key]
            m_, se_ = c["diff"], c["se"]
            out[f"TCS/{key}/deff/practical"] = f"{((m_ - 0.12) / (Z * se_)) ** 2:.1f}"
            out[f"TCS/{key}/deff/positive"] = f"{(m_ / (Z * se_)) ** 2:.1f}"

    # ---------------------------------------------------------------- 7. D8 one-sentence convention arm (across runs)
    for key, fname, pkey in (("DeightVsix", "d8-v6.csv", "VsixQ"), ("DeightVfive", "d8-v5b-pilot.csv", "VfiveB")):
        base = P.get(pkey)
        path = os.path.join(be.REPO, be.ROOT_PACKAGES, "side-runs-2026-11", fname)
        if not base or base["status"] == be.PENDING or not os.path.exists(path):
            continue
        units = {u: dict(x) for u, x in base["_units"].items()}
        n_d8 = 0
        for r in _rows(path):
            if r["unit"] in units and r.get("seed", "0") == "0":
                units[r["unit"]]["d8"] = 1 if r["solved"] in ("1", "True", "true") else 0
                n_d8 += 1
        for name, sel in (("tr", lambda t: t in TRANSFORM), ("ot", lambda t: t not in TRANSFORM)):
            sub = {u: x for u, x in units.items() if "d8" in x and sel(be.task_type(u))}
            if not sub:
                continue
            out[f"{key}/{name}/n"] = str(len(sub))
            for a, b in (("d8", "none"), ("retrieved_task", "d8"), ("d8", "placebo")):
                c = be.contrast(sub, a, b, clusters=False)
                if c:
                    out[f"{key}/{name}/{a}-{b}/diff"] = _f3(c["diff"])
                    out[f"{key}/{name}/{a}-{b}/ci"] = _ci(*c["ci95_newcombe"])
                    out[f"{key}/{name}/{a}-{b}/p"] = _p(c["p_mcnemar"])
                    out[f"{key}/{name}/{a}-{b}/wl"] = f"{c['wins']}/{c['losses']}"

    # ---------------------------------------------------------------- 8. volunteer cells, reported separately
    for c in cells:
        cc = (c.get("contrasts") or {}).get("retrieved_task-placebo")
        if cc and c["key"] in ("BzeroThree", "BzeroSeven"):
            lo, hi = cc["ci95_newcombe"]
            out[f"{c['key']}/retrieved_task-placebo/cinc"] = _ci(lo, hi)

    # ---------------------------------------------------------------- 9. V5B net gains by type (PR #239)
    p = P.get("VfiveB")
    if p and p["status"] != be.PENDING:
        for t, r in p["by_type"].items():
            c = r.get("retrieved_task-placebo")
            if c:
                out[f"VfiveB/netgain/{be.TYPE_SHORT[t]}"] = str(c["wins"] - c["losses"])

    # ---------------------------------------------------------------- 10a. EM7 binding bootstrap, recomputed
    p = P.get("EMseven")
    if p and p["status"] != be.PENDING and p.get("registered"):
        import random
        units = p["_units"]
        order = sorted(units)
        for k, r in p["registered"]["contrasts"].items():
            a, b = [x.strip() for x in r["contrast"].split(" - ")]
            ds = [units[u][a] - units[u][b] for u in order if a in units[u] and b in units[u]]
            rng = random.Random(20261202)
            n = len(ds)
            means = sorted(sum(ds[rng.randrange(n)] for _ in range(n)) / n for _ in range(10000))
            # the registered script's percentile: linear interpolation between order statistics
            def pct(q):
                i = q * (len(means) - 1)
                j = int(i)
                return means[j] + (means[min(j + 1, len(means) - 1)] - means[j]) * (i - j)
            lo, hi = pct(0.025), pct(0.975)
            ok = abs(lo - r["ci"][0]) < 1e-9 and abs(hi - r["ci"][1]) < 1e-9
            be.check(f"TEXTCRAFT-M5-EM7: registered bootstrap interval for {a} - {b} recomputed "
                     f"(random.Random(20261202), 10000 resamples, percentile interval; units in our order)", ok,
                     f"ours [{lo:+.6f}, {hi:+.6f}] vs registered [{r['ci'][0]:+.6f}, {r['ci'][1]:+.6f}]")

    # ---------------------------------------------------------------- 10b. protocol versus START of measurement
    import json
    gaps = []
    for p in progs:
        if p["status"] == be.PENDING:
            continue
        kpath = os.path.join(be.REPO, p["source"]["knowledge"])
        runs = [json.loads(l) for l in open(kpath, encoding="utf-8") if '"kind": "run"' in l or '"kind":"run"' in l]
        runs = [x for x in runs if x.get("kind") == "run"]
        if not runs or not p.get("protocol_created_at"):
            continue
        m = runs[-1]["payload"].get("measurement") or {}
        if m.get("work_s") and m.get("finished_at"):
            from datetime import datetime, timedelta
            fin = datetime.fromisoformat(m["finished_at"].replace("Z", "+00:00"))
            start = fin - timedelta(seconds=float(m["work_s"]))
            prot = datetime.fromisoformat(p["protocol_created_at"].replace("Z", "+00:00"))
            gap = (start - prot).total_seconds() / 60
            be.check(f"{p['program']}: protocol object precedes the estimated START of measurement "
                     f"(finished_at - work_s)", gap > 0, f"protocol {gap:.0f} min before the estimated start")
            out[f"{p['key']}/protocolgap"] = f"{gap:.0f}"
            gaps.append(gap)
        else:
            out[f"{p['key']}/protocolgap"] = "not bounded"
    out["protocolgap/programs"] = str(len(gaps))
    out["protocolgap/min"] = f"{min(gaps):.0f}"
    out["protocolgap/max"] = f"{max(gaps):.0f}"

    # ---------------------------------------------------------------- 10c. instrument files: public or hash-only
    import re
    import subprocess
    files = subprocess.run(["git", "ls-files"], cwd=be.REPO, capture_output=True, text=True).stdout.splitlines()
    public = set()
    for f in files:
        fp = os.path.join(be.REPO, f)
        if os.path.isfile(fp):
            public.add(be.sha256(fp))
    # Files published with a small edit (local paths, spending figures): digest of the file the study used.
    with open(os.path.join(be.REPO, "tools", "api_studies", "MANIFEST.json"), encoding="utf-8") as f:
        edited = {v["original_sha256"] for v in json.load(f)["files"].values() if v["changed"] != "no"}
    hexre = re.compile(r"^[0-9a-f]{64}$")

    def pins(obj, acc):
        if isinstance(obj, dict):
            for k, v in obj.items():
                if isinstance(v, str) and hexre.match(v) and ("/" in k or "." in k):
                    acc[v] = k
                else:
                    pins(v, acc)
        elif isinstance(obj, list):
            for v in obj:
                pins(v, acc)
    lines = [be.HEADER, r"\begin{tabular}{@{}lrrr>{\raggedright\arraybackslash}p{0.42\textwidth}@{}}", r"\toprule",
             r"Program & Pinned & Identical & Edited & Hash-only files \\", r"\midrule"]
    for p in progs:
        if p["status"] == be.PENDING:
            continue
        kpath = os.path.join(be.REPO, p["source"]["knowledge"])
        acc = {}
        for l in open(kpath, encoding="utf-8"):
            x = json.loads(l)
            if x.get("kind") == "run":
                pins(x["payload"], acc)
        if not acc:
            continue
        pub = [h for h in acc if h in public]
        near = [h for h in acc if h not in public and h in edited]
        missing = sorted({os.path.basename(acc[h]) for h in acc if h not in public and h not in edited})
        ex = ", ".join(be.tex_escape(m) for m in missing[:4]) + (", \\dots" if len(missing) > 4 else "")
        lines.append(f"{be.tex_escape(p['program'])} & {len(acc)} & {len(pub)} & {len(near)} & {ex or '--'} \\\\")
        out[f"{p['key']}/pins/all"] = str(len(acc))
        out[f"{p['key']}/pins/public"] = str(len(pub))
        out[f"{p['key']}/pins/edited"] = str(len(near))
    lines += [r"\bottomrule", r"\end{tabular}", ""]
    be.write(os.path.join(be.OUT_TABLES, "tab_instruments.tex"), "\n".join(lines))

    # ---------------------------------------------------------------- 10d. range of games per task type
    ns = [r["n"] for p in progs if p["status"] != be.PENDING and p.get("by_type")
          and p["key"] in ("VfourQ", "VfiveB", "VsixQ", "WtwoQ", "HardA") for r in p["by_type"].values()]
    if ns:
        out["types/nmin"] = str(min(ns))
        out["types/nmax"] = str(max(ns))

    # ---------------------------------------------------------------- 11. RULE-V2: registered arm - arm contrasts
    # Plan of ALFWORLD-API-HAIKU-RULE-V2: primary retrieved_task - type_rule; conditioning retrieved_task -
    # type_rule_bare (intersection-union with the primary, same z); secondary family k = 3; descriptive rest.
    # The lab's arm - placebo verdicts are secondary. Paired Wald at the plan's z = 2.39398 and at 95%.
    p = P.get("RuleD")
    if p and p["status"] != be.PENDING:
        z_rule = 2.39398
        sesoi = 0.12

        def state(lo, hi):
            if lo >= sesoi:
                return "practical"
            if lo > 0:
                return "positive"
            if hi < 0:
                return "negative"
            if lo > -sesoi and hi < sesoi:
                return "equivalent"
            return "inconclusive"
        family = [("primary", "retrieved_task", "type_rule"),
                  ("conditioning", "retrieved_task", "type_rule_bare"),
                  ("secondary", "type_rule", "none"),
                  ("secondary", "type_rule_bare", "type_rule"),
                  ("secondary", "retrieved_self", "type_rule"),
                  ("descriptive", "type_rule_bare", "none"),
                  ("descriptive", "retrieved_self", "retrieved_task")]
        lines = [be.HEADER, r"\begin{tabular}{@{}lllrrrl@{}}", r"\toprule",
                 r"Role & Contrast & Gains/losses & Difference & 95\% Wald & Plan interval ($z=2.394$) & State \\",
                 r"\midrule"]
        for role, a, b in family:
            c = be.contrast(p["_units"], a, b, z_lab=z_rule, clusters=True)
            st = state(*c["ci_lab"])
            key = f"RuleD/rr/{a}-{b}"
            out[f"{key}/diff"] = _f3(c["diff"])
            out[f"{key}/ci"] = _ci(*c["ci95"])
            out[f"{key}/cilab"] = _ci(*c["ci_lab"])
            out[f"{key}/wl"] = f"{c['wins']}/{c['losses']}"
            out[f"{key}/p"] = _p(c["p_mcnemar"])
            out[f"{key}/state"] = st
            if c.get("ci95_floorplan"):
                out[f"{key}/cifp"] = _ci(*c["ci95_floorplan"])
            lines.append(f"{role} & {be.tex_escape(a)} $-$ {be.tex_escape(b)} & {c['wins']}/{c['losses']} & "
                         f"{_f3(c['diff'])} & {_ci(*c['ci95'])} & {_ci(*c['ci_lab'])} & {st} \\\\")
        lines += [r"\bottomrule", r"\end{tabular}", ""]
        be.write(os.path.join(be.OUT_TABLES, "tab_rule.tex"), "\n".join(lines))
        # identical units between the bare card and no memory (explains equal rt - bare and rt - none)
        out["RuleD/bare_eq_none"] = str(sum(1 for v in p["_units"].values()
                                            if v.get("type_rule_bare") == v.get("none")))

    # ---------------------------------------------------------------- 12. RT-SWAP: B1 sub-plan leakage rule
    # Registered before the main data: every registered contrast is also reported on the units WITHOUT the
    # target_in_shown_tree flag of the retrieved_task block (a bank walkthrough containing a target's full solution).
    p = P.get("TCS")
    if p and p["status"] != be.PENDING:
        rows = _rows(os.path.join(be.REPO, be.ROOT_PACKAGES, p["package"], "per_unit.csv"))
        leaked = {r["unit"] for r in rows if r["arm"] == "retrieved_task" and int(r.get("target_in_shown_tree") or 0) > 0}
        out["TCS/leak/n"] = str(len(leaked))
        sub = {u: x for u, x in p["_units"].items() if u not in leaked}
        out["TCS/noleak/n"] = str(len(sub))
        for a, b in [("retrieved_task", "placebo"), ("retrieved_task", "none"), ("retrieved_task", "mismatched_target"),
                     ("mismatched_target", "placebo")]:
            c = be.contrast(sub, a, b, clusters=False)
            out[f"TCS/noleak/{a}-{b}/diff"] = _f3(c["diff"])
            out[f"TCS/noleak/{a}-{b}/ci"] = _ci(*c["ci95"])
            out[f"TCS/noleak/{a}-{b}/wl"] = f"{c['wins']}/{c['losses']}"

    # ---------------------------------------------------------------- 10. what the cross-checks cover
    n_int = sum(1 for c in be.CHECKS if "interval reproduced" in c["check"])
    out["checks/intervals"] = str(n_int)
    out["checks/all"] = str(len(be.CHECKS))
    out["checks/other"] = str(len(be.CHECKS) - n_int)
    return out


def _chi2_sf(x: float, k: int) -> float:
    """Upper tail of the chi-square distribution (regularised incomplete gamma), no SciPy needed."""
    a = k / 2.0
    xx = x / 2.0
    if xx <= 0:
        return 1.0
    if xx < a + 1:
        s, term, n = 1.0 / a, 1.0 / a, 0
        while abs(term) > 1e-14 and n < 10000:
            n += 1
            term *= xx / (a + n)
            s += term
        return max(0.0, 1.0 - s * math.exp(-xx + a * math.log(xx) - math.lgamma(a)))
    # continued fraction
    b, c, d = xx + 1 - a, 1e300, 1.0 / (xx + 1 - a)
    h = d
    for i in range(1, 10000):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = 1e-300 if abs(d) < 1e-300 else d
        c = b + an / c
        c = 1e-300 if abs(c) < 1e-300 else c
        d = 1.0 / d
        de = d * c
        h *= de
        if abs(de - 1) < 1e-14:
            break
    return math.exp(-xx + a * math.log(xx) - math.lgamma(a)) * h
