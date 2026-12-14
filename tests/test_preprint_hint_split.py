"""The exploratory split of the two Qwen repeats of RULE-V2 (paper/preprint-1/scripts/hint_split.py)."""
import importlib.util
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("hint_split", ROOT / "paper/preprint-1/scripts/hint_split.py")
hint_split = importlib.util.module_from_spec(spec)
spec.loader.exec_module(hint_split)

FOLDERS = {"4B": "rulev2-qwen3-4b-krapcys1-maker-b1-15", "9B": "rulev2-qwen35-9b-kangtegong-b1-15"}


def wins(data, games, arm):
    return sum(hint_split.won(data[g][arm]) for g in games)


def test_pair():
    assert hint_split.pair("rv2~train/pick_heat_then_place_in_recep-Mug-None-CoffeeMachine-14/trial_T1") == (
        "Mug", "CoffeeMachine")


def test_split_counts():
    expected = {  # (padded card, walkthroughs), games solved within 20 steps
        "4B": {"place/yes": (62, 104), "place/no": (33, 38), "pair/yes": (70, 109), "pair/no": (25, 33)},
        "9B": {"place/yes": (110, 147), "place/no": (48, 52), "pair/yes": (112, 151), "pair/no": (46, 48)}}
    for model, folder in FOLDERS.items():
        data = hint_split.load(folder)
        split = hint_split.groups(sorted(data))
        assert {k: len(v) for k, v in split.items()} == {"place/yes": 198, "place/no": 102, "pair/yes": 233, "pair/no": 67}
        got = {k: (wins(data, v, "type_rule"), wins(data, v, "retrieved_task")) for k, v in split.items()}
        assert got == expected[model]


def test_the_table_lists_the_walkthroughs_that_were_shown():
    _, shown = hint_split.hints()
    for folder in FOLDERS.values():
        data = hint_split.load(folder)
        assert len(data) == 300
        assert all(r["retrieved_task"]["memory_sources"] == shown[g] for g, r in data.items())
