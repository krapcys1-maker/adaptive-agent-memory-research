"""Analysis of the place-or-procedure test, fixed before the data (../PLACE_PLAN.md). Python and scipy only.

    python place_analysis.py pilot --manifest pilot.manifest.json --records pilot.jsonl --ledger <study ledger>
    python place_analysis.py main --manifest main.manifest.json --records records.jsonl --out report.json

Both read only records made under the given manifest, and both need the replay receipt `<records>.replay.jsonl`
(place_agent.py replay): every record played again in the game, with the same result. `main` counts only complete
repeats (all 134 games x 6 arms), takes per game the share of those repeats won within the manifest's primary limit,
and applies the gate, the three primary contrasts and the reading table of the plan. Decisions use unrounded values.
Everything else it prints is secondary and carries no verdict.

    python place_analysis.py skeleton --main-manifest M --main-records R --manifest SK --records SKR [--out F]

The extra question (the empty skeleton): pairs each skeleton game with the same game and repeat of the main run's
`none`, `placebo` and `full`; only repeats complete in both runs; the reading is marked INTERIM until all are.
"""
from __future__ import annotations

import argparse
import collections
import csv
import hashlib
import json
import math
import os
import random
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
ARMS = ("none", "placebo", "full", "masked", "stale", "places_only")
N_GAMES = 134
PILOT_GAMES, PILOT_ALL_ARMS = 20, 10
STOP_USD, RESERVE_USD, SAFETY = 38.0, 1.0, 1.2
SMALL = 0.10                                   # "either is enough": both primary contrasts shown below 10 points
SHARE_MIN_GAIN = 0.05                          # shares only when full - placebo is shown above 5 points
TYPE_VERB = {"pick_cool_then_place_in_recep": "cool", "pick_heat_then_place_in_recep": "heat",
             "pick_clean_then_place_in_recep": "clean"}


def tq(p: float, df: int) -> float:
    from scipy import stats
    return float(stats.t.ppf(p, df))


def read_jsonl(path: str) -> list:
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def task_of(rec: dict) -> str:
    return rec["unit"].split("~", 1)[1]


def family(task: str) -> str:
    """Goal and room: the task folder without the trial."""
    return task.split("/")[1]


def ttype(task: str) -> str:
    return family(task).split("-")[0]


def won_within(rec: dict, limit: int) -> int:
    m = rec["metrics"]
    return int(bool(m["won"]) and m["won_step"] is not None and m["won_step"] <= limit)


