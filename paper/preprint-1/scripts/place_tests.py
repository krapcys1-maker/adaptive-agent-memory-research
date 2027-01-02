"""The direct place test of #357 and the relevance test of #409 on both Qwen models, for Section 5 (standard library).

Called by build_evidence.py. Each arm was played once per game, within 20 steps unless a key says T50.

#357 (data/contrib/stale357-kangtegong-2026-12/, both models): the three planned comparisons, paired by game, with the
CR1 interval clustered by floor plan at z = 2.394 and the reading of stale_agent.py (margin 0.12), as fixed in #357.
#409 (data/lab/alfworld-relevance-v1/per_unit.csv for Qwen3-4B, data/contrib/relevance-qwen35-9b-kangtegong/ for
Qwen3.5-9B): the three planned comparisons with `contrast` and the place test with `place_hint_test` of
tools/alfworld_ladder/rule_v2/src/relevance_analysis.py, the analysis fixed for #409, called unchanged.

DESCRIPTIVE, chosen after the results: the splits by a right place (95%, not adjusted), the 50-step contrasts and
`loc_stale` - `none` (at z = 2.394 like the planned comparisons, as stale_agent.py does at 50 steps), the
length-matched check, the differences between the models (95%), the first `go to`, the returns to a wrong place and the
heating and cooling counts. The returns come from replay_episodes.jsonl of the #357 package and the pickups from the
replay file of the Qwen3.5-9B #409 package. Whether the agent heated or cooled an object needs the game's answers, which
only the package's replay of those games printed; those four counts are read from its followup_output.txt.
"""
import collections
import csv
import importlib.util
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
STALE = "data/contrib/stale357-kangtegong-2026-12"
REL9 = "data/contrib/relevance-qwen35-9b-kangtegong"
REL4 = "data/lab/alfworld-relevance-v1/per_unit.csv"
PR_TABLE = "tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv"
RA = "tools/alfworld_ladder/rule_v2/src/relevance_analysis.py"
LIMIT = 20
Z3 = 2.394                     # #357: Bonferroni for three comparisons, two-sided 95%
SESOI = 0.12
LENGTH_TOL = 0.03
STALE_RUNS = (("StaleFour", "qwen3-4b"), ("StaleNine", "qwen35-9b"))
STALE_ARMS = ("none", "placebo", "retrieved_task", "loc_masked", "loc_stale")
STALE_PLANNED = (("rt-masked", "retrieved_task", "loc_masked"), ("stale-masked", "loc_stale", "loc_masked"),
                 ("stale-placebo", "loc_stale", "placebo"))
REL_RUNS = ("RelFour", "RelNine")
REL_ARMS = ("placebo", "random_other_type", "random_same_type", "retrieved_task")
REL_PLANNED = (("rt-same", "retrieved_task", "random_same_type"), ("same-other", "random_same_type", "random_other_type"),
               ("other-placebo", "random_other_type", "placebo"))
HEAT_COOL = ("pick_heat_then_place_in_recep", "pick_cool_then_place_in_recep")
NAME = {"none": "none", "placebo": "placebo", "retrieved_task": "walkthroughs", "loc_masked": "place hidden",
        "loc_stale": "wrong place", "random_other_type": "random, other type", "random_same_type": "random, same type"}
SHORT = {"rt-masked": ("walkthroughs", "place hidden"), "stale-masked": ("wrong place", "place hidden"),
         "stale-placebo": ("wrong place", "placebo"), "rt-same": ("similar goals", "random, same type"),
         "same-other": ("random, same type", "random, other type"), "other-placebo": ("random, other type", "placebo")}


def input_files():
    return [PR_TABLE, REL4, RA, f"{STALE}/qwen3-4b/records.jsonl", f"{STALE}/qwen35-9b/records.jsonl",
            f"{STALE}/replay_episodes.jsonl", f"{REL9}/records.jsonl", f"{REL9}/records.jsonl.replay.jsonl",
            f"{REL9}/followup_output.txt"]


def relevance_analysis():
    spec = importlib.util.spec_from_file_location("relevance_analysis", ROOT / RA)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def jsonl(path):
    with (ROOT / path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f if line.strip()]


def task(unit):
    return unit.split("~", 1)[1]


def won(record, limit=LIMIT):
    ws = record["metrics"]["won_step"]
    return int(ws is not None and ws <= limit)


def wins(records, limit=LIMIT):
    """arm -> game (task path) -> 0/1."""
    out = collections.defaultdict(dict)
    for r in records:
        out[r["arm"]][task(r["unit"])] = won(r, limit)
    return out


