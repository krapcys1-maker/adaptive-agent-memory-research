#!/usr/bin/env python3
"""Independent CPU re-check of AAMR RULE-V2 and RT-SWAP published package tables."""
from __future__ import annotations
import csv, hashlib, json, re, subprocess, sys
from pathlib import Path

PACKAGES = {
    "rule-v2": {
        "folder": "autolab-alfworld-api-haiku-rule-v2",
        "requested": [
            ("retrieved_task", "type_rule", "coordinator exploratory; outside lab registered family"),
            ("retrieved_task", "type_rule_bare", "coordinator exploratory; outside lab registered family"),
            ("type_rule_bare", "none", "descriptive"),
            ("retrieved_self", "retrieved_task", "descriptive"),
        ],
    },
    "rt-swap": {
        "folder": "autolab-textcraft-api-haiku-rt-swap-v1",
        "requested": [
            ("retrieved_task", "placebo", "registered primary"),
            ("retrieved_task", "mismatched_target", "exploratory content contrast; outside registered variant-placebo family"),
        ],
    },
}

def find_repo_root():
    for candidate in Path(__file__).resolve().parents:
        if (candidate / "data" / "lab").is_dir() and (candidate / "scripts").is_dir():
            return candidate
    raise RuntimeError("could not locate the repository root")

def sha256(path):
    digest = hashlib.sha256()
    with Path(path).open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()

def load_jsonl(path):
    with Path(path).open(encoding="utf-8") as stream:
        return [json.loads(line) for line in stream if line.strip()]

def contrast(a, b, rows, seed, cycle, z):
    by_arm = {a: {}, b: {}}
    for row in rows:
        if int(row["seed"]) != seed or int(row["cycle"]) != cycle or row["arm"] not in by_arm:
            continue
        unit = row["unit"]
        if unit in by_arm[row["arm"]]:
            raise AssertionError(f"duplicate row for {(cycle, unit, row['arm'], seed)}")
        by_arm[row["arm"]][unit] = int(row["solved"])
    keys = sorted(set(by_arm[a]) & set(by_arm[b]))
    n = len(keys)
    if not n:
        raise AssertionError(f"no paired units for {a} versus {b}")
    gains = sum(by_arm[a][u] == 1 and by_arm[b][u] == 0 for u in keys)
    losses = sum(by_arm[a][u] == 0 and by_arm[b][u] == 1 for u in keys)
    diff = (gains - losses) / n
    variance = max(((gains + losses) / n - diff * diff) / n, 0.0)
    se = variance ** 0.5 if variance > 0 else 1.0 / n
    return {
        "a": a, "b": b, "n": n, "gains": gains, "losses": losses,
        "difference": diff, "discordance": (gains + losses) / n,
        "ci95_family_adjusted": [diff - z * se, diff + z * se],
        "rate_a": sum(by_arm[a][u] for u in keys) / n,
        "rate_b": sum(by_arm[b][u] for u in keys) / n,
    }

def parse_readme_comparisons(readme):
    pattern = re.compile(
        r"^\|\s*(.*?)\s*\|\s*([+-]?\d+\.\d+)\s*\|\s*"
        r"\[\s*([+-]?\d+\.\d+),\s*([+-]?\d+\.\d+)\s*\]\s*\|\s*"
        r"(\d+)\s*/\s*(\d+)\s*\|"
    )
    out = []
    for line in readme.splitlines():
        m = pattern.match(line)
        if not m:
            continue
        label = re.sub(r"\s+\(primary\)$", "", m.group(1).strip())
        if "−" in label:
            a, b = (part.strip() for part in label.split("−", 1))
        else:
            a, b = (part.strip() for part in label.split("-", 1))
        out.append({
            "a": a, "b": b, "label": label,
            "difference": float(m.group(2)),
            "ci": [float(m.group(3)), float(m.group(4))],
            "gains": int(m.group(5)), "losses": int(m.group(6)),
        })
    return out

