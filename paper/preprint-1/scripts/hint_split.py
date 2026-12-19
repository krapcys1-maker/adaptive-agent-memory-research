"""Where the walkthroughs' lead over the padded rule card sits, for the two Qwen repeats of RULE-V2 (standard library).

Called by build_evidence.py. EXPLORATORY: both splits were chosen after the results had been seen.

Split a ("place"): does at least one of the two walkthroughs shown to `retrieved_task` take its own object from a kind of
receptacle that, at the start of the tested game, holds the object this game asks for? Read from the column
`P_holds_target` of tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv, which was made without any episode.

Split b ("pair"): does the expert bank contain a walkthrough with the same pair of object type and goal receptacle type
(the lamp in lamp games), whatever its task type?

Also: the difference between the two models on the same games, the make-up of the banks, and cut-off answers.
"""
import collections
import csv
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
TABLE = "tools/alfworld_ladder/rule_v2/data/stale_pr_table.csv"
BANK = "tools/alfworld_ladder/v6/data/bank.jsonl"
RUNS = ("RuleQ", "RuleNine")
ARMS = ("placebo", "type_rule", "retrieved_task")
LIMIT = 20


def input_files():
    return [TABLE, BANK]


def jsonl(path):
    with (ROOT / path).open(encoding="utf-8") as f:
        return [json.loads(line) for line in f]


def pair(task):
    """'train/pick_heat_then_place_in_recep-Mug-None-CoffeeMachine-14/trial_...' -> ('Mug', 'CoffeeMachine')"""
    _, obj, _, receptacle, _ = task.split("train/", 1)[1].split("/")[0].split("-")
    return obj, receptacle


def hints():
    """Game -> number of shown walkthroughs (0, 1 or 2) that point to a right kind of place; game -> the walkthroughs."""
    good, shown = collections.defaultdict(set), collections.defaultdict(dict)
    with (ROOT / TABLE).open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f):
            shown[r["unit"]][r["item"]] = r["walkthrough"]
            if r["P_holds_target"] == "1":
                good[r["unit"]].add(r["item"])
    return {u: len(good[u]) for u in shown}, {u: [v[i] for i in sorted(v)] for u, v in shown.items()}


def load(folder):
    """Game -> arm -> record."""
    out = collections.defaultdict(dict)
    for r in jsonl(f"data/contrib/{folder}/records.jsonl"):
        out[r["unit"]][r["arm"]] = r
    return out


def won(record, limit=LIMIT):
    m = record["metrics"]
    return int(bool(m["won"]) and m["won_step"] <= limit)


def groups(games):
    counts, _ = hints()
    known = {pair(x["task"]) for x in jsonl(BANK)}
    return {"place/yes": [g for g in games if counts[g] > 0], "place/no": [g for g in games if counts[g] == 0],
            "pair/yes": [g for g in games if pair(g) in known], "pair/no": [g for g in games if pair(g) not in known]}


def clustered(be, pairs):
    m = sum(d for _, d in pairs) / len(pairs)
    se, _ = be.cluster_se(pairs, be.floor_plan)
    return m, [m - be.Z95 * se, m + be.Z95 * se]


