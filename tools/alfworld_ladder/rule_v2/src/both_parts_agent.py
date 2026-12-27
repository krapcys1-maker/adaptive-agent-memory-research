"""Runner for "rule, places, or both": ../BOTH_PARTS_PLAN.md.

Four arms on the 137 confirmation games that need an object cleaned, cooled or heated: `placebo` (filler), `type_rule`
(the rule), `places_only` (the places), `rule_places` (both). All four texts have about the same length. The arms, the
prompt and the game loop are those of `places_agent.py` (#404, by @kangtegong) and `rule_agent.py`, both imported
unchanged. `guarded_run.py` adds its repairs: a server outage is never played as a lost game.

    python both_parts_agent.py batch --out batch.jsonl              # 1,644 plays; --trial: 20 plays to test the setup
    python both_parts_agent.py run --batch batch.jsonl --out records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1
    python both_parts_agent.py replay --records records.jsonl --data-root $ALFWORLD_DATA/json_2.1.1  # no model, no GPU
    python both_parts_analysis.py records.jsonl                     # the four counts and the verdict of the plan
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

R, A = P.R, P.A
PROGRAM = "both-parts-v1"
ARMS = ("placebo", "type_rule", "places_only", "rule_places")
REPEATS, TRIAL, TRIAL_GAMES, TRIAL_WINS = (1, 2, 3), 9, 5, 2
SETTINGS = {"prompt": "v6", "t_star": 20, "max_steps": 50}
FIXED = {"temperature": 0.7, "max_tokens": 2048, "min_tokens": 8, "history_length": 50, "k": 2, "format_reminder": True,
         "obs_chars_in_memory": 240}
GAMES_FILE = os.path.join(R.RULE_V2, "data", "confirm_games.json")
GAMES_SHA256 = "1d74f82738f7ef74212a74d84da2753f6c7397de9e0ff70cacde9dd4b5b3a52f"
# the 137 + 5 game files together: another ALFWorld archive is refused
GAME_FILES_SHA256 = "ede7af04b782166b7b4200703c6659921caf98ccf547de65d10fbf0d714e9ad1"
SOURCES = {"places_agent.py": "09de6e453e516c198c61b96a515c66b2ce31f1e63a32a4bb992c94a0f1a172bc", "place_lists.py": "77e2f163f1e25e480b93387ad3cf7a71719f783b96c700f8195a568ed221dc95"}
RULE_V2_UNITS = R.units                                  # the 300 games of the earlier studies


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


def game_files(data_root: str) -> str:
    h = hashlib.sha256()
    for t in units():
        h.update(R.sha256(os.path.join(data_root, *t.split("/"), "game.tw-pddl")).encode())
    return h.hexdigest()


def code() -> dict:
    """The digests of the code that decides what is played."""
    for name, digest in SOURCES.items():
        if R.sha256(os.path.join(HERE, name)) != digest:
            raise ValueError(f"{name} differs from its pinned sha256")
    P.check_pins()
    return {"both_parts_agent.py": R.sha256(os.path.abspath(__file__)), "guarded_run.py": R.sha256(G.__file__)}


def ask(path: str) -> dict:
    with urllib.request.urlopen(A.CFG["base_url"] + path, timeout=30) as r:
        return json.load(r)


def make_card(batch: str, data_root: str) -> dict:
    """Written next to the records at the first start and compared at every later one."""
    now = {k: A.CFG[k] for k in FIXED}
    if now != FIXED:
        raise ValueError(f"the plan fixes {FIXED}, this run has {now}: unset the LADDER_* settings")
    if os.environ.get("LADDER_EPISODE_TIMEOUT"):
        raise ValueError("unset LADDER_EPISODE_TIMEOUT: a short limit would remove long, mostly lost games")
    if game_files(data_root) != GAME_FILES_SHA256:
        raise ValueError(f"the game files in {data_root} are not the ones of the plan")
    served = ask("/v1/models")["data"]
    mine = [m for m in served if m["id"] == A.CFG["model"]]
    if not mine:
        raise ValueError(f"the server offers {[m['id'] for m in served]}, not {A.CFG['model']!r}: set LADDER_MODEL")
    return {"program": PROGRAM, "model": A.CFG["model"], "vllm": ask("/version")["version"],
            "max_model_len": mine[0].get("max_model_len"), "settings": {**SETTINGS, **FIXED}, "code": code(),
            "batch_sha256": R.sha256(batch), "game_files_sha256": GAME_FILES_SHA256}


def read(path: str) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def cmd_batch(a) -> int:
    js = jobs(a.trial)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.writelines(json.dumps(j) + "\n" for j in js)
    print(f"{len(js)} plays -> {a.out}")
    return 0


def cmd_run(a) -> int:
    try:
        batch, trial = read(a.batch), jobs(trial=True)
        if batch not in (jobs(), trial):
            raise ValueError(f"{a.batch} is not a list that `batch` writes")
        now, path = make_card(a.batch, a.data_root), a.out + ".card.json"
        if os.path.exists(path):
            if json.load(open(path, encoding="utf-8")) != now:
                raise ValueError(f"{a.out} was started with another model, server, list or code: use a new file")
        elif os.path.exists(a.out):
            raise ValueError(f"{a.out} exists without its card: use a new file")
        else:
            with open(path, "w", encoding="utf-8", newline="\n") as f:
                f.write(json.dumps(now, indent=1) + "\n")
    except (ValueError, KeyError, OSError) as e:
        sys.exit(f"config error: {e}")
    P.cmd_run(argparse.Namespace(**vars(a), **SETTINGS))
    recs = read(a.out)
    have = {(r["unit"], r["arm"]) for r in recs}
    left = sum((j["unit"], j["arm"]) not in have for j in batch)
    print(f"{len(batch) - left} of {len(batch)} plays recorded" + (": start the same command again" if left else ""))
    if batch == trial and not left:
        won = sum(r["metrics"]["won"] for r in recs)
        print(f"trial: {won} of {len(batch)} plays won within 50 steps. " +
              ("Go on with the full run." if won >= TRIAL_WINS else
               f"The plan needs at least {TRIAL_WINS}: do not start the full run with this model."))
    return 6 if left else 0


def play_again(job: tuple) -> tuple:
    """(same result?, step at which the object was in hand, step at which it was cleaned, cooled or heated)"""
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
    n = 0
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
    same = won == m["won_step"] and (won is not None) == m["won"] and n == len(r["actions"]) == m["steps"]
    return same, took, did


def cmd_replay(a) -> int:
    recs, bad = read(a.records), 0
    with multiprocessing.Pool(a.workers, maxtasksperchild=20) as pool, \
            open(a.records + ".replay.jsonl", "w", encoding="utf-8", newline="\n") as f:
        for r, (same, took, did) in zip(recs, pool.imap(play_again, [(a.data_root, r) for r in recs], chunksize=1)):
            bad += not same
            f.write(json.dumps({"unit": r["unit"], "arm": r["arm"], "same": same, "took_step": took,
                                "did_step": did}) + "\n")
    print(f"{len(recs) - bad} of {len(recs)} plays give the same result when played again")
    return 1 if bad else 0


def connect() -> None:
    """Point the imported runners at these games and put the repairs of guarded_run.py on them, in this process only."""
    R.units = units
    G.LOADED.update(name=PROGRAM, module=P, core=R, api=A, chat=A.chat, episode=R.episode)
    A.chat, R.episode = G.chat, G.episode
    P.Pool = multiprocessing.get_context("fork").Pool    # the workers inherit all of this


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
    args = argparse.Namespace(**{k: v for k, v in vars(a).items() if k not in ("cmd", "f")})
    return a.f(args)


if __name__ == "__main__":
    sys.exit(main())
