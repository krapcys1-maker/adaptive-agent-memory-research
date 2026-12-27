"""TextCraft with a clearer message (#452), one sentence against remembered wins in TextCraft (#427) and the ScienceWorld
run with Claude Haiku 5.5 (#462), for Section 5 (standard library).

Called by build_evidence.py. Inputs:
- data/lab/textcraft-clear-v1/ (per_run.csv, README.md) and data/lab/textcraft-loop-v1/per_unit.csv. The solved counts
  are computed with `load` of the package's check.py. The intervals are the ones of the README, from the script fixed
  before the run (20,000 resamples with numpy); the build repeats them with its own 5,000 resamples and stops if a limit
  differs by more than 0.6 points.
- data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c1 to -c8/records.jsonl and
  data/contrib/textcraft-syntax-qwen35-9b-kangtegong-tune/records.jsonl (@kangtegong, PR #469 and #459). Counts,
  differences, steps and tokens only. The registered interval groups the items by raw material, which needs
  Minecraft's recipe files; they are not redistributed, so `decide` of tools/textcraft_syntax gives it, not this build. The
  intervals here group the two plays of an item and are marked as ours.
- data/lab/scienceworld-walkthrough-haiku-v1/per_episode.csv, with the method of the package's check.py.
"""
import collections
import csv
import importlib.util
import json
import math
import random
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
CLEAR = "data/lab/textcraft-clear-v1"
LOOP = "data/lab/textcraft-loop-v1/per_unit.csv"
SYNTAX = [f"data/contrib/textcraft-syntax-qwen3-4b-kangtegong-c{i}/records.jsonl" for i in range(1, 9)]
TUNE = "data/contrib/textcraft-syntax-qwen35-9b-kangtegong-tune/records.jsonl"
SCIENCE = "data/lab/scienceworld-walkthrough-haiku-v1/per_episode.csv"
CONDS = ("none", "placebo", "syntax_hint", "experience_memory")
KEY = {"none": "none", "placebo": "placebo", "syntax_hint": "hint", "experience_memory": "memory"}
REPS = 5000


def input_files():
    return [f"{CLEAR}/{f}" for f in ("README.md", "check.py", "per_run.csv")] + [LOOP, *SYNTAX, TUNE, SCIENCE]


def half(x):
    return f"{x:.1f}".removesuffix(".0")