def run(be, runs):
    folder = {r["key"]: r["dir"] for r in runs}
    data = {k: load(folder[k]) for k in RUNS}
    games = sorted(data[RUNS[0]])
    _, shown = hints()
    be.check("split by place hint: the table lists the two walkthroughs that each model was shown in every game",
             all(data[k][g]["retrieved_task"]["memory_sources"] == shown.get(g) for k in RUNS for g in games),
             f"{len(games)} games, {len(RUNS)} models")
    split = groups(games)
    out = {}
    for s in ("place", "pair"):
        yes, no = split[f"{s}/yes"], split[f"{s}/no"]
        be.check(f"split by {s}: the two groups add up to all games", len(yes) + len(no) == len(games)
                 and not set(yes) & set(no), f"{len(yes)} + {len(no)} games")
    for name, members in split.items():
        out[f"split/{name}/n"] = str(len(members))
        out[f"split/{name}/heatcool"] = str(sum("/pick_heat" in g or "/pick_cool" in g for g in members))
        for k in RUNS:
            wins = {a: sum(won(data[k][g][a]) for g in members) for a in ARMS}
            for a, v in wins.items():
                out[f"split/{k}/{name}/{a}"] = str(v)
            diff, ci = clustered(be, [(g, won(data[k][g]["retrieved_task"]) - won(data[k][g]["type_rule"]))
                                      for g in members])
            out[f"split/{k}/{name}/net"] = f"{wins['retrieved_task'] - wins['type_rule']:+d}"
            out[f"split/{k}/{name}/diff"], out[f"split/{k}/{name}/ci"] = be.f3(diff), be.ci3(ci)

    # Is the lead larger in the first group than in the second? Each game's deviation from its group mean, weighted so that
    # the clustered standard error of the mean is the one of the difference between the two group means
    for s in ("place", "pair"):
        for k in RUNS:
            d = {g: won(data[k][g]["retrieved_task"]) - won(data[k][g]["type_rule"]) for g in games}
            mean = {w: sum(d[g] for g in split[f"{s}/{w}"]) / len(split[f"{s}/{w}"]) for w in ("yes", "no")}
            gap = mean["yes"] - mean["no"]
            scores = [(g, gap + sign * len(games) / len(split[f"{s}/{w}"]) * (d[g] - mean[w]))
                      for w, sign in (("yes", 1), ("no", -1)) for g in split[f"{s}/{w}"]]
            diff, ci = clustered(be, scores)
            out[f"split/{k}/{s}/gap/diff"], out[f"split/{k}/{s}/gap/ci"] = be.f3(diff), be.ci3(ci)

    # The same difference in both models, paired by game: 9B minus 4B, descriptive
    four, nine = RUNS
    for tag, limit in (("", 20), ("T50/", 50)):
        for a, b in (("retrieved_task", "type_rule"), ("type_rule_bare", "none"), ("retrieved_self", "retrieved_task")):
            d = {k: {g: won(data[k][g][a], limit) - won(data[k][g][b], limit) for g in games} for k in RUNS}
            diff, ci = clustered(be, [(g, d[nine][g] - d[four][g]) for g in games])
            out[f"models/{tag}{a}-{b}/diff"], out[f"models/{tag}{a}-{b}/ci"] = be.f3(diff), be.ci3(ci)

    # Banks: wins of the model itself against the expert bank, heating and cooling
    def transform(bank):
        return sum(x["type"].startswith(("pick_heat", "pick_cool")) for x in bank)
    expert = jsonl(BANK)
    out["bank/expert/n"], out["bank/expert/heatcool"] = str(len(expert)), str(transform(expert))
    for k in RUNS:
        own = jsonl(f"data/contrib/{folder[k]}/self_bank.jsonl")
        out[f"bank/{k}/n"], out[f"bank/{k}/heatcool"] = str(len(own)), str(transform(own))

    # Answers cut off at the token limit, per step; untagged answers that were not cut off, per arm
    for k in RUNS:
        rate, untagged = {}, collections.Counter()
        for a in data[k][games[0]]:
            ms = [data[k][g][a]["metrics"] for g in games]
            rate[a] = sum(m["truncated"] for m in ms) / sum(m["steps"] for m in ms)
            untagged[a] = sum(m["untagged_not_truncated"] for m in ms)
        for a, v in rate.items():
            out[f"{k}/cut/{a}"] = f"{v:.3f}"
        out[f"{k}/cut/min"], out[f"{k}/cut/max"] = f"{min(rate.values()):.3f}", f"{max(rate.values()):.3f}"
        out[f"{k}/untaggedmax"], out[f"{k}/untaggedtotal"] = str(max(untagged.values())), str(sum(untagged.values()))
    return out


def table_split(values):
    """The exploratory split as a LaTeX table."""
    label = {"place/yes": "at least one shown walkthrough names a right kind of place",
             "place/no": "no shown walkthrough does",
             "pair/yes": "object--goal pair occurs in the expert bank", "pair/no": "pair does not occur in the bank"}
    lines = [r"\begin{tabular}{@{}lrrrlrrl@{}}", r"\toprule",
             r" & & \multicolumn{3}{l}{Qwen3-4B} & \multicolumn{3}{l}{Qwen3.5-9B} \\",
             r"Games & $n$ & card & walk. & difference & card & walk. & difference \\", r"\midrule"]
    for name, text in label.items():
        cells = [text, values[f"split/{name}/n"]]
        for k in RUNS:
            v = f"split/{k}/{name}/"
            cells += [values[v + "type_rule"], values[v + "retrieved_task"], f"{values[v + 'diff']} {values[v + 'ci']}"]
        lines.append(" & ".join(cells) + r" \\")
        if name == "place/no":
            lines.append(r"\midrule")
    return "\n".join(["% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.", "",
                      *lines, r"\bottomrule", r"\end{tabular}", ""])


def table_models(be, runs):
    """Planned and 50-step comparisons of the two Qwen repeats, side by side."""
    by = {r["key"]: r for r in runs}
    name = {"retrieved_task": "walkthroughs", "type_rule": "padded card", "type_rule_bare": "bare card", "none": "none",
            "placebo": "placebo", "retrieved_self": "own episodes"}
    planned = by[RUNS[0]]["planned"]
    late = [("retrieved_task", "type_rule"), ("retrieved_task", "type_rule_bare"), ("retrieved_self", "retrieved_task")]
    lines = [r"\begin{tabular}{@{}llll@{}}", r"\toprule", r"Limit & Contrast & Qwen3-4B & Qwen3.5-9B \\", r"\midrule"]
    for limit, field, pairs in ((20, "contrasts", planned), (50, "contrasts50", late)):
        for i, (a, b) in enumerate(pairs):
            cells = [f"{limit} steps" if i == 0 else "", f"{name[a]} $-$ {name[b]}"]
            for k in RUNS:
                c = by[k][field][f"{a}-{b}"]
                cells.append(f"{be.f3(c['diff'])} {be.ci3(c['ci'])}")
            lines.append(" & ".join(cells) + r" \\")
        if limit == 20:
            lines.append(r"\midrule")
    return "\n".join(["% GENERATED by paper/preprint-1/scripts/build_evidence.py -- do not edit by hand.", "",
                      *lines, r"\bottomrule", r"\end{tabular}", ""])
