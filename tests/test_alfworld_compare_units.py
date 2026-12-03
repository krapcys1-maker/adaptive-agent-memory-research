"""CPU-only checks for the per-unit comparison helper (#169)."""
import csv
import hashlib
from collections import Counter
import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/alfworld_cpu/compare_units.py"
spec = importlib.util.spec_from_file_location("compare_units", SCRIPT)
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


class ComparisonTests(unittest.TestCase):
    def test_four_outcomes(self):
        rows, summary = mod.compare(dict(a=0, b=1, c=1, d=0), dict(a=1, b=0, c=1, d=0))
        self.assertEqual(summary["counts"], dict(gain=1, loss=1, both_solved=1, both_unsolved=1))
        self.assertEqual(summary["net_difference"], 0)
        self.assertIsNone(summary["repeat_counts"])
        self.assertEqual([r["unit"] for r in rows], list("abcd"))

    def test_repeat_disagreement(self):
        rows, s = mod.compare(dict(a=0, b=1, c=0), dict(a=1, b=0, c=1),
                              dict(a=0, b=0, c=0), dict(a=1, b=0, c=0))
        self.assertEqual(s["repeat_counts"], dict(baseline_seed_flip=1, candidate_seed_flip=1,
            any_seed_flip=2, gain_with_seed_flip=1, loss_with_seed_flip=1,
            gain_both_seeds=1, loss_both_seeds=0))
        self.assertEqual([r["any_seed_disagrees"] for r in rows], [0, 1, 1])

    def test_missing_pairs(self):
        for args in [(dict(a=0), dict(b=1)), ({}, {}),
                     (dict(a=0), dict(a=1), dict(a=0), dict(b=1)),
                     (dict(a=0), dict(a=1), dict(a=0), None)]:
            with self.assertRaises(ValueError):
                mod.compare(*args)

    def test_binary(self):
        with self.assertRaises(ValueError):
            mod.compare(dict(a=2), dict(a=1))
        with self.assertRaises(ValueError):
            mod.compare(dict(a=0), dict(a=1), dict(a=0), dict(a=2))

    def test_csv_filters_and_duplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "table.csv"
            p.write_text('unit,arm,seed,solved,cycle\n"a,1",x,0,0,1\n"a,1",y,0,1,1\n"a,1",x,1,1,1\n"a,1",x,0,1,2\n')
            self.assertEqual(mod.read_arms(p, ["x", "y"], 0, 1), {"x": {"a,1": 0}, "y": {"a,1": 1}})
            with self.assertRaises(ValueError):
                mod.read_arms(p, ["x", "y"], 0)
            with self.assertRaises(ValueError):
                mod.read_arms(p, ["x", "missing"], 0, 1)

    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "bad.csv"
            for s in ["unit,arm,seed\na,x,0\n", "unit,arm,seed,solved\na,x,0,yes\n",
                      "unit,arm,seed,solved\na,x,0\n", "unit,arm,seed,solved\n,x,0,1\n",
                      "unit,arm,seed,solved,solved\na,x,0,0,0\n",
                      "unit,arm,seed,solved,error\na,x,0,0,1\nb,y,0,1,0\n"]:
                p.write_text(s)
                with self.assertRaises(ValueError):
                    mod.read_arms(p, ["x", "y"], 0)

    def test_disjoint_cycles_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "table.csv"
            p.write_text("unit,arm,seed,solved,cycle\na,x,0,0,1\na,y,0,1,1\nb,x,0,1,2\nb,y,0,0,2\n")
            with self.assertRaisesRegex(ValueError, "Multiple cycles"):
                mod.read_arms(p, ["x", "y"], 0)

    def test_cli_writes_new_path_only(self):
        with tempfile.TemporaryDirectory() as tmp:
            p, out = Path(tmp) / "table.csv", Path(tmp) / "out.csv"
            p.write_text("unit,arm,seed,solved\na,x,0,0\na,y,0,1\n")
            cmd = [sys.executable, str(SCRIPT), str(p), "--baseline", "x", "--candidate", "y", "--output", str(out)]
            r = subprocess.run(cmd, capture_output=True, text=True, check=True)
            self.assertEqual(json.loads(r.stdout)["counts"]["gain"], 1)
            original = out.read_bytes()
            self.assertNotEqual(subprocess.run(cmd, capture_output=True).returncode, 0)
            self.assertEqual(out.read_bytes(), original)
            with out.open(newline="") as source:
                self.assertEqual(list(csv.DictReader(source))[0]["outcome"], "gain")

    def test_published_v6(self):
        source = ROOT / "data/lab/autolab-alfworld-ladder-r4-v6/per_unit.csv"
        repeat = ROOT / "data/lab/side-runs-2026-11/v6-seed1.csv"
        # The repository's * -text attribute preserves Git blob bytes on checkout.
        for path, digest, expected_counts in [
            (source, "44d08d069f9d0fe687fedaaa032793700b805bd4",
             {(arm, "0", "1"): 300 for arm in
              ("none", "placebo", "retrieved_plan", "retrieved_steps", "retrieved_task")}),
            (repeat, "1054a782c9048234ee9fe463fe293e9e37ddc84e",
             {(arm, "1", ""): 300 for arm in ("placebo", "retrieved_task")}),
        ]:
            raw = path.read_bytes()
            git_blob = b"blob " + str(len(raw)).encode("ascii") + b"\0" + raw
            self.assertEqual(hashlib.sha1(git_blob).hexdigest(), digest)
            with path.open(encoding="utf-8-sig", newline="") as stream:
                records = list(csv.DictReader(stream, strict=True))
            self.assertEqual(len(records), sum(expected_counts.values()))
            self.assertEqual(Counter((r["arm"], r["seed"], r.get("cycle", ""))
                                     for r in records), expected_counts)
            keys = {(r["unit"], r["arm"], r["seed"], r.get("cycle", "")) for r in records}
            self.assertEqual(len(keys), len(records))

        a = mod.read_arms(source, ["placebo", "retrieved_task"], 0, 1)
        b = mod.read_arms(repeat, ["placebo", "retrieved_task"], 1)
        rows, s = mod.compare(a["placebo"], a["retrieved_task"], b["placebo"], b["retrieved_task"])
        self.assertEqual(len(rows), 300)
        self.assertEqual(s["counts"], dict(gain=72, loss=33, both_solved=110, both_unsolved=85))
        self.assertEqual(s["net_difference"], 0.13)
        self.assertEqual(s["repeat_counts"], dict(baseline_seed_flip=62, candidate_seed_flip=76,
            any_seed_flip=122, gain_with_seed_flip=36, loss_with_seed_flip=24,
            gain_both_seeds=36, loss_both_seeds=9))


if __name__ == "__main__":
    unittest.main()
