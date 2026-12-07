"""CPU tests of the frozen valid_seen blocks (rung 0 of #172) and the --none-only cell mode (no GPU, no ALFWorld)."""
import collections
import hashlib
import importlib.util
import json
import pathlib

import pytest

TOOLS = pathlib.Path(__file__).resolve().parents[1] / "tools" / "alfworld_ladder"
POOLS = TOOLS / "contrib" / "pools.json"
# The block list frozen in pools.json; a change to it (or to the dealing rule) must be a new pool, never an edit.
VALID_SEEN_BLOCKS_SHA256 = "c5fc9558f81ef9758a592ee0d7823bea3238a05ab904c6067b5d39912cef865e"
VALID_SEEN_GAMES_SHA256 = "29aecd64cc297ca0b0d14454d39d0a5ec122c6a2a0968bd129fc1a982697fb37"


def load(name, file):
    spec = importlib.util.spec_from_file_location(name, TOOLS / file)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


@pytest.fixture()
def bd():
    return load("ladder_build_data", "build_data.py")


@pytest.fixture()
def pc(tmp_path, monkeypatch):
    monkeypatch.setenv("AAMR_CONTRIB_ROOT", str(tmp_path))
    monkeypatch.delenv("LADDER_MODEL", raising=False)
    monkeypatch.delenv("LADDER_FORMAT_REMINDER", raising=False)
    return load("placebo_check_vs", "placebo_check.py")


def pool():
    return json.loads(POOLS.read_text(encoding="utf-8"))["valid_seen"]


def fake_units(counts=None):
    """140 fake valid_seen ids with the real per-type counts."""
    counts = counts or {"pick_and_place_simple": 35, "pick_clean_then_place_in_recep": 27,
                        "pick_cool_then_place_in_recep": 25, "pick_two_obj_and_place": 24,
                        "pick_heat_then_place_in_recep": 16, "look_at_obj_in_light": 13}
    return [f"valid_seen/{ty}-Obj{i}-None-Recep-{i}/trial_T{i:04d}" for ty, n in counts.items() for i in range(n)]


# The builder

def test_blocks_are_seven_by_twenty_type_stratified_and_order_free(bd):
    units = fake_units()
    blocks = bd.valid_seen_blocks(units)
    assert list(blocks) == [f"B{i:02d}" for i in range(7)]
    assert all(len(b) == 20 for b in blocks.values())
    games = [g for b in blocks.values() for g in b]
    assert sorted(games) == sorted(units)
    for ty in bd.TYPES:  # every block has floor or ceil of 1/7 of each type
        per_block = [sum(bd.ttype_of(g) == ty for g in b) for b in blocks.values()]
        assert max(per_block) - min(per_block) <= 1
    assert bd.valid_seen_blocks(list(reversed(units))) == blocks  # input order does not matter
    assert bd.valid_seen_blocks(units, seed=1) != blocks  # the seed does


@pytest.mark.parametrize("bad", ["count", "duplicate", "valid_unseen", "train"])
def test_blocks_refuse_anything_but_140_distinct_valid_seen_games(bd, bad):
    units = fake_units()
    if bad == "count":
        units = units[:-1]
    elif bad == "duplicate":
        units = units[:-1] + units[:1]
    elif bad == "valid_unseen":
        units[0] = units[0].replace("valid_seen/", "valid_unseen/")
    else:
        units[0] = units[0].replace("valid_seen/", "train/")
    with pytest.raises(ValueError):
        bd.valid_seen_blocks(units)


