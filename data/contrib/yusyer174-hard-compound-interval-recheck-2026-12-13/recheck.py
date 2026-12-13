#!/usr/bin/env python3
"""Independent CPU re-check of HARD-V1 and COMPOUND-V1B published paired contrasts."""
from __future__ import annotations
import csv, hashlib, json, re, subprocess, sys
from pathlib import Path

PACKAGES = {
    "hard-v1": "autolab-alfworld-api-haiku-hard-v1",
    "compound-v1b": "autolab-textcraft-api-haiku-compound-v1b",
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

def check_package(repo, key, folder_name):
    folder = repo / "data" / "lab" / folder_name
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
    expected_readme_rows = {"hard-v1": 7, "compound-v1b": 5}[key]
    if len(readme_checks) != expected_readme_rows:
        raise AssertionError(
            f"{key}: expected {expected_readme_rows} README contrasts, found {len(readme_checks)}"
        )
    if not all(item["matches"] for item in readme_checks):
        raise AssertionError(f"{key}: a README contrast did not reproduce")

    primary = result["primary"]
    registered = []
    for arm in sorted(primary):
        item = contrast(arm, "placebo", rows, seed, cycle, z)
        declared = primary[arm]
        item["registered_result_matches"] = (
            item["n"] == declared["n"] and item["gains"] == declared["gains"]
            and item["losses"] == declared["losses"]
            and round(item["difference"], 6) == round(float(declared["diff"]), 6)
            and [round(x, 6) for x in item["ci95_family_adjusted"]] == [round(float(x), 6) for x in declared["ci"]]
        )
        registered.append(item)
    if not all(item["registered_result_matches"] for item in registered):
        raise AssertionError(f"{key}: primary contrast did not match result object")

    return {
        "package": key, "cycle": cycle, "seed": seed, "n_units": len(units),
        "family_size": int(protocol["family_size"]), "family_adjusted_z": z,
        "arm_solve_rates": rates, "published_file_digests": digest_checks,
        "provenance_verifier": verifier.stdout.strip(), "provenance_objects": len(objects),
        "readme_contrasts_reproduced": len(readme_checks),
        "readme_contrasts_total": expected_readme_rows, "readme_checks": readme_checks,
        "registered_primary_contrasts": registered,
        "unit_to_target_map_in_published_manifest": any("target" in x["path"].lower() and "map" in x["path"].lower() for x in manifest["published"]),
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
    results = [check_package(repo, key, folder) for key, folder in PACKAGES.items()]
    packages = []
    for result, folder_name in zip(results, PACKAGES.values()):
        readme_contrasts = [
            _output_contrast(check["actual"]) for check in result["readme_checks"]
        ]
        primary_contrasts = []
        for item in result["registered_primary_contrasts"]:
            formatted = _output_contrast(item)
            formatted["registered_result_matches"] = item["registered_result_matches"]
            primary_contrasts.append(formatted)

        textcraft_primary = next(
            item for item in primary_contrasts
            if item["a"] == "experience_memory" and item["b"] == "placebo"
        ) if result["package"] == "compound-v1b" else None
        textcraft_interval = None
        if textcraft_primary is not None:
            textcraft_interval = {
                "contrast": "experience_memory − placebo",
                "difference": textcraft_primary["difference"],
                "ci": textcraft_primary["ci"],
                "n": textcraft_primary["n"],
                "gains": textcraft_primary["gains"],
                "losses": textcraft_primary["losses"],
            }

        packages.append({
            "package": result["package"],
            "folder": f"data/lab/{folder_name}",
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
            "readme_comparisons": readme_contrasts,
            "registered_primary_contrasts": primary_contrasts,
            "textcraft_unit_level_primary_interval": textcraft_interval,
            "target_clustered_interval": None if result["package"] == "compound-v1b" else None,
            "target_clustered_interval_reason": (
                "No unit-to-target mapping is included among the published package files; "
                "no target-cluster assignments or interval are inferred."
                if result["package"] == "compound-v1b" else None
            ),
            "unit_to_target_map_in_published_manifest": result[
                "unit_to_target_map_in_published_manifest"
            ],
            "published_file_digests": [
                {
                    "path": f"data/lab/{folder_name}/{item['path']}",
                    "sha256": item["sha256"],
                    "ok": item["ok"],
                }
                for item in result["published_file_digests"]
            ],
            "provenance_verifier_passed": True,
            "provenance_objects": result["provenance_objects"],
        })
    textcraft_cluster_note = (
        "The public COMPOUND-V1B package includes unit-level per_unit.csv but no unit-to-target mapping "
        "among the published artifacts. A target-clustered interval cannot be reconstructed without "
        "knowing which unit rows share a target/target cluster; no cluster labels are inferred."
    )
    counts = [package["readme_contrasts_total"] for package in packages]
    return {
        "method": "paired Wald interval using each package's exported family-adjusted z; first protocol seed and audited cycle only",
        "summary": {
            "hard_v1_readme_contrasts_reproduced": f"{counts[0]}/{counts[0]}",
            "compound_v1b_readme_contrasts_reproduced": f"{counts[1]}/{counts[1]}",
            "total": f"{sum(counts)}/{sum(counts)}",
        },
        "packages": packages,
        "textcraft_cluster_note": textcraft_cluster_note,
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
