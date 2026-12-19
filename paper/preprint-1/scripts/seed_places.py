"""Two more seeds of RULE-V2 on both Qwen models (#403), the 54 games with the place hidden (#448) and the rule with one
sentence about usual places on both Qwen models (#404), for Section 5 (standard library).

Called by build_evidence.py. Wins are counted within 20 steps unless a key says T50. The functions of each package's
own analysis.py and of the laboratory's check.py are called unchanged, and the results are checked against the
printed outputs of the packages.

#403 (data/contrib/rulev2-qwen35-9b-kangtegong-seeds-1-2/, PR #446): the two tests fixed in #403, on seeds 1 and 2
only, the two seeds averaged within each game, clustered by floor plan at z = 2.241. Test 2 counts a game in one seed
with that seed's place label (the unit was chosen after the run); the plan read literally, one row per game, is the
slope on the share of seeds with a right place. Seed 0 is #399. The same two tests on Qwen3-4B come from
data/contrib/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2/ (PR #476), which uses a copy of the same analysis; its seed 0 is
the repeat with blocks 1 to 15. The models are judged apart; their differences (95%) were chosen after the results.
#448 (data/contrib/masked54-qwen35-9b-kangtegong/): the rule fixed in the review of #446 before the run, on the 54
games whose place label differs between seeds 1 and 2.
#404 on Qwen3.5-9B (data/contrib/places404-qwen35-9b-kangtegong/, PR #447): the three tests of the plan at z = 2.394,
the two seeds averaged within each game; the other arms come from #403. On Qwen3-4B (data/lab/alfworld-short-v1/,
plan public in #430): the laboratory's two tests at 97.5%, the wider of Newcombe's paired interval and the interval
clustered by floor plan, without filler.

DESCRIPTIVE, chosen after the results: within 50 steps, the agreement between seeds, the wins in the 54 games, the
split by whether the list of places is right, the heating games and the drift check of #404.
"""
import collections
import importlib.util
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
SEEDS_PKG = "data/contrib/rulev2-qwen35-9b-kangtegong-seeds-1-2"
SEEDS_FOUR = "data/contrib/rulev2-qwen3-4b-krapcys1-maker-seeds-1-2"
MASKED = "data/contrib/masked54-qwen35-9b-kangtegong"
PLACES9 = "data/contrib/places404-qwen35-9b-kangtegong"
PLACES9_ZERO = "data/contrib/places404-seed0-qwen35-9b-kangtegong"
SHORT4 = "data/lab/alfworld-short-v1"
SEED0 = "data/contrib/rulev2-qwen35-9b-kangtegong-b1-15/records.jsonl"
SEED0_FOUR = "data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/records.jsonl"
STATES = "tools/alfworld_ladder/rule_v2/data/stale_initial_states.json"
RULE_ARMS = ("none", "placebo", "type_rule", "retrieved_task")
PLACE_ARMS = ("none", "placebo", "type_rule", "retrieved_task", "places_only", "rule_places")
HEAT = "pick_heat_then_place_in_recep"


def input_files():
    return [f"{p}/{f}" for p in (SEEDS_PKG, SEEDS_FOUR)
            for f in ("analysis.py", "analysis_output.txt", "records-s1.jsonl", "records-s2.jsonl",
                      "place_table_s1.csv", "place_table_s2.csv")] + [
        f"{MASKED}/{f}" for f in ("analysis.py", "analysis_output.txt", "records.jsonl")] + [
        f"{PLACES9}/{f}" for f in ("analysis.py", "analysis_output.txt", "records.jsonl", "summary.json")] + [
        f"{PLACES9_ZERO}/{f}" for f in ("analysis.py", "records.jsonl", "README.md")] + [
        f"{SHORT4}/check.py", f"{SHORT4}/per_unit.csv", SEED0, SEED0_FOUR, STATES,
        "tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv", "tools/alfworld_ladder/rule_v2/src/places_agent.py"]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def printed(path):
    return (ROOT / path).read_text(encoding="utf-8")


def key(arm):
    return arm.replace("_", "")


