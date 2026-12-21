"""Runner for the confirmation on unused games with meta-llama/Llama-3.1-8B-Instruct: ../CONFIRM_PLAN.md.

It is `confirm_agent.py` (unchanged: same 285 games, arms, repeats, settings, card, error handling and replay) with
the Llama-3.1-8B-Instruct weight pin and token-matched walkthrough table (`confirm_blocks_llama31_8b.csv`).

    python confirm_llama31_agent.py batch --out batch.jsonl
    python confirm_llama31_agent.py card|run|status|replay ...             # as in confirm_agent.py
"""
from __future__ import annotations

import hashlib
import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(os.path.dirname(HERE), "data")
_spec = importlib.util.spec_from_file_location("llama31_confirm_agent", os.path.join(HERE, "confirm_agent.py"))
C = importlib.util.module_from_spec(_spec)
_old, sys.dont_write_bytecode = sys.dont_write_bytecode, True
_spec.loader.exec_module(C)
sys.dont_write_bytecode = _old
V, R, A = C.V, C.R, C.A

MODEL = "meta-llama/Llama-3.1-8B-Instruct"
TABLE = os.path.join(DATA, "confirm_blocks_llama31_8b.csv")
TABLE_SHA256 = "3cef329fdec4af6f901eb3ef7276e73c008c495af20ed4ad6632b2cfdcdd4988"
CONFIRM_SHA256 = "622e1182a43c80215861d99628abfa9714c55a6f8c5911cd28894d1319abd372"
MODELS = {
    MODEL: {
        "revision": "0e9e39f249a16976918f6564b8830bc894c89659",
        "sha256": {
            "model-00001-of-00004.safetensors":
                "2b1879f356aed350030bb40eb45ad362c89d9891096f79a3ab323d3ba5607668",
            "model-00002-of-00004.safetensors":
                "09d433f650646834a83c580877bd60c6d1f88f7755305c12576b5c7058f9af15",
            "model-00003-of-00004.safetensors":
                "fc1cdddd6bfa91128d6e94ee73d0ce62bfcdb7af29e978ddcab30c66ae9ea7fa",
            "model-00004-of-00004.safetensors":
                "92ecfe1a2414458b4821ac8c13cf8cb70aed66b5eea8dc5ad9eeb4ff309d6d7b"},
        "server_args": {"--max-model-len": "16384"}},
}

_CHECK = V.check_instrument


def check_instrument() -> str:
    """The pins of confirm_agent.py, the Llama-3.1-8B table, and the digest of all runners together."""
    if R.sha256(os.path.join(HERE, "confirm_agent.py")) != CONFIRM_SHA256:
        raise ValueError("confirm_agent.py differs from its pinned sha256")
    return hashlib.sha256((_CHECK() + R.sha256(os.path.abspath(__file__))).encode()).hexdigest()[:12]


# confirm_agent.py and relevance_agent.py look these up when they run, in this private copy only
C.MODELS, C.TABLE, C.TABLE_SHA256 = MODELS, TABLE, TABLE_SHA256
V.TABLE, V.TABLE_SHA256 = TABLE, TABLE_SHA256
V.PINS = {**{k: v for k, v in V.PINS.items() if not k.endswith("confirm_blocks.csv")},
          "rule_v2/data/confirm_blocks_llama31_8b.csv": TABLE_SHA256}
V.load_table = lambda path=TABLE: C._LOAD(path)
V.check_instrument = check_instrument


def main(argv=None) -> int:
    return C.main(argv)


if __name__ == "__main__":
    sys.exit(main())
