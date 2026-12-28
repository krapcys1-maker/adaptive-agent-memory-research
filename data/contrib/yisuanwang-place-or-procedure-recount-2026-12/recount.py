#!/usr/bin/env python3
"""Independent recount, integrity check, and stress test of Result C of issue #518:
Place or procedure (gpt-6-luna, 134 ALFWorld valid_unseen games).

    python3 data/contrib/yisuanwang-place-or-procedure-recount-2026-12/recount.py

Standard library only, no model calls, no GPU. The core recount and stress tests
were written and executed before reading
data/lab/alfworld-place-or-procedure-134-luna/check.py.
"""

from __future__ import annotations

import collections
import hashlib
import json
import math
import random
import subprocess
import sys
from pathlib import Path
from statistics import fmean

STUDY_REL = Path("data") / "lab" / "alfworld-place-or-procedure-134-luna"
ARMS_MAIN = ["none", "placebo", "full", "masked", "stale", "places_only"]
ARMS_ALL = ARMS_MAIN + ["skeleton"]


def load_jsonl(path: Path) -> list[dict]:
    with path.open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def parse_unit(unit: str) -> tuple[str, str, str, str, str]:
    rep, game = unit.split("~", 1)
    folder = game.split("/")[1]
    task_type = folder.split("-", 1)[0]
    room = folder.rsplit("-", 1)[1]
    return rep, game, folder, task_type, room


def win_within(rec: dict, limit: int) -> int:
    m = rec["metrics"]
    return 1 if (bool(m["won"]) and m["won_step"] is not None and m["won_step"] <= limit) else 0


def is_odd_win(rec: dict, limit: int) -> bool:
    """Won within limit, non-lamp task, and the winning action does not move an object."""
    if not win_within(rec, limit) or "look_at" in rec["unit"]:
        return False
    ws = rec["metrics"]["won_step"]
    return not rec["actions"][ws - 1].startswith("move ")


