"""Read a local synthetic AdaMEM-style trajectory; no model or network calls."""
import argparse
import json
from pathlib import Path


class ContractError(ValueError):
    """The input does not match the documented viewer contract."""


def unique_object(pairs):
    obj = {}
    for key, value in pairs:
        if key in obj:
            raise ContractError(f"duplicate JSON key: {ascii(key)}")
        obj[key] = value
    return obj


def reject_constant(value):
    raise ContractError(f"non-JSON constant: {value}")


def quote(value):
    # Escape control characters, including ANSI and bidi controls, in terminal text.
    return json.dumps(value, ensure_ascii=True)


def render_episode(data, index=0):
    if not isinstance(data, list) or not data:
        raise ContractError("expected a non-empty array of episodes")
    if type(index) is not int or not 0 <= index < len(data):
        raise ContractError("episode index out of range")
    episode = data[index]
    if not isinstance(episode, dict) or not isinstance(episode.get("steps"), list):
        raise ContractError("episode must contain a steps array")
    lines = [f"Episode {index} (zero-based)"]
    count = 0
    for pos, step in enumerate(episode["steps"], 1):
        if not isinstance(step, dict) or "curr_action" not in step:
            raise ContractError(f"step {pos}: missing curr_action")
        action = step["curr_action"]
        if action is not None and not isinstance(action, str):
            raise ContractError(f"step {pos}: curr_action must be a string or null")
        entries = step.get("shown_memory")
        if entries is not None and (not isinstance(entries, list) or any(not isinstance(e, str) for e in entries)):
            raise ContractError(f"step {pos}: shown_memory must be an array of strings or null")
        if action is None or action == "None":
            continue  # AdaMEM non-action sentinel; preserve original step numbering.
        if not action.strip():
            raise ContractError(f"step {pos}: empty action")
        count += 1
        lines.append(f"Step {pos}: action = {quote(action)}")
        if entries is None:
            lines.append("  Shown memory: UNRECORDED")
        elif not entries:
            lines.append("  Shown memory: NONE (explicit empty list)")
        else:
            lines.append(f"  Shown memory ({len(entries)} entries):")
            lines.extend(f"    {quote(entry)}" for entry in entries)
    lines.append(f"Decisions: {count}")
    return "\n".join(lines) + "\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("trajectory", type=Path)
    parser.add_argument("--episode", type=int, default=0, help="zero-based episode index")
    args = parser.parse_args(argv)
    try:
        data = json.loads(args.trajectory.read_text(encoding="utf-8"), object_pairs_hook=unique_object, parse_constant=reject_constant)
        output = render_episode(data, args.episode)
    except (OSError, ValueError, RecursionError) as exc:
        parser.exit(2, f"Error: {ascii(str(exc))}\n")
    print(output, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