def test_the_frozen_pool_is_what_the_builder_deals_and_its_digests_hold(bd):
    p = pool()
    games = [g for b in p["blocks"].values() for g in b]
    assert len(games) == len(set(games)) == 140 and all(g.startswith("valid_seen/") for g in games)
    assert not any("valid_unseen" in g for g in games)
    assert bd.valid_seen_pool(games, p["seed"]) == p  # regenerated from its own game set: same blocks and digests
    assert p["blocks_sha256"] == VALID_SEEN_BLOCKS_SHA256 == bd.canonical_sha256(p["blocks"])
    assert p["games_sha256"] == VALID_SEEN_GAMES_SHA256 == hashlib.sha256(json.dumps(sorted(games)).encode()).hexdigest()
    assert collections.Counter(bd.ttype_of(g) for g in games)["look_at_obj_in_light"] == 13


def test_write_valid_seen_pools_reads_only_valid_seen_and_keeps_other_pools(bd, tmp_path):
    root = tmp_path / "json_2.1.1"
    for g in fake_units() + ["valid_unseen/look_at_obj_in_light-X-None-Y-1/trial_T9", "train/pick_and_place_simple-A-None-B-1/trial_T8"]:
        f = root.joinpath(*g.split("/"), "game.tw-pddl")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(f"game {g}\n".encode())
    pools_path = tmp_path / "contrib" / "pools.json"
    pools_path.parent.mkdir()
    pools_path.write_bytes(POOLS.read_bytes())
    before = json.loads(POOLS.read_text(encoding="utf-8"))
    out = bd.write_valid_seen_pools(str(root), str(pools_path))
    after = json.loads(pools_path.read_text(encoding="utf-8"))
    assert {k: v for k, v in after.items() if k != "valid_seen"} == {k: v for k, v in before.items() if k != "valid_seen"}
    vs = after["valid_seen"]
    games = {g for b in vs["blocks"].values() for g in b}
    assert out["games"] == 140 and games == set(fake_units())
    manifest = json.loads((tmp_path / "contrib" / bd.VALID_SEEN_MANIFEST).read_text(encoding="utf-8"))
    assert set(manifest["games"]) == games
    assert manifest["games_canonical_sha256"] == bd.canonical_sha256(manifest["games"])
    g = sorted(games)[0]
    assert manifest["games"][g] == hashlib.sha256(f"game {g}\n".encode()).hexdigest()


# The supplementary manifest and the cell tool

def test_the_reference_profile_pins_every_valid_seen_pool_game(pc):
    games = pc.load_manifest(pc.REFERENCE_PROFILE)
    assert {g for b in pool()["blocks"].values() for g in b} <= set(games)
    assert not any("valid_unseen" in g for g in games)
    assert games[pc.ARCHIVE_CHECK_GAME] == pc.ARCHIVE_CHECK_SHA256  # the main manifest is still there


def test_a_tampered_supplementary_manifest_is_refused(pc, tmp_path, monkeypatch):
    fake = tmp_path / "vs.json"
    fake.write_text(json.dumps({"games": {"valid_seen/x/trial_T0": "0" * 64}}))
    sup = dict(pc.ARCHIVE_PROFILES["reference"]["supplements"][0], manifest=str(fake))
    monkeypatch.setitem(pc.ARCHIVE_PROFILES["reference"], "supplements", [sup])
    with pytest.raises(pc.CellError, match="not the pinned"):
        pc.load_manifest("reference")


def test_default_prepare_is_unchanged(pc, tmp_path):
    pc.main(["prepare", "--block", "B00"])
    card = json.loads((tmp_path / "placebo-v4-B00-r1-mt8-fr0" / "card.json").read_text())
    assert card["arms"] == pc.ARMS == ["none", "placebo", "retrieved_task"]


def test_none_only_and_with_mismatched_exclude_each_other(pc, tmp_path):
    with pytest.raises(SystemExit) as exit_:
        pc.main(["prepare", "--pool", "valid_seen", "--block", "B00", "--none-only", "--with-mismatched"])
    assert "exclude" in str(exit_.value.code)
    assert not list(tmp_path.iterdir())


