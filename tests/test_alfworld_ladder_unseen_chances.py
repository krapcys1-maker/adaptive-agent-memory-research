"""The corrected simulated chances for valid_unseen (CPU only, no result of these games is read)."""
import random
import statistics
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder" / "rule_v2" / "src"))
# confirm_agent.py registers its episode runner by name for its worker pool; another test file needs its own copy there
_before = sys.modules.get("confirm_relevance_agent")
import unseen_chances as C  # noqa: E402

if _before is not None:
    sys.modules["confirm_relevance_agent"] = _before

GAMES = C.opened_games()
POOLS = {C.U.task_type(t): [1.0, 0.5, 0.0, -0.5] for t in GAMES}          # mean 0.25


def test_the_real_list_of_games():
    assert (len(GAMES), len({C.A.family(t) for t in GAMES}), len({C.U.room(t) for t in GAMES})) == (134, 47, 4)


def test_a_game_that_loses_its_lead_keeps_its_spread():
    def sample(**k):
        rng = random.Random(1)
        return [x for _ in range(60) for x in C.draw(rng, GAMES, POOLS, **k).values()]
    full, none, flat = sample(), sample(keep=0.0), sample(keep=0.0, flat=True)
    assert abs(statistics.mean(full) - 0.25) < 0.03 and abs(statistics.mean(none)) < 0.03
    assert abs(statistics.pstdev(none) - statistics.pstdev(full)) < 0.02 and set(flat) == {0.0}


def test_a_claim_needs_every_rest_without_one_room():
    big = max({C.U.room(t) for t in GAMES}, key=lambda r: sum(C.U.room(t) == r for t in GAMES))
    crit = (2.6, 2.7)
    assert C.claim({t: 0.5 + 0.01 * (i % 2) for i, t in enumerate(GAMES)}, *crit) == 1
    assert C.claim({t: -0.5 - 0.01 * (i % 2) for i, t in enumerate(GAMES)}, *crit) == -1
    assert C.claim({t: 1.0 if C.U.room(t) == big else -0.01 for t in GAMES}, *crit) == 0


def test_the_table_is_printed(capsys):
    assert C.main(2) == 0
    assert len(capsys.readouterr().out.splitlines()) == 12
