"""Synthetic CPU-only coverage for the #297 -> Rung 0 converter."""

import copy
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest

from tools.alfworld_cpu.convert_rung0_flips import convert, stable_json_bytes
from tools.alfworld_cpu.rung0_flips import classify

ROOT = Path(__file__).resolve().parents[1]
FIXTURE = ROOT / "tests/fixtures/rung0-comparator"
SCRIPT = ROOT / "tools/alfworld_cpu/convert_rung0_flips.py"


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=True, indent=2) + "\n", encoding="utf-8")


class ComparatorConversionTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name) / "fixture"
        shutil.copytree(FIXTURE, self.folder)
        self.sidecar_path = self.folder / "sidecar.json"
        self.sidecar = json.loads(self.sidecar_path.read_text(encoding="utf-8"))

    def tearDown(self):
        self.temp.cleanup()

    def save_sidecar(self):
        write_json(self.sidecar_path, self.sidecar)

    def report(self, report_id):
        return next(item for item in self.sidecar["reports"] if item["id"] == report_id)

    def refresh_file_hash(self, report_id, kind):
        item = self.report(report_id)
        path = self.folder / item[kind]
        item["sha256"][kind] = digest(path.read_bytes())

    def refresh_summary(self, report_id, mutate):
        item = self.report(report_id)
        path = self.folder / item["summary"]
        summary = json.loads(path.read_text(encoding="utf-8"))
        mutate(summary)
        write_json(path, summary)
        self.refresh_file_hash(report_id, "summary")

    def test_synthetic_golden_annotation_and_provenance_are_byte_stable(self):
        annotation, provenance = convert(self.sidecar_path)
        # Feed the exact converted object into the already-accepted contract parser.
        self.assertEqual(classify(annotation)["schema"], "aamr.rung0-flips.v1")
        expected_annotation = (FIXTURE / "expected-annotations.json").read_bytes()
        expected_provenance = (FIXTURE / "expected-provenance.json").read_bytes()
        self.assertEqual(stable_json_bytes(annotation), expected_annotation)
        self.assertEqual(stable_json_bytes(provenance), expected_provenance)
        self.assertEqual(stable_json_bytes(convert(self.sidecar_path)[0]), expected_annotation)

    def test_reordering_sidecar_reports_and_repeats_does_not_change_bytes(self):
        expected, expected_provenance = convert(self.sidecar_path)
        self.sidecar["reports"].reverse()
        self.sidecar["repeats"].reverse()
        self.save_sidecar()
        actual, provenance = convert(self.sidecar_path)
        self.assertEqual(stable_json_bytes(actual), stable_json_bytes(expected))
        self.assertEqual(stable_json_bytes(provenance), stable_json_bytes(expected_provenance))

    def test_cli_writes_both_utf8_artifacts(self):
        annotation_path = self.folder / "converted.json"
        provenance_path = self.folder / "converted.provenance.json"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.sidecar_path),
             "--output", str(annotation_path), "--provenance-output", str(provenance_path)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(annotation_path.read_bytes(), (FIXTURE / "expected-annotations.json").read_bytes())
        self.assertEqual(provenance_path.read_bytes(), (FIXTURE / "expected-provenance.json").read_bytes())

    def test_rung0_arm_can_be_the_comparator_candidate_only_when_declared(self):
        self.sidecar["configuration"], self.sidecar["candidate_configuration"] = (
            self.sidecar["candidate_configuration"], self.sidecar["configuration"]
        )
        self.sidecar["rung0_arm"] = "candidate"
        for repeat in self.sidecar["repeats"]:
            source_report = self.report(repeat["source"]["report_id"])
            repeat["id"] = source_report["runs"][repeat["source"]["slot"]]["candidate_run_id"]
        self.save_sidecar()
        annotation, _ = convert(self.sidecar_path)
        self.assertEqual(annotation["comparison"]["outcomes"]["game-01"], [1, 0])
        self.assertEqual(annotation["comparison"]["baseline_run_id"], "candidate-run-10")
        self.assertEqual(annotation["comparison"]["candidate_run_id"], "ref-run-10")

    def test_comparator_source_is_pinned_to_exact_commit_and_blob(self):
        self.sidecar["comparator"]["blob_sha"] = "0" * 40
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "Unknown comparator source"):
            convert(self.sidecar_path)

    def test_csv_digest_mismatch_is_rejected(self):
        path = self.folder / self.report("pair-a")["csv"]
        path.write_bytes(path.read_bytes() + b"\n")
        with self.assertRaisesRegex(ValueError, "CSV SHA-256 mismatch"):
            convert(self.sidecar_path)

    def test_summary_digest_mismatch_is_rejected(self):
        self.report("pair-a")["sha256"]["summary"] = "f" * 64
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "summary SHA-256 mismatch"):
            convert(self.sidecar_path)

    def test_missing_unit_is_not_silently_filled_with_zero(self):
        report = self.report("pair-a")
        path = self.folder / report["csv"]
        lines = path.read_text(encoding="utf-8").splitlines()
        path.write_text("\n".join(lines[:-1]) + "\n", encoding="utf-8")
        self.refresh_file_hash("pair-a", "csv")
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "complete manifest"):
            convert(self.sidecar_path)

    def test_blank_outcome_is_not_coerced_to_zero(self):
        report = self.report("pair-a")
        path = self.folder / report["csv"]
        raw = path.read_bytes().replace(b"game-01,0,1,gain", b"game-01,,1,gain")
        path.write_bytes(raw)
        self.refresh_file_hash("pair-a", "csv")
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "literal 0 or 1"):
            convert(self.sidecar_path)

    def test_repeat_flags_must_match_the_actual_outcomes(self):
        report = self.report("pair-a")
        path = self.folder / report["csv"]
        raw = path.read_bytes().replace(b"game-01,0,1,gain,1,1,1,0,1",
                                        b"game-01,0,1,gain,1,1,0,0,1")
        path.write_bytes(raw)
        self.refresh_file_hash("pair-a", "csv")
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "disagreement flags disagree"):
            convert(self.sidecar_path)

    def test_summary_counts_must_match_rows(self):
        self.refresh_summary("pair-a", lambda summary: summary["counts"].update(gain=2))
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "summary counts disagree"):
            convert(self.sidecar_path)

    def test_unverified_manifest_is_rejected(self):
        self.refresh_summary("pair-a", lambda summary: summary.update(cohort_verified=False))
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "verified the explicit cohort manifest"):
            convert(self.sidecar_path)

    def test_candidate_config_must_not_alias_baseline_config(self):
        self.sidecar["candidate_configuration"] = copy.deepcopy(self.sidecar["configuration"])
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "Candidate configuration equals"):
            convert(self.sidecar_path)

    def test_run_ids_must_match_explicit_report_mapping(self):
        self.report("pair-a")["runs"]["primary"]["baseline_run_id"] = "guessed-run"
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "source does not identify this exact run"):
            convert(self.sidecar_path)

    def test_reports_cannot_mix_cycles(self):
        self.refresh_summary("pair-b", lambda summary: summary.update(cycle=5))
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "same declared cycle"):
            convert(self.sidecar_path)

    def test_repeat_slot_must_exist_when_declared(self):
        self.report("pair-a")["runs"]["repeat"] = None
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "repeat run IDs do not match"):
            convert(self.sidecar_path)

    def test_duplicate_reference_run_ids_are_rejected(self):
        self.sidecar["repeats"][2]["id"] = self.sidecar["repeats"][0]["id"]
        self.sidecar["repeats"][2]["source"] = copy.deepcopy(
            self.sidecar["repeats"][0]["source"]
        )
        self.save_sidecar()
        with self.assertRaisesRegex(ValueError, "Duplicate reference run ID"):
            convert(self.sidecar_path)

    def test_cli_rejects_bad_sidecar_with_exit_code_two(self):
        self.sidecar["schema"] = "unknown"
        self.save_sidecar()
        annotation_path = self.folder / "should-not-exist.json"
        provenance_path = self.folder / "should-not-exist.provenance.json"
        result = subprocess.run(
            [sys.executable, str(SCRIPT), str(self.sidecar_path),
             "--output", str(annotation_path), "--provenance-output", str(provenance_path)],
            cwd=ROOT, capture_output=True, text=True, encoding="utf-8", timeout=30,
        )
        self.assertEqual(result.returncode, 2)
        self.assertIn("conversion rejected: Unsupported sidecar schema", result.stderr)
        self.assertFalse(annotation_path.exists())
        self.assertFalse(provenance_path.exists())


if __name__ == "__main__":
    unittest.main()