def seeds_part(be, out, k="RuleSeeds", model="", pkg=SEEDS_PKG, seed0=SEED0):
    """#403: seeds 1 and 2 of four RULE-V2 arms, on Qwen3.5-9B or (with the other package) on Qwen3-4B."""
    A = load(f"aamr_{k}_analysis", f"{pkg}/analysis.py")
    text = printed(f"{pkg}/analysis_output.txt")
    recs = {s: A.read(ROOT / pkg / f"records-s{s}.jsonl") for s in (1, 2)}
    recs[0] = A.read(ROOT / seed0)
    w = {s: A.wins(recs[s]) for s in (0, 1, 2)}
    w50 = {s: A.wins(recs[s], 50) for s in (0, 1, 2)}
    right = {s: A.right_place(ROOT / pkg / f"place_table_s{s}.csv")[0] for s in (1, 2)}
    games = sorted(w[1]["retrieved_task"])
    be.check(f"#403{model}: seeds 1 and 2 have every arm on the same games, one record each, and a place label for each game",
             all(sorted(w[s][a]) == games for s in (0, 1, 2) for a in RULE_ARMS)
             and all(len(recs[s]) == len(RULE_ARMS) * len(games) for s in (1, 2))
             and all(sorted(right[s]) == games for s in (1, 2)), f"{len(games)} games")
    out[f"{k}/n"] = str(len(games))
    for s in (0, 1, 2):
        for a in RULE_ARMS:
            out[f"{k}/s{s}/won/{key(a)}"] = str(sum(w[s][a].values()))
    for s in (1, 2):
        out[f"{k}/right/s{s}"] = str(sum(right[s].values()))

    lead = {s: {g: w[s]["retrieved_task"][g] - w[s]["type_rule"][g] for g in games} for s in (1, 2)}
    avg = {g: (lead[1][g] + lead[2][g]) / 2 for g in games}
    m, lo, hi = A.mean_ci(list(avg.items()), A.Z2)
    out[f"{k}/t1/diff"], out[f"{k}/t1/ci"] = be.f3(m), be.ci3([lo, hi])
    be.check(f"#403{model} test 1 as printed by the package", f"{A.fmt(m, lo, hi)} -> confirmed" in text, A.fmt(m, lo, hi))

    units = [(g, s) for g in games for s in (1, 2)]
    _, _, _, _, m, lo, hi = A.gap(units, {(g, s): lead[s][g] for g, s in units},
                                  {(g, s): right[s][g] for g, s in units}, A.Z2)
    out[f"{k}/t2/diff"], out[f"{k}/t2/ci"] = be.f3(m), be.ci3([lo, hi])
    be.check(f"#403{model} test 2 as printed by the package", f"difference {A.fmt(m, lo, hi)} -> confirmed" in text,
             A.fmt(m, lo, hi))
    share = {g: (right[1][g] + right[2][g]) / 2 for g in games}
    m, lo, hi = A.slope(games, avg, share, A.Z2)
    out[f"{k}/t2/literal/diff"], out[f"{k}/t2/literal/ci"] = be.f3(m), be.ci3([lo, hi])
    be.check(f"#403{model} test 2 read literally as printed by the package", A.fmt(m, lo, hi) in text, A.fmt(m, lo, hi))

    lead50 = {g: sum(w50[s]["retrieved_task"][g] - w50[s]["type_rule"][g] for s in (1, 2)) / 2 for g in games}
    m, lo, hi = A.mean_ci(list(lead50.items()), A.Z95)
    out[f"{k}/T50/diff"], out[f"{k}/T50/ci"] = be.f3(m), be.ci3([lo, hi])
    for a in ("type_rule", "retrieved_task"):
        out[f"{k}/agree3/{key(a)}"] = str(sum(w[0][a][g] == w[1][a][g] == w[2][a][g] for g in games))
    out[f"{k}/disc/n"] = str(sum(right[1][g] != right[2][g] for g in games))
    for x, y in (("retrieved_task", "placebo"), ("retrieved_task", "none"), ("placebo", "none")):
        for T, ww in (("", w), ("T50/", w50)):
            m, lo, hi = A.mean_ci([(g, sum(ww[s][x][g] - ww[s][y][g] for s in (1, 2)) / 2) for g in games], A.Z95)
            out[f"{k}/{T}{key(x)}-{key(y)}/diff"], out[f"{k}/{T}{key(x)}-{key(y)}/ci"] = be.f3(m), be.ci3([lo, hi])
    for part, flag in (("yes", True), ("no", False)):
        us = [(g, s) for g, s in units if bool(right[s][g]) == flag]
        out[f"{k}/right/{part}/n"] = str(len(us))
        out[f"{k}/right/{part}/diff"] = be.f3(sum(lead[s][g] for g, s in us) / len(us))
    for a in RULE_ARMS:  # untagged answers that were not cut off, per step, seeds 1 and 2 together
        ms = [r["metrics"] for s in (1, 2) for r in recs[s] if r["arm"] == a]
        out[f"{k}/untagged/{key(a)}"] = f"{sum(m['untagged_not_truncated'] for m in ms) / sum(m['steps'] for m in ms):.3f}"
    return {"A": A, "right": right, "lead": avg, "lead50": lead50, "games": games}