def record_sha(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


# --- manifest, records, replay -------------------------------------------------------------------------------------
def load_manifest(path: str) -> dict:
    with open(path, encoding="utf-8") as f:
        doc = json.load(f)
    body = {k: v for k, v in doc.items() if k != "sha256"}
    if doc.get("sha256") != hashlib.sha256(json.dumps(body, sort_keys=True).encode()).hexdigest():
        sys.exit(f"{path} was changed after it was made")
    return doc


def check_data(doc: dict, need_analysis: bool) -> list:
    """The data files (and for the main run this analysis) are the ones the manifest froze."""
    now = {"games_sha256": sha_file(os.path.join(DATA, "unseen_games.json")),
           "table_sha256": sha_file(os.path.join(DATA, "unseen_blocks.csv"))}
    if need_analysis:
        now["analysis_sha256"] = sha_file(os.path.abspath(__file__))
    return [f"{k} differs from the manifest" for k, v in now.items() if doc.get(k) != v]


def sha_file(path: str) -> str:
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def good_records(doc: dict, records: str) -> tuple:
    """({(unit, arm): record} of the manifest's jobs, problems). One success per job; a job with two successes, a
    record of another manifest or of a job outside it is a problem."""
    jobs = {(j["unit"], j["arm"]) for j in doc["jobs"]}
    out, problems = {}, []
    for r in read_jsonl(records):
        k = (r.get("unit"), r.get("arm"))
        if r.get("manifest_sha256") != doc["sha256"]:
            problems.append(f"record of another manifest: {k}")
        elif k not in jobs:
            problems.append(f"record outside the manifest: {k}")
        elif "error" in r:
            continue
        elif k in out:
            problems.append(f"two successes of one job: {k}")
        else:
            out[k] = r
    return out, problems


def replay_receipt(recs: dict, records: str) -> tuple:
    """({record_sha256: replay line}, problems): every record replayed, the same win step every time."""
    rp = {x["record_sha256"]: x for x in read_jsonl(records + ".replay.jsonl")}
    problems = []
    for k, r in recs.items():
        x = rp.get(record_sha(r))
        if x is None:
            problems.append(f"not replayed: {k}")
        elif not x["same"]:
            problems.append(f"replay differs: {k}")
    return rp, problems


def complete(doc: dict, recs: dict) -> tuple:
    """({repeat: {(task, arm): record}} of the complete repeats only, list of incomplete repeat numbers)."""
    by = collections.defaultdict(list)
    for j in doc["jobs"]:
        by[j["repeat"]].append(j)
    full, partial = {}, []
    for rep, jobs in sorted(by.items()):
        if all((j["unit"], j["arm"]) in recs for j in jobs):
            full[rep] = {(j["task"], j["arm"]): recs[(j["unit"], j["arm"])] for j in jobs}
        else:
            partial.append(rep)
    return full, partial


def per_game(reps: dict, limit: int, score=None) -> dict:
    """{task: {arm: mean over complete repeats}}."""
    score = score or (lambda r: won_within(r, limit))
    out = collections.defaultdict(dict)
    tasks = {t for d in reps.values() for t, _ in d}
    for t in tasks:
        for a in ARMS:
            vals = [score(d[(t, a)]) for d in reps.values()]
            out[t][a] = sum(vals) / len(vals)
    return out


# --- intervals -----------------------------------------------------------------------------------------------------
def interval(diffs: dict, level: float) -> dict:
    """Mean of per-game differences; the wider of the t interval over games and the interval clustered by family.
    Values are not rounded: decisions read them as they are."""
    tasks = sorted(diffs)
    n = len(tasks)
    d = [diffs[t] for t in tasks]
    mean = sum(d) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in d) / (n - 1)) if n > 1 else float("nan")
    se_g = sd / math.sqrt(n)
    fam = collections.defaultdict(float)
    for t in tasks:
        fam[family(t)] += diffs[t] - mean
    g = len(fam)
    se_c = math.sqrt(g / (g - 1) * sum(v * v for v in fam.values())) / n if g > 1 else float("nan")
    q = 0.5 + level / 2
    hw_g, hw_c = tq(q, n - 1) * se_g, tq(q, g - 1) * se_c
    hw = max(hw_g, hw_c)
    return {"mean": mean, "low": mean - hw, "high": mean + hw, "n_games": n, "n_families": g,
            "half_width_games": hw_g, "half_width_families": hw_c, "level": level}


def contrast(pg: dict, a: str, b: str, level: float, keep=None) -> dict:
    diffs = {t: v[a] - v[b] for t, v in pg.items() if keep is None or keep(t)}
    if len(diffs) < 3:
        return {"contrast": f"{a} - {b}", "n_games": len(diffs), "mean": None, "low": None, "high": None}
    return {"contrast": f"{a} - {b}", **interval(diffs, level)}


def sign(c: dict) -> str:
    if c.get("low") is None or math.isnan(c["low"]):
        return "too few games"
    return "above 0" if c["low"] > 0 else "below 0" if c["high"] < 0 else "not shown"


def rounded(x):
    if isinstance(x, float):
        return round(x, 4)
    if isinstance(x, dict):
        return {k: rounded(v) for k, v in x.items()}
    if isinstance(x, list):
        return [rounded(v) for v in x]
    return x


