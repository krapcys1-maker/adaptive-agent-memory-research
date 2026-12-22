"""The confirmation on the 285 games of #456 with a third model family, Llama-3.1-8B-Instruct, run by @Hoyant-Su on
two RTX 4090 cards (#463, #494, #506), for Section 5 (standard library).

Called by build_evidence.py. Input: data/contrib/confirm-llama31-8b-hoyant-su/ (card.json, records.jsonl and the replay
and error files, per_episode.csv, report.json, check.py, README.md). The package's own check.py replays nothing; it
checks the records against the card, rebuilds per_episode.csv from them and recomputes every number of report.json.
The build runs it, then recounts the wins per condition from records.jsonl itself, recomputes the four claims with the
package's `table` and `contrast` (unit: a game, value: the share of wins over three repeats; interval: the wider of
games independent and games grouped by room) and checks every number the text uses against report.json and README.md.

PLANNED in #456 before the first Qwen game and kept for this run (README, CONFIRM_PLAN.md): the four claims, 98.75%
each, and the described comparisons, 95%. The truncated answers are described, chosen after the results.
"""
import collections
import contextlib
import importlib.util
import io
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PKG = "data/contrib/confirm-llama31-8b-hoyant-su"
SHORT = {"none": "none", "placebo": "placebo", "random_same_type": "same", "retrieved_task": "rt"}
CLAIMS = ("t1", "t2", "t3", "t4")


def input_files():
    return [f"{PKG}/{f}" for f in ("card.json", "check.py", "per_episode.csv", "report.json", "README.md", "records.jsonl",
                                   "records.jsonl.replay.jsonl", "records.jsonl.errors.jsonl")]


def raw_wins():
    """Wins per condition within 20 and 50 steps, games and episodes with a truncated answer, straight from the records."""
    wins = {lim: collections.Counter() for lim in (20, 50)}
    seen, games = set(), collections.defaultdict(set)
    trunc_eps, trunc, steps = collections.Counter(), collections.Counter(), collections.Counter()
    for line in (ROOT / PKG / "records.jsonl").read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        r = json.loads(line)
        repeat, game = r["unit"].split("~", 1)
        key = (game, r["arm"], repeat)
        if key in seen:
            raise ValueError(f"duplicate record {key}")
        seen.add(key)
        m, a = r["metrics"], r["arm"]
        for lim in wins:
            wins[lim][a] += int(bool(m["won"]) and m["won_step"] is not None and m["won_step"] <= lim)
        steps[a] += m["steps"]
        trunc[a] += m["truncated"]
        if m["truncated"]:
            trunc_eps[a] += 1
            games[a].add(game)
    return wins, len(seen), {a: (trunc_eps[a], len(games[a]), trunc[a] / steps[a]) for a in SHORT}


def run(be):
    out = {}
    spec = importlib.util.spec_from_file_location("aamr_confirm_llama_check", ROOT / PKG / "check.py")
    C = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(C)
    try:
        with contextlib.redirect_stdout(io.StringIO()):
            code = C.main()
        ran = not code
    except SystemExit as e:
        ran = not e.code
    be.check("confirm-llama: the package's check.py checks the records against the card and recomputes report.json", ran, "check.py")

    report = json.loads((ROOT / PKG / "report.json").read_text(encoding="utf-8"))
    readme = " ".join((ROOT / PKG / "README.md").read_text(encoding="utf-8").split())
    card = json.loads((ROOT / PKG / "card.json").read_text(encoding="utf-8"))
    recs, _ = C.verify_raw()
    rows = C.load_csv(recs)
    tabs = {lim: C.table(rows, lim) for lim in (20, 50)}

    wins, n_records, cut = raw_wins()
    n = len(tabs[20])
    out["ConfLlama/n"] = str(n)
    out["ConfLlama/episodes"] = f"{n_records:,}".replace(",", "{,}")
    out["ConfLlama/plays"] = str(3 * n)
    out["ConfLlama/rooms"] = str(report["claims"][0]["rooms"])
    for lim in (20, 50):
        for a, s in SHORT.items():
            out[f"ConfLlama/won{lim}/{s}"] = str(wins[lim][a])
    be.check("confirm-llama: wins per condition, recounted by this build from records.jsonl, equal report.json",
             {f"{lim} steps": dict(wins[lim]) for lim in wins} == report["wins"] and n == 285 and n_records == 3420,
             json.dumps({lim: dict(w) for lim, w in wins.items()}))

    ok = []
    for tag, (_, x, y, lim), theirs in zip(CLAIMS, C.CLAIMS, report["claims"]):
        c = C.contrast(tabs[lim], x, y, 0.9875)
        out[f"ConfLlama/{tag}/diff"], out[f"ConfLlama/{tag}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        out[f"ConfLlama/{tag}/wl"] = f"{c['better']}/{c['worse']}"
        out[f"ConfLlama/{tag}/verdict"] = theirs["verdict"]
        ok.append(abs(c["diff"] - theirs["diff"]) <= 5e-5 and (c["better"], c["worse"]) == (theirs["better"], theirs["worse"])
                  and all(abs(p - q) <= 5e-5 for p, q in zip(c["ci"], theirs["ci"]))
                  and (theirs["verdict"] == "confirmed") == (c["ci"][0] > 0))
    be.check("confirm-llama: the four claims, their 98.75% intervals and verdicts, recomputed, equal report.json",
             ok == [True] * 4 and all(c["verdict"] == "confirmed" for c in report["claims"]))
    for (x, y, lim), theirs in zip(C.DESCRIBED, report["described"]):
        c = C.contrast(tabs[lim], x, y, 0.95)
        name = f"ConfLlama/{SHORT[x]}-{SHORT[y]}/{lim}"
        out[f"{name}/diff"], out[f"{name}/ci"] = be.f3(c["diff"]), be.ci3(c["ci"])
        ok.append((theirs["first"], theirs["second"], theirs["steps"]) == (x, y, lim) and abs(c["diff"] - theirs["diff"]) <= 5e-5
                  and all(abs(p - q) <= 5e-5 for p, q in zip(c["ci"], theirs["ci"])))
    be.check("confirm-llama: the described comparisons (95%) equal report.json", all(ok), f"{len(ok)} rows")

    for a, s in SHORT.items():
        eps, games, share = cut[a]
        out[f"ConfLlama/cut/{s}/episodes"], out[f"ConfLlama/cut/{s}/games"] = str(eps), str(games)
        out[f"ConfLlama/cut/{s}/share"] = f"{100 * share:.1f}"
    out["ConfLlama/maxtokens"] = f"{card['settings']['max_tokens']:,}".replace(",", "{,}")
    be.check("confirm-llama: the model, the two RTX 4090 cards and the answer limit are those of the card and report",
             card["settings"]["model"] == report["model"] == "meta-llama/Llama-3.1-8B-Instruct"
             and "2x NVIDIA GeForce RTX 4090" in report["gpu"] and card["settings"]["max_tokens"] == 2048,
             report["gpu"])

    said = [f"`{report['wins']['20 steps']['none']}/855`", f"`{report['wins']['20 steps']['retrieved_task']}/855`"]
    missing = [s for s in said if s not in readme]
    be.check("confirm-llama: the wins in the text appear in the contributor's README", not missing, "; ".join(missing) or "all found")
    return out
