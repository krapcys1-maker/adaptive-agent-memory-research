"""The one confirmation on ALFWorld's `valid_unseen` split, 134 games in four rooms the memory bank never saw, on both Qwen
models (plan #477, #478; result #499), for Section 5 (standard library).

Called by build_evidence.py. Inputs: data/lab/alfworld-unseen-134-qwen3-4b/ and data/lab/alfworld-unseen-134-qwen35-9b/
(per_episode.csv, report.json, check.py, README.md), data/lab/alfworld-unseen-134-prediction/prediction.json and the table
of the shown pairs, tools/alfworld_ladder/rule_v2/data/unseen_blocks.csv. `load`, `tables` and `contrast` of the packages'
own check.py are called unchanged: the unit is a game, its value the share of wins over three repeats, and an interval
is the wider of two, games independent and games grouped by goal and room (the folder name of the game; 47 groups).

PLANNED in #477 and #478 before the first game: the five claims (99% each) with the verdict rule, and the prediction
(frozen file, SHA-256 in the prediction README).
DESCRIBED, chosen after the results: the lead of matching examples over the rule within 50 steps, the lead outside the
kitchen, the split by whether a shown example starts in the right kind of place (its label was in the table of pairs
before the run), and the share of the predicted lead that random examples of the same type reproduce.
"""
import collections
import contextlib
import csv
import importlib.util
import io
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNS = (("UnsFour", "data/lab/alfworld-unseen-134-qwen3-4b"), ("UnsNine", "data/lab/alfworld-unseen-134-qwen35-9b"))
PRED = "data/lab/alfworld-unseen-134-prediction/prediction.json"
BLOCKS = "tools/alfworld_ladder/rule_v2/data/unseen_blocks.csv"
BANK = "tools/alfworld_ladder/v6/data/bank.jsonl"
SHORT = {"none": "none", "placebo": "placebo", "type_rule": "rule", "random_same_type": "same", "retrieved_task": "rt"}
ARMS = tuple(SHORT)
CLAIMS = ("c1", "c2", "c3", "c4", "c5")
ROOMS = {"10": "kitchen", "308": "bedroom", "424": "bathroom", "219": "living"}  # by size; the README names them so
COOK = ("pick_cool_then_place_in_recep", "pick_heat_then_place_in_recep")


def input_files():
    return ([f"{p}/{f}" for _, p in RUNS for f in ("check.py", "per_episode.csv", "report.json", "README.md")]
            + [PRED, BLOCKS, BANK, "data/lab/alfworld-unseen-134-prediction/README.md",
               "data/lab/alfworld-unseen-134-prediction/check.py"])


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def room(game):
    return game.split("/")[1].rsplit("-", 1)[1]


def kind(game):
    return game.split("/")[1].split("-")[0]


def contrast95(C, tab, x, y):
    """The package's own interval (the wider of two) at the 95% level, for the comparisons described after the results."""
    d = {t: v[x] - v[y] for t, v in tab.items()}
    n = len(d)
    mean = sum(d.values()) / n
    se1 = math.sqrt(n / (n - 1) * sum(((d[t] - mean) / n) ** 2 for t in d))
    g = collections.defaultdict(float)
    for t in d:
        g[C.family(t)] += (d[t] - mean) / n
    k = len(g)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in g.values()))
    half = max(C.t_quantile(0.975, n - 1) * se1, C.t_quantile(0.975, k - 1) * se2)
    return mean, [mean - half, mean + half]


def mean_ci95(values, C):
    """Mean and 95% t interval, games independent (the README's interval outside the kitchen)."""
    n = len(values)
    m = sum(values) / n
    half = C.t_quantile(0.975, n - 1) * math.sqrt(sum((v - m) ** 2 for v in values) / (n - 1) / n)
    return m, [m - half, m + half]