def clustered(be, win, x, y, games, z):
    """Paired difference over `games` with the CR1 interval clustered by floor plan; gains and losses."""
    pairs = [("~" + g, win[x][g] - win[y][g]) for g in games]
    m = sum(d for _, d in pairs) / len(pairs)
    se, _ = be.cluster_se(pairs, be.floor_plan)
    d = [v for _, v in pairs]
    return m, [m - z * se, m + z * se], d.count(1), d.count(-1)


def reading_357(ci):
    lo, hi = ci
    inside = -SESOI < lo and hi < SESOI
    if lo > 0 or hi < 0:
        return ("positive" if lo > 0 else "negative") + (", small" if inside else "")
    return "equivalent" if inside else "inconclusive"


def place_right():
    """Game -> True if a walkthrough shown to retrieved_task (seed 0) takes its object from a kind of receptacle that
    holds the target type at the start (the labels corrected in #426); also the game's R places."""
    right, rplaces = collections.defaultdict(bool), collections.defaultdict(set)
    with (ROOT / PR_TABLE).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            right[task(r["unit"])] |= r["P_holds_target"] == "1"
            rplaces[task(r["unit"])].add(r["R"])
    return dict(right), rplaces


def r_holds():
    """Games in which the kind of receptacle put in as the wrong place (R) holds an object of the target type at the
    start (the labels corrected in #426), so there the stale place is not wrong."""
    with (ROOT / PR_TABLE).open(encoding="utf-8", newline="") as f:
        return {task(r["unit"]) for r in csv.DictReader(f) if r["R_holds_target"] == "1"}


def first_go(record):
    for a in record["actions"]:
        if a and a.startswith("go to "):
            return a[len("go to "):]
    return None