def masked_part(be, out):
    """#448: loc_masked with seeds 1 and 2 on the games whose place label differs between the seeds."""
    M = load("aamr_pkg448_analysis", f"{MASKED}/analysis.py")
    text = printed(f"{MASKED}/analysis_output.txt")
    states = json.loads(printed(STATES))
    right = {s: M.labels(ROOT / SEEDS_PKG / f"place_table_s{s}.csv") for s in (1, 2)}
    games = sorted(g for g in right[1] if right[1][g] != right[2][g])
    yes = {g: 1 if right[1][g] else 2 for g in games}
    recs = {}
    for s in (1, 2):
        for r in M.read(ROOT / SEEDS_PKG / f"records-s{s}.jsonl"):
            recs[(M.game(r["unit"]), r["arm"], s)] = r
    new = M.read(ROOT / MASKED / "records.jsonl")
    for r in new:
        recs[(M.game(r["unit"]), r["arm"], int(r["seed"]))] = r
    be.check("#448: the run has loc_masked with both seeds on exactly these games",
             sorted((M.game(r["unit"]), int(r["seed"])) for r in new) == [(g, s) for g in games for s in (1, 2)]
             and {r["arm"] for r in new} == {"loc_masked"}, f"{len(new)} records, {len(games)} games")

    def right_first(g, arm, s):
        place = M.first_go(recs[(g, arm, s)])
        return place is not None and bool(M.S.holds_target(states[g], M.S.rtype(place)))

    out["Masked/n"] = str(len(games))
    for a in ("retrieved_task", "loc_masked"):
        first = [sum(right_first(g, a, yes[g]) for g in games), sum(right_first(g, a, 3 - yes[g]) for g in games)]
        won = [sum(M.won(recs[(g, a, yes[g])]) for g in games), sum(M.won(recs[(g, a, 3 - yes[g])]) for g in games)]
        for part, f_, w_ in zip(("yes", "no"), first, won):
            out[f"Masked/first/{key(a)}/{part}"], out[f"Masked/won/{key(a)}/{part}"] = str(f_), str(w_)
        tag = "(this run)" if a == "loc_masked" else "(#403)"
        line = f"{a} {tag} | {first[0]} | {first[1]} | {first[0] - first[1]:+d}"
        be.check(f"#448: first moves of {a} as printed by the package", line in text, f"{first[0]} and {first[1]}")
    gap = int(out["Masked/first/locmasked/yes"]) - int(out["Masked/first/locmasked/no"])
    out["Masked/reading"] = M.reading(gap)
    be.check("#448: the reading of the rule", out["Masked/reading"] == "the named place steers the first move",
             out["Masked/reading"])