def one_model(be, out, key, pkg):
    C = load(f"aamr_{key}_check", f"{pkg}/check.py")
    rows = C.load()
    report = json.loads((ROOT / pkg / "report.json").read_text(encoding="utf-8"))
    readme = " ".join((ROOT / pkg / "README.md").read_text(encoding="utf-8").split())
    tabs = C.tables(rows)
    n = len(tabs[20])
    out[f"{key}/n"], out[f"{key}/episodes"] = str(n), f"{len(rows):,}".replace(",", "{,}")
    out[f"{key}/plays"] = str(3 * n)
    out[f"{key}/rooms"] = str(len({room(g) for g in tabs[20]}))
    sizes = collections.Counter(room(g) for g in tabs[20])
    be.check(f"{key}: the four rooms have the sizes the README names (kitchen, bedroom, bathroom, living room)",
             {ROOMS[r]: c for r, c in sizes.items()} == {"kitchen": 77, "bedroom": 27, "bathroom": 19, "living": 11}
             and "a kitchen with 77 games, a bedroom with 27, a bathroom with 19, a living room with 11" in readme, str(dict(sizes)))
    for r, name in ROOMS.items():
        out[f"{key}/room/{name}/n"] = str(sizes[r])
    out[f"{key}/groups"] = str(len({C.family(g) for g in tabs[20]}))
    wins = {lim: {a: sum(round(v[a] * 3) for v in tabs[lim].values()) for a in ARMS} for lim in (20, 50)}
    for lim in (20, 50):
        for a in ARMS:
            out[f"{key}/won{lim}/{SHORT[a]}"] = str(wins[lim][a])
            out[f"{key}/rate{lim}/{SHORT[a]}"] = f"{100 * wins[lim][a] / (3 * n):.1f}"
    be.check(f"{key}: wins per condition equal report.json",
             wins == {lim: report["wins"][f"{lim} steps"] for lim in wins})

    def put(name, diff, ci, tab=None, x=None, y=None):
        out[f"{key}/{name}/diff"], out[f"{key}/{name}/ci"] = be.f3(diff), be.ci3(ci)
        if tab is not None:
            d = [v[x] - v[y] for v in tab.values()]
            out[f"{key}/{name}/wl"] = f"{sum(v > 0 for v in d)}/{sum(v < 0 for v in d)}"

    ok = []
    for tag, (_, x, y, lim), theirs in zip(CLAIMS, C.CLAIMS, report["claims"]):
        mean, ci, verdict, by_room, without = C.contrast(tabs[lim], x, y)
        put(tag, mean, ci, tabs[lim], x, y)
        out[f"{key}/{tag}/verdict"] = "confirmed" if verdict == "confirmed" else "open"
        d = [v[x] - v[y] for v in tabs[lim].values()]
        ok.append(verdict == theirs["verdict"] and (sum(v > 0 for v in d), sum(v < 0 for v in d)) == (theirs["better"], theirs["worse"])
                  and abs(mean - theirs["diff"]) < 2e-4 and all(abs(a - b) < 2e-4 for a, b in zip(ci, theirs["ci"])))
        for r, name in ROOMS.items():
            out[f"{key}/{tag}/room/{name}"] = be.f3(by_room[r])
            out[f"{key}/{tag}/without/{name}"] = be.f3(without[r])
    be.check(f"{key}: the five claims, their intervals, verdicts and counts of better and worse games equal report.json",
             ok == [True] * 5, ", ".join(out[f"{key}/{t}/verdict"] for t in CLAIMS))
    out[f"{key}/confirmed"] = str(sum(out[f"{key}/{t}/verdict"] == "confirmed" for t in CLAIMS))
    out[f"{key}/replayed"] = str(sum(r["attempt"] != "1" for r in rows))  # episodes played again after a server error
    # supplementary, outside the plan: the interval grouped by room only (4 rooms, 3 degrees of freedom)
    grouped = 0
    for (_, x, y, lim), tag in zip(C.CLAIMS, CLAIMS):
        if out[f"{key}/{tag}/verdict"] != "confirmed":
            continue
        tab = tabs[lim]
        d = {g: v[x] - v[y] for g, v in tab.items()}
        mean = sum(d.values()) / len(d)
        by = collections.defaultdict(float)
        for g in d:
            by[room(g)] += (d[g] - mean) / len(d)
        q = len(by)
        half = C.t_quantile(1 - C.ALPHA / 2, q - 1) * math.sqrt(q / (q - 1) * sum(v * v for v in by.values()))
        grouped += mean - half <= 0
    out[f"{key}/roomgrouped"] = str(grouped)

    # described: the same differences within 50 steps against the rule, and against random examples (95%, from the package)
    theirs = {(d["first"], d["second"], d["steps"]): d for d in report["described"]}
    for x, y, lim in (("retrieved_task", "type_rule", 50), ("retrieved_task", "random_same_type", 50),
                      ("type_rule", "none", 20), ("random_same_type", "none", 20), ("placebo", "none", 20),
                      ("random_same_type", "type_rule", 20)):
        d = theirs[(x, y, lim)]
        mean, ci = contrast95(C, tabs[lim], x, y)
        be.check(f"{key}: described {SHORT[x]} - {SHORT[y]} within {lim} steps recomputed from per_episode.csv equals report.json",
                 abs(mean - d["diff"]) < 2e-4 and all(abs(a - b) < 2e-4 for a, b in zip(ci, d["ci"])), f"{mean:+.4f}")
        put(f"{SHORT[x]}-{SHORT[y]}/{lim}", mean, ci, tabs[lim], x, y)
    # the kitchen carries the lead over no memory within 50 steps (claim 4): the 57 games of the other three rooms
    kitchen = [g for g in tabs[50] if ROOMS[room(g)] == "kitchen"]
    rest = [g for g in tabs[50] if ROOMS[room(g)] != "kitchen"]
    for part, games in (("kitchen", kitchen), ("others", rest)):
        m, ci = mean_ci95([tabs[50][g]["retrieved_task"] - tabs[50][g]["none"] for g in games], C)
        put(f"c4/{part}", m, ci)
        out[f"{key}/c4/{part}/n"] = str(len(games))
    out[f"{key}/c4/roommean"] = be.f3(sum(
        sum(tabs[50][g]["retrieved_task"] - tabs[50][g]["none"] for g in tabs[50] if room(g) == r) / sizes[r]
        for r in sizes) / len(sizes))
    out[f"{key}/c4/kitchenextra"] = str(round(3 * sum(tabs[50][g]["retrieved_task"] - tabs[50][g]["none"] for g in kitchen)))
    out[f"{key}/c4/extra"] = str(wins[50]["retrieved_task"] - wins[50]["none"])
    return C, tabs, rows