def stale_part(be, ra, out):
    right, rplaces = place_right()
    holds = r_holds()
    readme = " ".join((ROOT / STALE / "README.md").read_text(encoding="utf-8").split())
    replay = {(e["model"], e["line"]): e for e in jsonl(f"{STALE}/replay_episodes.jsonl")}
    win20 = {}
    for key, folder in STALE_RUNS:
        recs = jsonl(f"{STALE}/{folder}/records.jsonl")
        win, win50 = wins(recs), wins(recs, 50)
        win20[key] = win
        games = sorted(win["retrieved_task"])
        be.check(f"#357 {key}: every arm has the same {len(games)} games, one record each",
                 all(sorted(win[a]) == games for a in STALE_ARMS) and len(recs) == len(STALE_ARMS) * len(games),
                 f"{len(recs)} records")
        out[f"{key}/n"] = str(len(games))
        for a in STALE_ARMS:
            out[f"{key}/won/{a.replace('_', '')}"] = str(sum(win[a].values()))
        for name, x, y in STALE_PLANNED:
            m, ci, g, l = clustered(be, win, x, y, games, Z3)
            out[f"{key}/{name}/diff"], out[f"{key}/{name}/ci"] = be.f3(m), be.ci3(ci)
            out[f"{key}/{name}/wl"], out[f"{key}/{name}/reading"] = f"{g}/{l}", reading_357(ci)
            m, ci, _, _ = clustered(be, win50, x, y, games, Z3)       # at 50 steps with the same z, as the runner
            out[f"{key}/T50/{name}/diff"], out[f"{key}/T50/{name}/ci"] = be.f3(m), be.ci3(ci)
        for limit, w in (("", win), ("T50/", win50)):              # not planned; the same z as the planned ones
            m, ci, _, _ = clustered(be, w, "loc_stale", "none", games, Z3)
            out[f"{key}/{limit}stale-none/diff"], out[f"{key}/{limit}stale-none/ci"] = be.f3(m), be.ci3(ci)
        # the planned comparisons without the games where a block is more than 3% longer or shorter than retrieved_task
        long = {task(r["unit"]) for r in recs if abs(r["metrics"].get("block_length_diff") or 0) > LENGTH_TOL}
        kept = [g for g in games if g not in long]
        out[f"{key}/lenmatch/dropped"] = str(len(long))
        for name, x, y in STALE_PLANNED:
            m, ci, _, _ = clustered(be, win, x, y, kept, Z3)
            out[f"{key}/lenmatch/{name}/diff"], out[f"{key}/lenmatch/{name}/ci"] = be.f3(m), be.ci3(ci)
            out[f"{key}/lenmatch/{name}/reading"] = reading_357(ci)
        # without the games where the wrong place is of a kind that holds the target (95%, as the package README)
        clean = [g for g in games if g not in holds]
        out[f"{key}/rholds/n"] = str(len(games) - len(clean))
        cells = []
        for name, x, y in (("stale-masked", "loc_stale", "loc_masked"), ("stale-placebo", "loc_stale", "placebo")):
            m, ci, _, _ = clustered(be, win, x, y, clean, be.Z95)
            out[f"{key}/norholds/{name}/diff"], out[f"{key}/norholds/{name}/ci"] = be.f3(m), be.ci3(ci)
            # the package rounds to four places before printing three (stale_agent.contrast), so -48/275 shows as -0.174
            p4 = [round(v, 4) for v in (m, *ci)]
            cells.append(f"{p4[0]:+.3f} [{p4[1]:+.3f}, {p4[2]:+.3f}]".replace("-", "\u2212"))
        be.check(f"#357 {key}: without the {out[f'{key}/rholds/n']} games where the wrong place holds the target, the package README "
                 "gives the same two intervals", all(c in readme for c in cells), "; ".join(cells))
        # by a right place (95%)
        for part, gs in (("yes", [g for g in games if right[g]]), ("no", [g for g in games if not right[g]])):
            out[f"{key}/place/{part}/n"] = str(len(gs))
            m, ci, _, _ = clustered(be, win, "retrieved_task", "loc_masked", gs, be.Z95)
            out[f"{key}/rt-masked/{part}/diff"], out[f"{key}/rt-masked/{part}/ci"] = be.f3(m), be.ci3(ci)
        test = ra.place_hint_test({"retrieved_task": win["retrieved_task"], "random_same_type": win["loc_masked"]},
                                  {"retrieved_task": {g: right[g] for g in games}})
        out[f"{key}/rt-masked/gap/diff"] = be.f3(test["difference"])
        out[f"{key}/rt-masked/gap/ci"] = be.ci3(test["ci95"])
        # the first `go to` names a changed place (R), and returns to an R shown without the target (replay)
        by = {(r["arm"], task(r["unit"])): r for r in recs}
        for a, short in (("loc_stale", "stale"), ("loc_masked", "masked")):
            out[f"{key}/{short}/firstR"] = str(sum(first_go(by[(a, g)]) in rplaces[g] for g in games))
        eps = [replay[(folder, i)] for i in range(len(recs))]
        be.check(f"#357 {key}: replay_episodes.jsonl follows the records line by line",
                 all((e["unit"], e["arm"]) == (r["unit"], r["arm"]) for r, e in zip(recs, eps)), f"{len(eps)} lines")
        out[f"{key}/stale/back"] = str(sum(e["back_to_empty_r"] for r, e in zip(recs, eps) if r["arm"] == "loc_stale"))
    be.check("#357: the split by a right place is the one of the hint split",
             out["StaleNine/place/yes/n"] == out.get("split/place/yes/n", out["StaleNine/place/yes/n"]),
             f"{out['StaleNine/place/yes/n']} and {out['StaleNine/place/no/n']} games")
    # wrong place minus hidden place, Qwen3-4B minus Qwen3.5-9B, paired by game (95%)
    four, nine = (win20[k] for k, _ in STALE_RUNS)
    games = sorted(four["loc_stale"])
    pairs = [("~" + g, (four["loc_stale"][g] - four["loc_masked"][g]) - (nine["loc_stale"][g] - nine["loc_masked"][g]))
             for g in games]
    m = sum(d for _, d in pairs) / len(pairs)
    se, _ = be.cluster_se(pairs, be.floor_plan)
    out["models/stale/stale-masked/diff"] = be.f3(m)
    out["models/stale/stale-masked/ci"] = be.ci3([m - be.Z95 * se, m + be.Z95 * se])


def rel_wins_4b():
    win = collections.defaultdict(dict)
    with (ROOT / REL4).open(encoding="utf-8", newline="") as f:
        for row in csv.DictReader(f):
            ws = row["won_step"]
            win[row["arm"]][row["task"]] = int(ws != "" and int(float(ws)) <= LIMIT)
            if row["solved"] != str(win[row["arm"]][row["task"]]):
                raise ValueError(f"{REL4}: solved and won_step disagree for {row['task']} {row['arm']}")
    return win