def check_package(repo, key, spec):
    folder = repo / "data" / "lab" / spec["folder"]
    manifest = json.loads((folder / "PUBLISHED_FILES.json").read_text(encoding="utf-8"))
    digest_checks = []
    for entry in manifest["published"]:
        path = folder / entry["path"]
        actual = sha256(path)
        ok = actual == entry["sha256"] == entry.get("sha256_source", entry["sha256"])
        digest_checks.append({"path": entry["path"], "sha256": actual, "ok": ok})
    if not all(item["ok"] for item in digest_checks):
        raise AssertionError(f"{key}: published file digest mismatch")

    knowledge_path = folder / "knowledge.jsonl"
    objects = load_jsonl(knowledge_path)
    protocol = next(o["payload"] for o in objects if o["kind"] == "protocol")
    result = next(o["payload"] for o in objects if o["kind"] == "result")
    provenance = json.loads((folder / "PROVENANCE.json").read_text(encoding="utf-8"))
    if sha256(knowledge_path) != provenance["knowledge_sha256"] or provenance.get("integrity_problems"):
        raise AssertionError(f"{key}: PROVENANCE.json check failed")
    verifier = subprocess.run(
        [sys.executable, str(folder / "verify_provenance.py"), str(knowledge_path)],
        cwd=folder, capture_output=True, text=True, check=False,
    )
    if verifier.returncode:
        raise AssertionError(f"{key}: verify_provenance.py failed: {verifier.stdout}{verifier.stderr}")

    with (folder / "per_unit.csv").open(newline="", encoding="utf-8") as stream:
        rows = list(csv.DictReader(stream))
    cycles = sorted({int(row["cycle"]) for row in rows})
    if len(cycles) != 1:
        raise AssertionError(f"{key}: expected one audited cycle, got {cycles}")
    cycle, seed, z = cycles[0], int(result["seed"]), float(result["z"])
    arms = sorted({r["arm"] for r in rows if int(r["seed"]) == seed and int(r["cycle"]) == cycle})
    units = sorted({r["unit"] for r in rows if int(r["seed"]) == seed and int(r["cycle"]) == cycle})
    rates = {}
    for arm in arms:
        subset = [r for r in rows if r["arm"] == arm and int(r["seed"]) == seed and int(r["cycle"]) == cycle]
        values = {r["unit"]: int(r["solved"]) for r in subset}
        if len(values) != len(subset) or set(values) != set(units):
            raise AssertionError(f"{key}: duplicate or missing unit rows for {arm}")
        rates[arm] = sum(values.values()) / len(values)
        if round(rates[arm], 6) != round(float(result["success_rate"][arm]), 6):
            raise AssertionError(f"{key}: success rate mismatch for {arm}")

    readme = (folder / "README.md").read_text(encoding="utf-8")
    readme_checks = []
    for declared in parse_readme_comparisons(readme):
        actual = contrast(declared["a"], declared["b"], rows, seed, cycle, z)
        ok = (
            round(actual["difference"], 3) == round(declared["difference"], 3)
            and [round(x, 3) for x in actual["ci95_family_adjusted"]] == [round(x, 3) for x in declared["ci"]]
            and actual["gains"] == declared["gains"]
            and actual["losses"] == declared["losses"]
        )
        readme_checks.append({"label": declared["label"], "actual": actual, "matches": ok})
    expected_readme_rows = {"rule-v2": 7, "rt-swap": 5}[key]
    if len(readme_checks) != expected_readme_rows:
        raise AssertionError(
            f"{key}: expected {expected_readme_rows} README contrasts, found {len(readme_checks)}"
        )
    if not all(item["matches"] for item in readme_checks):
        raise AssertionError(f"{key}: a README contrast did not reproduce")

    requested = []
    for a, b, status in spec["requested"]:
        item = contrast(a, b, rows, seed, cycle, z)
        item["status"] = status
        item["in_readme_table"] = any(x["a"] == a and x["b"] == b for x in parse_readme_comparisons(readme))
        requested.append(item)
    return {
        "package": key, "cycle": cycle, "seed": seed, "n_units": len(units),
        "family_size": int(protocol["family_size"]), "family_adjusted_z": z,
        "arm_solve_rates": rates, "published_file_digests": digest_checks,
        "provenance_verifier": verifier.stdout.strip(), "provenance_objects": len(objects),
        "readme_contrasts_reproduced": len(readme_checks),
        "readme_contrasts_total": expected_readme_rows, "readme_checks": readme_checks,
        "requested_contrasts": requested,
    }

def _round6(value):
    return round(float(value), 6)


def _output_contrast(item):
    return {
        "a": item["a"],
        "b": item["b"],
        "n": item["n"],
        "gains": item["gains"],
        "losses": item["losses"],
        "difference": _round6(item["difference"]),
        "ci": [_round6(value) for value in item["ci95_family_adjusted"]],
    }


def run(repo=None):
    repo = repo or find_repo_root()
    packages = []
    for key, spec in PACKAGES.items():
        result = check_package(repo, key, spec)
        packages.append({
            "package": key,
            "folder": f"data/lab/{spec['folder']}",
            "cycle": result["cycle"],
            "seed": result["seed"],
            "n_units": result["n_units"],
            "family_size": result["family_size"],
            "family_adjusted_z": _round6(result["family_adjusted_z"]),
            "arm_solve_rates": {
                arm: _round6(rate) for arm, rate in sorted(result["arm_solve_rates"].items())
            },
            "readme_contrasts_reproduced": result["readme_contrasts_reproduced"],
            "readme_contrasts_total": result["readme_contrasts_total"],
            "readme_contrasts": [
                _output_contrast(check["actual"]) for check in result["readme_checks"]
            ],
            "requested_contrasts": [
                {
                    "a": item["a"],
                    "b": item["b"],
                    "n": item["n"],
                    "gains": item["gains"],
                    "losses": item["losses"],
                    "difference": _round6(item["difference"]),
                    "ci": [_round6(value) for value in item["ci95_family_adjusted"]],
                    "status": item["status"],
                }
                for item in result["requested_contrasts"]
            ],
            "manifest_digest_validation": (
                f"{len(result['published_file_digests'])}/"
                f"{len(result['published_file_digests'])} published file digests matched"
            ),
            "provenance_objects": result["provenance_objects"],
            "provenance_verifier_passed": True,
        })
    return {
        "method": "paired Wald interval using each package's exported family-adjusted z; first protocol seed and audited cycle only",
        "packages": packages,
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--write",
        action="store_true",
        help="write the reproducible output to output.json beside this script",
    )
    args = parser.parse_args()
    output = run()
    rendered = json.dumps(output, indent=2, sort_keys=True) + "\\n"
    if args.write:
        output_path = Path(__file__).with_name("output.json")
        output_path.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:
        print(f"RECHECK FAILED: {exc}", file=sys.stderr)
        raise SystemExit(1)
