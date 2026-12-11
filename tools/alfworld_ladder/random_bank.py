"""Deterministic candidate sampling for the ALFWorld whole-bank random control.

A seeded SHA-256 stream samples candidate k-tuples from the entire bank. The runner
then checks a small character-length shortlist with the model tokenizer and picks
the candidate closest to the retrieved_task token budget. No task-type or relevance
filter is applied to the candidate pool.
"""
from __future__ import annotations

import hashlib
import math
from collections.abc import Sequence

SEED_NAMESPACE = "aamr.random-bank.v1"
DEFAULT_CANDIDATE_COUNT = 400
DEFAULT_TOKEN_CHECKS = 8


def seeded_candidate_indices(
    bank_size: int,
    *,
    task: str,
    seed: int,
    k: int = 2,
    candidate_count: int = DEFAULT_CANDIDATE_COUNT,
) -> tuple[tuple[int, ...], ...]:
    """Return a repeatable, random-ordered sample of distinct k-tuples from the whole bank.

    Candidate sampling uses a SHA-256 counter stream rather than Python's process-randomized
    hash or a version-specific PRNG implementation. Each tuple is sampled without replacement;
    duplicate unordered tuples are discarded. The tuple order remains the sampled presentation
    order, which is also deterministic for a given task and seed.
    """
    if not isinstance(bank_size, int) or isinstance(bank_size, bool) or bank_size < 0:
        raise ValueError("bank_size must be a non-negative integer")
    if not isinstance(k, int) or isinstance(k, bool) or k < 1:
        raise ValueError("k must be a positive integer")
    if bank_size < k:
        raise ValueError(f"the bank has {bank_size} entries; {k} distinct entries are required")
    if not isinstance(candidate_count, int) or isinstance(candidate_count, bool) or candidate_count < 1:
        raise ValueError("candidate_count must be a positive integer")
    if not isinstance(task, str) or not task:
        raise ValueError("task must be a non-empty string")

    wanted = min(candidate_count, math.comb(bank_size, k))
    candidates: list[tuple[int, ...]] = []
    seen: set[tuple[int, ...]] = set()
    draw = 0
    max_draws = max(1000, wanted * 100)

    while len(candidates) < wanted and draw < max_draws:
        selected: list[int] = []
        for slot in range(k):
            material = f"{SEED_NAMESPACE}|{task}|{seed}|{draw}|{slot}".encode("utf-8")
            digest = hashlib.sha256(material).digest()
            available = [index for index in range(bank_size) if index not in selected]
            offset = int.from_bytes(digest[:8], "big") % len(available)
            selected.append(available[offset])

        key = tuple(sorted(selected))
        if key not in seen:
            seen.add(key)
            candidates.append(tuple(selected))
        draw += 1

    if len(candidates) != wanted:
        raise RuntimeError(
            f"could sample only {len(candidates)} of {wanted} distinct bank candidates"
        )
    return tuple(candidates)


def closest_length_positions(
    candidate_lengths: Sequence[int],
    target_length: int,
    *,
    limit: int = DEFAULT_TOKEN_CHECKS,
) -> tuple[int, ...]:
    """Rank candidate blocks by character length; exact token counts are checked by the runner.

    Stable position order breaks ties, preserving the seeded candidate order.
    """
    if not isinstance(target_length, int) or isinstance(target_length, bool) or target_length < 0:
        raise ValueError("target_length must be a non-negative integer")
    if not isinstance(limit, int) or isinstance(limit, bool) or limit < 1:
        raise ValueError("limit must be a positive integer")
    if any(not isinstance(value, int) or isinstance(value, bool) or value < 0 for value in candidate_lengths):
        raise ValueError("candidate lengths must be non-negative integers")
    return tuple(
        sorted(
            range(len(candidate_lengths)),
            key=lambda index: (abs(candidate_lengths[index] - target_length), index),
        )[:limit]
    )
