"""The instrument's OWN rendering of the memory prompt, written independently of the experience_memory package.

Copied rule by rule from the measured lab instrument (``tools/alfworld_ladder/v6/src/agent.py``: ``render``,
``wrap``, ``placebo_items``, the suffix build in ``episode``), with the ALFWorld room extraction replaced by the
stored first observation. The agent builds every step's prompt with the package API and with this module and
refuses the episode if the two differ (prompt parity at every step, as in W2). Do not import experience_memory here:
a shared bug would hide a mismatch.
"""
from __future__ import annotations

from typing import Callable

OBS_CHARS = 240

ACTION_INSTR = """
Now it's your turn to take an action.
You should first reason step-by-step about the current situation. This reasoning process MUST be enclosed within <think> </think> tags.
Once you've finished your reasoning, you should choose an admissible action for current step and present it within <action> </action> tags.
"""
MEMORY_WRAPPER = """
Here are some task solving trajectories on similar tasks:

Retrieved Experiences:
{retrieved_exp}

Now it's your turn to take an action.
You should first reason step-by-step about the current situation. This reasoning process MUST be enclosed within <think> </think> tags.
Once you've finished your reasoning, you should choose an admissible action for current step and present it within <action> </action> tags.
"""
FORMAT_REMINDER = "\nReminder: end your answer with exactly one admissible action inside <action> </action> tags.\n"


def render(entry: dict) -> str:
    """One walkthrough record (``goal``, ``initial_observation``, ``steps`` [{action, observation}])."""
    def cut(o: str) -> str:
        return " ".join(o.split())[:OBS_CHARS]
    obs = [cut(entry["initial_observation"])] + [cut(s["observation"]) for s in entry["steps"]]
    lines = [f"Task: {entry['goal']}."]
    for i, s in enumerate(entry["steps"]):
        lines.append(f"[Observation {i + 1}: '{obs[i]}', Action {i + 1}: '{s['action']}']")
    lines.append(f"Final observation: '{obs[-1]}'")
    return "\n".join(lines)


def wrap(items: list[str]) -> str:
    return "\n\n".join(f"Retrieved Item {i}:\n{c}" for i, c in enumerate(items))


def placebo_items(n_tokens: int, count_tokens: Callable[[str], int], filler_lines: list[str]) -> list[str]:
    """Neutral filler in two items, the line count closest to ``n_tokens`` (V5B/V6 rule)."""
    lines = [ln for ln in filler_lines if ln.strip() and not ln.startswith("#")]

    def items(n_lines: int) -> list[str]:
        out = [lines[i % len(lines)] for i in range(n_lines)]
        half = (len(out) + 1) // 2
        return ["\n".join(out[:half]), "\n".join(out[half:])]

    prev, prev_n = items(1), count_tokens(wrap(items(1)))
    for n_lines in range(2, 400):
        cur = items(n_lines)
        c = count_tokens(wrap(cur))
        if c >= n_tokens:
            return cur if (c - n_tokens) <= (n_tokens - prev_n) else prev
        prev, prev_n = cur, c
    return prev


def suffix(block_text: str | None, format_reminder: bool = True) -> str:
    s = ACTION_INSTR if not block_text else MEMORY_WRAPPER.format(retrieved_exp=block_text)
    return s + (FORMAT_REMINDER if format_reminder else "")