def _betacf(a: float, b: float, x: float) -> float:
    maxit, eps, fpmin = 200, 3e-12, 1e-300
    qab, qap, qam = a + b, a + 1.0, a - 1.0
    c = 1.0
    d = 1.0 - qab * x / qap
    if abs(d) < fpmin:
        d = fpmin
    d = 1.0 / d
    h = d
    for m in range(1, maxit + 1):
        m2 = 2 * m
        aa = m * (b - m) * x / ((qam + m2) * (a + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        h *= d * c
        aa = -(a + m) * (qab + m) * x / ((a + m2) * (qap + m2))
        d = 1.0 + aa * d
        if abs(d) < fpmin:
            d = fpmin
        c = 1.0 + aa / c
        if abs(c) < fpmin:
            c = fpmin
        d = 1.0 / d
        delta = d * c
        h *= delta
        if abs(delta - 1.0) < eps:
            break
    return h


def _betainc(a: float, b: float, x: float) -> float:
    if x <= 0.0:
        return 0.0
    if x >= 1.0:
        return 1.0
    bt = math.exp(
        math.lgamma(a + b) - math.lgamma(a) - math.lgamma(b)
        + a * math.log(x) + b * math.log(1.0 - x)
    )
    if x < (a + 1.0) / (a + b + 2.0):
        return bt * _betacf(a, b, x) / a
    return 1.0 - bt * _betacf(b, a, 1.0 - x) / b


def t_cdf(t_val: float, df: int) -> float:
    x = df / (df + t_val * t_val)
    ib = _betainc(df / 2.0, 0.5, x)
    return 1.0 - 0.5 * ib if t_val >= 0 else 0.5 * ib


def t_crit(level: float, df: int) -> float:
    target = 0.5 + level / 2.0
    lo, hi = 0.0, 100.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if t_cdf(mid, df) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


def paired_ci(diffs_by_game: dict[str, float], cluster_fn, level: float = 0.95) -> dict:
    """Wider of games-independent t-interval and cluster-robust t-interval."""
    games = sorted(diffs_by_game)
    n = len(games)
    vals = [diffs_by_game[g] for g in games]
    mu = fmean(vals)

    var_g = sum((v - mu) ** 2 for v in vals) / (n - 1) if n > 1 else 0.0
    se_g = math.sqrt(var_g / n) if n > 1 else 0.0
    hw_g = t_crit(level, n - 1) * se_g if n > 1 else 0.0

    clusters: dict[str, list[float]] = collections.defaultdict(list)
    for g in games:
        clusters[cluster_fn(g)].append(diffs_by_game[g])
    c = len(clusters)
    if c > 1:
        s_j = [sum(v - mu for v in vs) / n for vs in clusters.values()]
        var_c = (c / (c - 1)) * sum(s * s for s in s_j)
        se_c = math.sqrt(var_c)
        hw_c = t_crit(level, c - 1) * se_c
    else:
        se_c, hw_c = 0.0, 0.0

    hw = max(hw_g, hw_c) if c > 1 else hw_g
    wider = "cluster" if (c > 1 and hw_c >= hw_g) else "game"
    return {
        "n_games": n,
        "n_clusters": c,
        "level": level,
        "mean": round(mu, 6),
        "low": round(mu - hw, 6),
        "high": round(mu + hw, 6),
        "hw_game": round(hw_g, 6),
        "hw_cluster": round(hw_c, 6),
        "wider": wider,
    }


def verify_replays(recs: list[dict], reps: list[dict], label: str) -> dict:
    rmap = {(r["unit"], r["arm"]): r for r in reps}
    if len(rmap) != len(recs):
        raise AssertionError(f"{label} replay count mismatch: {len(rmap)} != {len(recs)}")
    same_ok = 0
    hash_ok = 0
    checks_ok = 0
    for rec in recs:
        key = (rec["unit"], rec["arm"])
        rp = rmap.get(key)
        if rp is None:
            raise AssertionError(f"missing {label} replay receipt for {key}")
        dig = hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()
        if rp.get("record_sha256") != dig:
            raise AssertionError(f"{label} replay digest mismatch for {key}")
        hash_ok += 1
        if rp.get("same") is not True:
            raise AssertionError(f"{label} replay same!=True for {key}")
        same_ok += 1
        if all(bool(v) for v in rp.get("checks", {}).values()):
            checks_ok += 1
    return {"total": len(recs), "hash_match": hash_ok, "same_true": same_ok, "all_checks_true": checks_ok}


def run(root: Path, run_package_check: bool = True) -> dict:
    study = Path(root) / STUDY_REL
    main_recs = load_jsonl(study / "records.jsonl")
    skel_recs = load_jsonl(study / "skeleton.records.jsonl")
    main_replays = load_jsonl(study / "records.jsonl.replay.jsonl")
    skel_replays = load_jsonl(study / "skeleton.records.jsonl.replay.jsonl")
    err_recs = load_jsonl(study / "records.jsonl.errors.jsonl")

    replay_summary = {
        "main": verify_replays(main_recs, main_replays, "main"),
        "skeleton": verify_replays(skel_recs, skel_replays, "skeleton"),
    }

    by_ga: dict[tuple[str, str], dict[str, dict]] = collections.defaultdict(dict)
    game_meta: dict[str, dict[str, str]] = {}
    for rec in main_recs + skel_recs:
        rep, game, folder, task_type, room = parse_unit(rec["unit"])
        arm = rec["arm"]
        if rep in by_ga[(game, arm)]:
            raise AssertionError(f"duplicate record {(game, arm, rep)}")
        by_ga[(game, arm)][rep] = rec
        game_meta[game] = {"folder": folder, "task_type": task_type, "room": room}

    games = sorted(game_meta)
    if len(games) != 134:
        raise AssertionError(f"expected 134 games, got {len(games)}")

    prompt_mismatches = 0
    for g in games:
        for arm in ARMS_ALL:
            if len(by_ga[(g, arm)]) != 3:
                raise AssertionError(f"expected 3 repeats for {(g, arm)}")
            hashes = {r["metrics"]["prompt_sha256_step0"] for r in by_ga[(g, arm)].values()}
            if len(hashes) != 1:
                prompt_mismatches += 1

    fam_fn = lambda g: game_meta[g]["folder"]
    room_fn = lambda g: game_meta[g]["room"]

    def game_means(arm: str, limit: int = 20, reps: list[str] | None = None, drop_odd: bool = False) -> dict[str, float]:
        out = {}
        for g in games:
            recs = [by_ga[(g, arm)][rp] for rp in (reps or sorted(by_ga[(g, arm)]))]
            if drop_odd:
                out[g] = fmean(0 if is_odd_win(r, limit) else win_within(r, limit) for r in recs)
            else:
                out[g] = fmean(win_within(r, limit) for r in recs)
        return out

    def diff_map(a: dict[str, float], b: dict[str, float], subset: list[str] | None = None) -> dict[str, float]:
        gs = subset if subset is not None else sorted(a)
        return {g: a[g] - b[g] for g in gs}

    # 1. Arm totals & format check
    arm_totals = {}
    for arm in ARMS_ALL:
        recs = [r for g in games for r in by_ga[(g, arm)].values()]
        tot_steps = sum(r["metrics"]["steps"] for r in recs)
        w20 = sum(win_within(r, 20) for r in recs)
        w50 = sum(win_within(r, 50) for r in recs)
        odd20 = sum(1 for r in recs if is_odd_win(r, 20))
        arm_totals[arm] = {
            "plays": len(recs),
            "won_20": w20,
            "share_20": round(w20 / len(recs), 6),
            "won_50": w50,
            "share_50": round(w50 / len(recs), 6),
            "mean_steps": round(fmean(r["metrics"]["steps"] for r in recs), 4),
            "untagged_per_step": round(sum(r["metrics"].get("untagged_not_truncated", 0) for r in recs) / tot_steps, 6),
            "truncated_per_step": round(sum(r["metrics"].get("truncated", 0) for r in recs) / tot_steps, 6),
            "invalid_actions_per_step": round(sum(r["metrics"].get("invalid_actions", 0) for r in recs) / tot_steps, 6),
            "odd_wins_20": odd20,
        }

    gm20 = {arm: game_means(arm, 20) for arm in ARMS_ALL}
    gm50 = {arm: game_means(arm, 50) for arm in ARMS_ALL}

    # 2. Planned contrasts within 20 and 50 steps
    contrast_specs_20 = [
        ("gate_full_minus_none", "full", "none", 0.95),
        ("gate_full_minus_placebo", "full", "placebo", 0.95),
        ("PROC_full_minus_places_only", "full", "places_only", 0.975),
        ("PLACE_full_minus_masked", "full", "masked", 0.975),
        ("DOM_masked_minus_places_only", "masked", "places_only", 0.975),
        ("masked_minus_placebo_975", "masked", "placebo", 0.975),
        ("places_only_minus_placebo_975", "places_only", "placebo", 0.975),
        ("stale_minus_masked_95", "stale", "masked", 0.95),
        ("stale_minus_full_95", "stale", "full", 0.95),
        ("skeleton_minus_none_95", "skeleton", "none", 0.95),
        ("skeleton_minus_placebo_95", "skeleton", "placebo", 0.95),
        ("full_minus_skeleton_95", "full", "skeleton", 0.95),
    ]
    contrasts_20 = {
        name: paired_ci(diff_map(gm20[a], gm20[b]), fam_fn, lvl)
        for name, a, b, lvl in contrast_specs_20
    }
    contrasts_20["interaction_95"] = paired_ci(
        {g: (gm20["full"][g] - gm20["masked"][g]) - (gm20["places_only"][g] - gm20["placebo"][g]) for g in games},
        fam_fn,
        0.95,
    )

    contrasts_50 = {
        name: paired_ci(diff_map(gm50[a], gm50[b]), fam_fn, lvl)
        for name, a, b, lvl in [
            ("full_minus_none_95", "full", "none", 0.95),
            ("full_minus_placebo_95", "full", "placebo", 0.95),
            ("PROC_full_minus_places_only_975", "full", "places_only", 0.975),
            ("PLACE_full_minus_masked_975", "full", "masked", 0.975),
            ("DOM_masked_minus_places_only_975", "masked", "places_only", 0.975),
            ("full_minus_skeleton_95", "full", "skeleton", 0.95),
            ("skeleton_minus_none_95", "skeleton", "none", 0.95),
        ]
    }

    # 3. Room and task-type stress tests
    kitchen = [g for g in games if game_meta[g]["room"] == "10"]
    non_kitchen = [g for g in games if game_meta[g]["room"] != "10"]
    no_heat = [g for g in games if "heat" not in game_meta[g]["task_type"]]
    non_transform = [g for g in games if not any(k in game_meta[g]["task_type"] for k in ("heat", "cool", "clean"))]

    subgroup_checks = {}
    for label, subset in [
        ("kitchen_room_10", kitchen),
        ("non_kitchen_3_rooms", non_kitchen),
        ("without_heat", no_heat),
        ("non_transform_only", non_transform),
    ]:
        subgroup_checks[label] = {
            "n_games": len(subset),
            "full_minus_none_95": paired_ci(diff_map(gm20["full"], gm20["none"], subset), fam_fn, 0.95),
            "full_minus_placebo_95": paired_ci(diff_map(gm20["full"], gm20["placebo"], subset), fam_fn, 0.95),
            "PROC_975": paired_ci(diff_map(gm20["full"], gm20["places_only"], subset), fam_fn, 0.975),
            "PLACE_975": paired_ci(diff_map(gm20["full"], gm20["masked"], subset), fam_fn, 0.975),
            "DOM_975": paired_ci(diff_map(gm20["masked"], gm20["places_only"], subset), fam_fn, 0.975),
            "full_minus_skeleton_95": paired_ci(diff_map(gm20["full"], gm20["skeleton"], subset), fam_fn, 0.95),
            "stale_minus_masked_95": paired_ci(diff_map(gm20["stale"], gm20["masked"], subset), fam_fn, 0.95),
        }

    # 4. Shared-walkthrough connected-component & room clustering sensitivity
    parent = {g: g for g in games}

    def find(x: str) -> str:
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x

    def union(a: str, b: str) -> None:
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb

    fam_to_games: dict[str, list[str]] = collections.defaultdict(list)
    src_to_games: dict[str, list[str]] = collections.defaultdict(list)
    for g in games:
        fam_to_games[game_meta[g]["folder"]].append(g)
        for src in by_ga[(g, "full")]["pp1"]["memory_sources"]:
            src_to_games[src].append(g)
    for grp in list(fam_to_games.values()) + list(src_to_games.values()):
        for g in grp[1:]:
            union(grp[0], g)
    comp_fn = lambda g: find(g)

    clustering_checks = {}
    for name, a, b, lvl in [
        ("PROC_975", "full", "places_only", 0.975),
        ("PLACE_975", "full", "masked", 0.975),
        ("DOM_975", "masked", "places_only", 0.975),
        ("full_minus_none_95", "full", "none", 0.95),
        ("full_minus_placebo_95", "full", "placebo", 0.95),
        ("full_minus_skeleton_95", "full", "skeleton", 0.95),
        ("stale_minus_masked_95", "stale", "masked", 0.95),
    ]:
        d = diff_map(gm20[a], gm20[b])
        clustering_checks[name] = {
            "family_47": paired_ci(d, fam_fn, lvl),
            "source_component_20": paired_ci(d, comp_fn, lvl),
            "room_4": paired_ci(d, room_fn, lvl),
        }

    # 5. Carried-record (pp2+pp3 only) and odd-win sensitivity
    gm20_unc = {arm: game_means(arm, 20, reps=["pp2", "pp3"]) for arm in ARMS_ALL}
    uncarried_pp2_pp3 = {
        "full_minus_none_95": paired_ci(diff_map(gm20_unc["full"], gm20_unc["none"]), fam_fn, 0.95),
        "PROC_975": paired_ci(diff_map(gm20_unc["full"], gm20_unc["places_only"]), fam_fn, 0.975),
        "PLACE_975": paired_ci(diff_map(gm20_unc["full"], gm20_unc["masked"]), fam_fn, 0.975),
        "DOM_975": paired_ci(diff_map(gm20_unc["masked"], gm20_unc["places_only"]), fam_fn, 0.975),
    }

    gm20_no_odd = {arm: game_means(arm, 20, drop_odd=True) for arm in ARMS_ALL}
    odd_games = sorted({
        g for g in games for arm in ARMS_ALL
        if any(is_odd_win(r, 20) for r in by_ga[(g, arm)].values())
    })
    clean_games = [g for g in games if g not in set(odd_games)]
    odd_win_sensitivity = {
        "odd_win_games": odd_games,
        "odd_wins_counted_as_lost_PROC_975": paired_ci(
            diff_map(gm20_no_odd["full"], gm20_no_odd["places_only"]), fam_fn, 0.975
        ),
        "odd_wins_counted_as_lost_PLACE_975": paired_ci(
            diff_map(gm20_no_odd["full"], gm20_no_odd["masked"]), fam_fn, 0.975
        ),
        "excluding_odd_games_PROC_975": paired_ci(
            diff_map(gm20["full"], gm20["places_only"], clean_games), fam_fn, 0.975
        ),
    }

    # 6. Family sign-flip permutation test for PROC
    rng = random.Random(518)
    fam_sums = [sum(gm20["full"][g] - gm20["places_only"][g] for g in gs) for gs in fam_to_games.values()]
    obs = sum(fam_sums)
    ge = sum(abs(sum(rng.choice((-x, x)) for x in fam_sums)) >= abs(obs) for _ in range(20000))
    proc_perm_p = round((ge + 1) / 20001, 6)

    # 7. Package check.py (run after independent recount)
    pkg_check = None
    if run_package_check:
        cp = subprocess.run(
            [sys.executable, str(study / "check.py")],
            capture_output=True,
            text=True,
            check=False,
        )
        pkg_check = {
            "returncode": cp.returncode,
            "last_line": (cp.stdout.strip().splitlines() or ["no output"])[-1],
        }

    return {
        "study": STUDY_REL.as_posix(),
        "input_digests": {
            "records_jsonl_sha256": sha256_file(study / "records.jsonl"),
            "skeleton_records_jsonl_sha256": sha256_file(study / "skeleton.records.jsonl"),
            "errors_jsonl_rows": len(err_recs),
        },
        "integrity": {
            "n_games": len(games),
            "n_families": len(fam_to_games),
            "n_rooms": len({m["room"] for m in game_meta.values()}),
            "distinct_source_walkthroughs": len(src_to_games),
            "shared_source_walkthroughs_across_families": sum(
                1 for gs in src_to_games.values() if len({game_meta[g]["folder"] for g in gs}) > 1
            ),
            "prompt_sha256_step0_mismatches": prompt_mismatches,
            "carried_main_records": sum(1 for r in main_recs if r.get("carried")),
            "replays": replay_summary,
        },
        "arm_totals": arm_totals,
        "contrasts_20": contrasts_20,
        "contrasts_50": contrasts_50,
        "subgroup_checks_20": subgroup_checks,
        "clustering_checks_20": clustering_checks,
        "uncarried_pp2_pp3_20": uncarried_pp2_pp3,
        "odd_win_sensitivity_20": odd_win_sensitivity,
        "proc_family_signflip_p": proc_perm_p,
        "package_check": pkg_check,
    }


def main() -> None:
    args = [a for a in sys.argv[1:] if a != "--write"]
    root = Path(args[0]).resolve() if args else Path(__file__).resolve().parents[3]
    result = run(root, run_package_check=True)
    if "--write" in sys.argv[1:]:
        out_path = Path(__file__).resolve().parent / "output.json"
        out_path.write_text(json.dumps(result, indent=2, sort_keys=False) + "\n", encoding="utf-8")
    else:
        print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
