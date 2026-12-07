"""Verify the nested witnesses against pinned public Git objects."""
import copy
import json
import unittest

import pytest

from tools.alfworld_cpu.r4_nested_witnesses import FIXTURE, audit, verify


class NestedWitnessTests(unittest.TestCase):
    @pytest.mark.requires_git_history
    def test_pinned_sources_and_witness_output(self):
        expected = json.loads(FIXTURE.with_name("nested-expected.json").read_text(encoding="utf-8"))
        self.assertEqual(audit(), expected)

    def test_invalid_capacity_and_label_fail(self):
        c = json.loads(FIXTURE.read_text(encoding="utf-8"))["v6"]
        invalid = copy.deepcopy(c)
        invalid["A"][0][0] = 100
        with self.assertRaises(ValueError):
            verify(invalid)
        invalid = copy.deepcopy(c)
        invalid["looks"][0][2][0] = "practical"
        with self.assertRaises(ValueError):
            verify(invalid)

    def test_non_nested_stage_fails(self):
        c = json.loads(FIXTURE.read_text(encoding="utf-8"))["v6"]
        c["A"][1][0] = 5
        c["A"][1][7] += 2
        with self.assertRaisesRegex(ValueError, "Non-nested"):
            verify(c)
