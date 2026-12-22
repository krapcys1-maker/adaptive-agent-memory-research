"""Verify records, replay, card, per_episode.csv, and report.json for the Llama-3.1-8B-Instruct confirmation run.

Standard library only:

    python data/contrib/confirm-llama31-8b-hoyant-su/check.py

Follows tools/alfworld_ladder/rule_v2/CONFIRM_PLAN.md: the unit is a game, its value the share of wins over three
repeats; the four claims share a 5% error (98.75% each) and only they get a verdict; each interval is the wider of
two, games independent and games grouped by room (the scene number). Checks and described comparisons are 95% and show
only estimate, interval, and direction.
"""
import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from pathlib import Path
from statistics import NormalDist

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
GAMES_JSON = ROOT / "tools" / "alfworld_ladder" / "rule_v2" / "data" / "confirm_games.json"
BANK_JSONL = ROOT / "tools" / "alfworld_ladder" / "v6" / "data" / "bank.jsonl"
ARMS = ("none", "placebo", "random_same_type", "retrieved_task")
CLAIMS = (("matching examples beat no memory, 20 steps", "retrieved_task", "none", 20),
          ("matching examples beat filler, 20 steps", "retrieved_task", "placebo", 20),
          ("matching examples beat random examples of the same task type, 20 steps", "retrieved_task",
           "random_same_type", 20),
          ("matching examples beat no memory, whole game of 50 steps", "retrieved_task", "none", 50))
DESCRIBED = tuple((x, y, lim) for lim in (20, 50) for x, y in (
    ("placebo", "none"), ("random_same_type", "none"), ("random_same_type", "placebo"), ("retrieved_task", "placebo"),
    ("retrieved_task", "random_same_type")) if (x, y, lim) not in {c[1:] for c in CLAIMS})
FIELD = {20: "solved", 50: "won"}
FIXED = {"prompt": "v6", "t_star": 20, "max_steps": 50, "temperature": 0.7, "max_tokens": 2048, "min_tokens": 8}
MODEL = "meta-llama/Llama-3.1-8B-Instruct"
REVISION = "0e9e39f249a16976918f6564b8830bc894c89659"
WEIGHT_SHA256 = {
    "model-00001-of-00004.safetensors": "2b1879f356aed350030bb40eb45ad362c89d9891096f79a3ab323d3ba5607668",
    "model-00002-of-00004.safetensors": "09d433f650646834a83c580877bd60c6d1f88f7755305c12576b5c7058f9af15",
    "model-00003-of-00004.safetensors": "fc1cdddd6bfa91128d6e94ee73d0ce62bfcdb7af29e978ddcab30c66ae9ea7fa",
    "model-00004-of-00004.safetensors": "92ecfe1a2414458b4821ac8c13cf8cb70aed66b5eea8dc5ad9eeb4ff309d6d7b",
}
CONFIRM_AGENT_SHA256 = "622e1182a43c80215861d99628abfa9714c55a6f8c5911cd28894d1319abd372"
GAMES_SHA256 = "1d74f82738f7ef74212a74d84da2753f6c7397de9e0ff70cacde9dd4b5b3a52f"
TABLE_SHA256 = "3cef329fdec4af6f901eb3ef7276e73c008c495af20ed4ad6632b2cfdcdd4988"