def run(be):
    out = {}
    done = [one_model(be, out, key, pkg) for key, pkg in RUNS]
    (C, four, _), (_, nine, _) = done
    be.check("the unseen packages: both models played the same games", set(four[20]) == set(nine[20]), f"{len(four[20])} games")
    # what a similar goal adds over random walkthroughs of the same type, Qwen3-4B minus Qwen3.5-9B, paired by game (95%, after the results)
    gap = {g: {"x": four[20][g]["retrieved_task"] - four[20][g]["random_same_type"],
               "y": nine[20][g]["retrieved_task"] - nine[20][g]["random_same_type"]} for g in four[20]}
    mean, ci = contrast95(C, gap, "x", "y")
    out["models/uns/rt-same/20/diff"], out["models/uns/rt-same/20/ci"] = be.f3(mean), be.ci3(ci)
    pred = json.loads((ROOT / PRED).read_text(encoding="utf-8"))
    with (ROOT / BLOCKS).open(encoding="utf-8", newline="") as f:
        pairs = list(csv.DictReader(f))
    right = {r["task"]: int(r["place_right"]) for r in pairs if r["arm"] == "retrieved_task"}
    be.check("the unseen table of pairs covers the games played", set(right) == set(four[20]), f"{len(right)} games")
    pred_readme = " ".join((ROOT / "data/lab/alfworld-unseen-134-prediction/README.md").read_text(encoding="utf-8").split())

    # the frozen prediction: examples add most over the rule in cooling and heating (44 games, one kitchen)
    needed = [g for g in four[20] if kind(g) in COOK]
    other = [g for g in four[20] if kind(g) not in COOK]
    out["Uns/pred/needed"], out["Uns/pred/other"] = str(len(needed)), str(len(other))
    out["Uns/pred/kitchens"] = str(len({room(g) for g in needed}))

    def lead(x, lim, games):
        return sum((four[lim][g][x] - four[lim][g]["type_rule"] + nine[lim][g][x] - nine[lim][g]["type_rule"]) / 2
                   for g in games) / len(games)
    full = None
    for tag, x, lim in (("rt", "retrieved_task", 20), ("same", "random_same_type", 20), ("rt50", "retrieved_task", 50)):
        d = lead(x, lim, needed) - lead(x, lim, other)
        out[f"Uns/pred/{tag}/diff"] = be.f3(d)
        out[f"Uns/pred/{tag}/needed"], out[f"Uns/pred/{tag}/other"] = be.f3(lead(x, lim, needed)), be.f3(lead(x, lim, other))
        if tag == "rt":
            full = d
            be.check("the prediction test: the difference of the leads equals prediction.json",
                     abs(d - pred["test"]["diff"]) < 2e-4 and pred["test"]["games_examples_needed"] == len(needed), be.f3(d))
        if tag == "rt50":
            be.check("the prediction within 50 steps equals prediction.json",
                     abs(d - pred["within_50_steps"]["diff"]) < 2e-4, be.f3(d))
        if tag == "same":
            share = round(100 * d / full)
            out["Uns/pred/same/share"] = str(share)
            be.check("random examples of the same type give the share of the predicted lead that the README names (79%)",
                     "(79%)" in pred_readme and share == 79, f"{100 * d / full:.1f}%")
    # the plan's further conditions for a verdict (UNSEEN_PLAN.md): the same sign inside the rooms with cooling or heating
    # games and for each model alone; check.py of the prediction package does not test them, so the build does
    cook_rooms = {room(g) for g in needed}
    in_rooms = [g for g in four[20] if room(g) in cook_rooms]
    d_rooms = (lead("retrieved_task", 20, [g for g in in_rooms if kind(g) in COOK])
               - lead("retrieved_task", 20, [g for g in in_rooms if kind(g) not in COOK]))

    def lead1(tab, games):
        return sum(tab[20][g]["retrieved_task"] - tab[20][g]["type_rule"] for g in games) / len(games)
    d_models = [lead1(t, needed) - lead1(t, other) for t in (four, nine)]
    out["Uns/pred/cookrooms/diff"] = be.f3(d_rooms)
    be.check("the prediction: the same sign inside the rooms with cooling or heating games and for each model alone (plan)",
             full > 0 and d_rooms > 0 and all(d > 0 for d in d_models),
             f"rooms {sorted(cook_rooms)}: {be.f3(d_rooms)}; models {', '.join(be.f3(d) for d in d_models)}")
    # the prediction package's own script recomputes the test and its interval from both per_episode.csv files
    P = load("aamr_unseen_prediction_check", "data/lab/alfworld-unseen-134-prediction/check.py")
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            P.main()
        ran = True
    except SystemExit as e:
        ran = False if e.code else True
    be.check("the prediction package's check.py recomputes prediction.json from per_episode.csv", ran, "check.py")
    out["Uns/pred/ci"], out["Uns/pred/diff"] = be.ci3(pred["test"]["ci"]), be.f3(pred["test"]["diff"])
    out["Uns/pred/50/ci"] = be.ci3(pred["within_50_steps"]["ci"])
    for key, short in (("UnsFour", "qwen3-4b"), ("UnsNine", "qwen3.5-9b")):
        # from per_episode.csv: prediction.json keeps four places, and rounding those again can move the third
        pkg = "alfworld-unseen-134-" + short.replace("qwen3.5", "qwen35")
        diff, ci, _ = P.two_groups(P.lead(pkg, "retrieved_task", 20))
        out[f"{key}/pred/diff"], out[f"{key}/pred/ci"] = be.f3(diff), be.ci3(ci)
        out[f"{key}/pred/50/diff"] = be.f3(pred["within_50_steps"]["each_model_alone"][short]["diff"])
    out["Uns/pred/verdict"] = pred["test"]["verdict"]
    be.check("the prediction verdict is the one the README states", pred["test"]["verdict"] == "the prediction holds"
             and "holds in the narrow sense only" in pred_readme, pred["test"]["verdict"])

    # where the shown examples start in the right kind of place (a pointer, not a causal test)
    for key, (_, tabs, _) in zip(("UnsFour", "UnsNine"), done):
        for part, keep in (("none", lambda g: right[g] == 0), ("some", lambda g: right[g] > 0)):
            games = [g for g in tabs[20] if keep(g)]
            out[f"{key}/place/{part}/n"] = str(len(games))
            for x, y in (("retrieved_task", "random_same_type"), ("retrieved_task", "type_rule")):
                out[f"{key}/place/{part}/{SHORT[x]}-{SHORT[y]}"] = be.f3(
                    sum(tabs[20][g][x] - tabs[20][g][y] for g in games) / len(games))
    out["Uns/roomgrouped"] = str(int(out["UnsFour/roomgrouped"]) + int(out["UnsNine/roomgrouped"]))
    out["Uns/confirmed"] = str(int(out["UnsFour/confirmed"]) + int(out["UnsNine/confirmed"]))
    be.check("the confirmed claims whose interval grouped by room alone contains zero: the README's 4 of 8",
             (out["Uns/roomgrouped"], out["Uns/confirmed"]) == ("4", "8")
             and "leaves 4 of the 8 confirmed claims" in pred_readme, f"{out['Uns/roomgrouped']} of {out['Uns/confirmed']}")
    # the two similar walkthroughs are ranked by goal words, not filtered by type: how many are of another task type
    rt_pairs = [r for r in pairs if r["arm"] == "retrieved_task"]
    out["Uns/rt/othertype/games"] = str(sum(int(r["same_type"]) < 2 for r in rt_pairs))
    out["Uns/rt/othertype/walks"] = str(sum(2 - int(r["same_type"]) for r in rt_pairs))
    out["Uns/rt/walks"] = str(2 * len(rt_pairs))
    # the defect of the memory bank (Section 7, as for the 285 games): examples won without the final move, and games
    # whose object starts in two places; the five claims without both, as point estimates and 95% (described)
    walks = [json.loads(x) for x in open(ROOT / BANK, encoding="utf-8")]
    bad = {w["task"] for w in walks if w["steps"][-1]["action"].split()[0] in ("clean", "heat", "cool")}
    shown = {r["task"] for r in pairs if {r["source_1"], r["source_2"]} & bad}
    two = {r["task"] for r in csv.DictReader(open(ROOT / RUNS[0][1] / "per_episode.csv", encoding="utf-8"))
           if r["two_places"] == "1"}
    left = [g for g in four[20] if g not in shown | two]
    out["Uns/baddemos/n"], out["Uns/baddemos/bank"] = str(len(bad)), str(len(walks))
    out["Uns/baddemos/games"], out["Uns/twoplaces"] = str(len(shown)), str(len(two))
    out["Uns/baddemos/either"], out["Uns/baddemos/left"] = str(len(shown | two)), str(len(left))
    texts = {key: " ".join((ROOT / pkg / "README.md").read_text(encoding="utf-8").split()) for key, pkg in RUNS}
    be.check("the unseen packages: defective bank examples, games shown one, games with two places and games left equal the READMEs",
             all(f"Eleven of the {len(walks)} examples of the memory bank end without the last move" in t
                 and f"{len(two)} games have the object in two places" in t
                 and f"({len(four[20]) - len(shown)} games)" in t and f"({len(left)} games)" in t for t in texts.values())
             and len(bad) == 11, f"{len(bad)} of {len(walks)}, {len(shown)} shown, {len(two)} two places, {len(left)} left")
    for key, (Ck, tabs, _) in zip(("UnsFour", "UnsNine"), done):
        lows = {}
        for name, (_, x, y, lim) in zip(CLAIMS, Ck.CLAIMS):
            m, ci = contrast95(Ck, {g: tabs[lim][g] for g in left}, x, y)
            out[f"{key}/baddemos/{name}/diff"], out[f"{key}/baddemos/{name}/ci"] = be.f3(m), be.ci3(ci)
            lows[name] = ci[0]
        out[f"{key}/baddemos/diffs"] = "; ".join(f"{out[f'{key}/baddemos/{c}/diff']} {out[f'{key}/baddemos/{c}/ci']}" for c in CLAIMS)
        be.check(f"{key}: without both defects claims 1, 2 and 4 stay above zero at 95% (described), as the README says,"
                 " and no point estimate changes its sign",
                 all(lows[c] > 0 for c in ("c1", "c2", "c4"))
                 and all(not out[f"{key}/baddemos/{c}/diff"].startswith("-") for c in CLAIMS), out[f"{key}/baddemos/diffs"])

    def lead50(games):
        return 100 * sum(nine[50][g]["retrieved_task"] - nine[50][g]["none"] for g in games) / len(games)
    said = f"claim 4 falls from {lead50(nine[50]):+.1f} to {lead50(left):+.1f} without both defects"
    be.check("UnsNine: claim 4 without both defects equals the README's sentence", said in texts["UnsNine"], said)
    for k, v in out.items():
        if v == "-0.000":
            out[k] = "+0.000"
    be.check("no shown example starts in the right place in 36 games (the README's number)",
             out["UnsFour/place/none/n"] == "36" and "36 games where neither does" in pred_readme, out["UnsFour/place/none/n"])
    return out