def places_nine_part(be, out):
    """#404 on Qwen3.5-9B: the two new arms with seeds 1 and 2; the other arms from #403."""
    B = load("aamr_pkg447_analysis", f"{PLACES9}/analysis.py")
    P = B.P
    text = printed(f"{PLACES9}/analysis_output.txt")
    main = B.read(ROOT / PLACES9 / "records.jsonl")
    base = B.read(ROOT / SEEDS_PKG / "records-s1.jsonl") + B.read(ROOT / SEEDS_PKG / "records-s2.jsonl")
    s = P.summarize(main, base)
    be.check("#404 Qwen3.5-9B: summarize of the merged runner equals the package's summary.json",
             s == json.loads(printed(f"{PLACES9}/summary.json")))
    win = {T: collections.defaultdict(dict) for T in (20, 50)}
    for src, recs in (("main", main), ("base", base)):
        for r in recs:
            if (src == "main") == (r["arm"] in P.NEW):
                for T in win:
                    win[T][r["arm"]][(r["unit"], int(r["seed"]))] = B.won(r, T)
    games = sorted({u for u, _ in win[20]["rule_places"]})
    be.check("#404 Qwen3.5-9B: every arm has both seeds of the same games",
             all(sorted(win[20][a]) == [(u, x) for u in games for x in P.SEEDS] for a in PLACE_ARMS),
             f"{len(games)} games")
    score = {T: {a: {u: sum(win[T][a][(u, x)] for x in P.SEEDS) / len(P.SEEDS) for u in games} for a in PLACE_ARMS}
             for T in win}
    out["PlacesNine/plays"] = str(len(games) * len(P.SEEDS))
    for a in PLACE_ARMS:
        out[f"PlacesNine/won/{key(a)}"] = str(sum(win[20][a].values()))
    for i, (name, weights) in enumerate(P.TESTS, 1):
        c = B.combo(score[20], weights, games, P.Z3)
        reading = P.sign(c["ci"]) if i < 3 else P.reading_357(c["ci"])
        out[f"PlacesNine/t{i}/diff"], out[f"PlacesNine/t{i}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        out[f"PlacesNine/t{i}/reading"] = reading
        line = f"{name:48s} {B.fmt(c)}  {reading:12s} at 50 steps"
        be.check(f"#404 Qwen3.5-9B: test {i} as printed by the package", line in text, B.fmt(c))
    out["PlacesNine/outcome"] = s["outcome"]
    # the list names a kind of place that holds the object at the start (right), or not, or there is no list
    states = json.loads(printed(STATES))
    lists = P.lists()
    right = {u for u in games if set(B.PL.places(lists, states[B.task(u)]["target"])) & set(states[B.task(u)]["holding"])}
    for part, gs in (("yes", [u for u in games if u in right]), ("no", [u for u in games if u not in right])):
        c = B.combo(score[20], {"rule_places": 1.0, "type_rule": -1.0}, gs, P.Z)
        out[f"PlacesNine/list/{part}/n"] = str(len(gs))
        out[f"PlacesNine/list/{part}/diff"], out[f"PlacesNine/list/{part}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
    heat = [u for u in games if B.task_type(u) == HEAT]
    out["PlacesNine/heat/plays"] = str(len(heat) * len(P.SEEDS))
    for a in ("rule_places", "retrieved_task"):
        out[f"PlacesNine/heat/{key(a)}"] = str(sum(win[20][a][(u, x)] for u in heat for x in P.SEEDS))
    # drift: type_rule played again in the batch of the new arms on two blocks
    mine = {(r["unit"], int(r["seed"])): int(B.won(r, 20)) for r in main if r["arm"] == "type_rule"}
    pairs = sorted(mine)
    c = B.combo({"d": {k: mine[k] - int(win[20]["type_rule"][k]) for k in pairs}}, {"d": 1.0}, pairs, P.Z,
                cluster=lambda k: P.floor_plan(k[0]))
    out["PlacesNine/drift/games"] = str(len({u for u, _ in pairs}))
    out["PlacesNine/drift/diff"], out["PlacesNine/drift/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
    be.check("#404 Qwen3.5-9B: the drift check as printed by the package", f"difference {B.fmt(c)}" in text, B.fmt(c))
    return {B.task(u) for u in right}


def places_zero_part(be, out):
    """#457: the two arms of #404 with seed 0 on Qwen3.5-9B, next to the #399 run (descriptive)."""
    A = load("aamr_pkg457_analysis", f"{PLACES9_ZERO}/analysis.py")
    recs = A.read(A.BASE) + A.read(ROOT / PLACES9_ZERO / "records.jsonl")
    won = {a: {A.task(r["unit"]): int(A.won(r, 20)) for r in recs if r["arm"] == a} for a in A.ARMS}
    games = set(won["rule_places"])
    be.check("#457: the same 300 games in all six arms, one record each", len(games) == 300 and all(
        set(w) == games and sum(r["arm"] == a for r in recs) == 300 for a, w in won.items()), f"{len(games)} games")
    for a in ("type_rule", "retrieved_task", "places_only", "rule_places"):
        out[f"PlacesZero/won/{key(a)}"] = str(sum(won[a].values()))
    pairs = [(u, won["rule_places"][u] - (won["type_rule"][u] + won["retrieved_task"][u]) / 2) for u in sorted(games)]
    m = sum(d for _, d in pairs) / len(pairs)
    se, _ = be.cluster_se(pairs, lambda u: u.split("/")[1].rsplit("-", 1)[1])
    lo, hi = m - 2.394 * se, m + 2.394 * se
    out["PlacesZero/t2/diff"], out["PlacesZero/t2/ci"] = be.f3(m), be.ci3([lo, hi])
    readme = (ROOT / PLACES9_ZERO / "README.md").read_text(encoding="utf-8").replace("\u2212", "-")
    be.check("#457: wins and the halfway contrast equal the README",
             f"| `rule_places` | {out['PlacesZero/won/ruleplaces']} (" in readme
             and f"{out['PlacesZero/t2/diff']} {out['PlacesZero/t2/ci']}" in readme,
             f"{out['PlacesZero/won/ruleplaces']} wins, {out['PlacesZero/t2/diff']} {out['PlacesZero/t2/ci']}")


def short_four_part(be, out, right9):
    """#404 on Qwen3-4B, laboratory run SHORT-4B: bare rule, rule and places, two walkthroughs, no memory."""
    L = load("aamr_short4b_check", f"{SHORT4}/check.py")
    d = L.load()
    conds = {"none": L.NONE, "rule": L.RULE, "ruleplaces": L.PLACES, "retrievedtask": L.EXAMPLES}
    out["ShortFour/n"] = str(len(d))
    for k, c in conds.items():
        out[f"ShortFour/won/{k}"] = str(sum(L.wins(d, c, 20).values()))
        out[f"ShortFour/T50/won/{k}"] = str(sum(L.wins(d, c, 50).values()))

    def contrast(x, y, z):
        ts = sorted(x)
        m, lo, hi, b, c = L.newcombe([x[t] for t in ts], [y[t] for t in ts], z)
        e = z * L.room_error(x, y)
        return m, [min(lo, m - e), max(hi, m + e)], b, c

    for name, (x, y, limit) in (("t1", (L.PLACES, L.RULE, 20)), ("t2", (L.PLACES, L.EXAMPLES, 50))):
        xw, yw = L.wins(d, x, limit), L.wins(d, y, limit)
        m, ci, b, c = contrast(xw, yw, L.Z2)
        out[f"ShortFour/{name}/diff"], out[f"ShortFour/{name}/ci"] = be.f3(m), be.ci3(ci)
        out[f"ShortFour/{name}/wl"] = f"{b}/{c}"
        be.check(f"#404 Qwen3-4B (SHORT-4B): test {name[1]} as computed by the laboratory's check.py",
                 L.compare(xw, yw, L.Z2) == f"{100*m:+.1f} points [{100*ci[0]:+.1f}, {100*ci[1]:+.1f}]  {b}/{c}",
                 L.compare(xw, yw, L.Z2))
    for part, v in (("yes", "1"), ("no", "0")):
        keep = (lambda g, v=v: g[L.NONE]["list_right"] == v)
        out[f"ShortFour/list/{part}/n"] = str(sum(map(keep, d.values())))
        for k, c in (("rule", L.RULE), ("ruleplaces", L.PLACES)):
            out[f"ShortFour/list/{part}/{k}"] = str(sum(L.wins(d, c, 20, keep).values()))
    be.check("#404: the list of places is right in the same games for both models",
             {t for t, g in d.items() if g[L.NONE]["list_right"] == "1"} == right9, f"{len(right9)} games")


def run(be):
    out = {}
    nine = seeds_part(be, out)
    four = seeds_part(be, out, "RuleSeedsFour", " on Qwen3-4B", SEEDS_FOUR, SEED0_FOUR)
    be.check("#403: both models have the same games and the same place labels in seeds 1 and 2",
             nine["games"] == four["games"] and nine["right"] == four["right"], f"{len(nine['games'])} games")
    for tag, lead in (("", "lead"), ("T50/", "lead50")):
        m, lo, hi = nine["A"].mean_ci([(g, nine[lead][g] - four[lead][g]) for g in nine["games"]], nine["A"].Z95)
        out[f"models/seeds/{tag}diff"], out[f"models/seeds/{tag}ci"] = be.f3(m), be.ci3([lo, hi])
    masked_part(be, out)
    right9 = places_nine_part(be, out)
    places_zero_part(be, out)
    short_four_part(be, out, right9)
    be.check("#448: its games are the games of #403 whose place label differs between the seeds",
             out["Masked/n"] == out["RuleSeeds/disc/n"], out["Masked/n"])
    return out
