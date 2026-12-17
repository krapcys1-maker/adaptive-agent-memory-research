"""Token counter of the ALFWorld API instrument: the Qwen3 tokenizer, locally on the CPU (no server, no API call).

The V6 / DS-HARD-1 blocks were token-matched with the vLLM ``/tokenize`` of Qwen3-4B-Instruct-2507 (placebo filler cut
to the retrieved_task block, mismatched_type pair chosen by length). This file is the same tokenizer (byte-level BPE,
``tokenizer.json`` of Qwen/Qwen3-Embedding-0.6B: same vocabulary, merges, normalizer and pre-tokenizer as the Instruct
model; counting with ``add_special_tokens=False`` equals vLLM ``/tokenize`` of the Instruct model, which adds no BOS),
copied from the TextCraft API instrument and pinned by sha256. Equivalence evidence for THIS instrument:
``python -m alfworld_api.token_check`` regenerates every text DS-HARD-1 counted through vLLM (200 V6 games x 4 arms,
HARD wording) and compares each count with ``data/token_cache_ds_hard_1.json`` (must be 0 differences; written to
``instrument/tokenizer_check.json``).
"""
from __future__ import annotations

import functools
import hashlib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TOKENIZER_FILE = ROOT / "instrument" / "qwen3_tokenizer.json"
TOKENIZER_SHA256 = "def76fb086971c7867b829c23a26261e38d9d74e02139253b38aeb9df8b4b50a"
DESCRIPTION = "qwen3 tokenizer.json (local, add_special_tokens=False)"


@functools.lru_cache(maxsize=1)
def _tokenizer():
    data = TOKENIZER_FILE.read_bytes()
    if hashlib.sha256(data).hexdigest() != TOKENIZER_SHA256:
        raise RuntimeError(f"{TOKENIZER_FILE} differs from the pinned sha256 {TOKENIZER_SHA256[:12]}")
    from tokenizers import Tokenizer
    return Tokenizer.from_str(data.decode("utf-8"))


@functools.lru_cache(maxsize=200_000)
def count_tokens(text: str) -> int:
    """Qwen3 token count of ``text`` (no special tokens), deterministic and thread-safe (pure function)."""
    return len(_tokenizer().encode(text, add_special_tokens=False).ids)
