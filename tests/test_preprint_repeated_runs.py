"""Contrasts averaged over repeated runs on the same tasks (paper/preprint-1/scripts/repeated_runs.py)."""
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


def test_every_sample_of_an_arm_is_used(values):
    got = {a: values[f"repeat/haiku/samples/{a}"] for a in ("own", "expert", "none", "placebo")}
    assert got == {"own": "2", "expert": "4", "none": "3", "placebo": "3"}


def test_pooled_contrasts(values):
    assert values["repeat/haiku/pooled/own-expert/diff"] == "+0.022"
    assert values["repeat/haiku/pooled/own-none/diff"] == "+0.147"
    # data/lab/textcraft-loop-v1/README.md: +12.7 points (95% interval +8.9 to +16.4)
    assert values["repeat/qwen/experience_memory-placebo/diff"] == "+0.127"
    assert values["repeat/qwen/experience_memory-placebo/ci"] == "[+0.089, +0.164]"


def test_shortened_own_examples_and_heating(values):
    assert (values["repeat/selfbank/cut"], values["repeat/selfbank/shown"]) == ("540", "600")
    assert (values["repeat/selfbank/heat/net"], values["repeat/selfbank/all/net"]) == ("27", "53")
