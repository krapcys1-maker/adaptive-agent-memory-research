#!/usr/bin/env python3
"""Run the package's own replay with worker processes restarted every few episodes.

    python data/contrib/kangtegong-rulev2-qwen-recheck-2026-12/replay_recycled.py --data-root $ALFWORLD_DATA/json_2.1.1

It imports `play` and `FILES` from data/contrib/rulev2-qwen3-4b-krapcys1-maker-b1-15/replay.py unchanged, so every
episode is compared exactly as replay.py compares it.

Why a second driver: fast_downward (TextWorld's planner) copies its 34.7 MB library into a temporary folder for every
game it loads. The copy is deleted at once, but it stays mapped until the worker process exits, so its disk space is
not released. replay.py keeps its workers for the whole run, so its 2,244 episodes need about 78 GB of free disk. On a
machine with 26 GB free it stopped with "No space left on device". Restarting each worker after 20 episodes keeps the
peak below 1 GB per worker.
"""
import argparse
import json
import os
import sys
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
PKG = os.path.normpath(os.path.join(HERE, "..", "rulev2-qwen3-4b-krapcys1-maker-b1-15"))
sys.path.insert(0, PKG)
import replay  # noqa: E402  (the package's replay.py)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--data-root", required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--episodes-per-worker", type=int, default=20)
    a = ap.parse_args()
    jobs = [(a.data_root, f, i, json.loads(line)) for f in replay.FILES
            for i, line in enumerate(open(os.path.join(PKG, f), encoding="utf-8"))]
    tot, bad = {}, []
    with Pool(a.workers, maxtasksperchild=a.episodes_per_worker) as pool:
        for name, i, ok, info in pool.imap(replay.play, jobs, chunksize=1):
            t = tot.setdefault(name, [0, 0])
            t[0] += 1
            t[1] += ok
            if not ok:
                bad.append((name, i, info))
    for name, (n, k) in tot.items():
        print(f"{name}: {k}/{n} episodes reproduce won, won_step and steps")
    for b in bad[:20]:
        print("MISMATCH", b)
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