def test_a_pool_game_outside_its_split_is_refused(pc, tmp_path, monkeypatch):
    pools = json.loads(POOLS.read_text(encoding="utf-8"))
    pools["valid_seen"]["blocks"]["B00"][0] = "valid_unseen/look_at_obj_in_light-X-None-Y-1/trial_T9"
    pools["v4"]["blocks"]["B00"][0] = pools["valid_seen"]["blocks"]["B01"][0]  # a train pool may not take valid_seen
    fake = tmp_path / "pools.json"
    fake.write_text(json.dumps(pools))
    monkeypatch.setattr(pc, "POOLS", str(fake))
    for pool_name in ("valid_seen", "v4"):
        with pytest.raises(SystemExit) as exit_:
            pc.main(["prepare", "--pool", pool_name, "--block", "B00", "--none-only"])
        assert "refusing: a block game is outside" in str(exit_.value.code)


def test_a_none_only_valid_seen_cell_runs_finishes_and_summarises(pc, tmp_path, monkeypatch):
    block = pool()["blocks"]["B02"]
    data_root = tmp_path / "alfworld_data" / "json_2.1.1"
    digests = {}
    for g in block:
        f = data_root.joinpath(*g.split("/"), "game.tw-pddl")
        f.parent.mkdir(parents=True, exist_ok=True)
        f.write_bytes(f"json_2.1.2 game {g}\n".encode())
        digests[g] = pc.sha_file(str(f))
    fake = tmp_path / "vs-manifest.json"
    fake.write_text(json.dumps({"games": digests}))
    monkeypatch.setitem(pc.ARCHIVE_PROFILES["reference"], "supplements",
                        [{"manifest": str(fake), "games_canonical_sha256": pc.canonical_sha256(digests)}])

    pc.main(["prepare", "--pool", "valid_seen", "--block", "B02", "--replicate", "3", "--none-only"])
    cid = "placebo-valid_seen-B02-r3-mt8-fr0-none"
    d = tmp_path / cid
    card = json.loads((d / "card.json").read_text())
    batch = [json.loads(l) for l in (d / "batch.jsonl").read_text().splitlines()]
    assert card["arms"] == ["none"] and card["games"] == block and card["pool"] == "valid_seen"
    assert len(batch) == 20 and {b["arm"] for b in batch} == {"none"} and {b["seed"] for b in batch} == {3}
    assert card["archive"]["games_canonical_sha256"] == pc.ARCHIVE_PROFILES["reference"]["games_canonical_sha256"]

    settings = {"model": pc.V3V4_MODEL, "min_tokens": 8, "format_reminder": False, "temperature": 0.7,
                "max_tokens": 2048, "max_steps": 50}
    recs = [{"unit": f"{cid}~{g}", "arm": "none", "seed": 3, "solved": i % 2 == 0, "memory_sources": [],
             "metrics": {"steps": 10, "empty_retries": 0, "invalid_no_action_tag": 0, "memory_tokens": 0, **settings}}
            for i, g in enumerate(block)]

    class Done:
        returncode = 0

    def fake_run(cmd, env=None, **kw):
        with open(cmd[cmd.index("--out") + 1], "a", encoding="utf-8") as f:
            f.writelines(json.dumps(r) + "\n" for r in recs)
        return Done()

    monkeypatch.setattr(pc.subprocess, "run", fake_run)
    with pytest.raises(SystemExit) as exit_:
        pc.main(["run", str(d), "--data-root", str(data_root)])
    assert exit_.value.code == 0
    monkeypatch.setattr(pc, "machine_facts", lambda url: {})
    pc.main(["finish", str(d)])
    card = json.loads((d / "card.json").read_text())
    assert card["status"] == "complete" and card["invalid_reasons"] == []
    assert card["archive"]["receipts"][0]["games_checked"] == 20
    s = pc.summarise(recs, card)
    assert s["games_with_all_arms"] == 20 and s["none"]["solved"] == 10
    assert not any("-" in k for k in s if k not in ("games_with_all_arms", "games_declared"))  # no paired comparison
