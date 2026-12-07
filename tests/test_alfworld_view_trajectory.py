import json
from pathlib import Path
import subprocess
import sys

import pytest

ROOT = Path(__file__).resolve().parents[1]
SCRIPT = ROOT / "tools/alfworld_cpu/view_trajectory.py"
FIXTURE = ROOT / "tests/fixtures/aamr-viewer/synthetic.json"


def run(path=FIXTURE, *args):
    return subprocess.run([sys.executable, str(SCRIPT), str(path), *args], capture_output=True, text=True, check=False)


def test_fixture():
    result = run()
    assert result.returncode == 0
    assert result.stderr == ""
    assert result.stdout == (
        'Episode 0 (zero-based)\nStep 1: action = "look"\n'
        '  Shown memory: NONE (explicit empty list)\n'
        'Step 2: action = "open cupboard"\n  Shown memory (2 entries):\n'
        '    "Search cupboards"\n    "Open before inspecting contents"\n'
        'Step 4: action = "take mug"\n  Shown memory: UNRECORDED\n'
        'Step 5: action = "inventory"\n  Shown memory: UNRECORDED\nDecisions: 4\n'
    )


def test_select_episode():
    r = run(FIXTURE, "--episode", "1")
    assert r.returncode == 0 and "A second synthetic episode" in r.stdout
    assert "cupboard" not in r.stdout


@pytest.mark.parametrize("index", ["-1", "2", "abc"])
def test_bad_index(index):
    r = run(FIXTURE, "--episode", index)
    assert r.returncode == 2 and r.stdout == ""


@pytest.mark.parametrize("raw", [
    '{}', '[]', '[null]', '[{"steps":{}}]', '[{"steps":[null]}]',
    '[{"steps":[{}]}]', '[{"steps":[{"curr_action":1}]}]',
    '[{"steps":[{"curr_action":""}]}]',
    '[{"steps":[{"curr_action":"look","shown_memory":"x"}]}]',
    '[{"steps":[{"curr_action":"look","shown_memory":[1]}]}]',
    '[{"steps":[],"steps":[]}]', '[{"steps":[],"x":NaN}]', '{',
    '[{"steps":[{"curr_action":"look"},{"curr_action":false}]}]',
])
def test_malformed_no_partial_output(tmp_path, raw):
    file = tmp_path / "bad.json"
    file.write_text(raw, encoding="utf-8")
    r = run(file)
    assert r.returncode == 2 and r.stdout == "" and "Error:" in r.stderr
    assert "Traceback" not in r.stderr


def test_missing_file(tmp_path):
    r = run(tmp_path / "missing.json")
    assert r.returncode == 2 and r.stdout == ""


def test_terminal_control_escaping(tmp_path):
    file = tmp_path / "escaped.json"
    file.write_text(json.dumps([{"steps": [{"curr_action": "look\x1b[2J", "shown_memory": ["a\nforged step\u202e"]}]}]), encoding="utf-8")
    r = run(file)
    assert r.returncode == 0
    assert "\x1b" not in r.stdout and "\u202e" not in r.stdout
    assert r'\u001b' in r.stdout and r'\nforged step\u202e' in r.stdout


def test_no_decisions(tmp_path):
    file = tmp_path / "none.json"
    file.write_text('[{"steps":[{"curr_action":null}]}]', encoding="utf-8")
    r = run(file)
    assert r.returncode == 0 and r.stdout.endswith("Decisions: 0\n")
