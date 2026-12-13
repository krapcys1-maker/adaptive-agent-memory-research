"""The stale-notes study: copied files unchanged, claims equal to their sources, README numbers equal to the files."""
import importlib.util
import json
import re
import shutil
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
STUDY = ROOT / "data" / "lab" / "stale-notes-v1"
_spec = importlib.util.spec_from_file_location("stale_notes_verify", ROOT / "scripts" / "stale_notes" / "verify.py")
verify = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(verify)


def test_published_files_pass():
    assert verify.main([]) == 0


@pytest.mark.parametrize("field, value", [("estimate_pp", 12.5), ("ci95_pp", [-20.4, 4.6]), ("label", "support")])
def test_a_changed_claim_is_found(tmp_path, field, value):
    study = tmp_path / "study"
    shutil.copytree(STUDY, study)
    path = study / "release" / "claims.json"
    claims = json.loads(path.read_text(encoding="utf-8"))
    claims["claims"][1]["estimates"][0][field] = value
    path.write_text(json.dumps(claims), encoding="utf-8")
    assert verify.check_digests(study) == ["changed: claims.json"]
    assert verify.check_estimates(study)[1]


def test_readme_numbers_match_the_files():
    text = (STUDY / "README.md").read_text(encoding="utf-8")
    table = verify.completion(STUDY)
    for arm, name in verify.ARMS.items():
        cells = [f"{a}/{n}" for model in table.values() for a, n in (model[arm]["valid"], model[arm]["stale"])]
        assert f"| {name} | " + " | ".join(cells) + " |" in text
    shares = [verify.break_even(table[m], "generic_check_own_note", "generic_check")
              for m in ("Claude Haiku", "Gemma 4 12B", "Qwen3.5 9B")]
    got = re.search(r"about (\d+)% stale notes for Claude Haiku, (\d+)% for Gemma 4 12B and (\d+)% for\s+Qwen3.5 9B", text)
    assert [round(100 * s) for s in shares] == [int(g) for g in got.groups()]
    for claim in json.loads((STUDY / "release" / "claims.json").read_text(encoding="utf-8"))["claims"]:
        for item in claim.get("estimates", []):
            low, high = item["ci95_pp"]
            shown = f"{item['estimate_pp']:+.1f} [{low:+.1f}, {high:+.1f}]".replace("-", "−")
            assert shown + (f" {item['label']}" if item["valid"] else " †") in text, shown
