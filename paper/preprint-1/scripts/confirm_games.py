"""The confirmation on 285 games that no earlier study of the project had played, on both Qwen models (#456), for
Section 5 (standard library).

Called by build_evidence.py. Inputs: data/lab/alfworld-confirm-285-qwen3-4b/ and data/lab/alfworld-confirm-285-qwen35-9b/
(per_episode.csv, report.json) and the pairs drawn before the run (tools/alfworld_ladder/rule_v2/data/confirm_blocks.csv).
`load`, `table` and `contrast` of the packages' own check.py are called unchanged: the unit is a game, its value the
share of wins over three repeats, and an interval is the wider of two, games independent and games grouped by room.

PLANNED in #456 before the first game: the four claims (98.75% each), the two checks of each claim and the described
comparisons (95%).
DESCRIPTIVE, chosen after the results: the wins by task type without a place to act on them, the wins whose object was
never put at the target, the episodes that copy a shown example, the split by a right place (its labels were in the
table of pairs before the run), the split by a shown example with the same object and destination (labels in the same
table), the difference between the two models, and the steps and tokens.
"""
import collections
import csv
import importlib.util
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
RUNS = (("ConfFour", "data/lab/alfworld-confirm-285-qwen3-4b"), ("ConfNine", "data/lab/alfworld-confirm-285-qwen35-9b"))
BLOCKS = "tools/alfworld_ladder/rule_v2/data/confirm_blocks.csv"
BANK = "tools/alfworld_ladder/v6/data/bank.jsonl"
SHORT = {"none": "none", "placebo": "placebo", "random_same_type": "same", "retrieved_task": "rt"}
ARMS = tuple(SHORT)
CLAIMS = ("t1", "t2", "t3", "t4")
TYPES = (("pick_and_place_simple", "simple"), ("pick_clean_then_place_in_recep", "clean"),
         ("pick_cool_then_place_in_recep", "cool"), ("pick_heat_then_place_in_recep", "heat"),
         ("pick_two_obj_and_place", "two"))
APPLIANCE = ("clean", "cool", "heat")


def input_files():
    return [f"{p}/{f}" for _, p in RUNS for f in ("check.py", "per_episode.csv", "report.json", "README.md")] + [BLOCKS, BANK]


