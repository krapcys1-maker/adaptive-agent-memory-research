"""Independent implementation agreement and filesystem boundaries (Refs #169)."""

import csv
import hashlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest.mock import patch

from tools.alfworld_cpu import compare_units as compare

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/alfworld_cpu/compare_units.py"
VERIFY = ROOT / "tools/alfworld_cpu/verify_units.mjs"
V6 = ROOT / "data/lab/autolab-alfworld-ladder-r4-v6"
REPEAT = ROOT / "data/lab/side-runs-2026-11/v6-seed1.csv"
NODE = shutil.which("node")
HEADERS = "unit,arm,seed,solved,cycle,error\n"


def decimal_rows(path):
    with path.open(newline="", encoding="utf-8") as source:
        return [
            {key: value if key in {"unit", "outcome"} else int(value) for key, value in row.items()}
            for row in csv.DictReader(source)
        ]


class IntegrityTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path(self.enterContext(tempfile.TemporaryDirectory()))
        self.source = self.folder / "before.csv"
        self.repeat = self.folder / "after.csv"
        self.manifest = self.folder / "units.json"
        self.destination = self.folder / "result.csv"
        self.source.write_bytes((HEADERS + '"a,1",x,0,0,1,0\n"a,1",y,0,1,1,0\n').encode())
        self.repeat.write_bytes((HEADERS + '"a,1",x,1,1,1,0\n"a,1",y,1,0,1,0\n').encode())
        self.manifest.write_text('["a,1"]', encoding="utf-8")

    def python_cli(self, *extra):
        return subprocess.run(
            [sys.executable, str(SCRIPT), str(self.source), "--repeat-csv", str(self.repeat),
             "--baseline", "x", "--candidate", "y", "--manifest", str(self.manifest),
             "--output", str(self.destination), *map(str, extra)],
            cwd=self.folder, capture_output=True, text=True,
        )

    def js_cli(self, *extra):
        return subprocess.run(
            [NODE, str(VERIFY), str(self.source), str(self.repeat), "--baseline", "x",
             "--candidate", "y", "--manifest", str(self.manifest), *map(str, extra)],
            cwd=self.folder, capture_output=True, text=True,
        )

    @unittest.skipUnless(NODE, "Node.js is required for separate implementation comparison")
    def test_published_rows_agree(self):
        js = json.loads(subprocess.check_output([NODE, VERIFY, "--reference", ROOT], cwd=self.folder))
        run = next(
            row["payload"] for row in map(json.loads, (V6 / "knowledge.jsonl").read_text(
                encoding="utf-8").splitlines()) if row["id"] == "run:ce59d37333f8a5f6"
        )
        primary = compare.read_run(V6 / "per_unit.csv", ["placebo", "retrieved_task"], 0, 1)
        repeat = compare.read_run(REPEAT, primary.arms, 1)
        rows, summary = compare.compare_runs(primary, repeat, expected_units=run["units"])
        self.assertEqual(len(rows), 300)
        self.assertEqual(rows, js["rows"])
        for field in ("n", "counts", "net_difference", "repeat_counts"):
            self.assertEqual(summary[field], js[field])
        self.assertEqual(summary["repeat_cycle_check"], "unverified")
        self.assertEqual(js["sources"]["primary"]["sha256"], primary.sha256)
        self.assertEqual(js["sources"]["repeat"]["sha256"], repeat.sha256)

    @unittest.skipUnless(NODE, "Node.js is required for separate implementation comparison")
    def test_synthetic_valid_and_negative_inputs_agree(self):
        result = self.python_cli()
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual(decimal_rows(self.destination), json.loads(self.js_cli().stdout)["rows"])
        self.destination.unlink()
        source, repeat = self.source.read_bytes(), self.repeat.read_bytes()
        configs = [self.folder / name for name in ("config.json", "repeat.json")]
        for path, model in zip(configs, ["model-a", "model-b"]):
            path.write_text(json.dumps({"model": model}), encoding="utf-8")
        for label, a, b, cohort, flags in [
            ("omitted from all arms", source, repeat, '["a,1","missing"]', ()),
            ("wrong cohort", source, repeat, '["a,2"]', ()),
            ("duplicated cohort", source, repeat, '["a,1","a,1"]', ()),
            ("duplicate row", source + b'"a,1",x,0,0,1,0\n', repeat, '["a,1"]', ()),
            ("mixed cycles", source.replace(b"y,0,1,1,0", b"y,0,1,2,0"), repeat, '["a,1"]', ()),
            ("different cycles", source, repeat.replace(b",1,0\n", b",2,0\n"), '["a,1"]', ()),
            ("same seed", source, repeat, '["a,1"]', ("--repeat-seed", "0")),
            ("mismatched settings", source, repeat, '["a,1"]',
             ("--config", configs[0], "--repeat-config", configs[1])),
            ("malformed CSV", source + b"bad,row\n", repeat, '["a,1"]', ()),
            ("episode error", source.replace(b",1,0\n", b",1,1\n"), repeat, '["a,1"]', ()),
        ]:
            with self.subTest(case=label):
                self.source.write_bytes(a)
                self.repeat.write_bytes(b)
                self.manifest.write_text(cohort, encoding="utf-8")
                self.assertEqual(self.python_cli(*flags).returncode, 2)
                self.assertEqual(self.js_cli(*flags).returncode, 2)
                self.assertFalse(self.destination.exists())

    @unittest.skipUnless(NODE, "Node.js is required for separate implementation comparison")
    def test_configuration_duplicate_keys_rejected_in_both_clis(self):
        config, repeat_config = self.folder / "config.json", self.folder / "repeat.json"
        flags = ("--config", config, "--repeat-config", repeat_config)
        for malformed, valid in [
            ('{"model":"first","model":"second"}', '{"model":"second"}'),
            ('{"nested":[{"model":"first","model":"second"}]}', '{"nested":[{"model":"second"}]}'),
            (r'{"model":"first","m\u006fdel":"second"}', '{"model":"second"}'),
        ]:
            with self.subTest(configuration=malformed):
                config.write_text(malformed, encoding="utf-8")
                repeat_config.write_text(valid, encoding="utf-8")
                self.assertEqual(self.python_cli(*flags).returncode, 2)
                self.assertEqual(self.js_cli(*flags).returncode, 2)
                self.assertFalse(self.destination.exists())
        # Repeated keys in separate objects are allowed, as is punctuation in strings.
        valid = r'{"nested":[{"model":"a: {\"b\"}"},{"model":"c"}]}'
        config.write_text(valid, encoding="utf-8")
        repeat_config.write_text(valid, encoding="utf-8")
        result = self.python_cli(*flags)
        self.assertEqual(result.returncode, 0, result.stderr)
        js = self.js_cli(*flags)
        self.assertEqual(js.returncode, 0, js.stderr)
        self.assertEqual(decimal_rows(self.destination), json.loads(js.stdout)["rows"])

    def test_snapshot_identity_matches_parsed_bytes_after_replacement(self):
        original = self.source.read_bytes()
        parse = compare._parse_arms

        def replace_then_parse(snapshot, *args):
            self.source.write_bytes(original.replace(b"x,0,0", b"x,0,1"))
            return parse(snapshot, *args)

        with patch.object(compare, "_parse_arms", side_effect=replace_then_parse):
            primary = compare.read_run(self.source, ["x", "y"], 0)
        self.assertEqual(primary.sha256, hashlib.sha256(original).hexdigest())
        self.assertEqual(primary.outcomes["x"]["a,1"], 0)
        self.assertNotEqual(hashlib.sha256(self.source.read_bytes()).hexdigest(), primary.sha256)

    def test_snapshot_rejects_change_during_read(self):
        original_fstat = os.fstat
        calls = 0

        def append_after_initial_stat(fd):
            nonlocal calls
            info = original_fstat(fd)
            if calls == 0:
                with self.source.open("ab") as stream:
                    stream.write(b"\n")
            calls += 1
            return info

        with patch.object(compare.os, "fstat", side_effect=append_after_initial_stat):
            with self.assertRaisesRegex(ValueError, "changed"):
                compare.read_snapshot(self.source)

    def test_write_and_publish_failures_leave_no_incomplete_destination(self):
        initial = set(self.folder.iterdir())
        with self.assertRaisesRegex(OSError, "write failed"):
            with compare.new_output(self.destination) as stream:
                stream.write("partial")
                raise OSError("write failed")
        self.assertEqual(set(self.folder.iterdir()), initial)
        with patch.object(compare.os, "link", side_effect=OSError("unsupported")):
            with self.assertRaisesRegex(OSError, "unsupported"):
                with compare.new_output(self.destination) as stream:
                    stream.write("complete")
        self.assertEqual(set(self.folder.iterdir()), initial)

    def test_concurrent_destination_is_not_overwritten(self):
        with self.assertRaises(FileExistsError):
            with compare.new_output(self.destination) as stream:
                stream.write("candidate")
                self.destination.write_text("first writer", encoding="utf-8")
        self.assertEqual(self.destination.read_text(encoding="utf-8"), "first writer")
        self.assertEqual(len(list(self.folder.iterdir())), 4)