def clear_part(be, out):
    spec = importlib.util.spec_from_file_location("aamr_clear_check", ROOT / CLEAR / "check.py")
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    new, past, tasks, split = C.load()
    readme = (ROOT / CLEAR / "README.md").read_text(encoding="utf-8").replace("\u2212", "-")

    def won(r):
        return int(float(r["solved"]))
    y = {(m, a): [sum(won(new[t, a, m, s]) for s in "12") / 2 if (t, a) in split else won(past[t, a]) for t in tasks]
         for m in ("old", "clear") for a in C.ARMS}
    n = len(tasks)
    out["Clear/n"], out["Clear/replayed"], out["Clear/continuations"] = str(n), str(len(split)), f"{len(new):,}".replace(",", "{,}")
    for (m, a), v in y.items():
        out[f"Clear/{m}/{KEY[a]}"] = half(sum(v))
    rng = random.Random(20261219)
    draws = [collections.Counter(rng.choices(range(n), k=n)) for _ in range(REPS)]
    M, P, N = "experience_memory", "placebo", "none"

    def minus(a, b):
        return [x - z for x, z in zip(a, b)]
    gain = {(m, b): minus(y[m, M], y[m, b]) for m in ("old", "clear") for b in (P, N)}
    num = r"([+-][\d.]+)(?: points)? \(([+-]?[\d.]+) to ([+-]?[\d.]+)\)"
    rows = {"change/none": (minus(y["clear", N], y["old", N]), r"^\| no memory \|.*\| " + num),
            "change/placebo": (minus(y["clear", P], y["old", P]), r"^\| filler text \|.*\| " + num),
            "change/memory": (minus(y["clear", M], y["old", M]), r"^\| two solved examples \|.*\| " + num),
            "memory-placebo": (gain["clear", P], r"^\| over filler text \|.*\| \*\*([+-][\d.]+)\*\* \(([+-]?[\d.]+) to ([+-]?[\d.]+)\)"),
            "memory-none": (gain["clear", N], r"^\| over no memory \|.*\| \*\*([+-][\d.]+)\*\* \(([+-]?[\d.]+) to ([+-]?[\d.]+)\)")}
    bad = []
    for name, (d, pattern) in rows.items():
        m = re.search(pattern, readme, re.M)
        pub = [float(x) for x in m.groups()] if m else [math.nan] * 3
        sums = sorted(sum(d[i] * k for i, k in w.items()) / n * 100 for w in draws)
        ours = [100 * sum(d) / n, sums[int(0.025 * REPS)], sums[int(0.975 * REPS)]]
        if not (abs(ours[0] - pub[0]) <= 0.051 and all(abs(a - b) <= 0.6 for a, b in zip(ours[1:], pub[1:]))):
            bad.append((name, ours, pub))
        out[f"Clear/{name}/diff"] = be.f3(sum(d) / n)
        out[f"Clear/{name}/ci"] = be.ci3([pub[1] / 100, pub[2] / 100])
    kept = [i for i, t in enumerate(tasks) if (t, M) not in split and (t, P) not in split]  # neither game was played on: the lead comes from LOOP-V1
    lead = gain["clear", P]
    out["Clear/tasks"], out["Clear/kept/n"] = str(len({t for t, _ in split})), str(len(kept))
    out["Clear/kept/lead"], out["Clear/lead"] = half(sum(lead[i] for i in kept)), half(sum(lead))
    said = re.search(r"^([\d.]+) of the ([\d.]+) extra wins come from tasks in which neither agent.* In these (\d+) tasks", readme, re.M)
    if not said or said.groups() != (out["Clear/kept/lead"], out["Clear/lead"], str(len(kept))):
        be.check("textcraft-clear-v1: the extra wins in tasks that were not played on equal the README", False, str(len(kept)))
    be.check("textcraft-clear-v1: differences equal the README and its intervals are repeated within 0.6 points",
             not bad, str(bad) if bad else f"{len(rows)} rows")


