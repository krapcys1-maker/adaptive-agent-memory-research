"""Plan the second trial using procedure descriptions from the archived donor successes."""

from collections import Counter
import json
from pathlib import Path
import re
import sys

from design import idf_for, similarity, stable, terms
from instrument import Corpus, DOMAINS, json_bytes, sha

VERBS = {
    "add": "Add the", "archive": "Archive the", "assign": "Assign the", "cancel": "Cancel the",
    "clear": "Clear the", "copy": "Copy the", "create": "Create the", "delete": "Remove the",
    "find": "Find the", "forward": "Forward the", "get": "Look up the", "insert": "Add the",
    "list": "List the", "move": "Move the", "patch": "Update the", "query": "Check the",
    "remove": "Remove the", "replace": "Replace the", "reply": "Reply to the",
    "search": "Find the", "send": "Send the", "set": "Set the", "share": "Share the",
    "trash": "Trash the", "unarchive": "Restore the", "update": "Update the",
    "upload": "Upload the", "watch": "Subscribe to updates for the",
}


def workflow(events):
    result = []
    for event in events:
        parts = re.findall(r"[a-z0-9]+", event["name"].lower())
        verb_index = next((i for i, part in enumerate(parts) if part in VERBS), None)
        if verb_index is None:
            continue
        verb = VERBS[parts[verb_index]]
        object_words = [part for part in parts[verb_index + 1:]
                        if part not in {"v1", "by", "id", "from", "using"}]
        if not object_words:
            continue
        item = f"{verb} {' '.join(object_words)} using the request details."
        if item not in result:
            result.append(item)
    return result[:6]


def render_pair(related, mismatch):
    length = min(len(related), len(mismatch))
    if length < 2:
        return None
    a = "\n".join(f"{i}. {item}" for i, item in enumerate(related[:length], 1))
    b = "\n".join(f"{i}. {item}" for i, item in enumerate(mismatch[:length], 1))
    if a == b:
        return None
    # Match the character extent of the note without adding further instructions.
    width = max(len(a), len(b))
    return a.ljust(width), b.ljust(width)


def allocate(corpus, plan, source_rows):
    result = []
    successes = {
        row["task_id"]: workflow(row["successful_tools"]) for row in source_rows
        if row["task_id"] in plan["donors"] and row["solved"] is True and not row["error"]
    }
    for domain in DOMAINS:
        tasks = [task for task in corpus.tasks.values() if task.domain == domain]
        words = {task.id: terms(task.user_prompt) for task in tasks}
        weights = idf_for(tasks)
        donors = [donor for donor, proc in successes.items() if donor in words and len(proc) >= 2]
        for target in (key for key in plan["test_candidates"] if key in words):
            ranked = sorted(
                ((similarity(words[target], words[donor], weights), donor) for donor in donors),
                key=lambda item: (-item[0], stable(item[1])),
            )
            if not ranked or ranked[0][0] < 0.065:
                continue
            best, related = ranked[0]
            alternatives = []
            for score, donor in ranked[1:]:
                if best - score < 0.025:
                    continue
                pair = render_pair(successes[related], successes[donor])
                if pair:
                    alternatives.append((
                        abs(len(successes[related]) - len(successes[donor])),
                        abs(len(pair[0].rstrip()) - len(pair[1].rstrip())), score, stable(donor),
                        donor, pair,
                    ))
            if alternatives:
                _, _, score, _, mismatch, (a, b) = min(alternatives)
                result.append({"task_id": target, "related_donor": related, "unrelated_donor": mismatch,
                               "related_score": best, "unrelated_score": score, "retrieved": a, "mismatched": b})
    return sorted(result, key=lambda row: stable(row["task_id"]))


def main():
    source, plan_path, output = map(Path, sys.argv[1:])
    corpus = Corpus(source)
    raw = plan_path.read_bytes()
    plan = json.loads(raw)
    if plan["input_sha256"] != corpus.hashes:
        raise ValueError("Corpus differs from the original frozen plan")
    donor_file = source / "haiku-donors" / "episodes.jsonl"
    rows = [json.loads(line) for line in donor_file.read_text(encoding="utf-8").splitlines()]
    units = allocate(corpus, plan, rows)
    domains = Counter(corpus.tasks[item["task_id"]].domain for item in units)
    seeds = len({corpus.tasks[item["task_id"]].seed_sha256 for item in units})
    gate = plan["transfer_gate"]
    summary = {
        "advance": len(units) >= gate["eligible_tasks"] and seeds >= gate["distinct_seeds"] and len(domains) >= gate["domains"],
        "count": len(units), "distinct_seeds": seeds, "domains": dict(domains),
        "plan_sha256": sha(raw), "donor_rows_sha256": sha(donor_file.read_bytes()),
        "allocation_version": "procedure-word-overlap-v2",
    }
    with output.open("xb") as file:
        file.write(json_bytes({**summary, "units": units}) + b"\n")
    print(json.dumps(summary))


if __name__ == "__main__":
    main()

