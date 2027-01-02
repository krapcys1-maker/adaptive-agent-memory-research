"""Answer format in the confirmation on 285 games (#456), for Section 5 and the limitations (standard library).

Called by build_evidence.py. The packages data/lab/alfworld-confirm-285-*/ publish invalid and cut-off answers, but not
the two counters on which the laboratory's format rule rests, answers without an action tag that were not cut off and
requests repeated after an empty answer. data/confirm_answer_format.csv adds both (and the counter of V4's older rule)
for every episode, as numbers only. Every other number comes from
the packages. Counters are pooled over the steps of an arm. The interval of a difference treats the episodes of a game as
one unit; it is the wider of two, games independent and games grouped by room, as in the packages' check.py.

CHOSEN AFTER THE RESULTS: the plan of #456 sets no format criterion. The rule applied here is the one that the laboratory
has used since V5B: a counter fails if the difference exceeds 0.03 per step and its interval excludes zero.

With the full records of the two runs (not public, because they hold the model's answers) the file can be made again:

    python paper/preprint-1/scripts/confirm_format.py --records <4B records.jsonl> <9B records.jsonl>
"""
import argparse
import collections
import csv
import json
import math
from pathlib import Path

import confirm_games as G

FILE = "paper/preprint-1/data/confirm_answer_format.csv"
NEW = ("untagged_not_truncated", "invalid_no_action_tag", "empty_retries")
OLD = ("steps", "tokens", "invalid_actions", "truncated")
MODEL = {"ConfFour": "qwen3-4b", "ConfNine": "qwen35-9b"}
COUNTERS = (("untagged", "untagged_not_truncated"), ("notag", "invalid_no_action_tag"), ("cut", "truncated"),
            ("invalid", "invalid_actions"))
PAIRS = (("retrieved_task", "placebo"), ("retrieved_task", "none"), ("placebo", "none"),
         ("retrieved_task", "random_same_type"))
TOLERANCE = 0.03


def input_files():
    return [FILE]


def episodes(pkg):
    rows = list(csv.DictReader(open(G.ROOT / pkg / "per_episode.csv", encoding="utf-8", newline="")))
    return {(r["task"], r["repeat"], r["arm"]): r for r in rows}


def make(paths):
    """The file from the full records; stops unless every record agrees with the published row of its episode."""
    lines = []
    for (key, pkg), path in zip(G.RUNS, paths):
        public, seen = episodes(pkg), {}
        for text in open(path, encoding="utf-8"):
            r = json.loads(text)
            name, task = r["unit"].split("~", 1)
            k, m = (task, name[2:], r["arm"]), r["metrics"]
            if k in seen or k not in public or any(int(public[k][f]) != int(m[f]) for f in OLD):
                raise SystemExit(f"{key}: record and published row differ: {k}")
            seen[k] = m
        if set(seen) != set(public):
            raise SystemExit(f"{key}: {len(public) - len(seen)} published episodes have no record")
        lines += [[MODEL[key], *k, *(seen[k][f] for f in NEW)] for k in public]
    with open(G.ROOT / FILE, "w", encoding="utf-8", newline="") as f:
        out = csv.writer(f, lineterminator="\n")
        out.writerow(["model", "task", "repeat", "arm", *NEW])
        out.writerows(lines)
    print(f"{len(lines)} episodes written to {FILE}; every record agrees with its published row")


def rate_difference(C, count, steps, x, y, level=0.95):
    """Pooled rate per step of arm x minus arm y. count, steps: game -> arm -> sum over the repeats."""
    games = sorted(count)
    total = {a: (sum(count[g][a] for g in games), sum(steps[g][a] for g in games)) for a in (x, y)}
    rate = {a: k / s for a, (k, s) in total.items()}
    part = {g: (count[g][x] - rate[x] * steps[g][x]) / total[x][1] - (count[g][y] - rate[y] * steps[g][y]) / total[y][1]
            for g in games}
    rooms = collections.defaultdict(float)
    for g in games:
        rooms[G.room(g)] += part[g]
    half = 0
    for values in (part.values(), rooms.values()):
        n = len(values)
        half = max(half, C.t_quantile(1 - (1 - level) / 2, n - 1) * math.sqrt(n / (n - 1) * sum(v * v for v in values)))
    diff = rate[x] - rate[y]
    return diff, [diff - half, diff + half]