def rel_part(be, ra, out):
    recs9 = jsonl(f"{REL9}/records.jsonl")
    win = {"RelFour": rel_wins_4b(), "RelNine": ra.wins(recs9, LIMIT)}
    tab = ra.table()
    games = sorted(win["RelNine"]["retrieved_task"])
    hint = {g: int(tab[(g, "retrieved_task")]["place_right"]) > 0 for g in games}
    right, _ = place_right()
    be.check("#409: both runs have every arm on the same games", all(
        sorted(win[k][a]) == games for k in REL_RUNS for a in REL_ARMS), f"{len(games)} games")
    be.check("#409: the place hint of retrieved_task is the split by a right place of #357",
             all(hint[g] == right[g] for g in games), f"{sum(hint.values())} games with a right place")
    def contrast(x, y, z):
        # ra.contrast at full precision: it rounds to four places, and ci3 then rounds again to three (#342)
        games = sorted(x.keys() & y.keys())
        d = {t: x[t] - y[t] for t in games}
        n, gains, losses = len(d), sum(v == 1 for v in d.values()), sum(v == -1 for v in d.values())
        both = sum(x[t] and y[t] for t in games)
        diff, se = (gains - losses) / n, ra.clustered_se(d)
        nc = ra.newcombe(both, gains, losses, n - both - gains - losses, z)
        cl = (diff - z * se, diff + z * se) if se == se else nc
        return {"diff": diff, "ci": (min(nc[0], cl[0]), max(nc[1], cl[1])), "gains": gains, "losses": losses}

    for k in REL_RUNS:
        w = win[k]
        for a in REL_ARMS:
            out[f"{k}/won/{a.replace('_', '')}"] = str(sum(w[a].values()))
        for name, x, y in REL_PLANNED:
            c = contrast(w[x], w[y], ra.Z_ADJ)
            out[f"{k}/{name}/diff"], out[f"{k}/{name}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
            out[f"{k}/{name}/wl"] = f"{c['gains']}/{c['losses']}"
        for part, keep in (("yes", True), ("no", False)):
            sub = {a: {g: v for g, v in w[a].items() if hint[g] == keep} for a in REL_ARMS}
            c = contrast(sub["retrieved_task"], sub["random_same_type"], ra.Z95)
            out[f"{k}/rt-same/{part}/diff"], out[f"{k}/rt-same/{part}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        test = ra.place_hint_test(w, {"retrieved_task": hint})
        out[f"{k}/rt-same/gap/diff"], out[f"{k}/rt-same/gap/ci"] = be.f3(test["difference"]), be.ci3(test["ci95"])
    # the lead of similar goals over the same type, Qwen3-4B minus Qwen3.5-9B, paired by game (95%)
    d = {g: (win["RelFour"]["retrieved_task"][g] - win["RelFour"]["random_same_type"][g])
         - (win["RelNine"]["retrieved_task"][g] - win["RelNine"]["random_same_type"][g]) for g in games}
    m, se = sum(d.values()) / len(d), ra.clustered_se(d)
    out["models/rel/rt-same/diff"] = be.f3(m)
    out["models/rel/rt-same/ci"] = be.ci3([m - ra.Z95 * se, m + ra.Z95 * se])

    # heating and cooling games on Qwen3.5-9B: picked up (replay), heated or cooled (package replay), won
    hc = [g for g in games if ra.task_type(g) in HEAT_COOL]
    rp = {(x["arm"], task(x["unit"])): x for x in jsonl(f"{REL9}/records.jsonl.replay.jsonl")}
    be.check("#409 Qwen3.5-9B: the replay file reproduces every episode",
             len(rp) == len(recs9) and all(x["ok"] for x in rp.values()), f"{len(rp)} episodes")
    picked = {a: {g: ra.got(rp[(a, g)], LIMIT) for g in hc} for a in ("random_other_type", "random_same_type")}
    w9 = win["RelNine"]
    out["RelNine/hc/n"] = str(len(hc))
    for a, short in (("random_other_type", "other"), ("random_same_type", "same")):
        out[f"RelNine/hc/pick/{short}"] = str(sum(picked[a].values()))
        out[f"RelNine/hc/won/{short}"] = str(sum(w9[a][g] for g in hc))
    both = [g for g in hc if picked["random_other_type"][g] and picked["random_same_type"][g]]
    out["RelNine/hc/both/n"] = str(len(both))
    for a, short in (("random_other_type", "other"), ("random_same_type", "same")):
        out[f"RelNine/hc/both/won/{short}"] = str(sum(w9[a][g] for g in both))
    did = {}
    with (ROOT / REL9 / "followup_output.txt").open(encoding="utf-8") as f:
        for line in f:
            m = re.match(r"both \| (\w+) \| (\d+) \| (\d+) \| (\d+) \| (\d+) \| (\d+)$", line.strip())
            if m:
                did[m.group(1)] = [int(v) for v in m.groups()[1:]]
    for a, short in (("random_other_type", "other"), ("random_same_type", "same")):
        n, p, changed, _, w = did[a]
        be.check(f"#409 Qwen3.5-9B, {a}: the package's replay of the heating and cooling games agrees with the records",
                 (n, p, w) == (len(hc), sum(picked[a].values()), sum(w9[a][g] for g in hc)), f"{n}, {p}, {w}")
        out[f"RelNine/hc/did/{short}"] = str(changed)


def run(be, split):
    """split: the values of hint_split (for the check that both use the same games)."""
    ra = relevance_analysis()
    out = {"split/place/yes/n": split["split/place/yes/n"]}
    stale_part(be, ra, out)
    rel_part(be, ra, out)
    del out["split/place/yes/n"]
    return out


def _row(cells):
    return " & ".join(cells) + r" \\"


def table_stale(v):
    """#357 on both models."""
    runs = [k for k, _ in STALE_RUNS]
    lines = [r"\begin{tabular}{@{}lll@{}}", r"\toprule", r" & Qwen3-4B & Qwen3.5-9B \\", r"\midrule",
             r"\multicolumn{3}{@{}l}{Games won within 20 steps (of " + v["StaleNine/n"] + r")} \\"]
    for a in STALE_ARMS:
        lines.append(_row([r"\quad " + NAME[a]] + [v[f"{k}/won/{a.replace('_', '')}"] for k in runs]))
    lines += [r"\midrule", r"\multicolumn{3}{@{}l}{Planned comparisons (adjusted; gains/losses; reading)} \\"]
    for name, _, _ in STALE_PLANNED:
        x, y = SHORT[name]
        lines.append(_row([rf"\quad {x} $-$ {y}"] + [f"{v[f'{k}/{name}/diff']} {v[f'{k}/{name}/ci']}" for k in runs]))
        lines.append(_row([""] + [f"{v[f'{k}/{name}/wl']}; {v[f'{k}/{name}/reading']}" for k in runs]))
    lines += [r"\midrule", r"\multicolumn{3}{@{}l}{Walkthroughs $-$ place hidden, by a right place (95\%)} \\"]
    for part, text in (("yes", "a shown place is right"), ("no", "no shown place is right")):
        lines.append(_row([rf"\quad {text} ($n={v[f'StaleNine/place/{part}/n']}$)"]
                          + [f"{v[f'{k}/rt-masked/{part}/diff']} {v[f'{k}/rt-masked/{part}/ci']}" for k in runs]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])


def table_relevance(v):
    """#409 on both models."""
    lines = [r"\begin{tabular}{@{}lll@{}}", r"\toprule", r" & Qwen3-4B & Qwen3.5-9B \\", r"\midrule",
             r"\multicolumn{3}{@{}l}{Games won within 20 steps (of " + v["StaleNine/n"] + r")} \\"]
    for a in REL_ARMS:
        label = "similar goals" if a == "retrieved_task" else NAME[a]
        lines.append(_row([r"\quad " + label] + [v[f"{k}/won/{a.replace('_', '')}"] for k in REL_RUNS]))
    lines += [r"\midrule", r"\multicolumn{3}{@{}l}{Planned comparisons (98.3\%; gains/losses)} \\"]
    for name, _, _ in REL_PLANNED:
        x, y = SHORT[name]
        lines.append(_row([rf"\quad {x} $-$ {y}"]
                          + [f"{v[f'{k}/{name}/diff']} {v[f'{k}/{name}/ci']}; {v[f'{k}/{name}/wl']}" for k in REL_RUNS]))
    lines += [r"\midrule", r"\multicolumn{3}{@{}l}{Similar goals $-$ random, same type, by a right place (95\%)} \\"]
    for part, text in (("yes", "a shown place is right"), ("no", "no shown place is right")):
        lines.append(_row([rf"\quad {text} ($n={v[f'StaleNine/place/{part}/n']}$)"]
                          + [f"{v[f'{k}/rt-same/{part}/diff']} {v[f'{k}/rt-same/{part}/ci']}" for k in REL_RUNS]))
    lines.append(_row([r"\quad difference of the two"]
                      + [f"{v[f'{k}/rt-same/gap/diff']} {v[f'{k}/rt-same/gap/ci']}" for k in REL_RUNS]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])


HEADER = "% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.\n"