def load(name, path):
    spec = importlib.util.spec_from_file_location(name, ROOT / path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def room(game):
    return game.split("/")[1].rsplit("-", 1)[1]


def part_difference(C, tab, x, y, inside, level=0.95):
    """x minus y in the games of `inside` minus the same in the other games; wider of games independent and grouped by room."""
    d = {g: v[x] - v[y] for g, v in tab.items()}
    parts = [[g for g in d if (g in inside) == flag] for flag in (True, False)]
    means = [sum(d[g] for g in part) / len(part) for part in parts]
    share = {g: sign * (d[g] - m) / len(part) for part, m, sign in zip(parts, means, (1, -1)) for g in part}
    rooms = collections.defaultdict(float)
    for g, s in share.items():
        rooms[room(g)] += s
    half = max(C.t_quantile(1 - (1 - level) / 2, len(v) - 1) * math.sqrt(len(v) / (len(v) - 1) * sum(s * s for s in v))
               for v in (share.values(), rooms.values()))
    diff = means[0] - means[1]
    return diff, [diff - half, diff + half]


def one_model(be, out, key, pkg, right, near):
    C = load(f"aamr_{key}_check", f"{pkg}/check.py")
    rows = C.load()
    report = json.loads((ROOT / pkg / "report.json").read_text(encoding="utf-8"))
    tabs = {lim: C.table(rows, lim) for lim in (20, 50)}

    def put(name, c):
        out[f"{key}/{name}/diff"], out[f"{key}/{name}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        out[f"{key}/{name}/wl"] = f"{c['better']}/{c['worse']}"

    def agrees(c, r):
        return (c["n"] == r["n"] and abs(c["diff"] - r["diff"]) <= 5e-5 and (c["better"], c["worse"]) == (r["better"], r["worse"])
                and all(abs(x - y) <= 5e-5 for x, y in zip(c["ci"], r["ci"])))

    out[f"{key}/n"] = str(len(tabs[20]))
    out[f"{key}/rooms"] = str(len({room(g) for g in tabs[20]}))
    out[f"{key}/episodes"] = f"{len(rows):,}".replace(",", "{,}")
    out[f"{key}/plays"] = str(3 * len(tabs[20]))
    wins = {lim: {a: sum(int(r[C.FIELD[lim]]) for r in rows if r["arm"] == a) for a in ARMS} for lim in (20, 50)}
    for lim in (20, 50):
        for a in ARMS:
            out[f"{key}/won{lim}/{SHORT[a]}"] = str(wins[lim][a])
            out[f"{key}/rate{lim}/{SHORT[a]}"] = f"{100 * wins[lim][a] / (3 * len(tabs[20])):.1f}"
    be.check(f"{key}: wins per condition equal report.json", wins == {lim: report["wins"][f"{lim} steps"] for lim in wins})

    ok = []
    for tag, (_, x, y, lim), theirs in zip(CLAIMS, C.CLAIMS, report["claims"]):
        c = C.contrast(tabs[lim], x, y, 0.9875)
        put(tag, c)
        out[f"{key}/{tag}/verdict"] = theirs["verdict"]
        ok.append(agrees(c, theirs) and (theirs["verdict"] == "confirmed") == (c["ci"][0] > 0))
    be.check(f"{key}: the four claims, their intervals and verdicts equal report.json", ok == [True] * 4)
    for (x, y, lim), theirs in zip(C.DESCRIBED, report["described"]):
        c = C.contrast(tabs[lim], x, y, 0.95)
        put(f"{SHORT[x]}-{SHORT[y]}/{lim}", c)
        ok.append(agrees(c, theirs))
    # after the results: by how much the lead over no memory falls between the two step limits, paired by game
    # (no games better/worse: differences of thirds do not cancel exactly, so ties would be miscounted)
    fall = C.contrast({g: {a: v[a] - tabs[50][g][a] for a in ("retrieved_task", "none")} for g, v in tabs[20].items()},
                      "retrieved_task", "none", 0.95)
    out[f"{key}/fall/diff"], out[f"{key}/fall/ci"] = be.f3(fall["diff"]), be.ci3(fall["ci"])
    two = {r["task"] for r in rows if r["two_places"] == "1"}
    checks = iter(report["checks"])
    for tag, (_, x, y, lim) in zip(CLAIMS, C.CLAIMS):
        n = collections.Counter(C.task_type(g) for g in tabs[lim])
        same = C.contrast(tabs[lim], x, y, 0.95, {g: 1 / (len(n) * n[C.task_type(g)]) for g in tabs[lim]})
        one = C.contrast({g: v for g, v in tabs[lim].items() if g not in two}, x, y, 0.95)
        put(f"{tag}/equaltypes", same)
        put(f"{tag}/oneplace", one)
        ok += [agrees(same, next(checks)), agrees(one, next(checks))]
    be.check(f"{key}: the described comparisons and the checks of the plan equal report.json", all(ok), f"{len(ok)} rows")
    out[f"{key}/twoplaces"] = str(len(two))

    # wins by task type, and the share of the extra wins over no memory that lies in the types with an appliance step
    by = {lim: collections.defaultdict(collections.Counter) for lim in (20, 50)}
    for r in rows:
        for lim in by:
            by[lim][C.task_type(r["task"])][r["arm"]] += int(r[C.FIELD[lim]])
    for t, s in TYPES:
        out[f"{key}/type/{s}/n"] = str(sum(C.task_type(g) == t for g in tabs[20]))
        for a in ARMS:
            for lim in by:
                out[f"{key}/type/{s}/{lim}/{SHORT[a]}"] = str(by[lim][t][a])
    extra = {s: by[20][t]["retrieved_task"] - by[20][t]["none"] for t, s in TYPES}
    out[f"{key}/extra/all"] = str(sum(extra.values()))
    out[f"{key}/extra/appliance"] = str(sum(extra[s] for s in APPLIANCE))
    out[f"{key}/extra/share"] = f"{100 * sum(extra[s] for s in APPLIANCE) / sum(extra.values()):.0f}"
    be.check(f"{key}: every game has one of the five task types", sum(
        C.task_type(g) in dict(TYPES) for g in tabs[20]) == len(tabs[20]))

    # sensitivity: wins whose object was never put at the target, and episodes that copy a shown example
    real = [{**r, "solved": str(int(r["solved"] == "1" and r["put_down"] == "1")),
             "won": str(int(r["won"] == "1" and r["put_down"] == "1"))} for r in rows]
    out[f"{key}/notputdown"] = str(sum(r["won"] == "1" and r["put_down"] == "0" for r in rows))
    lows = []
    for tag, (_, x, y, lim) in zip(CLAIMS, C.CLAIMS):
        c = C.contrast(C.table(real, lim), x, y, 0.9875)
        put(f"{tag}/putdown", c)
        lows.append(c["ci"][0])
    be.check(f"{key}: the four lower limits stay above zero when wins without the object at the target count as losses",
             min(lows) > 0, ", ".join(f"{x:+.3f}" for x in lows))
    copied = {r["task"] for r in rows if r["copied"] == "1"}
    out[f"{key}/copied/episodes"] = str(sum(r["copied"] == "1" for r in rows))
    out[f"{key}/copied/games"] = str(len(copied))
    put("t3/nocopied", C.contrast({g: v for g, v in tabs[20].items() if g not in copied}, "retrieved_task",
                                  "random_same_type", 0.9875))
    uncopied = [{**r, "solved": "0" if r["copied"] == "1" else r["solved"]} for r in rows]
    put("t3/copiedlost", C.contrast(C.table(uncopied, 20), "retrieved_task", "random_same_type", 0.9875))

    # split by whether a goal-similar example took its object from a kind of place that holds this game's object
    be.check(f"{key}: the table of pairs covers the games played", set(right) == set(tabs[20]), f"{len(right)} games")
    for part, flag in (("yes", True), ("no", False)):
        sub = {g: v for g, v in tabs[20].items() if right[g] == flag}
        out[f"{key}/place/{part}/n"] = str(len(sub))
        for y in ("none", "random_same_type"):
            put(f"rt-{SHORT[y]}/place/{part}", C.contrast(sub, "retrieved_task", y, 0.95))

    # the four claims apart for games where a goal-similar example had the same object and destination, and for the rest
    for part, flag in (("yes", True), ("no", False)):
        for tag, (_, x, y, lim) in zip(CLAIMS, C.CLAIMS):
            c = C.contrast({g: v for g, v in tabs[lim].items() if (g in near) == flag}, x, y, 0.9875)
            put(f"{tag}/samepair/{part}", c)
            out[f"{key}/{tag}/samepair/{part}/n"] = str(c["n"])
            out[f"{key}/{tag}/samepair/{part}/ci95"] = be.ci3(
                C.contrast({g: v for g, v in tabs[lim].items() if (g in near) == flag}, x, y, 0.95)["ci"])
    for tag, (_, x, y, lim) in zip(CLAIMS, C.CLAIMS):
        d, ci = part_difference(C, tabs[lim], x, y, near)
        out[f"{key}/{tag}/samepair/gap/diff"], out[f"{key}/{tag}/samepair/gap/ci"] = be.f3(d), be.ci3(ci)

    # steps and tokens (prompt and answers of the whole episode), described
    total = {a: [sum(int(r[f]) for r in rows if r["arm"] == a) for f in ("tokens", "steps")] for a in ARMS}
    for a in ARMS:
        out[f"{key}/tokensperwin/{SHORT[a]}"] = f"{total[a][0] / wins[50][a] / 1000:.1f}"
        out[f"{key}/tokensperplay/{SHORT[a]}"] = f"{total[a][0] / sum(r['arm'] == a for r in rows) / 1000:.1f}"
        out[f"{key}/tokensperstep/{SHORT[a]}"] = f"{total[a][0] / total[a][1]:,.0f}".replace(",", "{,}")
    out[f"{key}/tokensperwin/change"] = (
        f"{100 * (1 - (total['retrieved_task'][0] / wins[50]['retrieved_task']) / (total['none'][0] / wins[50]['none'])):.0f}")
    out[f"{key}/tokensperstep/change"] = (
        f"{100 * (total['retrieved_task'][0] / total['retrieved_task'][1] / (total['none'][0] / total['none'][1]) - 1):.0f}")
    for a in ARMS:  # answers without a legal action and answers cut off at the token limit, per 100 steps
        for f, name in (("invalid_actions", "invalid"), ("truncated", "cut")):
            out[f"{key}/{name}/{SHORT[a]}"] = f"{100 * sum(int(r[f]) for r in rows if r['arm'] == a) / total[a][1]:.1f}"
    ep = collections.defaultdict(dict)
    for r in rows:
        ep[(r["task"], r["repeat"])][r["arm"]] = r
    both = [v for v in ep.values() if v["none"]["won"] == v["retrieved_task"]["won"] == "1"]
    out[f"{key}/bothwon/n"] = str(len(both))
    for a in ("none", "retrieved_task"):
        out[f"{key}/bothwon/steps/{SHORT[a]}"] = f"{sum(int(v[a]['won_step']) for v in both) / len(both):.1f}"
    return C, tabs


def run(be):
    out = {}
    pairs = list(csv.DictReader(open(ROOT / BLOCKS, encoding="utf-8", newline="")))
    right = {r["task"]: int(r["place_right"]) > 0 for r in pairs if r["arm"] == "retrieved_task"}
    near = {r["task"] for r in pairs if r["arm"] == "retrieved_task" and int(r["same_pair"]) > 0}
    thing = lambda g: tuple(g.split("/")[1].split("-")[i] for i in (1, 3))  # object and destination in a game id
    be.check("#456: the label 'same object and destination' equals the game ids", near == {
        r["task"] for r in pairs if r["arm"] == "retrieved_task" and thing(r["task"]) in (thing(r["source_1"]), thing(r["source_2"]))},
        f"{len(near)} games")
    kind = lambda g: g.split("/")[1].split("-")[0]
    out["Conf/pairs/rt/samepairothertype"] = str(sum(not any(
        thing(r[s]) == thing(r["task"]) and kind(r[s]) == kind(r["task"]) for s in ("source_1", "source_2"))
        for r in pairs if r["arm"] == "retrieved_task" and r["task"] in near))
    out["Conf/pairs/rt/othergoal"] = str(sum(r["arm"] == "retrieved_task" for r in pairs) - len(near))
    for arm, s in (("retrieved_task", "rt"), ("random_same_type", "same")):
        mine = [r for r in pairs if r["arm"] == arm]
        out[f"Conf/pairs/{s}/samepair"] = str(sum(int(r["same_pair"]) > 0 for r in mine))
        out[f"Conf/pairs/{s}/sameroom"] = str(sum(int(r["same_floor_plan"]) > 0 for r in mine))
        out[f"Conf/pairs/{s}/placeright"] = str(sum(int(r["place_right"]) > 0 for r in mine))
    done = [one_model(be, out, key, pkg, right, near) for key, pkg in RUNS]
    (C, four), (_, nine) = done
    be.check("#456: both models played the same games", set(four[20]) == set(nine[20]), f"{len(four[20])} games")
    bank = {room(json.loads(x)["task"]) for x in open(ROOT / BANK, encoding="utf-8")}
    out["Conf/bankrooms/games"] = str(sum(room(g) in bank for g in four[20]))
    out["Conf/bankrooms/rooms"] = str(len({room(g) for g in four[20]} & bank))
    fresh = [g for g in four[20] if room(g) not in bank]
    out["Conf/newrooms/games"], out["Conf/newrooms/rooms"] = str(len(fresh)), str(len({room(g) for g in fresh}))
    out["Conf/newrooms/plays"] = str(3 * len(fresh))
    # the random pair is not always as long as the similar pair: claim 3 without the games where it differs by over 3%
    off = {r["task"] for r in pairs if r["arm"] == "random_same_type" and abs(float(r["length_diff"])) > 0.03}
    out["Conf/pairs/same/offlength"] = str(len(off))
    out["Conf/pairs/same/maxlength"] = f"{100 * max(abs(float(r['length_diff'])) for r in pairs if r['arm'] == 'random_same_type'):.0f}"
    for (key, _), (_, tabs) in zip(RUNS, done):
        for a in ("none", "retrieved_task"):
            out[f"{key}/newrooms/{SHORT[a]}"] = str(round(sum(3 * tabs[20][g][a] for g in fresh)))
        c = C.contrast({g: v for g, v in tabs[20].items() if g not in off}, "retrieved_task", "random_same_type", 0.9875)
        out[f"{key}/t3/samelength/diff"], out[f"{key}/t3/samelength/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        be.check(f"{key}: claim 3 stays above zero without the games whose random pair has another length", c["ci"][0] > 0,
                 f"{c['n']} games, {be.f3(c['diff'])} {be.ci3(c['ci'])}")
    # walkthroughs in the bank that were won without the final move: their last action cleans, heats or cools the object
    walks = [json.loads(x) for x in open(ROOT / BANK, encoding="utf-8")]
    bad = {w["task"] for w in walks if w["steps"][-1]["action"].split()[0] in ("clean", "heat", "cool")}
    shown = {r["task"] for r in pairs if {r["source_1"], r["source_2"]} & bad}
    two = {r["task"] for r in csv.DictReader(open(ROOT / RUNS[0][1] / "per_episode.csv", encoding="utf-8")) if r["two_places"] == "1"}
    left = [g for g in four[20] if g not in shown | two]
    out["Conf/baddemos/n"], out["Conf/baddemos/bank"] = str(len(bad)), str(len(walks))
    out["Conf/baddemos/games"], out["Conf/baddemos/left"] = str(len(shown)), str(len(left))
    texts = [" ".join((ROOT / pkg / "README.md").read_text(encoding="utf-8").split()) for _, pkg in RUNS]
    be.check("#456: the defective walkthroughs, the games that were shown one and the games left equal the README",
             f"{len(bad)} of the {len(walks)} solved games in the memory bank have the same defect" in texts[1]
             and f"({len(shown)} games in all)" in texts[1] and f"({len(left)} games left)" in texts[1],
             f"{len(bad)} of {len(walks)}, {len(shown)} games, {len(left)} left")
    for (key, _), (_, tabs), t in zip(RUNS, done, texts):
        clean = [C.contrast({g: tabs[lim][g] for g in left}, x, y, 0.95) for _, x, y, lim in C.CLAIMS]
        mine = [c["diff"] for c in clean]
        out[f"{key}/baddemos/diffs"] = "; ".join(f"{be.f3(c['diff'])} {be.ci3(c['ci'])}" for c in clean)
        said = "{:+.1f}, {:+.1f}, {:+.1f} and {:+.1f} points".format(*(100 * d for d in mine))
        be.check(f"{key}: the four differences without these games equal the README and stay positive",
                 said in t and min(mine) > 0, said)
    # the same contrast on Qwen3-4B minus Qwen3.5-9B, paired by game (95%, chosen after the results)
    for tag, x, y, lim in (("rt-same/20", "retrieved_task", "random_same_type", 20),
                           ("rt-same/50", "retrieved_task", "random_same_type", 50),
                           ("rt-none/20", "retrieved_task", "none", 20),
                           ("same-none/20", "random_same_type", "none", 20)):
        tab = {g: {"x": four[lim][g][x] - four[lim][g][y], "y": nine[lim][g][x] - nine[lim][g][y]} for g in four[lim]}
        c = C.contrast(tab, "x", "y", 0.95)
        out[f"models/conf/{tag}/diff"], out[f"models/conf/{tag}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
    return out


HEADER = "% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.\n"
NAME = {"none": r"\texttt{none}", "placebo": r"\texttt{placebo}", "same": "random, same type", "rt": "similar goals"}


def _row(cells):
    return " & ".join(cells) + r" \\"


def table_claims(v):
    """The four claims of #456 on both models."""
    lines = [r"\begin{tabular}{@{}llll@{}}", r"\toprule", r"Claim (planned, 98.75\%) & Won within & Qwen3-4B & Qwen3.5-9B \\",
             r"\midrule"]
    for tag, x, y, lim in (("t1", "rt", "none", 20), ("t2", "rt", "placebo", 20), ("t3", "rt", "same", 20), ("t4", "rt", "none", 50)):
        lines.append(_row([f"{NAME[x]} $-$ {NAME[y]}", f"{lim} steps"]
                          + [f"{v[f'{k}/{tag}/diff']} {v[f'{k}/{tag}/ci']}; {v[f'{k}/{tag}/wl']}" for k, _ in RUNS]))
    lines += [r"\midrule", r"\multicolumn{4}{@{}l}{Described (95\%)} \\"]
    for x, y, lim in (("placebo", "none", 20), ("same", "none", 20), ("same", "placebo", 20), ("rt", "same", 50),
                      ("rt", "placebo", 50), ("placebo", "none", 50)):
        lines.append(_row([f"{NAME[x]} $-$ {NAME[y]}", f"{lim} steps"]
                          + [f"{v[f'{k}/{x}-{y}/{lim}/diff']} {v[f'{k}/{x}-{y}/{lim}/ci']}" for k, _ in RUNS]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])


def table_wins(v):
    """Wins of both models: all games at both limits, and by task type within 20 steps."""
    cols = [f"{k}/{{}}/{s}" for k, _ in RUNS for s in SHORT.values()]
    head = ["none", "placebo", "random", "similar"]
    lines = [r"\begin{tabular}{@{}lrrrrrrrrr@{}}", r"\toprule",
             r" & & \multicolumn{4}{c}{Qwen3-4B} & \multicolumn{4}{c}{Qwen3.5-9B} \\",
             r"\cmidrule(lr){3-6}\cmidrule(l){7-10}", _row(["Games won", "Plays", *head, *head]), r"\midrule"]
    for lim in (20, 50):
        lines.append(_row([f"all, within {lim} steps", v["ConfFour/plays"], *(v[c.format(f"won{lim}")] for c in cols)]))
    lines.append(r"\midrule")
    for s, text in (("simple", "place an object"), ("clean", "clean, then place"), ("cool", "cool, then place"),
                    ("heat", "heat, then place"), ("two", "place two objects")):
        lines.append(_row([f"{text}, 20 steps", str(3 * int(v[f"ConfFour/type/{s}/n"])),
                           *(v[c.format(f"type/{s}/20")] for c in cols)]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])


def table_pairs(v):
    """The four claims, apart for games with and without a shown example about the same object and destination."""
    head = [f"same ({v['Conf/pairs/rt/samepair']})", f"other ({v['Conf/pairs/rt/othergoal']})"]
    lines = [r"\begin{tabular}{@{}llllll@{}}", r"\toprule", r" & & \multicolumn{2}{l}{Qwen3-4B} & \multicolumn{2}{l}{Qwen3.5-9B} \\",
             _row(["Difference (98.75\\%)", "Won within", *head, *head]), r"\midrule"]
    for tag, x, y, lim in (("t1", "rt", "none", 20), ("t2", "rt", "placebo", 20), ("t3", "rt", "same", 20), ("t4", "rt", "none", 50)):
        lines.append(_row([f"{NAME[x]} $-$ {NAME[y]}", f"{lim} steps"]
                          + [f"{v[f'{k}/{tag}/samepair/{p}/diff']} {v[f'{k}/{tag}/samepair/{p}/ci']}" for k, _ in RUNS for p in ("yes", "no")]))
    return "\n".join([HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])
