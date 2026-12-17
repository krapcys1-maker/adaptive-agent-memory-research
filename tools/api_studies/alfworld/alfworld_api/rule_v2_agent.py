"""Runner of ALFWORLD-API-HAIKU-RULE-V2: ``rule_agent`` unchanged, under the program id / experiment of V2.

RULE-V1 stopped in the lab before any measurement (decision hold_unresolved, 0 units, 0 USD): the lab's reviewers
blocked the lab's comparison family of four treatments (type_rule_bare - placebo mixes the rule with the absence of
the filler; equivalence power 0.63 at n = 300 without a retry). V2 measures the same six arms with the same code,
rules and suffixes; only the program id, experiment (so the lab's unit ids) and the stage label differ. The functions
of ``rule_agent`` run as code objects rebound to a namespace with V2's constants (as ``rule_agent`` runs A's
episode), so ``rule_agent.py`` - pinned by V1's envelope - stays byte-identical.

    python -X utf8 -m alfworld_api.rule_v2_agent --model claude-haiku-5-5 --batch jobs.jsonl --out out.jsonl \
        --t-star 20 --pilot-result pilot/pilot_result-v2-be655487766a.json \
        --self-build selfbank/build-47fc9b14ec39/build_result.json --type-rules rule/type_rules.json [--parallel 8]
"""
from __future__ import annotations

import types

from . import rule_agent

PROGRAM = "ALFWORLD-API-HAIKU-RULE-V2"
EXPERIMENT = "alfworld-api-haiku-rule-v2"
STAGE = "rule-v2"
T_STAR = rule_agent.T_STAR
MODEL = rule_agent.MODEL
EXIT_CONFIG = rule_agent.EXIT_CONFIG
_NS = dict(vars(rule_agent))
_NS.update(PROGRAM=PROGRAM, EXPERIMENT=EXPERIMENT, STAGE=STAGE, __doc__=__doc__)


def _rebind(f):
    g = types.FunctionType(f.__code__, _NS, f.__name__, f.__defaults__, f.__closure__)
    _NS[f.__name__] = g
    return g


make_context = _rebind(rule_agent.make_context)
finish = _rebind(rule_agent.finish)
main = _rebind(rule_agent.main)
episode = rule_agent.episode

if __name__ == "__main__":
    raise SystemExit(main())
