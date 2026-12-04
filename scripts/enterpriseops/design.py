"""Output-independent public development, donor and test allocations."""

from collections import defaultdict
import hashlib
from itertools import combinations
import json
import math
from pathlib import Path
import re
import sys

from instrument import Corpus, DATASET, DOMAINS, IMAGE_DIGESTS, UPSTREAM, json_bytes, sha

PLAN_SALT = "AAMR-ENTOPS-MEM-1/2026-12-04"
STOP_WORDS = set("""
 a an and are as at be by can do for from have i in is it me my of on or please
 so that the their them then this to up use want was with you your named called
 following using next new make after first already also instead has per all any
""".split())
ARMS = ("none", "retrieved", "mismatched")


def stable(value):
    return hashlib.sha256(f"{PLAN_SALT}/{value}".encode()).hexdigest()


def by_seed(tasks):
    result = defaultdict(list)
    for task in tasks:
        result[task.seed_sha256].append(task)
    return dict(result)


def seed_subset(groups, desired, count_low, count_high, must_cover=False):
    ranks = []
    for k in range(count_low, count_high + 1):
        for keys in combinations(sorted(groups), k):
            size = sum(len(groups[key]) for key in keys)
            if must_cover and size < desired:
                continue
            ranks.append((abs(size - desired), stable("/".join(keys)), keys))
    if not ranks:
        raise ValueError("No compatible combination of distinct database seeds")
    return min(ranks)[2]


def select_ids(tasks, limit):
    return [task.id for task in sorted(tasks, key=lambda task: stable(task.id))[:limit]]


def assert_disjoint(tasks, *allocations):
    prior = set()
    for allocation in allocations:
        current = {tasks[task_id].seed_sha256 for task_id in allocation}
        if current & prior:
            raise ValueError("An initial database is shared by experiment phases")
        prior.update(current)


def plan(corpus):
    tasks = corpus.tasks
    calendar_groups = by_seed(task for task in tasks.values() if task.domain == "calendar")
    pilot_seeds = set(seed_subset(calendar_groups, 12, 3, 3, must_cover=True))
    pilot = select_ids([task for seed in pilot_seeds for task in calendar_groups[seed]], 12)
    donors = []
    tests = []
    for domain in DOMAINS:
        groups = by_seed(
            task for task in tasks.values()
            if task.domain == domain and task.seed_sha256 not in pilot_seeds
        )
        desired = round(0.33 * sum(len(items) for items in groups.values()))
        donor_seeds = set(seed_subset(groups, desired, 1, len(groups) - 2))
        source = [task for seed in donor_seeds for task in groups[seed]]
        holdout = [task for seed in groups.keys() - donor_seeds for task in groups[seed]]
        donors.extend(select_ids(source, 28))
        tests.extend(select_ids(holdout, 38))
    assert_disjoint(tasks, pilot, donors, tests)
    return {
        "experiment_id": "ENTOPS-MEM-1", "seed": PLAN_SALT,
        "upstream_commit": UPSTREAM, "dataset_commit": DATASET, "tool_mode": "plus_10_tools",
        "image_digests": IMAGE_DIGESTS, "input_sha256": corpus.hashes,
        "pilot": sorted(pilot, key=stable), "donors": sorted(donors, key=stable),
        "test_candidates": sorted(tests, key=stable),
        "model": "claude-haiku-5-5", "effort": "low", "max_turns": 28,
        "reply_tokens": 1024, "tool_result_chars": 12000,
        "caps_usd": {"pilot": 3.0, "donor": 5.0, "full": 17.0},
        "pilot_gate": {"episodes": 12, "min_solved": 2, "max_solved": 10, "max_projected_usd": 20.0},
        "transfer_gate": {"eligible_tasks": 80, "distinct_seeds": 10, "domains": 3, "min_completed_share": 0.95},
        "practical_threshold_pp": 10.0, "format_gap_limit_pp": 3.0,
    }


def terms(text):
    return frozenset(
        word for word in re.findall(r"[a-z]{3,}", text.casefold())
        if word not in STOP_WORDS
    )


def idf_for(tasks):
    documents = [terms(task.user_prompt) for task in tasks]
    all_terms = set().union(*documents)
    return {word: 1 + math.log((1 + len(documents)) / (1 + sum(word in d for d in documents)))
            for word in all_terms}


def similarity(a, b, weights):
    union = a | b
    return sum(weights[word] for word in sorted(a & b)) / sum(
        weights[word] for word in sorted(union)
    ) if union else 0.0


def recipe(successful_tools):
    steps = []
    for event in successful_tools:
        name = event["name"]
        fields = sorted(event["arguments"])
        description = f"{name}({', '.join(fields)})" if fields else f"{name}()"
        if description not in steps:
            steps.append(description)
    return "\n".join(f"{i}. {step}" for i, step in enumerate(steps[:8], 1))


def allocate_match(corpus, frozen, donors):
    tasks = corpus.tasks
    selected_donors = set(frozen["donors"])
    useful = {
        row["task_id"]: row for row in donors
        if row["task_id"] in selected_donors and row.get("solved") is True
        and len(row["successful_tools"]) >= 2 and recipe(row["successful_tools"])
    }
    eligible = []
    for domain in DOMAINS:
        domain_tasks = [task for task in tasks.values() if task.domain == domain]
        weights = idf_for(domain_tasks)
        tokens = {task.id: terms(task.user_prompt) for task in domain_tasks}
        choices = [key for key, row in useful.items() if row["domain"] == domain]
        for target in frozen["test_candidates"]:
            if target not in tokens:
                continue
            target_tools = set(tasks[target].tools)
            scored = []
            for choice in choices:
                kept = [event for event in useful[choice]["successful_tools"] if event["name"] in target_tools]
                note = recipe(kept)
                if len(note.splitlines()) < 2:
                    continue
                scored.append((similarity(tokens[target], tokens[choice], weights), choice, note))
            scored.sort(key=lambda hit: (-hit[0], stable(hit[1])))
            if not scored:
                continue
            related = scored[0]
            alternatives = [
                candidate for candidate in scored[1:]
                if related[0] - candidate[0] >= 0.06 and related[2] != candidate[2]
            ]
            if not alternatives:
                continue
            unrelated = min(alternatives, key=lambda hit: (
                abs(len(hit[2].splitlines()) - len(related[2].splitlines())),
                abs(len(hit[2]) - len(related[2])), hit[0], stable(hit[1]),
            ))
            eligible.append({
                "task_id": target, "related_donor": related[1], "unrelated_donor": unrelated[1],
                "related_score": related[0], "unrelated_score": unrelated[0],
                "retrieved": related[2], "mismatched": unrelated[2],
            })
    return sorted(eligible, key=lambda item: stable(item["task_id"]))


if __name__ == "__main__":
    directory = Path(sys.argv[1])
    output = Path(sys.argv[2])
    data = plan(Corpus(directory))
    with output.open("xb") as target:
        target.write(json_bytes(data) + b"\n")
    print(json.dumps({key: len(data[key]) for key in ("pilot", "donors", "test_candidates")}))
    print(f"plan_sha256={sha(output.read_bytes())}")