def reading(gate_none: dict, gate_placebo: dict, place: dict, proc: dict, dom: dict, masked_pl: dict,
            places_pl: dict) -> str:
    """The reading table of the plan, first matching row."""
    if sign(gate_none) != "above 0" or sign(gate_placebo) != "above 0":
        return "no gain to split"
    sp, sr, sd = sign(place), sign(proc), sign(dom)
    if "below 0" in (sp, sr):
        return "open (a primary contrast is below 0)"
    if sp == "above 0" and sr == "above 0":
        return "both: each adds to the other"
    if sp == "above 0" and sd == "below 0":
        return "mainly the place"
    if sr == "above 0" and sd == "above 0":
        return "mainly the procedure"
    if (place["high"] < SMALL and proc["high"] < SMALL and sign(masked_pl) == "above 0"
            and sign(places_pl) == "above 0"):
        return "either one is enough"
    return "open"


def shares(pg: dict, draws: int = 10000, seed: int = 0) -> dict:
    """(arm - placebo)/(full - placebo), bootstrap over families (the games of one family drawn together)."""
    fams = collections.defaultdict(list)
    for t in sorted(pg):
        fams[family(t)].append(t)
    names = sorted(fams)

    def ratio(fs, arm):
        ts = [t for f in fs for t in fams[f]]
        num = sum(pg[t][arm] - pg[t]["placebo"] for t in ts)
        den = sum(pg[t]["full"] - pg[t]["placebo"] for t in ts)
        return num / den if den > 0 else float("nan")

    rng = random.Random(seed)
    samples = [[rng.choice(names) for _ in names] for _ in range(draws)]
    out = {}
    for arm in ("masked", "places_only", "stale"):
        point = ratio(names, arm)
        boot = sorted(x for x in (ratio(s, arm) for s in samples) if not math.isnan(x))
        if not boot:
            out[arm] = {"share": None, "low": None, "high": None, "draws": 0}
            continue
        lo, hi = boot[int(0.025 * len(boot))], boot[int(0.975 * len(boot)) - 1]
        out[arm] = {"share": None if math.isnan(point) else point, "low": lo, "high": hi, "draws": len(boot)}
    return out


# --- mechanism, from the replayed observations ---------------------------------------------------------------------
def rtype(name: str) -> str:
    return re.sub(r"\s*\d+$", "", name.strip()).replace(" ", "").lower()


def first_goto_right(rec: dict, obs: list, holding: set) -> int:
    """1 if the first `go to` the game accepted ("You arrive at") went to a receptacle type that holds the object at the
    start; 0 otherwise, also when the episode has no such step (every episode stays in the denominator)."""
    for act, o in zip(rec["actions"], obs):
        if act.startswith("go to ") and o.lower().startswith("you arrive at"):
            return int(rtype(act[len("go to "):]) in holding)
    return 0


def failure(rec: dict, obs: list, target: str, task_type: str, limit: int) -> str:
    """Why an episode was not won within `limit` steps, from what the game answered, step by step:
    - never took the object: no "You pick up the <object> N";
    - two-object games: took only one of the two (one object number picked up);
    - cool / heat / clean: no "You cool (heat, clean) the <object> N" after the first pick-up of the object;
    - look at an object in light: no "You turn on the ...lamp" after the first pick-up;
    - otherwise: took it (and did the step), did not finish."""
    if won_within(rec, limit):
        return "won"
    seen = [o.lower() for o in obs[:limit]]
    pick = re.compile(rf"you pick up the {re.escape(target)} (\d+)")
    picks = [(i, m.group(1)) for i, o in enumerate(seen) for m in [pick.search(o)] if m]
    if not picks:
        return "never took the object"
    first = picks[0][0]
    if task_type == "pick_two_obj_and_place" and len({n for _, n in picks}) < 2:
        return "took only one of the two objects"
    verb = TYPE_VERB.get(task_type)
    if verb and not any(re.search(rf"you {verb} the {re.escape(target)} \d+", o) for o in seen[first + 1:]):
        return "took it, no step of the task type"
    if task_type == "look_at_obj_in_light" and not any(re.search(r"you turn on the \w*lamp", o)
                                                       for o in seen[first + 1:]):
        return "took it, no step of the task type"
    return "took it, did the step, did not finish"


def stale_misleading(rec: dict, holding: set) -> int:
    """1 if the stale block moved a place that holds this game's object type to one that does not."""
    for item in rec["metrics"].get("place_stale_places") or []:
        for c in item:
            if rtype(c["P"]) in holding and rtype(c["shown_as"]) not in holding:
                return 1
    return 0


