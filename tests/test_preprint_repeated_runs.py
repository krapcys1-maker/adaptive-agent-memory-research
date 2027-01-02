"""Contrasts averaged over repeated runs on the same tasks (paper/preprint-1/scripts/repeated_runs.py)."""
import collections
import csv
import json
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture(scope="module")
def values():
    sys.path.insert(0, str(ROOT / "paper/preprint-1/scripts"))
    try:
        import build_evidence as be
        import repeated_runs
        packages = {"SelfC": "alfworld-api-haiku-selfbank-v1", "RuleD": "alfworld-api-haiku-rule-v2",
                    "HardA": "alfworld-api-haiku-hard-v1", "EMseven": "textcraft-m5-em7"}
        progs = [{"key": k, "package": f"autolab-{p}",
                  "_units": be.load_units(str(ROOT / "data/lab" / f"autolab-{p}" / "per_unit.csv"))[0]}
                 for k, p in packages.items()]
        before = len(be.CHECKS)
        out = repeated_runs.run(be, progs)
        assert all(c["ok"] for c in be.CHECKS[before:])
        return out
    finally:
        sys.path.pop(0)


def test_every_arm_has_one_sample_per_run(values):
    got = {a: values[f"repeat/haiku/samples/{a}"] for a in ("own", "expert", "none", "placebo")}
    assert got == {"own": "2", "expert": "2", "none": "2", "placebo": "2"}


def test_pooled_contrasts(values):
    assert values["repeat/haiku/pooled/own-expert/diff"] == "+0.012"  # (10 - 3) / 600 games
    assert values["repeat/haiku/pooled/own-none/diff"] == "+0.148"  # (55 + 34) / 600 games
    # data/lab/textcraft-loop-v1/README.md: +12.7 points (95% interval +8.9 to +16.4)
    assert values["repeat/qwen/experience_memory-placebo/diff"] == "+0.127"
    assert values["repeat/qwen/experience_memory-placebo/ci"] == "[+0.089, +0.164]"


def test_shortened_own_examples_and_heating(values):
    assert (values["repeat/selfbank/cut"], values["repeat/selfbank/shown"]) == ("540", "600")
    assert (values["repeat/selfbank/heat/net"], values["repeat/selfbank/all/net"]) == ("27", "53")


def test_fall_of_the_lead_in_four_haiku_runs():
    """Recounted from per_unit.csv alone: lead over no memory within 20 steps minus the lead in the whole game."""
    evidence = (ROOT / "paper/preprint-1/derived/evidence.json").read_text(encoding="utf-8")
    json.loads(evidence)
    want = {"hard-v1": ("a", 11), "rep-t20-v1b": ("b", 16), "selfbank-v1": ("c", 30), "rule-v2": ("d", 19)}
    for name, (tag, games) in want.items():
        net, seen = 0, collections.Counter()
        with open(ROOT / f"data/lab/autolab-alfworld-api-haiku-{name}/per_unit.csv", encoding="utf-8", newline="") as f:
            for r in csv.DictReader(f):
                if r["arm"] in ("retrieved_task", "none"):
                    late = int(r["won_step"] != "") - int(r["solved"])
                    net += late if r["arm"] == "none" else -late
                    seen[r["arm"]] += 1
        assert seen == {"retrieved_task": 300, "none": 300} and net == games, (name, net, seen)
        assert f'"HaikuFall/{tag}/diff": "{net / 300:+.3f}"' in evidence


def test_loop_intervals_equal_the_published_ones(values):
    """The build compares only the solved counts of LOOP-V1 with its README; here the intervals are compared too."""
    import re
    keys = {"examples − filler (planned)": "LoopV/planned/experience_memory-placebo",
            "loop line − filler (planned)": "LoopV/planned/placebo_loop_note-placebo",
            "examples − nothing": "LoopV/experience_memory-none", "filler − nothing": "LoopV/placebo-none"}
    readme = (ROOT / "data/lab/textcraft-loop-v1/README.md").read_text(encoding="utf-8")
    for name, key in keys.items():
        row = next(x for x in readme.splitlines() if x.startswith(f"| {name} |"))
        said = [float(x) for x in re.findall(r"[+-][0-9]+\.[0-9]", row)]
        mine = [100 * float(x) for x in re.findall(r"[+-][0-9]\.[0-9]+", values[f"{key}/diff"] + values[f"{key}/ci"])]
        assert len(said) == len(mine) == 3
        assert all(abs(a - b) <= 0.1001 for a, b in zip(said, mine)), (name, said, mine)
