"""Runner for "rule, places, or both": ../BOTH_PARTS_PLAN.md.

Four arms on the 137 confirmation games that need an object cleaned, cooled or heated: `placebo` (filler), `type_rule`
(the rule), `places_only` (the places), `rule_places` (both). All four texts have about the same length. The arms, the
prompt and the game loop are those of `places_agent.py` (#404, by @kangtegong) and `rule_agent.py`, both imported
unchanged. `guarded_run.py` adds its repairs: a server outage is never played as a lost game. The supervised list of
plays and the repair of a cut-off file are those of `relevance_agent.py`.

    python both_parts_agent.py batch --trial --out trial.jsonl      # 20 plays; without --trial: the 1,644 of the plan
    python both_parts_agent.py run --batch trial.jsonl --out trial-records.jsonl --setup "..." --data-root <games>
    python both_parts_agent.py run --batch batch.jsonl --out records.jsonl --trial trial-records.jsonl --setup "..." \\
        --data-root <games>
    python both_parts_agent.py replay --records records.jsonl --data-root <games>                 # no model, no GPU
    python both_parts_analysis.py records.jsonl                     # the four counts and the verdict of the plan

Exit codes of `run`: 0 complete, 1 refused, 6 plays are left (start the same command again), 7 the trial was not passed.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import multiprocessing
import os
import random
import re
import sys
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[:0] = [HERE, os.path.dirname(os.path.dirname(HERE))]
import guarded_run as G  # noqa: E402
import places_agent as P  # noqa: E402
import relevance_agent as V  # noqa: E402

R, A = P.R, P.A
PROGRAM = "both-parts-v1"
ARMS = ("placebo", "type_rule", "places_only", "rule_places")
REPEATS, TRIAL, TRIAL_GAMES, TRIAL_WINS = (1, 2, 3), 9, 5, 2
SETTINGS = {"prompt": "v6", "t_star": 20, "max_steps": 50}
FIXED = {"temperature": 0.7, "max_tokens": 2048, "min_tokens": 8, "history_length": 50, "k": 2, "format_reminder": True,
         "obs_chars_in_memory": 240}
MAX_LENGTH_DIFF, CONTEXT = 0.03, 16384      # between a text and its target length; tokens the server must accept
GAMES_FILE = os.path.join(R.RULE_V2, "data", "confirm_games.json")
GAMES_SHA256 = "1d74f82738f7ef74212a74d84da2753f6c7397de9e0ff70cacde9dd4b5b3a52f"
TRIAL_GOALS = os.path.join(R.LADDER, "v6", "data", "unit_goals.json")
# the 137 + 5 game files together: another ALFWorld archive is refused
GAME_FILES_SHA256 = "ede7af04b782166b7b4200703c6659921caf98ccf547de65d10fbf0d714e9ad1"
SOURCES = {"places_agent.py": "09de6e453e516c198c61b96a515c66b2ce31f1e63a32a4bb992c94a0f1a172bc",
           "place_lists.py": "77e2f163f1e25e480b93387ad3cf7a71719f783b96c700f8195a568ed221dc95"}
RULE_V2_UNITS = R.units                                  # the 300 games of the earlier studies


# --- the list of plays ------------------------------------------------------------------------------------------------
def games() -> list:
    """[{task, goal, target, holding, two_places}] of the 137 games, in the order of the frozen list."""
    if R.sha256(GAMES_FILE) != GAMES_SHA256:
        raise ValueError(f"{GAMES_FILE} differs from its pinned sha256")
    return [g for g in json.load(open(GAMES_FILE, encoding="utf-8")) if "_then_place_" in g["task"]]


def trial_tasks() -> list:
    """Five games of the earlier studies, so that the trial never touches a measured game."""
    pool = [t for t in RULE_V2_UNITS() if "_then_place_" in t]
    return random.Random(A._h(PROGRAM, "trial")).sample(pool, TRIAL_GAMES)


def units() -> list:
    return [g["task"] for g in games()] + trial_tasks()


def jobs(trial: bool = False) -> list:
    """Repeat by repeat; in each, the games in a new random order and the four arms of a game next to each other in
    random order."""
    tasks, out = trial_tasks() if trial else [g["task"] for g in games()], []
    for r in (TRIAL,) if trial else REPEATS:
        rng = random.Random(A._h(PROGRAM, "order", r))
        order = list(tasks)
        rng.shuffle(order)
        for t in order:
            arms = list(ARMS)
            rng.shuffle(arms)
            out += [{"unit": f"bp{r}~{t}", "task": t, "arm": x, "seed": 0} for x in arms]
    return out


def cmd_batch(a) -> int:
    js = jobs(a.trial)
    text = "".join(json.dumps(j) + "\n" for j in js)
    if os.path.exists(a.out) and open(a.out, encoding="utf-8").read() != text:
        sys.exit(f"{a.out} exists and holds something else: choose another name")
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    print(f"{len(js)} plays -> {a.out}")
    return 0


# --- what must be true before a play ----------------------------------------------------------------------------------
def game_files(data_root: str) -> str:
    h = hashlib.sha256()
    for t in units():
        h.update(R.sha256(os.path.join(data_root, *t.split("/"), "game.tw-pddl")).encode())
    return h.hexdigest()


def code() -> dict:
    """The digests of the code that decides what is played."""
    for name, want in SOURCES.items():
        if R.sha256(os.path.join(HERE, name)) != want:
            raise ValueError(f"{name} differs from its pinned sha256")
    P.check_pins()
    return {"both_parts_agent.py": R.sha256(os.path.abspath(__file__)), "guarded_run.py": R.sha256(G.__file__),
            "relevance_agent.py": R.sha256(V.__file__)}


def ask(path: str, body: dict | None = None) -> dict:
    req = urllib.request.Request(A.CFG["base_url"] + path, data=json.dumps(body).encode() if body else None,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)


def longest_difference() -> float:
    """The largest relative difference between a text and its target length over all games and arms, counted with the
    tokenizer of the served model."""
    R.init_worker("unused", None, SETTINGS["prompt"], SETTINGS["t_star"], SETTINGS["max_steps"])
    known = json.load(open(TRIAL_GOALS, encoding="utf-8"))
    goals = {**{g["task"]: g["goal"] for g in games()}, **{t: known[t] for t in trial_tasks()}}
    return max(abs(P.select(t, goal, arm, 0, SETTINGS["prompt"])["metrics"]["block_length_diff"])
               for t, goal in goals.items() for arm in ARMS)


def make_card(data_root: str, setup: str) -> dict:
    """What must stay the same from the trial to the last play. The server does not report its precision or whether the
    model reasons on its own, so `setup` states them; a local model folder is also identified by its files."""
    now = {k: A.CFG[k] for k in FIXED}
    if now != FIXED:
        raise ValueError(f"the plan fixes {FIXED}, this run has {now}: unset the LADDER_* settings")
    if os.environ.get("LADDER_EPISODE_TIMEOUT"):
        raise ValueError("unset LADDER_EPISODE_TIMEOUT: a short limit would remove long, mostly lost games")
    if game_files(data_root) != GAME_FILES_SHA256:
        raise ValueError(f"the game files in {data_root} are not the ones of the plan")
    served = ask("/v1/models")["data"]
    mine = [m for m in served if m["id"] == A.CFG["model"]]
    if len(served) != 1 or not mine:
        raise ValueError(f"the server offers {[m['id'] for m in served]}, wanted only {A.CFG['model']!r}: "
                         "set LADDER_MODEL")
    if (mine[0].get("max_model_len") or 0) < CONTEXT:
        raise ValueError(f"start the server with --max-model-len {CONTEXT} or more")
    tokens = ask("/tokenize", {"model": A.CFG["model"], "messages": [{"role": "user", "content": "Hello"}]}).get("tokens")
    weights = V.served_weights()
    if not tokens or not weights or not weights.get("root"):
        raise ValueError("the server does not say how it formats a chat or what it loaded: is it vLLM 0.33 or newer?")
    if os.path.isabs(weights["root"]):
        weights["root"] = os.path.basename(weights["root"].rstrip("/"))      # the card is published: no private folder
    return {"program": PROGRAM, "model": A.CFG["model"], "setup": setup, "weights": weights,
            "chat_format_sha256": hashlib.sha256(json.dumps(tokens).encode()).hexdigest(),
            "vllm": ask("/version")["version"], "max_model_len": mine[0]["max_model_len"],
            "settings": {**SETTINGS, **FIXED}, "code": code(), "game_files_sha256": GAME_FILES_SHA256}


def digest(rec: dict) -> str:
    return hashlib.sha256(json.dumps(rec, sort_keys=True).encode()).hexdigest()


def own_records(path: str) -> list:
    """The records of a file; each has to name the card that lies next to it, so runs cannot be mixed."""
    recs, card = V.read_jsonl(path), digest(json.load(open(path + ".card.json", encoding="utf-8")))
    if any(r["metrics"].get("card_sha256") != card for r in recs):
        raise ValueError(f"{path} holds plays of another run than its card")
    return recs


def trial_wins(path: str) -> int:
    """Wins of a complete trial; a trial with a play missing or standing there twice is refused."""
    recs = own_records(path)
    if sorted(map(V.key, recs)) != sorted(map(V.key, jobs(trial=True))):
        raise ValueError(f"{path} is not a complete trial")
    return sum(r["metrics"]["won"] for r in recs)


def same_card(path: str, card: dict, what: str) -> None:
    old = json.load(open(path, encoding="utf-8"))
    bad = {k: (old.get(k), card[k]) for k in card if old.get(k) != card[k]}
    if bad:
        raise ValueError(f"{what} was played with another {', '.join(bad)} (then, now): {bad}")


def prepare(a) -> list:
    """Check everything before a play and return the list of plays."""
    batch, trial = V.read_jsonl(a.batch), jobs(trial=True)
    if batch not in (jobs(), trial):
        raise ValueError(f"{a.batch} is not a list that `batch` writes")
    card, path = make_card(a.data_root, a.setup), a.out + ".card.json"
    if batch == trial:
        if a.trial:
            raise ValueError("--trial names the records of the passed trial and belongs to the full run only")
    else:
        if not a.trial:
            raise ValueError("play the trial first and name its records with --trial")
        same_card(a.trial + ".card.json", card, "the trial")
        if trial_wins(a.trial) < TRIAL_WINS:
            raise ValueError(f"the trial has fewer than {TRIAL_WINS} wins: the plan stops here for this model")
    card["batch_sha256"] = R.sha256(a.batch)
    if os.path.exists(path):
        same_card(path, card, a.out)
        for suffix in V.LOGS:                                   # only files that are known to be ours
            V.repair_tail(a.out + suffix)
    elif any(os.path.exists(a.out + x) for x in V.LOGS):
        raise ValueError(f"{a.out} or its logs exist without their card: use a new file")
    else:
        if batch == trial:
            print("counting the length of every text with this model's tokenizer ...", flush=True)
            off = longest_difference()
            if off > MAX_LENGTH_DIFF:
                raise ValueError(f"with this tokenizer a text is {off:.1%} off its length, the plan allows "
                                 f"{MAX_LENGTH_DIFF:.0%}: please report it")
        with open(path + ".tmp", "w", encoding="utf-8", newline="\n") as f:
            f.write(json.dumps(card, indent=1) + "\n")
        os.replace(path + ".tmp", path)
    have = [V.key(r) for r in own_records(a.out)]
    if len(set(have)) != len(have) or not set(have) <= set(map(V.key, batch)):
        raise ValueError(f"{a.out} holds a play twice or a play of another list")
    return batch


# --- run --------------------------------------------------------------------------------------------------------------
def play(job: dict, card: str) -> dict:
    rec = G.episode(job)
    if "error" not in rec:
        rec["metrics"]["card_sha256"] = card
    return rec


def cmd_run(a) -> int:
    import fcntl
    try:
        lock = open(a.out + ".lock", "w")                       # released when this process ends
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        batch = prepare(a)
    except BlockingIOError:
        sys.exit(f"config error: another process is writing {a.out}")
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"config error: {e}")
    have = set(map(V.key, V.read_jsonl(a.out)))
    todo, reason = [j for j in batch if V.key(j) not in have], None
    print(f"{len(batch)} plays, {len(have)} recorded, running {len(todo)} with {a.parallel} in parallel", flush=True)
    card = digest(json.load(open(a.out + ".card.json", encoding="utf-8")))
    if todo:
        # fork: the workers inherit the repairs; each worker is replaced after 20 plays
        with multiprocessing.get_context("fork").Pool(
                a.parallel, initializer=R.init_worker, maxtasksperchild=G.EPISODES_PER_WORKER,
                initargs=(a.data_root, None, SETTINGS["prompt"], SETTINGS["t_star"], SETTINGS["max_steps"])) as pool:
            def submit(job, callback):
                who = {k: job[k] for k in ("unit", "arm", "seed")}
                pool.apply_async(play, (job, card), callback=callback,
                                 error_callback=lambda e: callback({**who, "error": f"worker: {e!r}"[:300]}))
            _, _, reason = V.run_jobs(submit, todo, a.out, a.parallel)
    recs = V.read_jsonl(a.out)
    left = len(batch) - len(set(map(V.key, recs)))
    print(f"{len(batch) - left} of {len(batch)} plays recorded" + (f", stopped by: {reason}" if reason else ""))
    if left:
        print(f"{left} plays are left. Look at {a.out}.errors.jsonl, then start the same command again")
        return 6
    if a.trial:
        return 0
    won, cut = trial_wins(a.out), sum(r["metrics"]["truncated"] for r in recs)
    print(f"trial: {won} of {len(batch)} plays won within 50 steps; {cut / sum(r['metrics']['steps'] for r in recs):.1%} "
          "of the answers hit the token limit (more than a few percent: turn the model's own reasoning off and repeat "
          "the trial in a new file)")
    if won < TRIAL_WINS:
        print(f"NOT PASSED: the plan needs {TRIAL_WINS} wins. Please report this; do not start the full run")
        return 7
    print("passed: go on with the full run")
    return 0


# --- replay -----------------------------------------------------------------------------------------------------------
def play_again(job: tuple) -> tuple:
    """(same result and the game really over?, step at which the object was in hand, step at which it was cleaned,
    cooled or heated)"""
    root, r = job
    import textworld
    import textworld.gym
    from alfworld.agents.environment.alfred_tw_env import AlfredDemangler, AlfredInfos
    task = r["unit"].split("~", 1)[1]
    env = textworld.gym.make(textworld.gym.register_game(
        os.path.join(root, *task.split("/"), "game.tw-pddl"), textworld.EnvInfos(won=True, admissible_commands=True),
        max_episode_steps=SETTINGS["max_steps"], wrappers=[AlfredDemangler(), AlfredInfos]))
    target, verb = P.target_of(task), task.split("pick_")[1].split("_")[0]
    won = took = did = None
    n, done = 0, False
    try:
        env.reset()
        for n, action in enumerate(r["actions"], 1):
            obs, _, done, info = env.step(action)
            text = obs.lower()
            if took is None and re.search(rf"you (?:pick up|take) the {target} \d+ from", text):
                took = n
            if did is None and re.search(rf"you {verb} the {target} \d+ using", text):
                did = n
            if info["won"] and won is None:
                won = n
            if done:
                break
    finally:
        env.close()
    m = r["metrics"]
    same = bool(done) and won == m["won_step"] and (won is not None) == m["won"] and \
        n == len(r["actions"]) == m["steps"]
    return same, took, did


def cmd_replay(a) -> int:
    """One line per record, in the same order, with the digest of the record it belongs to."""
    if game_files(a.data_root) != GAME_FILES_SHA256:
        sys.exit(f"the game files in {a.data_root} are not the ones of the plan")
    recs, bad = V.read_jsonl(a.records), 0
    with multiprocessing.Pool(a.workers, maxtasksperchild=20) as pool, \
            open(a.records + ".replay.jsonl", "w", encoding="utf-8", newline="\n") as f:
        results = pool.imap(play_again, [(a.data_root, r) for r in recs], chunksize=1)
        for r in recs:
            same, took, did = results.next(timeout=900)         # a worker that died never answers
            bad += not same
            f.write(json.dumps({"unit": r["unit"], "arm": r["arm"], "same": same, "took_step": took, "did_step": did,
                                "record_sha256": digest(r)}) + "\n")
    print(f"{len(recs) - bad} of {len(recs)} plays give the same result when played again")
    return 1 if bad else 0


def connect() -> None:
    """Point the imported runners at these games and put the repairs of guarded_run.py on them, in this process only."""
    R.units = units
    G.LOADED.update(name=PROGRAM, module=P, core=R, api=A, chat=A.chat, episode=R.episode)
    A.chat, R.episode = G.chat, G.episode


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="rule, places, or both, on a local vLLM model")
    sub = ap.add_subparsers(dest="cmd", required=True)
    s = sub.add_parser("batch")
    s.add_argument("--out", required=True)
    s.add_argument("--trial", action="store_true", help="20 plays of 5 other games, to test the setup and the model")
    s.set_defaults(f=cmd_batch)
    s = sub.add_parser("run")
    s.add_argument("--batch", required=True)
    s.add_argument("--out", required=True)
    s.add_argument("--data-root", required=True, help="the json_2.1.1 folder that alfworld-download created")
    s.add_argument("--setup", required=True, help="model repository @ commit, precision, the model's reasoning on or off")
    s.add_argument("--trial", help="the records of the passed trial; needed for the full run")
    s.add_argument("--parallel", type=int, default=16)
    s.set_defaults(f=cmd_run)
    s = sub.add_parser("replay")
    s.add_argument("--records", required=True)
    s.add_argument("--data-root", required=True)
    s.add_argument("--workers", type=int, default=2)
    s.set_defaults(f=cmd_replay)
    a = ap.parse_args(argv)
    if a.cmd == "run":
        connect()
    return a.f(a)


if __name__ == "__main__":
    sys.exit(main())