def load_games() -> dict:
    with open(os.path.join(DATA, "unseen_games.json"), encoding="utf-8") as f:
        return {g["task"]: g for g in json.load(f)["games"]}


def load_pair_facts() -> dict:
    with open(os.path.join(DATA, "unseen_blocks.csv"), encoding="utf-8", newline="") as f:
        return {r["task"]: {"place_right": int(r["place_right"]), "same_object": int(r["same_object"])}
                for r in csv.DictReader(f) if r["arm"] == "retrieved_task"}


def ledger_spent(path: str) -> float:
    """Settled spend plus every open reservation of the study ledger (place_agent.py writes it)."""
    reserved, settled = {}, 0.0
    for x in read_jsonl(path):
        if x["kind"] == "reserve":
            reserved[x["id"]] = x["usd"]
        elif x["kind"] == "settle":
            reserved.pop(x["id"], None)
            settled += x["usd"]
    return settled + sum(reserved.values())


# --- commands ------------------------------------------------------------------------------------------------------
def cmd_main(a) -> int:
    doc = load_manifest(a.manifest)
    if doc["fake"] or doc["games"] != "unseen":
        sys.exit("the analysis reads only a real run of the 134 games")
    recs, problems = good_records(doc, a.records)
    problems += check_data(doc, need_analysis=True)
    for r in range(1, doc["repeats"] + 1):
        mine = {(j["task"], j["arm"]) for j in doc["jobs"] if j["repeat"] == r}
        if len(mine) != N_GAMES * len(ARMS) or len({t for t, _ in mine}) != N_GAMES:
            problems.append(f"repeat {r} of the manifest is not 134 games x 6 arms")
    rp, rproblems = replay_receipt(recs, a.records)
    if problems or rproblems:
        sys.exit("no analysis: " + "; ".join((problems + rproblems)[:10]))
    reps, partial = complete(doc, recs)
    if not reps:
        sys.exit(f"no complete repeat (incomplete: {partial}); no reading, as the plan says")
    games, facts = load_games(), load_pair_facts()
    primary = doc["primary_steps"]
    other = 50 if primary == 20 else 20
    pg = per_game(reps, primary)
    if set(pg) != set(games):
        sys.exit("the records do not cover the 134 games of unseen_games.json")
    gate_n = contrast(pg, "full", "none", 0.95)
    gate_p = contrast(pg, "full", "placebo", 0.95)
    place = contrast(pg, "full", "masked", 0.975)
    proc = contrast(pg, "full", "places_only", 0.975)
    dom = contrast(pg, "masked", "places_only", 0.975)
    m_pl = contrast(pg, "masked", "placebo", 0.975)
    p_pl = contrast(pg, "places_only", "placebo", 0.975)
    rep = {"manifest_sha256": doc["sha256"], "player": doc["player"], "primary_steps": primary,
           "complete_repeats": sorted(reps), "incomplete_repeats": partial,
           "wins_within_primary": {arm: sum(v[arm] for v in pg.values()) for arm in ARMS},
           "gate_full_minus_none": {**gate_n, "sign": sign(gate_n)},
           "gate_full_minus_placebo": {**gate_p, "sign": sign(gate_p)},
           "PLACE": {**place, "sign": sign(place)}, "PROC": {**proc, "sign": sign(proc)},
           "DOM": {**dom, "sign": sign(dom)},
           "masked_minus_placebo": {**m_pl, "sign": sign(m_pl)},
           "places_only_minus_placebo": {**p_pl, "sign": sign(p_pl)},
           "reading": reading(gate_n, gate_p, place, proc, dom, m_pl, p_pl)}
    sec = {}
    gate_passed = sign(gate_n) == "above 0" and sign(gate_p) == "above 0"
    if gate_passed and gate_p["low"] > SHARE_MIN_GAIN:
        sec["shares"] = shares(pg)
    else:
        sec["shares"] = "not computed: the gate failed or full - placebo is not shown above 5 points"
    sec["stale_minus_masked"] = contrast(pg, "stale", "masked", 0.95)
    any_rep = reps[min(reps)]
    misl = {t: stale_misleading(any_rep[(t, "stale")], set(games[t]["holding"])) for t in pg}
    for name, keep in (("stale_misleading", lambda t: misl[t] == 1), ("stale_not_misleading", lambda t: misl[t] == 0)):
        sec[name] = {"n": sum(keep(t) for t in pg), "stale - masked": contrast(pg, "stale", "masked", 0.95, keep),
                     "stale - full": contrast(pg, "stale", "full", 0.95, keep)}
    cells = {}
    for om in (0, 1):
        for pr in (0, 1):
            keep = (lambda o, p: lambda t: (facts[t]["same_object"] >= 1) == o
                    and (facts[t]["place_right"] >= 1) == p)(om, pr)
            cells[f"object_match={om},place_right={pr}"] = {
                "n": sum(keep(t) for t in pg), "PLACE": contrast(pg, "full", "masked", 0.95, keep),
                "PROC": contrast(pg, "full", "places_only", 0.95, keep)}
    sec["object_match_x_place_right"] = cells
    sec["object_match_x_place_right_note"] = "observational: these cells are not randomised"
    pg_o = per_game(reps, other)
    sec[f"within_{other}"] = {f"{x} - {y}": contrast(pg_o, x, y, 0.95) for x, y in
                              (("full", "none"), ("full", "placebo"), ("full", "masked"), ("full", "places_only"),
                               ("masked", "places_only"), ("masked", "placebo"), ("places_only", "placebo"),
                               ("stale", "masked"))}
    sec["against_none"] = {arm: contrast(pg, arm, "none", 0.95) for arm in ARMS if arm != "none"}
    sec["wins_per_arm"] = {f"within_{lim}": {arm: {"won": sum(won_within(d[(t, arm)], lim) for d in reps.values()
                                                              for t in pg), "episodes": len(reps) * len(pg)}
                                             for arm in ARMS} for lim in (20, 50)}
    by_type = collections.defaultdict(list)
    for t in pg:
        by_type[ttype(t)].append(t)
    sec["by_type_wins_within_primary"] = {ty: {arm: sum(pg[t][arm] for t in ts) / len(ts) for arm in ARMS}
                                          for ty, ts in sorted(by_type.items())}
    krooms = {family(t).rsplit("-", 1)[1] for t in pg if ttype(t) in ("pick_cool_then_place_in_recep",
                                                                       "pick_heat_then_place_in_recep")}
    sec["kitchen_rooms"] = sorted(krooms)
    for name, keep in (("kitchen", lambda t: family(t).rsplit("-", 1)[1] in krooms),
                       ("other rooms", lambda t: family(t).rsplit("-", 1)[1] not in krooms)):
        sec[name] = {"n": sum(keep(t) for t in pg), "PLACE": contrast(pg, "full", "masked", 0.95, keep),
                     "PROC": contrast(pg, "full", "places_only", 0.95, keep),
                     "DOM": contrast(pg, "masked", "places_only", 0.95, keep)}
    mech, fails = collections.defaultdict(list), collections.defaultdict(collections.Counter)
    for d in reps.values():
        for (t, arm), r in d.items():
            g, obs = games[t], rp[record_sha(r)]["observations"]
            mech[arm].append(first_goto_right(r, obs, set(g["holding"])))
            fails[arm][failure(r, obs, g["target"], ttype(t), primary)] += 1
    sec["first_goto_right_place"] = {arm: {"share": sum(v) / len(v), "n": len(v)} for arm, v in mech.items()}
    sec["descriptive_only"] = ("first_goto_right_place, failures_within_primary, process and by_type are counts "
                               "and shares without intervals")
    sec["failures_within_primary"] = {arm: dict(c) for arm, c in fails.items()}
    sec["process"] = {}
    for arm in ARMS:
        rs = [d[(t, arm)] for d in reps.values() for t in pg]
        steps = sum(r["metrics"]["steps"] for r in rs)
        sec["process"][arm] = {"invalid_share": sum(r["metrics"]["invalid_actions"] for r in rs) / max(1, steps),
                               "mean_steps": steps / len(rs)}
    rep["secondary"] = sec
    rep["cost_usd_records"] = sum(r["metrics"].get("cost_usd", 0) for r in recs.values())
    rep["cost_usd_errors"] = sum(r.get("cost_usd", 0) for r in read_jsonl(a.records) if "error" in r)
    text = json.dumps(rounded(rep), indent=1)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    print(text)
    return 0


