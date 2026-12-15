"""Place lists for #404, "rule plus typical places": where the V6 bank's expert walkthroughs took each object type.

For every object type, the receptacle types it was taken from (`take O N from P`), each counted once per
walkthrough, are ranked by that count. Ties go to the type in which the bank's observations (arrive / open) show that
object more often, then to the name. The first K types form the list. Only the 350 bank walkthroughs are read; the
tested games never are. Objects the bank never takes get no list.

    python place_lists.py --out ../data/place_lists.json      # writes the frozen file (byte-identical on rebuild)
"""
from __future__ import annotations

import argparse
import collections
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import stale_blocks as S  # noqa: E402  (bank_stats, rtype and the take pattern of #357)

LADDER = os.path.dirname(os.path.dirname(HERE))
V6_BANK = os.path.join(LADDER, "v6", "data", "bank.jsonl")
LISTS_FILE = os.path.join(os.path.dirname(HERE), "data", "place_lists.json")
K = 3
SENTENCE = ("Places where the object named in the task was most often found in the expert solutions, "
            "most frequent first: {}.")


def load_bank(path: str = V6_BANK) -> list:
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f if x.strip()]


def ranking(bank: list) -> dict:
    """object type -> [{type, walkthroughs, seen}] for every receptacle type it was taken from, best first."""
    seen = S.bank_stats(bank)["seen"]
    took = collections.defaultdict(collections.Counter)
    for b in bank:
        pairs = set()
        for s in b["steps"]:
            m = S._TAKE.match(s["action"])
            if m:
                pairs.add((m.group(1), S.rtype(m.group(2))))
        for obj, rtype in pairs:
            took[obj][rtype] += 1
    out = {}
    for obj in sorted(took):
        c = took[obj]
        order = sorted(c, key=lambda t: (-c[t], -seen[obj][t], t))
        out[obj] = [{"type": t, "walkthroughs": c[t], "seen": seen[obj][t]} for t in order]
    return out


def build(bank_path: str = V6_BANK) -> dict:
    with open(bank_path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    bank = load_bank(bank_path)
    return {"schema": "place-lists/1", "k": K, "sentence": SENTENCE,
            "source": {"bank_file": "tools/alfworld_ladder/v6/data/bank.jsonl", "bank_sha256": digest,
                       "bank_walkthroughs": len(bank), "derived_by": "tools/alfworld_ladder/rule_v2/src/place_lists.py",
                       "order": "walkthroughs that took the object from the type, then bank observations of the "
                                "object in the type, then name"},
            "objects": ranking(bank)}


def dumps(doc: dict) -> str:
    return json.dumps(doc, indent=1, sort_keys=False) + "\n"


def load(path: str = LISTS_FILE) -> dict:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def places(doc: dict, obj: str) -> list:
    """The listed receptacle types of an object type (at most K), or [] if the bank never takes it."""
    return [x["type"] for x in doc["objects"].get(obj, [])][: doc["k"]]


def sentence(doc: dict, obj: str) -> str | None:
    """The place sentence shown in both new arms, or None if there is no list."""
    types = places(doc, obj)
    return doc["sentence"].format(", ".join(types)) if types else None


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--out", default=LISTS_FILE)
    a = ap.parse_args(argv)
    with open(a.out, "w", encoding="utf-8", newline="\n") as f:
        f.write(dumps(build()))
    print(f"place lists -> {a.out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
