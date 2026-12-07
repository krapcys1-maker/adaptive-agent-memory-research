"""CPU-only tests for the proposed Rung 0 input and interpretation contract."""

import copy
import json
from pathlib import Path
import random
import unittest

from tools.alfworld_cpu.rung0_flips import classify, unique_keys

FIXTURES = Path(__file__).resolve().parents[1] / "data/contrib/rung0-flip-contract"


class Rung0FlipsTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads((FIXTURES / "fixture.json").read_text(encoding="utf-8"))

    def results(self):
        return {r["unit"]: r for r in classify(self.data)["rows"]}

    def test_reference_output_and_direction(self):
        expected = json.loads((FIXTURES / "expected.json").read_text())
        self.assertEqual(classify(self.data), expected)
        rows = self.results()
        self.assertEqual(rows["mixed"]["outcome"], "gain")
        self.assertEqual(rows["retried"]["outcome"], "loss")
        self.assertEqual(rows["unchanged"]["outcome"], "both_solved")
        self.assertEqual(rows["unchanged"]["interpretation"], "no_flip")
        self.assertFalse(expected["calibrated"])

    def test_unanimous_does_not_exclude_noise(self):
        row = self.results()["agreement"]
        self.assertFalse(row["observed_disagreement"])
        self.assertEqual(row["interpretation"], "interpretation_unestablished")

    def test_only_complete_reference_supports_compatibility(self):
        self.data["attempts"] = [r for r in self.data["attempts"]
                                 if (r["unit"], r["repeat_id"]) != ("mixed", "r2")]
        row = self.results()["mixed"]
        self.assertTrue(row["observed_disagreement"])
        self.assertEqual(row["completed_repeats"], 2)
        self.assertEqual(row["interpretation"], "insufficient_evidence")

    def test_absence_from_all_arms_is_preserved(self):
        rows = self.results()
        self.assertEqual(rows["missing"]["completed_repeats"], 0)
        self.assertIsNone(rows["missing"]["observed_disagreement"])
        self.assertIsNone(rows["comparison-missing"]["outcome"])
        self.assertEqual(rows["comparison-missing"]["limitations"], ["comparison_missing"])

    def test_retry_after_infrastructure_error_counts_once(self):
        self.assertEqual(self.results()["retried"]["completed_repeats"], 3)
        row = next(r for r in self.data["attempts"] if r["unit"] == "retried")
        row.update(status="completed", solved=0)
        with self.assertRaisesRegex(ValueError, "Retries require"):
            classify(self.data)

    def test_gap_in_retry_sequence_is_rejected(self):
        row = next(r for r in self.data["attempts"] if r["attempt"] == 2)
        row["attempt"] = 3
        with self.assertRaisesRegex(ValueError, "Noncontiguous"):
            classify(self.data)

    def test_duplicate_attempt_is_rejected(self):
        self.data["attempts"].append(copy.deepcopy(self.data["attempts"][0]))
        with self.assertRaisesRegex(ValueError, "Duplicate attempt"):
            classify(self.data)

    def test_duplicate_and_unknown_unit_are_rejected(self):
        self.data["cohort"]["units"].append("mixed")
        with self.assertRaisesRegex(ValueError, "Duplicate unit"):
            classify(self.data)
        self.data["cohort"]["units"].pop()
        self.data["attempts"][0]["unit"] = "alien"
        with self.assertRaisesRegex(ValueError, "outside"):
            classify(self.data)

    def test_mismatched_cohort_and_config_rejected(self):
        for target, key, new in (("comparison", "cohort_id", "another"),
                                 ("comparison", "baseline_config_sha256", "9" * 64)):
            data = copy.deepcopy(self.data)
            data[target][key] = new
            with self.assertRaisesRegex(ValueError, "differs"):
                classify(data)
        self.data["repeats"][0]["config_sha256"] = "8" * 64
        with self.assertRaisesRegex(ValueError, "Repeat configuration"):
            classify(self.data)

    def test_documented_independence_is_required(self):
        self.data["independence_documented"] = False
        row = self.results()["mixed"]
        self.assertTrue(row["observed_disagreement"])
        self.assertEqual(row["limitations"], ["independence_unestablished"])
        self.data["independence_documented"] = True
        self.data["repeats"][1]["execution_block"] = self.data["repeats"][0]["execution_block"]
        self.assertEqual(self.results()["mixed"]["interpretation"], "insufficient_evidence")

    def test_record_order_does_not_change_results(self):
        reference = classify(self.data)
        rng = random.Random(12)
        for records in (self.data["attempts"], self.data["repeats"], self.data["cohort"]["units"]):
            rng.shuffle(records)
        self.assertEqual(classify(self.data), reference)

    def test_bool_is_not_an_outcome_and_duplicate_json_keys_fail(self):
        self.data["comparison"]["outcomes"]["mixed"] = [0, True]
        with self.assertRaisesRegex(ValueError, "Invalid comparison outcome"):
            classify(self.data)
        with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
            json.loads('{"seed":5,"seed":6}', object_pairs_hook=unique_keys)

    def test_collection_types_do_not_turn_corruption_into_missingness(self):
        for path, invalid in (("units", {u: False for u in self.data["cohort"]["units"]}),
                              ("attempts", {}), ("attempts", ""),
                              ("repeats", {})):
            with self.subTest(path=path, invalid=invalid):
                data = copy.deepcopy(self.data)
                if path == "units":
                    data["cohort"][path] = invalid
                else:
                    data[path] = invalid
                with self.assertRaisesRegex(ValueError, "Expected.*list"):
                    classify(data)

    def test_noncompleted_attempt_requires_an_auditable_reason(self):
        row = next(r for r in self.data["attempts"]
                   if r["status"] == "infrastructure_error")
        row.pop("reason", None)
        with self.assertRaisesRegex(ValueError, "Missing attempt reason"):
            classify(self.data)
        row["reason"] = "  "
        with self.assertRaisesRegex(ValueError, "Missing attempt reason"):
            classify(self.data)

    def test_output_preserves_candidate_pin_and_reference_support(self):
        output = classify(self.data)
        self.assertEqual(output["candidate_config_sha256"],
                         self.data["comparison"]["candidate_config_sha256"])
        rows = {r["unit"]: r for r in output["rows"]}
        self.assertEqual(rows["agreement"]["reference_support"], [1])
        self.assertEqual(rows["mixed"]["reference_support"], [0, 1])
        self.assertEqual(rows["missing"]["reference_support"], [0])

    def test_separate_comparison_baseline_is_counted_in_reference_support(self):
        row = self.results()["mixed"]
        self.assertEqual(row["reference_support"], [0, 1])
        self.assertTrue(row["observed_disagreement"])
        self.assertEqual(row["completed_repeats"], 3)
        self.assertEqual(row["reference_observations"], 4)
        self.assertFalse(row["baseline_run_in_reference_repeats"])

    def test_baseline_outside_three_repeats_is_not_silently_ignored(self):
        self.data["comparison"]["outcomes"]["agreement"] = [0, 1]
        row = self.results()["agreement"]
        self.assertEqual(row["reference_support"], [0, 1])
        self.assertTrue(row["observed_disagreement"])
        self.assertEqual(row["interpretation"],
                         "compatible_with_observed_reference_variation")

    def test_baseline_run_id_bound_to_repeat_rejects_mismatch(self):
        self.data["comparison"]["baseline_run_id"] = "r0"
        self.data["comparison"]["outcomes"]["agreement"] = [0, 1]
        with self.assertRaisesRegex(ValueError, "baseline disagrees"):
            classify(self.data)

    def test_candidate_run_cannot_alias_reference_repeat(self):
        self.data["comparison"]["candidate_run_id"] = "r0"
        with self.assertRaisesRegex(ValueError, "Candidate run overlaps"):
            classify(self.data)

    def test_candidate_configuration_must_differ_from_baseline(self):
        self.data["comparison"]["candidate_config_sha256"] = (
            self.data["comparison"]["baseline_config_sha256"]
        )
        with self.assertRaisesRegex(ValueError, "Candidate configuration equals baseline"):
            classify(self.data)

    def test_baseline_run_bound_to_repeat_is_not_double_counted(self):
        self.data["comparison"]["baseline_run_id"] = "r0"
        # This baseline run is repeat r0 for every unit with a paired baseline.
        # Record the previously absent r0 result for "missing" so its baseline
        # value is consistent with the identified repeat rather than a separate run.
        self.data["attempts"].append({
            "unit": "missing", "repeat_id": "r0", "attempt": 1,
            "status": "completed", "solved": 0
        })
        row = self.results()["agreement"]
        self.assertTrue(row["baseline_run_in_reference_repeats"])
        self.assertEqual(row["reference_observations"], 3)
        self.assertEqual(row["reference_support"], [1])

    def test_both_unsolved_is_a_no_flip(self):
        self.data["comparison"]["outcomes"]["unchanged"] = [0, 0]
        row = self.results()["unchanged"]
        self.assertEqual(row["outcome"], "both_unsolved")
        self.assertEqual(row["interpretation"], "no_flip")

    def test_missing_attempt_is_not_a_completed_observation(self):
        self.data["attempts"].append({
            "unit": "missing", "repeat_id": "r0", "attempt": 1,
            "status": "missing", "solved": None, "reason": "Synthetic missing record"
        })
        row = self.results()["missing"]
        self.assertEqual(row["completed_repeats"], 0)
        self.assertEqual(row["reference_support"], [0])

    def test_retry_after_missing_is_rejected(self):
        self.data["attempts"].extend([
            {"unit": "missing", "repeat_id": "r0", "attempt": 1,
             "status": "missing", "solved": None, "reason": "Synthetic missing record"},
            {"unit": "missing", "repeat_id": "r0", "attempt": 2,
             "status": "completed", "solved": 0}
        ])
        with self.assertRaisesRegex(ValueError, "Retries require a previous infrastructure error"):
            classify(self.data)

    def test_blank_independence_reference_is_rejected(self):
        self.data["independence_ref"] = "   "
        with self.assertRaisesRegex(ValueError, "Invalid design reference"):
            classify(self.data)

    def test_duplicate_seeds_are_rejected(self):
        self.data["repeats"][1]["seed"] = self.data["repeats"][0]["seed"]
        with self.assertRaisesRegex(ValueError, "Duplicate seed"):
            classify(self.data)

    def test_cli_invalid_input_exits_two(self):
        import subprocess
        import sys
        import tempfile
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "invalid.json"
            path.write_text('{"schema":"not-a-schema"}', encoding="utf-8")
            script = Path(__file__).resolve().parents[1] / "tools/alfworld_cpu/rung0_flips.py"
            result = subprocess.run(
                [sys.executable, str(script), str(path)],
                capture_output=True, text=True, encoding="utf-8", timeout=30
            )
        self.assertEqual(result.returncode, 2)
        self.assertIn("Unsupported input schema", result.stderr)