def rates(by: dict, limit: int) -> dict:
    """Wins of `none` and `full` within `limit` steps on the pilot games that played both."""
    games = sorted({task_of(r) for r in by.get("none", [])} & {task_of(r) for r in by.get("full", [])})
    w = {arm: {task_of(r): won_within(r, limit) for r in by.get(arm, [])} for arm in ("none", "full")}
    n = len(games)
    none, full = sum(w["none"][t] for t in games), sum(w["full"][t] for t in games)
    return {"games": n, "none": none, "full": full, "gap_games": full - none,
            "floor_ok": 3 <= none, "none_not_too_high": none <= 12, "ceiling_ok": full <= 17, "gap_ok": full - none >= 2}


def all_ok(r: dict) -> bool:
    return r["games"] == PILOT_GAMES and r["floor_ok"] and r["none_not_too_high"] and r["ceiling_ok"] and r["gap_ok"]


def primary_limit(r20: dict, r50: dict):
    """20 if every criterion holds within 20 steps. 50 only if within 20 steps the floor alone fails (none below 3,
    the rest holds) and every criterion holds within 50. Otherwise None: this player fails the pilot."""
    if all_ok(r20):
        return 20
    floor_only = r20["games"] == PILOT_GAMES and not r20["floor_ok"] and r20["ceiling_ok"] and r20["gap_ok"]
    return 50 if floor_only and all_ok(r50) else None


