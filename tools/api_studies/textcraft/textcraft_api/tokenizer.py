"""Token counter of the TextCraft API instrument: the Qwen3 tokenizer, locally on the CPU (no server, no API call).

Why this tokenizer (and not the Messages ``count_tokens`` endpoint): the placebo of TEXTCRAFT-M5-EM7 was token-matched
to the experience_memory block with the Qwen3 tokenizer, and the arm contracts / rule X / ``metrics.memory_tokens``
are in Qwen tokens. Counting with the same tokenizer reproduces EM7's blocks byte for byte, so the ONLY change against
EM7 is the model that reads them (comparability of the contrast). The Claude tokenizer is not used for matching; the
length of each block in Claude tokens is observable post hoc from ``metrics.api_step0_input_tokens`` (the first
prompt of an episode = same base prompt in every arm + the arm's block).

File: ``instrument/qwen3_tokenizer.json`` = ``tokenizer.json`` of Qwen/Qwen3-Embedding-0.6B (same byte-level BPE,
vocabulary, merges, normalizer and pre-tokenizer as Qwen3-4B-Instruct-2507; its post-processor appends
``<|endoftext|>``, so counting uses ``add_special_tokens=False``, which equals vLLM ``/tokenize`` of the Instruct model:
no BOS is added there). Pinned by sha256 below. Equivalence evidence: ``python -m textcraft_api.tokenizer --check``
recomputes the whole EM7 length check (305 units x 4 arms, rule X) and compares it with
``instrument/length_check.json`` and with ``metrics.memory_tokens`` of the EM7 records (written to
``instrument/tokenizer_check_api.json``).
"""
from __future__ import annotations

import argparse
import functools
import hashlib
import json
import sys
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
    """Qwen3 token count of ``text`` (no special tokens), deterministic."""
    return len(_tokenizer().encode(text, add_special_tokens=False).ids)


def check(data_dir: str | Path, recipes: str | Path, em7_records: str | Path | None = None) -> dict:
    """Recompute the EM7 length check with this tokenizer and compare it cell by cell (and, if given, with
    ``metrics.memory_tokens`` of EM7's records)."""
    from textcraft_m5 import agent
    from textcraft_m5.arms import LENGTH_CHECK_SEEDS
    ctx = agent.load_context(data_dir, recipes, count_tokens)
    test = [ctx.tasks[u] for u in sorted(ctx.test_units)]
    rep = ctx.inst.length_check(test, LENGTH_CHECK_SEEDS, pilot=[], oracle=ctx.oracle)
    old = json.loads((ROOT / "instrument" / "length_check.json").read_text(encoding="utf-8"))
    a = {u["unit"]: u for u in old["units"]}
    b = {u["unit"]: u for u in rep["units"]}
    diff = sorted(k for k in set(a) | set(b) if a.get(k) != b.get(k))
    out = {"tokenizer": {"file": "instrument/qwen3_tokenizer.json", "sha256": TOKENIZER_SHA256,
                         "count": DESCRIPTION},
           "em7_length_check_sha256": hashlib.sha256((ROOT / "instrument" / "length_check.json").read_bytes()).hexdigest(),
           "units": len(b), "units_differing": len(diff), "differing_examples": diff[:5],
           "excluded_units_equal": old["excluded_units"] == rep["excluded_units"],
           "summary_equal": old["summary"] == rep["summary"], "flags_equal": old["flags"] == rep["flags"]}
    if em7_records:
        cells = mism = 0
        for line in Path(em7_records).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            r = json.loads(line)
            unit = agent.lab_task(r.get("unit"))
            arm = r.get("arm")
            want = (b.get(unit) or {}).get("seeds", {}).get(str(r.get("seed")), {}).get(arm, {})
            if arm == "none" or "memory_tokens" not in want:
                continue
            cells += 1
            mism += int(want["memory_tokens"] != (r.get("metrics") or {}).get("memory_tokens"))
        out["em7_records"] = {"file": str(em7_records),
                              "sha256": hashlib.sha256(Path(em7_records).read_bytes()).hexdigest(),
                              "memory_cells": cells, "memory_tokens_mismatches": mism}
    out["equal"] = (not diff and out["excluded_units_equal"] and out["summary_equal"] and out["flags_equal"]
                    and out.get("em7_records", {}).get("memory_tokens_mismatches", 0) == 0)
    return out


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="equivalence check of the local Qwen3 tokenizer against EM7")
    ap.add_argument("--check", action="store_true", required=True)
    ap.add_argument("--data-dir", default=str(ROOT / "data"))
    ap.add_argument("--recipes", required=True)
    ap.add_argument("--em7-records", help="raw.jsonl of TEXTCRAFT-M5-EM7 (read only)")
    ap.add_argument("--out", default=str(ROOT / "instrument" / "tokenizer_check_api.json"))
    a = ap.parse_args(argv)
    rep = check(a.data_dir, a.recipes, a.em7_records)
    Path(a.out).write_text(json.dumps(rep, indent=1) + "\n", encoding="utf-8", newline="\n")
    print(json.dumps(rep))
    return 0 if rep["equal"] else 1


if __name__ == "__main__":
    sys.exit(main())
