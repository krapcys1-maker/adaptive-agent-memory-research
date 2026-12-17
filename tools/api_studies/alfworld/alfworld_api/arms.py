"""The five arms of ALFWORLD-API-HAIKU-HARD: the block of one episode, chosen once and shown at every step.

- ``none``              no block (suffix = action-only line).
- ``placebo``           V6 code (``agent.choose_memory``): neutral filler (``instr/instrument/placebo.txt``) in the same
                        two-item layout, token-matched (Qwen3) to the retrieved_task block of the same (game, seed).
- ``retrieved_task``    V6 code: the 2 bank walkthroughs whose goal is most similar (content-word Jaccard; V5B/V6 rule).
- ``experience_memory`` the PACKAGE (experience_memory 0.1.0, certified commit 7ec35fa4, vendored with its lock) through
                        its API: ``ExperienceMemory.for_task`` over the same V6 bank. Parity certificate per episode: the
                        package's own ``prompt_suffix`` must equal, byte for byte, the V6 retrieved_task suffix of the same
                        (game, seed) in V6's normal wording (as the M5 acceptance test), and its sources must equal the V6
                        picks; otherwise the episode is an error (never a result). The block it returns is then sent in
                        this instrument's HARD/action-only wrapper, like every other arm.
- ``mismatched_type``   V6 code: 2 real walkthroughs of OTHER task types, least goal-similar, length-matched (Qwen3) to the
                        retrieved_task block, excluding the retrieved_task picks (V5B / DS-HARD-1 rule).

Block metrics (Qwen3 tokens, the wrapper SENT to the API): ``memory_tokens`` = tokens of the memory suffix
(header + block + action-only line; 0 for none), ``matched_block_tokens`` = the same for the retrieved_task block of the
(game, seed), ``block_length_diff`` = memory / matched - 1, ``content_tokens`` = tokens of the non-filler content
(0 for placebo). ``ref_suffix`` = the suffix of the reference arm (experience_memory -> retrieved_task; every other arm
-> itself) for the per-step prompt parity check.
"""
from __future__ import annotations

from . import prompts
from . import tokenizer as tok
from .v6 import LOCK, A, M5, POOL, init

ARMS = ("none", "placebo", "retrieved_task", "experience_memory", "mismatched_type")
PILOT_ARMS = ("none", "placebo")
NO_MEMORY_ARMS = ("none",)
PACKAGE_ARM = "experience_memory"
REFERENCE_ARM = {"experience_memory": "retrieved_task"}
_PKG = {"held": None}


class ParityError(RuntimeError):
    """The package block differs from the V6 retrieved_task block: the episode is an error, never a result."""


def init_package(held_tasks) -> None:
    """Vendored package (lock checked, imported from instr/vendor) + its memory over the V6 bank. ``held_tasks`` = every
    unit of the experiment (fixed list, not the batch): held-out ids and families as in the M5 acceptance test."""
    held = tuple(sorted(set(held_tasks)))
    with LOCK:
        init()
        if _PKG["held"] == held and M5.MEMORY is not None:
            return
        M5.LOCK = M5.verify_vendor(M5.BASE)
        M5.EM = M5.load_package(M5.BASE, M5.LOCK)
        bank = M5.EM.ExperienceBank((M5.EM.alfworld.from_lab_record(b) for b in A.BANK),
                                    held_out_ids=list(held),
                                    held_out_families=sorted({POOL.family_of(t) for t in held}))
        M5.MEMORY = M5.EM.ExperienceMemory(bank)
        _PKG["held"] = held


def _wrapped_tokens(block: str | None) -> int:
    return 0 if block is None else tok.count_tokens(prompts.api_suffix(block))


def select(task: str, goal: str, arm: str, seed: int) -> dict:
    """{suffix, ref_suffix, block, sources, memory_tokens, metrics{...}, calls, package}."""
    if arm not in ARMS:
        raise ValueError(f"arm {arm} is not in the catalogue {ARMS}")
    with LOCK:
        init()
        A.BLOCK_INFO.clear()
        A.MISMATCH_INFO.clear()
        out = {"calls": 0, "package": None}
        m = {"matched_block_tokens": None, "block_length_diff": None, "content_tokens": None,
             "mismatched_pool": None, "mismatched_length_diff": None, "overlap_with_retrieved": None,
             "sources_parity": None, "package_excluded_items": None}
        if arm == "none":
            block, sources = None, []
        elif arm == PACKAGE_ARM:
            if M5.MEMORY is None:
                raise ParityError("package memory not initialised (init_package)")
            shown = M5.MEMORY.for_task(goal, query_id=task, query_family=POOL.family_of(task), seed=seed)
            pkg_suffix = M5.EM.prompt_suffix(shown.block, format_reminder=True)
            ref_block, ref_sources = A.choose_memory(task, goal, "retrieved_task", seed, A.BANK)
            A.BLOCK_INFO.clear()
            v6_suffix = A.MEMORY_WRAPPER.format(retrieved_exp=ref_block) + A.FORMAT_REMINDER
            m["sources_parity"] = int(list(shown.block.item_ids) == list(ref_sources))
            m["package_excluded_items"] = len(shown.retrieval.excluded_ids)
            if pkg_suffix != v6_suffix or shown.block.text != ref_block or not m["sources_parity"]:
                raise ParityError(f"package block differs from V6 retrieved_task for {task} seed {seed}")
            block, sources = shown.block.text, list(shown.block.item_ids)
            out["calls"] = 2                  # for_task + prompt_suffix
            out["package"] = M5.package_execution(2)
            m["matched_block_tokens"] = _wrapped_tokens(ref_block)
            m["content_tokens"] = tok.count_tokens(block)
        else:
            block, sources = A.choose_memory(task, goal, arm, seed, A.BANK)
            info, mis = dict(A.BLOCK_INFO), dict(A.MISMATCH_INFO)
            target = info.get("target_block")
            if target is None:
                raise RuntimeError(f"V6 choose_memory gave no target block for {arm}")
            m["matched_block_tokens"] = _wrapped_tokens(target)
            if arm == "placebo":
                m["content_tokens"] = 0
            else:
                m["content_tokens"] = tok.count_tokens(block)
            if arm == "mismatched_type":
                m.update({"mismatched_pool": mis.get("mismatched_pool"),
                          "mismatched_length_diff": mis.get("mismatched_length_diff"),
                          "overlap_with_retrieved": mis.get("overlap_with_retrieved")})
        A.BLOCK_INFO.clear()
        A.MISMATCH_INFO.clear()
    suffix = prompts.api_suffix(block)
    mem = _wrapped_tokens(block)
    if m["matched_block_tokens"]:
        m["block_length_diff"] = round(mem / m["matched_block_tokens"] - 1, 4)
    ref_suffix = prompts.api_suffix(ref_block) if arm == PACKAGE_ARM else suffix
    out.update(suffix=suffix, ref_suffix=ref_suffix, block=block, sources=list(sources), memory_tokens=mem,
               metrics=m, reference_arm=REFERENCE_ARM.get(arm, arm))
    return out