def cost_per_repeat(by: dict) -> float:
    """134 games x the sum over arms of the pilot's mean cost of an episode of that arm, x the safety factor."""
    return SAFETY * N_GAMES * sum(sum(r["metrics"]["cost_usd"] for r in by[arm]) / len(by[arm]) for arm in ARMS)


def cmd_pilot(a) -> int:
    """The pilot criteria of the plan for one candidate player, and the repeats the money allows. 0: passes."""
    doc = load_manifest(a.manifest)
    if doc["games"] != "pilot":
        sys.exit("not a pilot manifest")
    recs, problems = good_records(doc, a.records)
    _rp, rproblems = replay_receipt(recs, a.records)
    jobs = {(j["unit"], j["arm"]) for j in doc["jobs"]}
    missing = sorted(jobs - set(recs))
    by = collections.defaultdict(list)
    for r in recs.values():
        by[r["arm"]].append(r)
    problems += check_data(doc, need_analysis=False)
    out = {"manifest_sha256": doc["sha256"], "player": doc["player"], "fake": doc["fake"], "episodes": len(recs),
           "jobs": len(jobs), "missing": len(missing), "problems": problems[:10],
           "replay_problems": rproblems[:10], "arms": {}}
    fmt = (not missing and not problems and not rproblems and not doc["fake"] and doc["keep_prompts"]
           and len(jobs) == PILOT_ALL_ARMS * len(ARMS) + (PILOT_GAMES - PILOT_ALL_ARMS) * 2)
    for arm in ARMS:
        rs = by.get(arm, [])
        steps = sum(r["metrics"]["steps"] for r in rs)
        adm = 1 - sum(r["metrics"]["invalid_actions"] for r in rs) / max(1, steps)
        out["arms"][arm] = {"games": len(rs), "won_20": sum(won_within(r, 20) for r in rs),
                            "won_50": sum(won_within(r, 50) for r in rs), "admissible_share": round(adm, 4),
                            "mean_cost_usd": round(sum(r["metrics"]["cost_usd"] for r in rs) / max(1, len(rs)), 6),
                            "mean_input_tokens_per_step": round(sum(r["metrics"]["usage"]["input"] for r in rs)
                                                                / max(1, steps), 1)}
        fmt = fmt and bool(rs) and adm >= 0.95
    r20, r50 = rates(by, 20), rates(by, 50)
    primary = primary_limit(r20, r50)
    ledger = doc.get("ledger") or a.ledger
    if a.ledger and os.path.abspath(a.ledger) != os.path.abspath(ledger):
        sys.exit("--ledger is not the manifest's ledger")
    spent = ledger_spent(ledger)
    left = STOP_USD - spent - RESERVE_USD
    unmetered = sum(r["metrics"]["usage"].get("unmetered", 0) + r["metrics"]["usage"].get("open_reservations", 0)
                    for r in recs.values())
    c = cost_per_repeat(by) if all(by.get(arm) for arm in ARMS) and not unmetered else float("inf")
    reps = max([r for r in (3, 2, 1) if r * c <= left] or [0])
    out.update(within_20=r20, within_50=r50, format_ok=fmt, primary_steps=primary,
               cost_per_repeat_with_safety=round(c, 4) if math.isfinite(c) else None,
               study_spent=round(spent, 4), money_left_for_main=round(left, 4), repeats=reps,
               projected_main_usd=round(reps * c, 4) if math.isfinite(c) else None,
               unmetered_or_open=unmetered, passes=bool(fmt and primary and reps >= 1))
    if a.out:
        out.update(ledger=os.path.abspath(ledger), records_sha256=sha_file(a.records),
                   replay_sha256=sha_file(a.records + ".replay.jsonl") if os.path.exists(a.records + ".replay.jsonl")
                   else None, analysis_sha256=sha_file(os.path.abspath(__file__)))
        out["sha256"] = hashlib.sha256(json.dumps(out, sort_keys=True).encode()).hexdigest()
        if os.path.exists(a.out):
            sys.exit(f"{a.out} exists: a pilot decision is never made twice")
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            json.dump(out, f, indent=1)
    print(json.dumps(out, indent=1))
    return 0 if out["passes"] else 1


