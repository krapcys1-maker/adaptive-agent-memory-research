"""The stale-notes study: copied files unchanged, claims equal to their sources, README numbers equal to the files."""
import csv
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


@pytest.mark.parametrize("field, value", [("estimate_pp", 12.5), ("ci95_pp", [-20.4, 4.6]), ("label", "support"),
                                           ("valid", False)])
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


def _claims():
    return {c["id"]: c for c in json.loads((STUDY / "release" / "claims.json").read_text(encoding="utf-8"))["claims"]}


def _prose(path):
    return re.sub(r"\s+", " ", (ROOT / path).read_text(encoding="utf-8"))


def test_a_changed_label_of_the_order_test_is_found(tmp_path):
    study = tmp_path / "study"
    shutil.copytree(STUDY, study)
    path = study / "release" / "claims.json"
    claims = json.loads(path.read_text(encoding="utf-8"))
    order = next(c for c in claims["claims"] if c["id"] == "C5")["estimates"]
    order[1].update(label="support", valid=True)
    path.write_text(json.dumps(claims), encoding="utf-8")
    assert len(verify.check_estimates(study)[1]) >= 1


def test_counts_and_shares_in_the_text_match():
    gemma, qwen, haiku = _claims()["C6"]["counts"]
    page, problems = _prose("data/lab/stale-notes-v1/README.md"), _prose("docs/research-map/OPEN_PROBLEMS.md")
    key = "then_built_the_route_that_needs_it"
    assert f"4 12B in {gemma[key]} of {gemma['episodes']} stale tasks" in page
    assert f"Qwen3.5 9B did so in {qwen[key]} of {qwen['episodes']}" in page
    assert f"({haiku['built_the_route_after_finding_its_item_empty']} of {haiku['episodes']})" in page
    table = verify.completion(STUDY)
    share = {m: round(100 * verify.break_even(a, "generic_check_own_note", "generic_check")) for m, a in table.items()}
    assert (f"about {share['Claude Haiku']}% stale notes for Claude Haiku, {share['Gemma 4 12B']}% for Gemma 4 12B "
            f"and {share['Qwen3.5 9B']}% for Qwen3.5 9B") in problems


def test_registry_and_corpus_numbers_match_the_claims():
    def est(claim, model, experiment=None):
        return next(e for e in _claims()[claim]["estimates"]
                    if e["model"] == model and (experiment is None or e["experiment"].endswith(experiment)))

    with (ROOT / "data" / "lab" / "experiment-registry.csv").open(encoding="utf-8-sig", newline="") as handle:
        rows = {r["experiment_id"]: r["result"] for r in csv.DictReader(handle)}
    for item in (est("C2", "Gemma 4 12B", "BUDGET"), est("C2", "Qwen3.5 9B", "BUDGET"),
                 est("C1", "Gemma 4 12B"), est("C1", "Qwen3.5 9B"), est("C2", "Gemma 4 12B", "CONFIRM-LOCAL"),
                 est("C2", "Claude Haiku"), est("C1", "Claude Haiku"),
                 est("C5", "Gemma 4 12B"), est("C5", "Qwen3.5 9B")):
        low, high = item["ci95_pp"]
        assert f"{item['estimate_pp']} [{low},{high}]" in rows[item["experiment"]], item
    for item in (est("C4", "Gemma 4 12B"), est("C4", "Qwen3.5 9B")):
        assert f"{item['estimate_pp']:+}" in rows[item["experiment"]]
    entry = next(x for x in json.loads((ROOT / "docs" / "research-map" / "corpus.json").read_text(encoding="utf-8"))
                 if x["key"] == "stale-notes-2026")["claim"]
    low, high = est("C1", "Qwen3.5 9B"), est("C1", "Claude Haiku")
    assert f"by {low['estimate_pp']} to {high['estimate_pp']} points" in entry
    for item in (est("C2", "Claude Haiku"), est("C2", "Gemma 4 12B", "BUDGET"),
                 est("C2", "Gemma 4 12B", "CONFIRM-LOCAL"), est("C2", "Qwen3.5 9B", "BUDGET")):
        assert f"{item['estimate_pp']:+}" in entry
