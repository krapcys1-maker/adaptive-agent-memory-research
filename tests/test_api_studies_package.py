"""tools/api_studies: the files match their manifest and carry no keys or paths of our computers."""
import csv
import hashlib
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "tools" / "api_studies"
OURS = {"MANIFEST.json", "README.md", "play.py", "blocks_sha256.csv", ".gitignore"}
SKIP = {"qwen3_tokenizer.json"}
MANIFEST = json.loads((ROOT / "MANIFEST.json").read_text(encoding="utf-8"))


def _files():
    return {p.relative_to(ROOT).as_posix(): p for p in ROOT.rglob("*")
            if p.is_file() and "__pycache__" not in p.parts and p.name not in SKIP}


def test_every_file_is_listed_with_its_digest():
    files = _files()
    assert set(files) - OURS == set(MANIFEST["files"])
    for name, row in MANIFEST["files"].items():
        assert hashlib.sha256(files[name].read_bytes()).hexdigest() == row["sha256"], name
        assert (row["sha256"] == row["original_sha256"]) == (row["changed"] == "no"), name


def test_no_keys_and_no_local_paths():
    bad = re.compile(r"sk-(?:ant-|proj-|or-)?[A-Za-z0-9_-]{20,}|hf_[A-Za-z0-9]{20,}"
                     r"|[A-Za-z]:[\\/]+(?:AAMR|kordynator|Users)|/home/[a-z]|/mnt/[a-z]/(?!x/y)")
    for name, path in _files().items():
        assert not bad.search(path.read_text(encoding="utf-8")), name


def test_digests_cover_every_game_and_condition():
    with open(ROOT / "blocks_sha256.csv", encoding="utf-8", newline="") as f:
        rows = list(csv.DictReader(f))
    count = {}
    for r in rows:
        count[r["study"]] = count.get(r["study"], 0) + 1
    assert count == {"HARD-V1": 1500, "REP-T20-V1B": 1500, "SELFBANK-V1": 1200, "RULE-V2": 1800}
    assert len({(r["study"], r["task"], r["arm"]) for r in rows}) == len(rows)