# --- the extra question: an empty skeleton -------------------------------------------------------------------------
def skeleton_reading(sk_none: dict, sk_pl: dict, full_sk: dict) -> str:
    """Written before any result (PLACE_PLAN.md, extra question). `form alone helps` when the skeleton beats filler of
    the same length; `no sign that form alone helps` when it does not and both its intervals end under 10 points;
    otherwise open. A second sentence says whether the content adds to the form. Amended after review I1: `form
    alone helps` needs the skeleton above both the empty prompt and the filler; above only one of them, the form is
    not shown to help."""
    if sk_pl["low"] > 0 and sk_none["low"] > 0:
        head = "form alone helps (the empty skeleton beats both no block and filler of the same length)"
    elif sk_pl["low"] > 0:
        head = "the skeleton beats filler but not the empty prompt: form not shown to help"
    elif sk_none["low"] > 0:
        head = "the skeleton beats the empty prompt but not filler: form not shown to help"
    elif sk_pl["high"] < 0.10 and sk_none["high"] < 0.10:
        head = "no sign that form alone helps (both upper ends under 10 points)"
    else:
        head = "open"
    tail = "content adds to the form" if full_sk["low"] > 0 else "content beyond the form not shown"
    return f"{head}; {tail}"


def cmd_skeleton(a) -> int:
    main_doc, sk_doc = load_manifest(a.main_manifest), load_manifest(a.manifest)
    if sk_doc["games"] != "skeleton" or main_doc["games"] != "unseen" or main_doc["fake"] or sk_doc["fake"]:
        sys.exit("the extra analysis reads a real main run and a real skeleton run")
    # the runner, the plan and the analysis differ by necessity (the skeleton code and section came after the main
    # manifest); everything the episodes depend on must be the same
    same = ("player", "primary_steps", "max_steps", "format_reminder", "repeats", "pilot_decisions_sha256",
            "game_files_sha256", "games_sha256", "table_sha256", "bank_sha256", "v6_agent_sha256", "ledger",
            "rule_agent_sha256", "stale_blocks_sha256", "placebo_sha256", "keep_prompts")
    problems = [f"{k} differs between the two manifests" for k in same if main_doc.get(k) != sk_doc.get(k)]
    if sk_doc.get("main_manifest_sha256") != main_doc["sha256"]:
        problems.append("the skeleton manifest was made with another main manifest")
    main_recs, p1 = good_records(main_doc, a.main_records)
    sk_recs, p2 = good_records(sk_doc, a.records)
    _, r1 = replay_receipt(main_recs, a.main_records)
    _, r2 = replay_receipt(sk_recs, a.records)
    problems += p1 + p2 + r1 + r2 + check_data(sk_doc, need_analysis=True)
    if problems:
        sys.exit("no analysis: " + "; ".join(problems[:10]))
    main_reps, main_partial = complete(main_doc, main_recs)
    sk_reps, sk_partial = complete(sk_doc, sk_recs)
    reps = sorted(set(main_reps) & set(sk_reps))
    if not reps:
        sys.exit("no repeat complete in both runs; no reading")
    final = not main_partial and not sk_partial
    out = {"main_manifest_sha256": main_doc["sha256"], "manifest_sha256": sk_doc["sha256"], "repeats": reps,
           "incomplete_repeats": {"main": main_partial, "skeleton": sk_partial},
           "status": "final" if final else "interim: not every repeat is complete in both runs"}
    for lim in (sk_doc["primary_steps"], 50 if sk_doc["primary_steps"] == 20 else 20):
        pg = collections.defaultdict(dict)
        for t in {t for t, _ in main_reps[reps[0]]}:
            for arm, src in (("none", main_reps), ("placebo", main_reps), ("full", main_reps), ("skeleton", sk_reps)):
                vals = [won_within(src[r][(t, arm)], lim) for r in reps]
                pg[t][arm] = sum(vals) / len(vals)
        if len(pg) != N_GAMES:
            sys.exit("the runs do not cover the 134 games")
        c = {"skeleton_minus_none": contrast(pg, "skeleton", "none", 0.95),
             "skeleton_minus_placebo": contrast(pg, "skeleton", "placebo", 0.95),
             "full_minus_skeleton": contrast(pg, "full", "skeleton", 0.95)}
        res = {"wins": {arm: sum(v[arm] for v in pg.values()) for arm in ("none", "placebo", "full", "skeleton")},
               "contrasts": {k: {**v, "sign": sign(v)} for k, v in c.items()},
               "by_type": {ty: {arm: sum(pg[t][arm] for t in pg if ttype(t) == ty) / sum(ttype(t) == ty for t in pg)
                                for arm in ("none", "placebo", "full", "skeleton")} for ty in sorted({ttype(t) for t in pg})}}
        if lim == sk_doc["primary_steps"]:
            res["reading"] = ("" if final else "INTERIM: ") + skeleton_reading(c["skeleton_minus_none"], c["skeleton_minus_placebo"],
                                              c["full_minus_skeleton"])
            out["primary"] = {"steps": lim, **res}
        else:
            out["other_limit"] = {"steps": lim, **res}
    text = json.dumps(rounded(out), indent=1)
    print(text)
    if a.out:
        with open(a.out, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="place_analysis.py")
    sub = p.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("pilot")
    s.add_argument("--manifest", required=True)
    s.add_argument("--records", required=True)
    s.add_argument("--ledger", default=None, help="the study ledger (an old manifest without one)")
    s.add_argument("--out", default=None, help="write the pilot decision here (the main manifest is made from it)")
    s = sub.add_parser("main")
    s.add_argument("--manifest", required=True)
    s.add_argument("--records", required=True)
    s.add_argument("--out", default=None)
    s = sub.add_parser("skeleton", help="the extra question: the empty skeleton against none, placebo and full")
    s.add_argument("--main-manifest", required=True)
    s.add_argument("--main-records", required=True)
    s.add_argument("--manifest", required=True)
    s.add_argument("--records", required=True)
    s.add_argument("--out", default=None)
    a = p.parse_args(argv)
    return {"pilot": cmd_pilot, "main": cmd_main, "skeleton": cmd_skeleton}[a.cmd](a)


if __name__ == "__main__":
    sys.exit(main())