def syntax_part(be, out):
    recs = []
    for i, path in enumerate(SYNTAX, 1):
        rs = [json.loads(x) for x in open(ROOT / path, encoding="utf-8")]
        if any(r["chunk"] != i for r in rs):
            raise ValueError(f"{path}: a record of another chunk")
        recs += rs
    won = {(r["chunk"], r["target"], r["cond"]): int(r["solved"]) for r in recs}
    games = sorted({k[:2] for k in won})
    plays = collections.Counter(t for _, t in games)
    be.check("#427 Qwen3-4B: every game of the eight chunks was played once in all four conditions, every item twice",
             len(won) == len(recs) == 4 * len(games) and set(won) == {(*g, c) for g in games for c in CONDS}
             and set(plays.values()) == {2}, f"{len(recs)} episodes, {len(games)} games, {len(plays)} items")
    out["Syntax/games"], out["Syntax/items"] = f"{len(games):,}".replace(",", "{,}"), str(len(plays))
    out["Syntax/episodes"] = f"{len(recs):,}".replace(",", "{,}")
    solved = {c: sum(won[(*g, c)] for g in games) for c in CONDS}
    for c in CONDS:
        out[f"Syntax/won/{KEY[c]}"] = str(solved[c])
        mine = [r for r in recs if r["cond"] == c]
        out[f"Syntax/tokensperwin/{KEY[c]}"] = f"{sum(r['prompt_tokens'] + r['answer_tokens'] for r in mine) / solved[c] / 1000:.1f}"
    all_won = {g for g in games if all(won[(*g, c)] for c in CONDS)}
    out["Syntax/allwon/n"] = str(len(all_won))
    for c in CONDS:
        out[f"Syntax/allwon/steps/{KEY[c]}"] = f"{sum(r['steps'] for r in recs if r['cond'] == c and (r['chunk'], r['target']) in all_won) / len(all_won):.2f}"
        out[f"Syntax/allwon/tokens/{KEY[c]}"] = f"{sum(r['prompt_tokens'] + r['answer_tokens'] for r in recs if r['cond'] == c and (r['chunk'], r['target']) in all_won) / len(all_won) / 1000:.1f}"
    for x, y in (("experience_memory", "syntax_hint"), ("syntax_hint", "placebo"), ("syntax_hint", "none"),
                 ("experience_memory", "placebo"), ("experience_memory", "none"), ("placebo", "none")):
        pairs = [(t, won[c, t, x] - won[c, t, y]) for c, t in games]
        m = sum(d for _, d in pairs) / len(pairs)
        se, _ = be.cluster_se(pairs, lambda t: t)
        out[f"Syntax/{KEY[x]}-{KEY[y]}/diff"] = be.f3(m)
        out[f"Syntax/{KEY[x]}-{KEY[y]}/ciitem"] = be.ci3([m - be.Z95 * se, m + be.Z95 * se])
        out[f"Syntax/{KEY[x]}-{KEY[y]}/wl"] = f"{sum(d > 0 for _, d in pairs)}/{sum(d < 0 for _, d in pairs)}"
    tune = [json.loads(x) for x in open(ROOT / TUNE, encoding="utf-8")]
    out["Syntax/tune/won"], out["Syntax/tune/n"] = str(sum(r["solved"] for r in tune)), str(len(tune))
    be.check("#427 Qwen3.5-9B tune run: no-help games only, above the 85% limit of the plan",
             {r["cond"] for r in tune} == {"none"} and sum(r["solved"] for r in tune) / len(tune) > 0.85,
             f"{out['Syntax/tune/won']} of {len(tune)}")


def science_part(be, out):
    pair = collections.defaultdict(dict)
    for r in csv.DictReader(open(ROOT / SCIENCE, encoding="utf-8", newline="")):
        pair[(r["task"], int(r["variation"]))][r["condition"]] = r
    be.check("ScienceWorld: every variation was played in both conditions, and solved means score 100",
             all(set(v) == {"none", "walkthrough"} and all(r["solved"] == str(int(r["score"] == "100")) for r in v.values())
                 for v in pair.values()), f"{len(pair)} variations")
    n = len(pair)
    by = collections.defaultdict(list)
    for (task, _), v in pair.items():
        by[task].append(int(v["walkthrough"]["solved"]) - int(v["none"]["solved"]))
    ds = [d for v in by.values() for d in v]
    rng = random.Random(0)
    draws = sorted(sum(rng.choice(xs) for xs in by.values() for _ in xs) / n for _ in range(20000))
    gained, lost = sum(d > 0 for d in ds), sum(d < 0 for d in ds)
    out["Science/n"], out["Science/tasks"] = str(n), str(len(by))
    for c in ("none", "walkthrough"):
        out[f"Science/won/{c}"] = str(sum(int(v[c]["solved"]) for v in pair.values()))
    out["Science/diff"], out["Science/ci"] = be.f3(sum(ds) / n), be.ci3([draws[499], draws[19499]])
    out["Science/wl"], out["Science/p"] = f"{gained}/{lost}", f"{be.mcnemar_exact(gained, lost):.3f}"
    same = [t for t, v in by.items() if sum(v) == 0]
    out["Science/tasks/unchanged"] = str(len(same))


def run(be):
    out = {}
    clear_part(be, out)
    syntax_part(be, out)
    science_part(be, out)
    return out
