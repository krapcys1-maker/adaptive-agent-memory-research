"""Descriptive bounds on two-way selection. Uses observed outcomes, never a predictor."""
import json
from collections import Counter, defaultdict

if __package__:
    from . import audit_budget_controls as audit
else:
    import audit_budget_controls as audit


def bound(pairs, key):
    """Best same choice within each group. Favour the bare rule on ties."""
    counts = defaultdict(Counter)
    for game, (expert, bare) in pairs.items():
        counts[key(game)][expert - bare] += 1
    won = sum(b for _, b in pairs.values())
    gain = sum(max(0, v[1] - v[-1]) for v in counts.values())
    return dict(groups=len(counts), mixed=sum(bool(v[1] and v[-1]) for v in counts.values()),
                wins=won + gain, missed=sum(min(v[1], v[-1]) for v in counts.values()))


def report():
    path = audit.ROOT / "tools/alfworld_ladder/v6/data/unit_goals.json"
    goals = json.loads(path.read_text(encoding="utf-8"))
    results = {}
    for run in (audit.D, audit.Q):
        panel, _, _ = audit.parse(run, audit.records(run), 300)
        example = {game: [x[audit.R], x[audit.U]] for game, x in panel.items()
                   if goals[game] == "put a hot cup in cabinet"}
        for k in (20, 50):
            pairs = {g: (audit.solved(x, audit.R, k), audit.solved(x, audit.U, k))
                     for g, x in panel.items()}
            freq = Counter(pairs.values())
            results[f"{run}/{k}"] = {
                "expert_only": freq[1, 0], "bare_only": freq[0, 1],
                "both": freq[1, 1], "neither": freq[0, 0],
                "constant": bound(pairs, lambda g: "all"),
                "type": bound(pairs, lambda g: g.split("/")[-2].split("-")[0]),
                "goal": bound(pairs, goals.__getitem__),
                "per_game": bound(pairs, lambda g: g),
                "cup_first_wins_expert_bare": example,
            }
    return results


if __name__ == "__main__":
    print(json.dumps(report(), indent=2, sort_keys=True))