HEADER = "% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.\n"
NAME = {"none": r"\texttt{none}", "placebo": r"\texttt{placebo}", "rule": "the type rule", "same": "random, same type",
        "rt": "similar goals"}


def _row(cells):
    return " & ".join(cells) + r" \\"


def table_claims(v):
    """The five claims of #477 on both models, with the lead in each room."""
    lines = [r"\begin{tabular}{@{}llll@{}}", r"\toprule",
             r"Claim (planned, 99\%) & Won within & Qwen3-4B & Qwen3.5-9B \\", r"\midrule"]
    for tag, x, y, lim in (("c1", "rt", "none", 20), ("c2", "rt", "placebo", 20), ("c3", "rt", "same", 20),
                           ("c4", "rt", "none", 50), ("c5", "rt", "rule", 20)):
        lines.append(_row([f"{NAME[x]} $-$ {NAME[y]}", f"{lim} steps"]
                          + [f"{v[f'{k}/{tag}/diff']} {v[f'{k}/{tag}/ci']}; {v[f'{k}/{tag}/wl']}, {v[f'{k}/{tag}/verdict']}"
                             for k, _ in RUNS]))
    lines += [r"\midrule", r"\multicolumn{4}{@{}l}{Lead in each room (kitchen, bedroom, bathroom, living room)} \\"]
    for tag, x, y, lim in (("c1", "rt", "none", 20), ("c3", "rt", "same", 20), ("c4", "rt", "none", 50), ("c5", "rt", "rule", 20)):
        lines.append(_row([f"{NAME[x]} $-$ {NAME[y]}", f"{lim} steps"]
                          + [", ".join(v[f"{k}/{tag}/room/{r}"] for r in ("kitchen", "bedroom", "bathroom", "living"))
                             for k, _ in RUNS]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])


def table_wins(v):
    """Plays won on valid_unseen by condition, within 20 and within 50 steps."""
    cols = [f"{k}/{{}}/{s}" for k, _ in RUNS for s in SHORT.values()]
    head = ["none", "filler", "rule", "random", "similar"]
    lines = [r"\begin{tabular}{@{}lrrrrrrrrrr@{}}", r"\toprule",
             r" & \multicolumn{5}{c}{Qwen3-4B} & \multicolumn{5}{c}{Qwen3.5-9B} \\",
             r"\cmidrule(lr){2-6}\cmidrule(l){7-11}", _row(["Plays won", *head, *head]), r"\midrule"]
    for lim in (20, 50):
        lines.append(_row([f"within {lim} steps (of {v['UnsFour/plays']})", *(v[c.format(f"won{lim}")] for c in cols)]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])
