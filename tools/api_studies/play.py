"""Use the instruments of the four ALFWorld API studies without the laboratory around them.

    python play.py blocks --study HARD-V1 --out blocks.csv            # the memory text of every game and arm, no model
    python play.py blocks --study HARD-V1 --check blocks_sha256.csv   # compare it with the digests of this folder
    python play.py run --study HARD-V1 --arm retrieved_task --games 5 --data-root <json_2.1.1> --out records.jsonl

``blocks`` needs ``pip install tokenizers`` and the tokenizer file named in README.md. ``run`` also needs ALFWorld and
``ANTHROPIC_API_KEY`` and costs money; ``--max-usd`` limits one run by the prices in anthropic_client.py. It calls the episode code of the study unchanged.
The studies' own ``main`` functions check the laboratory's frozen files and refuse here, because some of those files
had local paths or spending figures removed (MANIFEST.json).
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE / "alfworld"
STUDIES = ("HARD-V1", "REP-T20-V1B", "SELFBANK-V1", "RULE-V2")
SELF_BANK = "alfworld/selfbank/build-47fc9b14ec39/self_bank.jsonl"
_loaded: list[str] = []


def load(study: str):
    """(episode, arms module, context, goals) of a study. One process serves one study: the studies replace modules."""
    if _loaded and _loaded != [study]:
        raise RuntimeError(f"this process already loaded {_loaded[0]}; start a new one for {study}")
    _loaded[:] = [study]
    sys.path.insert(0, str(ROOT))
    if study == "REP-T20-V1B":            # this study ran with its own copy of agent.py (30 steps)
        import importlib.util
        import alfworld_api
        spec = importlib.util.spec_from_file_location("alfworld_api.agent", ROOT / "rep_t20" / "agent.py")
        mod = importlib.util.module_from_spec(spec)
        sys.modules["alfworld_api.agent"] = alfworld_api.agent = mod
        spec.loader.exec_module(mod)
    from alfworld_api import agent, units
    from alfworld_api.v6 import init
    init()
    extra = {}
    if study == "HARD-V1":
        from alfworld_api import arms
        run, tasks = agent.episode, units.load()[1]
        arms.init_package(tasks)
    elif study == "REP-T20-V1B":
        from alfworld_api import rep_agent, rep_arms as arms, rep_units
        run, tasks, extra = rep_agent.episode, rep_units.load(), {"max_steps": rep_agent.MAX_STEPS}
    else:
        from alfworld_api import selfbank_agent, selfbank_arms as arms
        files = json.loads((HERE / "MANIFEST.json").read_text(encoding="utf-8"))["files"]
        arms.load_self_bank(HERE / SELF_BANK, files[SELF_BANK]["sha256"])
        run, tasks = selfbank_agent.episode, units.load()[1]
        if study == "RULE-V2":
            from alfworld_api import rule_agent, rule_arms as arms
            arms.load_rules()
            run = rule_agent.episode
    ctx = agent.Context(False, 20, study, tasks, arms.ARMS, **extra)
    name = "data/rep_goals.json" if study == "REP-T20-V1B" else "instr/data/unit_goals.json"
    return run, arms, ctx, json.loads((ROOT / name).read_text(encoding="utf-8"))


def blocks(study: str):
    _, arms, ctx, goals = load(study)
    for task in ctx.tasks:
        for arm in ctx.arms:
            yield task, arm, arms.select(task, goals[task], arm, 0)["suffix"]


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    sub = ap.add_subparsers(dest="cmd", required=True)
    b = sub.add_parser("blocks")
    r = sub.add_parser("run")
    for p in (b, r):
        p.add_argument("--study", choices=STUDIES, required=True)
    b.add_argument("--out")
    b.add_argument("--check")
    r.add_argument("--arm", required=True)
    r.add_argument("--games", type=int, default=1)
    r.add_argument("--seed", type=int, default=0)
    r.add_argument("--data-root", required=True)
    r.add_argument("--python", default=sys.executable, help="a Python with ALFWorld 0.4.2")
    r.add_argument("--max-usd", type=float, default=1.0)
    r.add_argument("--out", required=True)
    a = ap.parse_args(argv)
    if a.cmd == "blocks":
        want = {}
        if a.check:
            with open(a.check, encoding="utf-8", newline="") as f:
                want = {(x["task"], x["arm"]): x["sha256"] for x in csv.DictReader(f) if x["study"] == a.study}
        got = {(t, m): s for t, m, s in blocks(a.study)}
        if a.out:
            with open(a.out, "w", encoding="utf-8", newline="") as f:
                w = csv.writer(f, lineterminator="\n")
                w.writerow(["study", "task", "arm", "text"])
                w.writerows([a.study, t, m, s] for (t, m), s in got.items())
        if a.check:
            same = sum(want.get(k) == hashlib.sha256(s.encode()).hexdigest() for k, s in got.items())
            print(f"{a.study}: {same} of {len(want)} memory texts identical")
            return 0 if same == len(want) == len(got) else 1
        return 0
    run, _, ctx, _ = load(a.study)
    if a.arm not in ctx.arms:
        ap.error(f"--arm must be one of {ctx.arms}")
    from alfworld_api import agent, anthropic_client as ac
    from alfworld_api.envproxy import EnvProxy
    spend = Path(tempfile.mkdtemp()) / "spend.jsonl"
    client = ac.from_env(agent.MODEL, {**os.environ, ac.MODEL_ENV: agent.MODEL, ac.CAP_ENV: str(a.max_usd),
                                       ac.SPEND_ENV: str(spend)})
    env = EnvProxy([a.python, str(ROOT / "alfworld_api" / "env_server.py"), "--data-root", a.data_root])
    failed = 0
    try:
        with open(a.out, "a", encoding="utf-8") as f:
            for task in ctx.tasks[: a.games]:
                rec = run({"unit": task, "task": task, "arm": a.arm, "seed": a.seed}, ctx, client, env)
                failed += "error" in rec
                f.write(json.dumps(rec) + "\n")
                print(task, rec.get("error") or ("won" if rec["solved"] else "not won"))
    finally:
        env.kill()
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main())
