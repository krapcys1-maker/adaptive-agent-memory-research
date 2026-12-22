"""Analysis of the goal-wording test, fixed before the run (../WORDING_PLAN.md). Standard library only.

    python wording_analysis.py report --records records.jsonl --card card.json [--stopped "<why>"] [--json out.json]
    python wording_analysis.py power

The unit is a game; its value in a cell (wording, arm) is the share of wins over the repeats that count. One model at a
time. Every record is checked against the plan, the card and the replay, and its memory text against the one rebuilt
from the bank. After an instrument error there is no report.
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import importlib.util
import json
import math
import os
import random
import sys
from fractions import Fraction

HERE = os.path.dirname(os.path.abspath(__file__))


def _load(name: str, file: str):
    spec = importlib.util.spec_from_file_location(name, os.path.join(HERE, *file.split("/")))
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


F = _load("wording_confirm_analysis", "confirm_analysis.py")      # `contrast` and `room` of the earlier plan
W = _load("wording_agent_for_analysis", "wording_agent.py")
TAGS = _load("failure_tags_for_wording", "../../../alfworld_cpu/failure_tags.py")       # the tags of our first report
CELLS = tuple((w, x) for w in W.WORDINGS for x in W.ARMS)
ALPHA = 0.05 / 2                                                  # two claims, tested together, each model alone
FULL_GAMES = 133                                                  # a repeat counts from 97% of the 137 games
MIN_GAMES = 125                                                   # three repeats with 4 games missing each leave 125
MIN_ROOMS = 11                                                    # below 10 degrees of freedom the interval is too rough
BOOT_RUNS = 2000
YES, NO, OPEN, NONE = "confirmed", "contradicted", "not confirmed, open", "no verdict"


def wording_effect(c, arm):
    """Named action minus adjective, within the same game."""
    return c["n", arm] - c["a", arm]


def gain(c, w, base, arm="retrieved_task"):
    return c[w, arm] - c[w, base]


def extra_gain(c, base, arm="retrieved_task"):
    """How much more `arm` adds under the adjective than under the named action."""
    return gain(c, "a", base, arm) - gain(c, "n", base, arm)


# (name, value of a game, step limit, largest possible value)
CLAIMS = (("1. without memory, the named action wins more often than the adjective, 50 steps",
           lambda c: wording_effect(c, "none"), 50, 1),
          ("2. walkthroughs change the wins over no memory more upwards under the adjective, 50 steps",
           lambda c: extra_gain(c, "none"), 50, 2))
# tested one after the other, only if claim 2 is confirmed; they use its share of the error
THEN = (("3. walkthroughs raise the wins over no memory under the adjective, 50 steps",
         lambda c: gain(c, "a", "none"), 50, 1),
        ("4. claims 2 and 3 also hold against filler: walkthroughs - filler under the adjective, 50 steps",
         lambda c: gain(c, "a", "placebo"), 50, 1),
        ("4. claims 2 and 3 also hold against filler: the difference between the wordings, 50 steps",
         lambda c: extra_gain(c, "placebo"), 50, 2))
# what may be written about one model, for every pair of verdicts (the table of the plan, word for word)
_C1 = {YES: "The wording changes the result: the named action wins more often.",
       OPEN: "An effect of the wording without memory is not shown.",
       NO: "The wording changes the result against our expectation: the adjective wins more often."}
_C2 = {YES: "In percentage points of games won, the effect of the walkthroughs is more positive under the adjective than "
            "under the named action.",
       OPEN: "In percentage points of games won, it is not shown that the walkthroughs work differently under the two "
             "wordings.",
       NO: "In percentage points of games won, the effect of the walkthroughs is more positive under the named action "
           "than under the adjective, against our expectation."}
DECISION = {(one, two): f"{_C1[one]} {_C2[two]}" for one in _C1 for two in _C2}
FEW_GAMES, FEW_ROOMS, NO_SPREAD = "too few complete games", "too few rooms", "every game has the same value"
NO_VERDICT = "No verdict on claim {}: {}."
SAVES = {YES: "Under the adjective, the walkthroughs win more games than no memory.",
         None: "It is not shown that the walkthroughs win more games than no memory under the adjective; only the "
               "difference between their effects is shown."}
CONTENT = {YES: "The walkthroughs also win more often than filler of about the same length under the adjective, and their "
                "lead over filler is larger there.",
           None: "It is not shown that they do better than filler of the same length; added text may do it too."}

# always next to claim 2, because points of games won depend on where a wording starts
ROOM = ("Without memory {} of the games are won under the named action and {} under the adjective; the wording that starts "
        "higher has less room to gain points. Of the games lost without memory, the walkthroughs save {} (net) under the "
        "named action and {} (net) under the adjective.")
CARD = ("If the card closes the gap between the wordings about as far as the walkthroughs do, this speaks for the "
        "missing piece being just that step. This is a description, not a tested claim, and a difference that is not "
        "shown does not mean that the two are equal.")

DESCRIBED = tuple((name, f, lim) for lim in (20, 50) for name, f in (
    *((f"named - adjective, {x}", lambda c, x=x: wording_effect(c, x)) for x in W.ARMS),
    *((f"{x} - {base}, {W.WORDINGS[w]}", lambda c, x=x, base=base, w=w: gain(c, w, base, x))
      for x, base in (("retrieved_task", "none"), ("retrieved_task", "placebo"), ("retrieved_task", "type_rule"),
                      ("type_rule", "none"), ("type_rule", "placebo"), ("placebo", "none")) for w in W.WORDINGS),
    *((f"({x} - {base}), adjective minus named", lambda c, x=x, base=base: extra_gain(c, base, x))
      for x, base in (("retrieved_task", "none"), ("retrieved_task", "placebo"), ("retrieved_task", "type_rule"),
                      ("type_rule", "none"), ("type_rule", "placebo"), ("placebo", "none")))))


# --- intervals --------------------------------------------------------------------------------------------------------
def contrast(tab: dict, f, alpha: float) -> dict:
    """Mean of f over the games; the wider of the two intervals of the earlier plan (games independent; by room).
    The games better and worse are counted from exact fractions. No interval for fewer than 11 rooms, or if all games
    have the same value."""
    d = {t: f(c) for t, c in tab.items()}
    out = F.contrast({t: {"x": float(v), "y": 0.0} for t, v in d.items()}, "x", "y", alpha)
    rooms = collections.Counter(F.room(t) for t in d)
    out.update(rooms=len(rooms), better=sum(v > 0 for v in d.values()), worse=sum(v < 0 for v in d.values()))
    if len(rooms) < MIN_ROOMS or len(set(d.values())) < 2:
        out.update(ci=None, sign=0, no_interval=FEW_ROOMS if len(rooms) < MIN_ROOMS else NO_SPREAD)
    return out


def details(tab: dict, f, alpha: float, missing: int, largest: int) -> dict:
    """For a claim: both standard errors, the weight of single rooms, and the range for the games left out."""
    d = {t: float(f(c)) for t, c in tab.items()}
    n, rooms = len(d), collections.defaultdict(float)
    if n < 2:
        return {}
    mean = sum(d.values()) / n
    for t, v in d.items():
        rooms[F.room(t)] += (v - mean) / n
    k, sizes = len(rooms), collections.Counter(F.room(t) for t in d)
    without = [contrast({t: c for t, c in tab.items() if F.room(t) != r}, f, alpha) for r in rooms]
    return {"se_games": round(math.sqrt(sum((v - mean) ** 2 for v in d.values()) / (n - 1) / n), 4),
            "se_rooms": round(math.sqrt(k / (k - 1) * sum(v * v for v in rooms.values())), 4) if k > 1 else None,
            "largest_room_share": round(max(sizes.values()) / n, 4),
            "without_one_room": {"smallest": min(x["diff"] for x in without), "largest": max(x["diff"] for x in without),
                                 "signs": sorted({x["sign"] for x in without})} if k > 1 else None,
            "games_left_out": missing,
            "mean_whatever_the_games_left_out_gave": [round((sum(d.values()) + sign * missing * largest) / (n + missing), 4)
                                                      for sign in (-1, 1)]}


def why_none(c: dict) -> str | None:
    """Why there is no verdict on a claim; None if there is one."""
    return FEW_GAMES if c["n"] < MIN_GAMES else c.get("no_interval")


def verdict(c: dict) -> str:
    if why_none(c):
        return NONE
    return {1: YES, -1: NO, 0: OPEN}[c["sign"]]


def reading(verdicts: list, why: tuple = (None, None)) -> str:
    """The sentences of the plan for the verdicts of claims 1, 2, 3 and 4 of one model; `why`: no verdict on 1 or 2."""
    one, two, saves, content = verdicts
    if NONE in (one, two):
        return " ".join(NO_VERDICT.format(i, w) for i, w in enumerate(why, 1) if w)
    out = DECISION[one, two]
    if two == YES:
        out += " " + SAVES[YES if saves == YES else None]
        if saves == YES:
            out += " " + CONTENT[YES if content == YES else None]
    return out


def boot(tab: dict, stats: dict, runs: int | None = None, seed: int = 1) -> dict:
    """Value and 95% percentile interval of statistics of the whole table, drawing rooms with replacement."""
    runs, by = runs or BOOT_RUNS, collections.defaultdict(list)
    for t, c in tab.items():
        by[F.room(t)].append((t, {k: float(v) for k, v in c.items()}))
    rng, names, draws = random.Random(seed), sorted(by), collections.defaultdict(list)
    whole = [x for r in names for x in by[r]]
    for _ in range(runs):
        rows = [x for r in rng.choices(names, k=len(names)) for x in by[r]]
        for k, f in stats.items():
            v = f(rows)
            if v is not None:
                draws[k].append(v)
    out = {}
    for k, f in stats.items():
        v, d = f(whole), sorted(draws[k])
        enough = v is not None and len(d) > 0.95 * runs and len(names) >= MIN_ROOMS and d[-1] - d[0] > 1e-9
        out[k] = {"value": None if v is None else round(v, 4),
                  "ci": [round(d[int(0.025 * len(d))], 4), round(d[int(0.975 * len(d)) - 1], 4)] if enough else None}
    return out


def _mean(rows: list, cell) -> float:
    return sum(c[cell] for _, c in rows) / len(rows)


def split_of_the_gap(value) -> dict:
    """The gap between the two GROUPS of games, each in its own wording (what we saw before), taken apart evenly:
    `wording` + `games` = `gap`. value(cells of a game, wording); the gap is adjective group minus named group."""
    written = {t: W.parse_goal(g["goal"])[0] for t, g in W.games().items()}

    def part(rows, which):
        own, other = {"n": [], "a": []}, {"n": [], "a": []}
        for t, c in rows:
            w = written[t]
            own[w].append(value(c, w))
            other[w].append(value(c, "a" if w == "n" else "n"))
        if not own["n"] or not own["a"]:
            return None
        nn, an = (sum(x["n"]) / len(x["n"]) for x in (own, other))             # games written named: as n, as a
        aa, na = (sum(x["a"]) / len(x["a"]) for x in (own, other))             # games written adjective: as a, as n
        return {"gap": aa - nn, "wording": ((an - nn) + (aa - na)) / 2, "games": ((aa + na) - (nn + an)) / 2}[which]
    return {k: (lambda rows, k=k: part(rows, k)) for k in ("gap", "wording", "games")}


def other_scales(base: str) -> dict:
    """The extra gain under the adjective on two other scales: the share of the losses of `base` that the walkthroughs
    save, and log odds. A help of the same strength in both wordings gives 0 on one of these, not on the share of wins."""
    def saved(rows, w):
        p, q = _mean(rows, (w, base)), _mean(rows, (w, "retrieved_task"))
        return None if p == 1 else (q - p) / (1 - p)

    def odds(rows, w):
        p, q = _mean(rows, (w, base)), _mean(rows, (w, "retrieved_task"))
        return None if {p, q} & {0, 1} else math.log(q / (1 - q)) - math.log(p / (1 - p))

    def minus(f):
        def g(rows):
            a, n = f(rows, "a"), f(rows, "n")
            return None if a is None or n is None else a - n
        return g
    return {"share of losses saved, named action": lambda r: saved(r, "n"),
            "share of losses saved, adjective": lambda r: saved(r, "a"),
            "share of losses saved, adjective minus named": minus(saved), "log odds, adjective minus named": minus(odds)}


# --- records ----------------------------------------------------------------------------------------------------------
def check_card(card: dict) -> None:
    model = card["settings"]["model"]
    batch = hashlib.sha256(W.C.batch_text(W.jobs_for(W.units())).encode()).hexdigest()
    if card["program"] != W.PROGRAM or model not in W.MODELS or card["games_sha256"] != W.GAMES_SHA256 \
            or card["runner"] != W.check_instrument() or card["batch_sha256"] != batch:
        raise ValueError("the card is not of a run of this plan and code")
    pins = W.MODELS[model]
    W.check_server(card["server"], model)
    if (card["prompt_settings"] != W.PROMPT_SETTINGS or card["parallel"] != W.PARALLEL[model]
            or card["vllm_version"] != W.C.VLLM or card["weights"]["sha256"] != pins["sha256"]
            or card["weights"]["revision"] != [pins["revision"]]):
        raise ValueError("the card has another server, other weights or other prompt settings than the plan")
    done = card["equiv"]
    if done["ok"] is not True or done["archive_sha256"] != W.ARCHIVE_SHA256 or done["games"] != len(W.units()) \
            or done["runner"] != card["runner"]:
        raise ValueError("the card has no check of the games in both wordings")
    if set(done["texts"]) != set(W.units()) or card["text_files_sha256"].get("tokenizer.json") != done["tokenizer_sha256"]:
        raise ValueError("the card does not name the memory text of every game, or another tokenizer was used for it")


def check_records(recs: list, card: dict, replay: list, errors: list = ()) -> None:
    broken = [e for e in errors if e.get("kind") == "instrument"]
    if broken:
        raise ValueError(f"{len(broken)} instrument errors, the first: {broken[0]['error']}")
    check_card(card)
    W.load_instrument()
    plan = {(j["unit"], j["arm"]) for j in W.jobs_for(W.units())}
    want = {**W.FIXED, "model": card["settings"]["model"], "runner": card["runner"], "stage": W.PROGRAM}
    back = {}
    for x in replay:
        if (x["unit"], x["arm"]) in back:
            raise ValueError(f"two replays of {x['unit']} {x['arm']}")
        back[x["unit"], x["arm"]] = x
    seen, text = set(), collections.defaultdict(set)
    for r in recs:
        k, m = (r["unit"], r["arm"]), r["metrics"]
        if k in seen or k not in plan or r["seed"] != 0:
            raise ValueError(f"not a planned job, or twice: {k}")
        seen.add(k)
        got = {x: m.get(x) for x in want}
        if got != want:
            raise ValueError(f"{k} was played with {got}, the plan and the card say {want}")
        _, w, task = W.split(r["unit"])
        own = W.games()[task]["goal"]
        if (m["wording"], m["goal_own"], m["goal_shown"]) != (w, own, W.goal_in(own, w)) \
                or not r["evidence"].startswith(f"goal: {W.goal_in(own, w)} | "):
            raise ValueError(f"the agent was shown another goal: {k}")
        sources, texts = W.planned_text(task, r["arm"])
        if r["memory_sources"] != sources or m["suffix_sha256"] not in texts \
                or m["suffix_sha256"] != card["equiv"]["texts"][task][r["arm"]]:
            raise ValueError(f"the agent was shown another memory text than planned: {k}")
        text[task, r["arm"]].add(m["suffix_sha256"])
        ws = m["won_step"]
        if m["won"] != (ws is not None) or r["solved"] != (ws is not None and ws <= m["t_star"]) \
                or not 1 <= m["steps"] == len(r["actions"]) <= m["max_steps"] \
                or (ws is not None and not 1 <= ws <= m["steps"]):
            raise ValueError(f"the result does not fit the length of the episode: {k}")
        if k not in back or back[k]["record_sha256"] != W.C.record_digest(r):
            raise ValueError(f"the replay file does not belong to this record: {k}")
        if back[k]["ok"] is not True:
            raise ValueError(f"the episode did not replay to the same result: {k}")
        if back[k]["prompts_ok"] is not True:
            raise ValueError(f"the prompts of the episode are not the planned ones: {k}")
    if set(back) != seen:
        raise ValueError("the replay file holds other episodes")
    bad = [k for k, v in text.items() if len(v) != 1]
    if bad:
        raise ValueError(f"the two wordings of a game were shown different memory: {bad[:3]}")


def by_repeat(recs: list, value) -> dict:
    """repeat -> game -> cell -> value(record); complete games of a repeat only."""
    out = collections.defaultdict(lambda: collections.defaultdict(dict))
    for r in recs:
        rep, w, task = W.split(r["unit"])
        out[rep][task][w, r["arm"]] = value(r)
    return {rep: {t: c for t, c in g.items() if len(c) == len(CELLS)} for rep, g in out.items()}


def full_repeats(recs: list) -> list:
    """The repeats that count: every one with at least 133 complete games. There may be none."""
    w = by_repeat(recs, lambda r: 0)
    return [r for r in range(1, W.REPEATS + 1) if len(w.get(r, {})) >= FULL_GAMES]


def table(recs: list, value, repeats: list) -> dict:
    """game -> cell -> mean value over the repeats that count, as an exact fraction; games complete in all of them."""
    if not repeats:
        return {}
    w = by_repeat(recs, value)
    tasks = set.intersection(*(set(w[r]) for r in repeats))
    return {t: {c: Fraction(sum(w[r][t][c] for r in repeats), len(repeats)) for c in CELLS} for t in sorted(tasks)}


def won_within(limit: int):
    return lambda r: int(r["metrics"]["won_step"] is not None and r["metrics"]["won_step"] <= limit)


def skipped_transform(limit: int):
    """1 for an episode that is lost within `limit` steps and has the tag `skipped_transform` of failure_tags.py, used
    as in section 7 of our first report: only the commands of these steps count, not what the game did with them."""
    def f(r):
        if won_within(limit)(r):
            return 0
        tags = TAGS.tag_failure(r["metrics"]["goal_shown"], r["actions"][:limit], None, step_limit=limit)
        return int("skipped_transform" in tags)
    return f


def room_to_gain(tab: dict) -> str:
    """The sentence that stands next to claim 2."""
    m = {c: sum(x[c] for x in tab.values()) / len(tab) for c in CELLS}
    start = [m[w, "none"] for w in "na"]
    saved = [None if p == 1 else (m[w, "retrieved_task"] - p) / (1 - p) for w, p in zip("na", start)]
    return ROOM.format(*("an undefined share" if x is None else f"{100 * float(x):.1f}%" for x in start + saved))


def means(tab: dict) -> dict:
    """None, not 0, where there is no game."""
    return {f"{W.WORDINGS[w]}, {x}": round(float(sum(c[w, x] for c in tab.values()) / len(tab)), 4) if tab else None
            for w, x in CELLS}


def process(recs: list, tasks: set, repeats: list) -> dict:
    """Format counters per step and tokens per episode, by cell, for the episodes that count."""
    keys = ("untagged_not_truncated", "truncated", "multi_action_answers", "invalid_actions")
    n = collections.defaultdict(collections.Counter)
    for r in recs:
        rep, w, task = W.split(r["unit"])
        if rep in repeats and task in tasks:
            c = n[w, r["arm"]]
            c.update({k: r["metrics"][k] for k in (*keys, "steps", "tokens")})
            c["episodes"] += 1
    return {f"{W.WORDINGS[w]}, {x}": {**{f"{k}_per_step": round(c[k] / c["steps"], 4) for k in keys},
                                      "steps_per_episode": round(c["steps"] / c["episodes"], 1),
                                      "tokens_per_episode": round(c["tokens"] / c["episodes"])}
            for (w, x), c in sorted(n.items())}


def groups() -> dict:
    meta = W.games()

    def own(t):
        return W.parse_goal(meta[t]["goal"])
    return {"games written with the named action": lambda t: own(t)[0] == "n",
            "games written with the adjective": lambda t: own(t)[0] == "a",
            "no shown walkthrough states the goal of either wording": lambda t: W.same_goal_shown(t) == "",
            "a shown walkthrough states the named goal only": lambda t: W.same_goal_shown(t) == "n",
            "a shown walkthrough states the adjective goal only": lambda t: W.same_goal_shown(t) == "a",
            "the shown walkthroughs state both goals": lambda t: W.same_goal_shown(t) == "na",
            "both walkthroughs written with the named action": lambda t: W.wording_of_examples(t) == "nn",
            "both walkthroughs written with the adjective": lambda t: W.wording_of_examples(t) == "aa",
            "heating (heat, hot: only the named action uses the verb of the game's command)": lambda t: own(t)[1] == "heat",
            "cleaning (the same word in both)": lambda t: own(t)[1] == "clean",
            "cooling (the same word in both)": lambda t: own(t)[1] == "cool",
            "without games whose object starts in two places": lambda t: not meta[t]["two_places"]}


def analyse(recs: list, replay: list) -> dict:
    planned, repeats = len(W.units()), full_repeats(recs)
    tabs = {lim: table(recs, won_within(lim), repeats) for lim in (20, 50)}
    n = len(tabs[50])
    out = {"games": n, "planned_games": planned, "repeats_counted": repeats, "episodes": len(recs),
           "complete_games_by_repeat": {r: len(g) for r, g in sorted(by_repeat(recs, lambda r: 0).items())},
           "share_of_wins": {f"{lim} steps": means(t) for lim, t in tabs.items()}, "claims": [], "checks": []}
    verdicts = []
    for name, f, lim, largest in CLAIMS + THEN:
        c = contrast(tabs[lim], f, ALPHA)
        v = verdict(c)
        tested = len(verdicts) < 2 or (verdicts[1] == YES and all(x == YES for x in verdicts[2:]))
        verdicts.append(v if tested else "not tested")
        out["claims"].append({"claim": name, **c, "verdict": verdicts[-1],
                              **details(tabs[lim], f, ALPHA, planned - n, largest)})
        if len(verdicts) <= 2:
            out["checks"] += [{"check": f"{name}; {g}",
                               **contrast({t: x for t, x in tabs[lim].items() if ok(t)}, f, 0.05)}
                              for g, ok in groups().items()]
    out["what_we_write"] = reading([*verdicts[:3], YES if verdicts[3:] == [YES, YES] else None],
                                   tuple(why_none(c) for c in out["claims"][:2]))
    if NONE not in verdicts[:2]:
        out["what_we_write"] += " " + room_to_gain(tabs[50])
    out["how_to_read_the_card"] = CARD
    if not n:
        return out
    out["described"] = [{"what": name, "steps": lim, **contrast(tabs[lim], f, 0.05)} for name, f, lim in DESCRIBED]
    out["gap_between_the_two_groups_of_games"] = {
        f"{what}, {lim} steps": boot(tabs[lim], split_of_the_gap(v)) for lim in tabs for what, v in (
            ("wins without memory", lambda c, w: c[w, "none"]),
            ("walkthroughs - no memory", lambda c, w: gain(c, w, "none")),
            ("walkthroughs - filler", lambda c, w: gain(c, w, "placebo")))}
    out["claim_2_on_other_scales"] = {f"against {b}, {lim} steps": boot(tabs[lim], other_scales(b))
                                      for lim in tabs for b in ("none", "placebo")}
    step = {(x["unit"], x["arm"]): x["stages"] for x in replay}
    out["share_of_all_episodes_that_reached"] = {}
    for k in W.STAGES:
        t = table(recs, lambda r, k=k: int(step[r["unit"], r["arm"]][k] is not None), repeats)
        out["share_of_all_episodes_that_reached"][k] = {
            **means(t), "named - adjective, none": contrast(t, lambda c: wording_effect(c, "none"), 0.05)}
    out["share_of_all_episodes_lost_after_a_skipped_transform"] = {}
    for lim in tabs:
        t = table(recs, skipped_transform(lim), repeats)
        out["share_of_all_episodes_lost_after_a_skipped_transform"][f"{lim} steps"] = {
            **means(t), "named - adjective, none": contrast(t, lambda c: wording_effect(c, "none"), 0.05),
            **{f"{x} - {b}, {W.WORDINGS[w]}": contrast(t, lambda c, x=x, b=b, w=w: gain(c, w, b, x), 0.05)
               for x, b in (("retrieved_task", "none"), ("type_rule", "none"), ("retrieved_task", "type_rule"))
               for w in W.WORDINGS}}
    out["process"] = process(recs, set(tabs[50]), repeats)
    out["length_against_the_walkthroughs"] = {}
    for x in ("placebo", "type_rule"):
        d = [abs(r["metrics"]["block_length_diff"]) for r in recs if r["arm"] == x]
        out["length_against_the_walkthroughs"][x] = {"largest": max(d), "share_over_3_percent":
                                                     round(sum(v > 0.03 for v in d) / len(d), 4)}
    return out


# --- chance to confirm ------------------------------------------------------------------------------------------------
# share of wins: none n, none a, walkthroughs n, walkthroughs a, card n, card a, filler n, filler a
SCENARIOS = (("no effect of the wording, walkthroughs +20", (.40, .40, .60, .60, .50, .50, .40, .40)),
             ("+15 and +10", (.45, .30, .60, .55, .55, .45, .45, .30)),
             ("+20 and +15", (.45, .25, .55, .50, .50, .40, .45, .25)),
             ("+20 and +15, filler does half of it", (.45, .25, .55, .50, .50, .40, .475, .35)),
             ("+20 and +15, filler does all of it", (.45, .25, .55, .50, .50, .40, .55, .50)),
             ("the earlier gap, Qwen3.5-9B", (.50, .20, .77, .75, .65, .60, .45, .20)),
             ("the earlier gap, Qwen3-4B", (.61, .11, .67, .52, .65, .40, .60, .12)))
# spread on the logit scale (by game, by room): difficulty, wording, walkthroughs, card, walkthroughs x wording, card x
# wording. Set so that the simulated gain of the walkthroughs varies between games as it did in confirm-v1 (standard
# deviation 0.40 to 0.44 of the per-game gain within 50 steps); the spread of the wording itself is not known.
SPREAD = {"hard": (1.4, 1.0), "wording": (1.2, 0.6), "walk": (2.4, 1.0), "card": (2.4, 1.0), "walk_a": (1.5, 0.7),
          "filler": (0.5, 0.3), "card_a": (1.5, 0.7)}
PARTS = (("hard",), ("hard", "wording"), ("hard", "walk"), ("hard", "wording", "walk", "walk_a"), ("hard", "card"),
         ("hard", "wording", "card", "card_a"), ("hard", "filler"), ("hard", "wording", "filler"))


def power(runs: int = 1000, seed: int = 1, scenarios=SCENARIOS, repeats=(3, 2, 1), games: int | None = None) -> list:
    """Share of simulated runs in which each claim is confirmed, with the real games and rooms and the rules above.
    Games of one room share a part of their difficulty, of the effect of the wording and of the help. The spread is an
    assumption. `covered`: how often the interval of claims 1 and 2 holds the true difference."""
    rng, out = random.Random(seed), []
    z = [rng.gauss(0, 1) for _ in range(4000)]

    def logistic(x):
        return 1 / (1 + math.exp(-x))

    def shift(target, sd):
        lo, hi = -12.0, 12.0
        for _ in range(40):
            mid = (lo + hi) / 2
            lo, hi = (mid, hi) if sum(logistic(sd * d + mid) for d in z) / len(z) < target else (lo, mid)
        return lo
    keys = (("n", "none"), ("a", "none"), ("n", "retrieved_task"), ("a", "retrieved_task"), ("n", "type_rule"),
            ("a", "type_rule"), ("n", "placebo"), ("a", "placebo"))
    tests = {"claim 1": (CLAIMS[0][1], ALPHA), "claim 2": (CLAIMS[1][1], ALPHA), "claim 3": (THEN[0][1], ALPHA),
             "claim 4, level": (THEN[1][1], ALPHA), "claim 4, difference": (THEN[2][1], ALPHA),
             "walkthroughs - card, adjective": (lambda c: gain(c, "a", "type_rule"), 0.05),
             "card - none, adjective": (lambda c: gain(c, "a", "none", "type_rule"), 0.05)}
    for name, p in scenarios:
        base = [shift(q, math.sqrt(sum(s * s for k in part for s in SPREAD[k]))) for q, part in zip(p, PARTS)]
        truth = dict(zip(keys, p))
        hit = {r: collections.Counter() for r in repeats}
        for _ in range(runs):
            room = collections.defaultdict(lambda: {k: rng.gauss(0, s[1]) for k, s in SPREAD.items()})
            tasks = W.units() if games is None else rng.sample(W.units(), games)
            won = {}
            for t in tasks:
                here = room[F.room(t)]
                e = {k: here[k] + rng.gauss(0, s[0]) for k, s in SPREAD.items()}
                q = [logistic(b + sum(e[k] for k in part)) for b, part in zip(base, PARTS)]
                won[t] = [[rng.random() < x for x in q] for _ in range(max(repeats))]
            for rep in repeats:
                tab = {t: {k: sum(v[i] for v in w[:rep]) / rep for i, k in enumerate(keys)} for t, w in won.items()}
                c = {k: contrast(tab, f, a) for k, (f, a) in tests.items()}
                hit[rep].update(k for k, v in c.items() if v["sign"] == 1)
                hit[rep]["1 and 2"] += c["claim 1"]["sign"] == c["claim 2"]["sign"] == 1
                chain = [c[k]["sign"] == 1 for k in ("claim 2", "claim 3", "claim 4, level", "claim 4, difference")]
                hit[rep]["2 and 3"] += all(chain[:2])
                hit[rep]["2, 3 and 4"] += all(chain)
                for k in ("claim 1", "claim 2"):
                    lo, hi = c[k]["ci"]
                    hit[rep][f"covered, {k}"] += lo <= tests[k][0](truth) <= hi
        out += [{"scenario": name, "repeats": rep, "games": games or len(W.units()),
                 "true": {k: round(f(truth), 2) for k, (f, _) in tests.items()},
                 **{k: round(hit[rep][k] / runs, 3) for k in (*tests, "1 and 2", "2 and 3", "2, 3 and 4", "covered, claim 1",
                                                              "covered, claim 2")}} for rep in repeats]
    return out


# Where each model started without memory, named action, and what the walkthroughs added there (earlier run); the smallest
# claim 1 we expect (../WORDING_PLAN.md) is taken as true while claim 2 is varied.
STARTS = {"Qwen3-4B": (.61, .06, .35), "Qwen3.5-9B": (.50, .27, .15)}


def smallest(runs: int = 1000, share: float = 0.8, seed: int = 1) -> list:
    """The smallest true difference, in whole points, that `share` of the simulated runs confirm; three repeats."""
    out = []
    for model, (start, help_n, claim1) in STARTS.items():
        for claim in ("claim 1", "claim 2"):
            def cells(d, claim=claim, start=start, help_n=help_n, claim1=claim1):
                a = start - (d if claim == "claim 1" else claim1)
                walk = a + help_n + (d if claim == "claim 2" else 0)
                return (start, a, start + help_n, walk, start + help_n / 2, (a + walk) / 2, start, a)
            lo, hi, found = 2, 30, {}
            while hi - lo > 1:
                mid = (lo + hi) // 2
                found[mid] = power(runs, seed, ((model, cells(mid / 100)),), (3,))[0][claim]
                lo, hi = (lo, mid) if found[mid] >= share else (mid, hi)
            out.append({"model": model, "claim": claim, "smallest_points": hi, "confirmed": dict(sorted(found.items()))})
    return out


def read_run(records: str, card_path: str, changed: str | None = None) -> tuple:
    """(records, card, replay, errors, changed files) of a run whose files belong together; ValueError otherwise."""
    V = W.V
    recs, card = V.read_jsonl(records), json.load(open(card_path, encoding="utf-8"))
    replay, errors = V.read_jsonl(records + ".replay.jsonl"), V.read_jsonl(records + ".errors.jsonl")
    fault = W.instrument_error(records)
    if fault:
        raise ValueError(f"instrument error: {fault}")
    if open(records + ".card", encoding="utf-8").read().strip() != W.R.sha256(card_path):
        raise ValueError("the records belong to another card")
    files = [k for k, v in W.frozen_files().items() if card["frozen_files"].get(k) != v]
    if files and not changed:
        raise ValueError(f"changed since the run was started: {files}; give --changed and publish the reason")
    return recs, card, replay, errors, files


def technical(recs: list, card: dict, replay: list, errors: list) -> dict:
    """Is the run technically correct? Decides whether the next model is started. Says nothing about wins."""
    try:
        check_records(recs, card, replay, errors)
        problem = None
    except (ValueError, KeyError, TypeError) as e:
        problem = repr(e)[:300]
    repeats = full_repeats(recs) if problem is None else []
    games = len(table(recs, lambda r: 0, repeats))
    return {"model": card["settings"]["model"], "technically_correct": problem is None and games >= MIN_GAMES,
            "problem": problem, "episodes": len(recs), "repeats_that_count": repeats, "complete_games": games,
            "errors_by_kind": dict(collections.Counter(e.get("kind") for e in errors))}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("report")
    s.add_argument("--records", required=True, help="with the files of `run` and `replay` next to it")
    s.add_argument("--card", required=True)
    s.add_argument("--stopped", help="why the run ended before every job was played or given up")
    s.add_argument("--changed", help="why the plan or the analysis differs from the one the run was started with")
    s.add_argument("--json")
    s = sub.add_parser("technical", help="is the run technically correct? No wins are shown")
    s.add_argument("--records", required=True)
    s.add_argument("--card", required=True)
    s = sub.add_parser("power")
    s.add_argument("--runs", type=int, default=1000)
    a = ap.parse_args(argv)
    if a.cmd == "power":
        for x in power(a.runs) + power(a.runs, scenarios=SCENARIOS[1:3], repeats=(3,), games=MIN_GAMES):
            print(json.dumps(x))
        for x in smallest(a.runs):
            print(json.dumps(x))
        return 0
    V = W.V
    try:
        recs, card, replay, errors, changed = read_run(a.records, a.card, getattr(a, "changed", None))
        if a.cmd == "technical":
            out = technical(recs, card, replay, errors)
            print(json.dumps(out))
            return 0 if out["technically_correct"] else 1
        check_records(recs, card, replay, errors)
    except (ValueError, KeyError, TypeError, OSError) as e:
        sys.exit(f"no report: {e!r}")
    have, given_up = {V.key(r) for r in recs}, V.used_up(a.records)
    jobs = {V.key(j) for j in W.jobs_for(W.units())}
    starts = V.read_jsonl(a.records + ".started.jsonl")
    left = {"given_up_after_3_errors": len(given_up - have), "never_finished": len(jobs - have - given_up),
            "errors_by_cell": dict(collections.Counter(f"{W.split(e['unit'])[1]} {e['arm']}" for e in errors)),
            "given_up_by_cell": dict(collections.Counter(f"{W.split(u)[1]} {x}" for u, x, _ in given_up - have)),
            "starts_without_an_end": len(starts) - len(recs) - len(errors) if starts else None}
    if left["never_finished"] and not a.stopped:
        sys.exit(f"{left['never_finished']} jobs were neither played nor given up: finish the run or give --stopped")
    text = json.dumps({"model": card["settings"]["model"], "gpu": card["gpu"], "stopped": a.stopped,
                       "changed_files": {"files": changed, "why": a.changed} if changed else None, "jobs": left,
                       **analyse(recs, replay)}, indent=1)
    print(text)
    if a.json:
        with open(a.json, "w", encoding="utf-8", newline="\n") as f:
            f.write(text + "\n")
    return 0


if __name__ == "__main__":
    sys.exit(main())
