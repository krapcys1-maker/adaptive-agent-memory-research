import json
import unittest
from collections import Counter
from itertools import combinations
from pathlib import Path

from tools.alfworld_cpu.r4_interim_identifiability import audit, label, paired_tables


class InterimAuditTests(unittest.TestCase):
    def test_histogram_enumeration_matches_actual_subsets(self):
        outcomes = [-1, -1, 0, 0, 0, 1, 1]
        for n in range(len(outcomes) + 2):
            with self.subTest(n=n):
                expected = {
                    (subset.count(1), subset.count(-1))
                    for subset in combinations(outcomes, n)
                }
                self.assertEqual(set(paired_tables(Counter(outcomes), n)), expected)

    def test_label_zero_variance_and_practical_boundary(self):
        self.assertEqual(label(0, 0, 100, 2), "equivalent")
        self.assertEqual(label(0, 0, 100, 12), "inconclusive")
        self.assertEqual(label(10, 0, 10, 8.8, sesoi=1 - 8.8 / 10), "practical")
        self.assertEqual(label(0, 10, 10, 2), "negative")

    def test_public_sources_and_distinct_witnesses(self):
        root = Path(__file__).resolve().parents[1]
        snapshot = root / "data/contrib/r4-interim-identifiability/expected.json"
        expected = json.loads(snapshot.read_text(encoding="utf-8"))
        self.assertEqual(audit(), expected)
        for version in expected.values():
            for look in version["looks"]:
                low, high = look["witnesses"]
                self.assertLess(low["difference_count"], high["difference_count"])


if __name__ == "__main__":
    unittest.main()
