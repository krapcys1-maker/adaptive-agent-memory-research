"""Prompt text of the ALFWorld API instrument: V6 prompts in HARD mode + the ANT-CEIL-2 action-only suffix.

Built from the V6 module's own strings at import, WITHOUT changing the module (other code, e.g. the package parity
check, still sees the V6 normal wording):

1. HARD (as DS-HARD-1 / ANT-CEIL-2, ``ant_agent.apply_hard``): in both step templates the admissible-action line
   ``Your admissible actions of the current situation are: [...]`` is replaced by :data:`GRAMMAR` (no action list);
   in the action instruction, memory wrapper and format reminder "an admissible action" -> "a valid command" and
   "admissible action" -> "valid command".
2. Action-only suffix (ANT-CEIL-2, ``ceiling-action-only/action_only.py``): the trailing HARD action instruction +
   format reminder (which asks for step-by-step reasoning in <think> tags) is replaced by :data:`ACTION_ONLY`, the
   SAME edit in every arm. The memory arms keep the wrapper's header and block before it.

So the prompt of a step is ``base (HARD template) + suffix`` with suffix = ``ACTION_ONLY`` (no block) or
``MEMORY_HEADER.format(retrieved_exp=block) + ACTION_ONLY``. :func:`api_suffix` builds it as the exact replacement of
the HARD suffix tail and fails if the tail is not there exactly once.
"""
from __future__ import annotations

from .v6 import A

ADMISSIBLE_LINE = "Your admissible actions of the current situation are: [{admissible_actions}]."
GRAMMAR = ("Valid commands have these forms: go to [receptacle]; open [receptacle]; close [receptacle]; "
           "take [object] from [receptacle]; move [object] to [receptacle]; use [object]; "
           "heat [object] with [receptacle]; cool [object] with [receptacle]; clean [object] with [receptacle]; "
           "slice [object] with [object]; examine [something]; inventory; look. "
           "Use the exact object and receptacle names with their numbers, e.g. 'take apple 1 from countertop 2'.")
ACTION_ONLY = ("\nChoose one valid action for this step. Reply with exactly that action between "
               "<action> and </action> tags.\n")
SUFFIX_ID = "ant-ceil-2-action-only"
MODE = "hard"


def hard_text(s: str) -> str:
    return s.replace("an admissible action", "a valid command").replace("admissible action", "valid command")


for _t in (A.TEMPLATE_NO_HIS, A.TEMPLATE):
    if _t.count(ADMISSIBLE_LINE) != 1:
        raise RuntimeError("V6 template without exactly one admissible-action line")
TEMPLATE_NO_HIS = A.TEMPLATE_NO_HIS.replace(ADMISSIBLE_LINE, GRAMMAR)
TEMPLATE = A.TEMPLATE.replace(ADMISSIBLE_LINE, GRAMMAR)
ACTION_INSTR = hard_text(A.ACTION_INSTR)
MEMORY_WRAPPER = hard_text(A.MEMORY_WRAPPER)
FORMAT_REMINDER = hard_text(A.FORMAT_REMINDER)
if not A.MEMORY_WRAPPER.endswith(A.ACTION_INSTR):
    raise RuntimeError("V6 memory wrapper does not end with the action instruction")
MEMORY_HEADER = A.MEMORY_WRAPPER[: -len(A.ACTION_INSTR)]
TAIL = ACTION_INSTR + FORMAT_REMINDER


def hard_suffix(block: str | None) -> str:
    """The HARD suffix of DS-HARD-1 (V6 suffix in HARD wording, format reminder on)."""
    return (ACTION_INSTR if block is None else MEMORY_WRAPPER.format(retrieved_exp=block)) + FORMAT_REMINDER


def api_suffix(block: str | None) -> str:
    """The suffix sent to the API: the HARD suffix with its trailing action instruction + reminder replaced by
    ACTION_ONLY (ValueError when the tail is not where it must be)."""
    s = hard_suffix(block)
    if not s.endswith(TAIL) or s.count(TAIL) != 1:
        raise ValueError("HARD suffix tail (action instruction + reminder) not found exactly once at the end")
    out = s[: -len(TAIL)] + ACTION_ONLY
    want = ACTION_ONLY if block is None else MEMORY_HEADER.format(retrieved_exp=block) + ACTION_ONLY
    if out != want:
        raise ValueError("API suffix differs from header + action-only")
    return out


def base_prompt(step: int, goal: str, hist: list, cur: str, history_length: int) -> str:
    """The HARD step prompt of V6's game loop (step 0 without history, then the last ``history_length`` steps)."""
    if step == 0:
        return TEMPLATE_NO_HIS.format(current_observation=cur, admissible_actions="")
    recent = hist[-history_length:]
    start = len(hist) - len(recent)
    ah = "\n".join(f"[Observation {start + j + 1}: '{o}', Action {start + j + 1}: '{a}']"
                   for j, (o, a) in enumerate(recent))
    return TEMPLATE.format(task_description=goal, step_count=len(hist), history_length=len(recent),
                           action_history=ah, current_step=len(hist) + 1, current_observation=cur,
                           admissible_actions="")
