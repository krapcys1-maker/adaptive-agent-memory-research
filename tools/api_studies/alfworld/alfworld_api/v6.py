"""The V6 instrument code (``instr/src``, copied byte for byte from ``<lab>/work/anthropic-pilot/instr``, which holds
the V6/M5 arms; the vLLM scripts ``run_episode.sh`` / ``vllm_serve.sh`` are deliberately NOT copied), imported on
Windows with its one model-server dependency replaced: ``agent.count_tokens`` (vLLM ``/tokenize``) -> the local Qwen3
tokenizer (``tokenizer.count_tokens``, same counts, see ``token_check``). ``agent.chat`` (vLLM chat) is replaced by a
function that refuses to run: this instrument calls the model only through ``anthropic_client``.

The V6 module keeps per-call state in module globals (``BLOCK_INFO``, ``MISMATCH_INFO``, ``_ITEM_TOKENS``); every
block choice therefore runs under :data:`LOCK` (block choice is fast; the episodes themselves run in parallel).
"""
from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

from . import tokenizer

ROOT = Path(__file__).resolve().parents[1]
INSTR = ROOT / "instr"
SRC = INSTR / "src"
DATA = INSTR / "data"
BANK_FILE = DATA / "bank.jsonl"
LOCK = threading.RLock()

if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

import agent as A  # noqa: E402  (V6 agent, unchanged file)
import agent_m5 as M5  # noqa: E402  (M5 package arm, unchanged file)
import check_pool_m5 as POOL  # noqa: E402

if Path(A.__file__).resolve().parent != SRC.resolve():          # another module named "agent" was imported first
    raise ImportError(f"V6 agent imported from {A.__file__}, expected {SRC}")


def _no_vllm_chat(prompt, seed):
    raise RuntimeError("the V6 vLLM chat is disabled in the ALFWorld API instrument")


A.count_tokens = tokenizer.count_tokens
A.chat = _no_vllm_chat
_INIT = {"done": False}


def init() -> None:
    """Load the V6 bank once (``agent.init``; data root unused on Windows: the games run in WSL)."""
    with LOCK:
        if not _INIT["done"]:
            A.init(os.devnull, str(BANK_FILE), None)
            _INIT["done"] = True