def fail(msg):
    raise SystemExit(f"check failed: {msg}")


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def record_digest(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


def t_quantile(p, df):
    """Student t quantile, Cornish-Fisher expansion (as in confirm_analysis.py)."""
    z = NormalDist().inv_cdf(p)
    return (z + (z ** 3 + z) / (4 * df) + (5 * z ** 5 + 16 * z ** 3 + 3 * z) / (96 * df ** 2)
            + (3 * z ** 7 + 19 * z ** 5 + 17 * z ** 3 - 15 * z) / (384 * df ** 3))


def verify_raw():
    card = json.loads((HERE / "card.json").read_text(encoding="utf-8"))
    if card["settings"]["model"] != MODEL or card["vllm_version"] != "0.33.0":
        fail("card model or vllm_version mismatch")
    if {k: card["settings"][k] for k in FIXED} != FIXED:
        fail("card settings differ from plan")
    if card["confirm_agent_sha256"] != CONFIRM_AGENT_SHA256 or card["games_sha256"] != GAMES_SHA256:
        fail("card confirm_agent_sha256 or games_sha256 mismatch")
    if card["instrument_sha256"].get("rule_v2/data/confirm_blocks_llama31_8b.csv") != TABLE_SHA256:
        fail("card table pin mismatch")
    if card["weights"]["sha256"] != WEIGHT_SHA256 or card["weights"]["revision"] != [REVISION]:
        fail("card weights mismatch")
    if card["batch_sha256"] != sha256_file(HERE / "batch.jsonl"):
        fail("batch.jsonl digest differs from card.json")

    recs = [json.loads(x) for x in (HERE / "records.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    replay = [json.loads(x) for x in (HERE / "records.jsonl.replay.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    starts = [json.loads(x) for x in (HERE / "records.jsonl.started.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    errors = [json.loads(x) for x in (HERE / "records.jsonl.errors.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    batch = [json.loads(x) for x in (HERE / "batch.jsonl").read_text(encoding="utf-8").splitlines() if x.strip()]
    if not (len(recs) == len(replay) == len(starts) == len(batch) == 3420 and len(errors) == 0):
        fail(f"unexpected counts: recs={len(recs)} replay={len(replay)} starts={len(starts)} errors={len(errors)}")

    plan = {(j["unit"], j["arm"]) for j in batch}
    want = {**FIXED, "model": MODEL, "runner": card["runner"], "stage": "confirm-v1"}
    back = {(x["unit"], x["arm"]): x for x in replay}
    if len(back) != 3420:
        fail("duplicate replay keys")
    seen = set()
    for r in recs:
        k, m = (r["unit"], r["arm"]), r["metrics"]
        if k in seen or k not in plan or r["seed"] != 0:
            fail(f"unexpected or duplicate record: {k}")
        seen.add(k)
        if {x: m.get(x) for x in want} != want:
            fail(f"record settings mismatch: {k}")
        if back[k]["ok"] is not True or back[k]["record_sha256"] != record_digest(r):
            fail(f"replay mismatch: {k}")
    if seen != plan:
        fail("records do not match batch.jsonl")
    print(f"Raw records & replay verified: 3420/3420 ok=True, 0 errors, runner={card['runner']}, "
          f"batch_sha256={card['batch_sha256'][:12]}")
    return recs, card


def load_csv(recs):
    rows = list(csv.DictReader(open(HERE / "per_episode.csv", encoding="utf-8", newline="")))
    games = {r["task"] for r in rows}
    want = {(g, rep, a) for g in games for rep in ("1", "2", "3") for a in ARMS}
    have = Counter((r["task"], r["repeat"], r["arm"]) for r in rows)
    if len(games) != 285 or set(have) != want or max(have.values()) != 1:
        fail("every one of 285 games x 3 repeats x 4 conditions must appear exactly once")
    games_meta = {g["task"]: g for g in json.loads(GAMES_JSON.read_text(encoding="utf-8"))}
    bank = {
        e["task"]: [s["action"] for s in e["steps"]]
        for e in (json.loads(x) for x in BANK_JSONL.read_text(encoding="utf-8").splitlines() if x.strip())
    }
    by_rec = {}
    for r in recs:
        rep, task = r["unit"].split("~", 1)
        by_rec[(task, rep[2:], r["arm"])] = r
    for r in rows:
        ws = int(r["won_step"]) if r["won_step"] else None
        if r["won"] != str(int(ws is not None)) or r["solved"] != str(int(ws is not None and ws <= 20)):
            fail(f"won / solved do not follow won_step: {r['task']} {r['repeat']} {r['arm']}")
        if ws is not None and not 1 <= ws <= 50:
            fail(f"won_step out of range: {r['task']}")
        rec = by_rec[(r["task"], r["repeat"], r["arm"])]
        m = rec["metrics"]
        if (m["won_step"] != ws or str(m["steps"]) != r["steps"] or str(m["tokens"]) != r["tokens"]
                or str(m["memory_tokens"]) != r["memory_tokens"]
                or str(m["invalid_actions"]) != r["invalid_actions"]
                or str(m["truncated"]) != r["truncated"]):
            fail(f"per_episode.csv differs from records.jsonl: {r['task']} {r['repeat']} {r['arm']}")
        ms = rec.get("memory_sources") or []
        csv_ms = [x for x in (r["source_1"], r["source_2"]) if x]
        if ms != csv_ms:
            fail(f"source_1 / source_2 differ from memory_sources: {r['task']} {r['repeat']} {r['arm']}")
        if r["scene"] != r["task"].split("/")[1].rsplit("-", 1)[1]:
            fail(f"scene mismatch: {r['task']}")
        if r["two_places"] != str(int(games_meta[r["task"]]["two_places"])):
            fail(f"two_places differs from confirm_games.json: {r['task']}")
        acts = rec.get("actions") or []
        dest = r["task"].split("/")[1].split("-")[3].lower()
        exp_put = str(int(any(a.startswith(("move ", "put ")) and dest in a.lower() for a in acts)))
        if r["put_down"] != exp_put:
            fail(f"put_down differs from actions: {r['task']} {r['repeat']} {r['arm']}")
        exp_cop = str(int(any(acts == bank.get(s) for s in ms)))
        if r["copied"] != exp_cop:
            fail(f"copied differs from actions/bank: {r['task']} {r['repeat']} {r['arm']}")
    print("per_episode.csv verified row-for-row against records.jsonl, confirm_games.json, and bank.jsonl "
          "(including source_1/source_2, two_places, put_down, and copied).")
    return rows


def table(rows, lim):
    t = defaultdict(lambda: defaultdict(int))
    for r in rows:
        t[r["task"]][r["arm"]] += int(r[FIELD[lim]])
    return {g: {a: v[a] / 3 for a in ARMS} for g, v in t.items()}


def contrast(tab, x, y, level, weights=None):
    d = {g: v[x] - v[y] for g, v in tab.items()}
    n = len(d)
    w = {g: (weights[g] if weights else 1 / n) for g in d}
    mean = sum(w[g] * d[g] for g in d)
    se1 = math.sqrt(n / (n - 1) * sum((w[g] * (d[g] - mean)) ** 2 for g in d))
    rooms = defaultdict(float)
    for g in d:
        rooms[g.split("/")[1].rsplit("-", 1)[1]] += w[g] * (d[g] - mean)
    k = len(rooms)
    se2 = math.sqrt(k / (k - 1) * sum(v * v for v in rooms.values())) if k > 1 else se1
    p = 1 - (1 - level) / 2
    half = max(t_quantile(p, n - 1) * se1, t_quantile(p, k - 1) * se2)
    return {"n": n, "diff": mean, "ci": [mean - half, mean + half],
            "better": sum(v > 0 for v in d.values()), "worse": sum(v < 0 for v in d.values())}


def line(name, c, verdict=False):
    lo, hi = c["ci"]
    side = "confirmed" if lo > 0 else "contradicted" if hi < 0 else "not confirmed, open"
    tail = f"-> {side}" if verdict else "(positive)" if lo > 0 else "(negative)" if hi < 0 else "(open)"
    print(f"  {name}: n={c['n']} {c['diff']:+.4f} [{lo:+.4f}, {hi:+.4f}] better/worse {c['better']}/{c['worse']} {tail}")


def same(ours, theirs, what):
    if ours["n"] != theirs["n"] or abs(ours["diff"] - theirs["diff"]) > 5e-5 or \
            any(abs(a - b) > 5e-5 for a, b in zip(ours["ci"], theirs["ci"])) or \
            (ours["better"], ours["worse"]) != (theirs["better"], theirs["worse"]):
        fail(f"{what} differs from report.json")


def task_type(g):
    return g.split("/")[1].split("-")[0]


def main():
    recs, _ = verify_raw()
    rows = load_csv(recs)
    rep = json.loads((HERE / "report.json").read_text(encoding="utf-8"))
    tabs = {lim: table(rows, lim) for lim in (20, 50)}
    for lim in (20, 50):
        wins = {a: sum(int(r[FIELD[lim]]) for r in rows if r["arm"] == a) for a in ARMS}
        print(f"wins within {lim} steps, of 855 each:", wins)
        if wins != rep["wins"][f"{lim} steps"]:
            fail(f"wins within {lim} steps differ from report.json")
    two = {r["task"] for r in rows if r["two_places"] == "1"}

    print("\nThe four claims (98.75% each; only these get a verdict)")
    for (name, x, y, lim), theirs in zip(CLAIMS, rep["claims"]):
        c = contrast(tabs[lim], x, y, 0.9875)
        same(c, theirs, name)
        line(name, c, verdict=True)

    print("\nChecks of the plan (95%)")
    checks = iter(rep["checks"])
    for name, x, y, lim in CLAIMS:
        n = Counter(task_type(g) for g in tabs[lim])
        types = {g: 1 / (len(n) * n[task_type(g)]) for g in tabs[lim]}
        c = contrast(tabs[lim], x, y, 0.95, types)
        same(c, next(checks), name + ", equal types")
        line(name + "; every task type counts the same", c)
        c = contrast({g: v for g, v in tabs[lim].items() if g not in two}, x, y, 0.95)
        same(c, next(checks), name + ", without two-place games")
        line(name + "; without the 7 games whose object starts in two places", c)

    print("\nDescribed comparisons (95%)")
    for (x, y, lim), theirs in zip(DESCRIBED, rep["described"]):
        c = contrast(tabs[lim], x, y, 0.95)
        same(c, theirs, f"{x} - {y}, {lim} steps")
        line(f"{x} - {y}, {lim} steps", c)

    print("\nWins by task type, of 3 x games")
    for lim in (20, 50):
        got = defaultdict(Counter)
        for r in rows:
            got[task_type(r["task"])][r["arm"]] += int(r[FIELD[lim]])
        for ty in sorted(got):
            g = sum(1 for t in tabs[lim] if task_type(t) == ty)
            print(f"  {lim} steps, {ty} ({g} games):", {a: got[ty][a] for a in ARMS})
            if {a: got[ty][a] for a in ARMS} != {a: rep["wins_by_type"][f"{lim} steps"][ty][a] for a in ARMS}:
                fail(f"wins by type differ from report.json: {ty}")

    print("\nPer-step invalid-action and format rates (from records.jsonl)")
    for a in ARMS:
        ar = [r for r in recs if r["arm"] == a]
        steps = sum(r["metrics"]["steps"] for r in ar)
        inv = sum(r["metrics"]["invalid_actions"] for r in ar)
        trunc = sum(r["metrics"]["truncated"] for r in ar)
        untag = sum(r["metrics"]["untagged_not_truncated"] for r in ar)
        empty = sum(r["metrics"]["empty_retries"] for r in ar)
        print(f"  {a}: invalid={inv}/{steps} ({100 * inv / steps:.1f}%), "
              f"truncated={trunc}/{steps} ({100 * trunc / steps:.1f}%), "
              f"untagged_not_truncated={untag}/{steps} ({100 * untag / steps:.1f}%), "
              f"empty_retries={empty}")

    print("\nSensitivity (98.75%, described, no verdict)")
    fixed = [{**r, "solved": str(int(r["solved"] == "1" and r["put_down"] == "1")),
              "won": str(int(r["won"] == "1" and r["put_down"] == "1"))} for r in rows]
    put0_wins = [r for r in rows if r["won"] == "1" and r["put_down"] == "0"]
    print("  wins without the object put down at the target:",
          len(put0_wins), dict(Counter(r["arm"] for r in put0_wins)),
          f"all_two_places={all(r['two_places'] == '1' for r in put0_wins)}",
          f"all_mug_coffeemachine={all('-Mug-None-CoffeeMachine-' in r['task'] for r in put0_wins)}")
    for name, x, y, lim in CLAIMS:
        line(name + "; those wins counted as losses", contrast(table(fixed, lim), x, y, 0.9875))
    copied_rows = [r for r in rows if r["copied"] == "1"]
    copied = {r["task"] for r in copied_rows}
    print(f"  episodes whose actions equal a shown example: {len(copied_rows)},"
          f" in {len(copied)} games, arms={dict(Counter(r['arm'] for r in copied_rows))},"
          f" won={sum(r['won'] == '1' for r in copied_rows)}/{len(copied_rows)},"
          f" solved_20={sum(r['solved'] == '1' for r in copied_rows)}/{len(copied_rows)}")
    name, x, y, lim = CLAIMS[2]
    line(name + "; without those games",
         contrast({g: v for g, v in tabs[lim].items() if g not in copied}, x, y, 0.9875))

    def goal(g):
        return tuple(g.split("/")[1].split("-")[i] for i in (1, 3))

    shown = {r["task"]: (r["source_1"], r["source_2"]) for r in rows if r["arm"] == "retrieved_task"}
    near = {g for g, pair in shown.items() if any(goal(s) == goal(g) for s in pair)}
    for what, keep in (("a matching example has the same object and destination", near), ("none has", set(shown) - near)):
        for name, x, y, lim in CLAIMS:
            line(f"{name}; {what}", contrast({g: v for g, v in tabs[lim].items() if g in keep}, x, y, 0.9875))

    print("\nPost-hoc Delta place_right split (retrieved_task - random_same_type, 20 steps, 95%)")
    pr_sets = defaultdict(lambda: defaultdict(set))
    for r in recs:
        if r["arm"] in ("retrieved_task", "random_same_type"):
            pr_sets[r["unit"].split("~", 1)[1]][r["arm"]].add(r["metrics"]["place_right"])
    pr = {}
    for g, by_arm in pr_sets.items():
        pr[g] = {}
        for a in ("retrieved_task", "random_same_type"):
            vals = by_arm[a]
            if len(vals) != 1:
                fail(f"place_right differs across repeats for {g} ({a}): {sorted(vals)}")
            pr[g][a] = next(iter(vals))
    for label, pred in (("Delta place_right < 0", lambda d: d < 0),
                        ("Delta place_right == 0", lambda d: d == 0),
                        ("Delta place_right > 0", lambda d: d > 0),
                        ("Delta place_right == +1", lambda d: d == 1),
                        ("Delta place_right == +2", lambda d: d == 2)):
        keep = {g for g, d in pr.items() if pred(d["retrieved_task"] - d["random_same_type"])}
        line(label, contrast({g: tabs[20][g] for g in keep}, "retrieved_task", "random_same_type", 0.95))

    print("\nAll recomputed numbers agree with report.json.")


if __name__ == "__main__":
    main()