def run(be):
    out, extra = {}, collections.defaultdict(dict)
    for r in csv.DictReader(open(G.ROOT / FILE, encoding="utf-8", newline="")):
        extra[r["model"]][(r["task"], r["repeat"], r["arm"])] = r
    for key, pkg in G.RUNS:
        C = G.load(f"aamr_{key}_format", f"{pkg}/check.py")
        public, mine = episodes(pkg), extra[MODEL[key]]
        be.check(f"{key}: the file of answer formats covers the published episodes", set(public) == set(mine),
                 f"{len(mine)} episodes")
        rows = {k: {**public[k], **{f: mine[k][f] for f in NEW}} for k in public}
        # an answer without a tag is never an allowed action, and it is either cut off or counted as untagged
        be.check(f"{key}: the answers without a tag fit the published counters of every episode", all(
            0 <= int(r["invalid_no_action_tag"]) <= min(int(r["invalid_actions"]),
                                                        int(r["untagged_not_truncated"]) + int(r["truncated"]))
            and int(r["untagged_not_truncated"]) + int(r["truncated"]) <= int(r["steps"]) for r in rows.values()))
        be.check(f"{key}: no request was repeated after an empty answer", all(r["empty_retries"] == "0" for r in rows.values()))
        steps = collections.defaultdict(collections.Counter)
        for (game, _, arm), r in rows.items():
            steps[game][arm] += int(r["steps"])
        for name, field in COUNTERS:
            count = collections.defaultdict(collections.Counter)
            for (game, _, arm), r in rows.items():
                count[game][arm] += int(r[field])
            for a in G.ARMS:
                n = sum(count[g][a] for g in count)
                out[f"{key}/format/{name}/{G.SHORT[a]}"] = f"{n / sum(steps[g][a] for g in steps):.3f}"
                out[f"{key}/format/{name}/{G.SHORT[a]}/n"] = f"{n:,}".replace(",", "{,}")
            for x, y in PAIRS:
                diff, ci = rate_difference(C, count, steps, x, y)
                tag = f"{key}/format/{name}/{G.SHORT[x]}-{G.SHORT[y]}"
                out[f"{tag}/diff"], out[f"{tag}/ci"] = be.f3(diff), be.ci3(ci)
                out[f"{tag}/balanced"] = "no" if abs(diff) > TOLERANCE and ci[0] * ci[1] > 0 else "yes"
    return out


def table(v):
    """Answers without a tag, cut off or not accepted, per step: both models, four arms, two differences."""
    lines = [r"\begin{tabular}{@{}lrrrrll@{}}", r"\toprule",
             G._row(["Answers per step", "none", "placebo", "random", "similar", r"similar $-$ placebo", r"similar $-$ none"])]
    for (key, _), model in zip(G.RUNS, ("Qwen3-4B", "Qwen3.5-9B")):
        lines += [r"\midrule", rf"\multicolumn{{7}}{{@{{}}l}}{{{model}}} \\"]
        for name, text in (("untagged", "no action tag, not cut off"), ("cut", "cut off at the token limit"),
                           ("invalid", "no action that the game allowed")):
            k = f"{key}/format/{name}"
            lines.append(G._row([text, *(v[f"{k}/{s}"] for s in G.SHORT.values()),
                                 *(f"{v[f'{k}/{d}/diff']} {v[f'{k}/{d}/ci']}" for d in ("rt-placebo", "rt-none"))]))
    return "\n".join([G.HEADER, *lines, r"\bottomrule", r"\end{tabular}", ""])


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--records", nargs=2, required=True, metavar=("QWEN3_4B", "QWEN35_9B"))
    make(ap.parse_args().records)
