import hashlib
import json
from pathlib import Path

cert_path = Path("tools/experience_memory/PARITY_CERT.json")
cert = json.loads(cert_path.read_text())
record_path = Path("data/lab/autolab-alfworld-ladder-r4-v5b/knowledge.jsonl")
record, = (r for line in record_path.read_text().splitlines()
           if line.strip() and (r := json.loads(line))["kind"] == "program"
           and r["payload"]["id"] == cert["program"])
envelope = record["payload"]
domain = envelope["domain_params"]
public = Path("tools/alfworld_ladder/v5b")
instrument = {"instrument/" + p.replace(chr(92), "/").rsplit("/", 1)[-1]: sha
              for p, sha in envelope["instrument"]["sha256"].items()}
print("program record:", record["id"], record_path)
print("SHA-256 columns: file | actual | certificate | published record | result")
def compare(path, cert_sha, published=None):
    actual = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else "MISSING"
    ok = actual == cert_sha and (published is None or actual == published)
    print(f"{path} | {actual} | {cert_sha} | {published or 'not separately pinned'} | {'MATCH' if ok else 'MISMATCH'}")
    return ok

pins = cert["instrument"]
assert sorted(instrument.values()) == pins["pins"]
assert set(instrument) == set(pins["files"])
runner = domain["runner"]["pins"]
record_pins = {}
for p, digest in runner.items():
    base = p.replace(chr(92), "/").rsplit("/", 1)[-1]
    for candidate in pins["runner_pins"]:
        if candidate.rsplit("/", 1)[-1] == base:
            assert candidate not in record_pins
            record_pins[candidate] = digest
assert {"src/agent.py", "data/bank.jsonl", "data/families.json", "data/units.json"} <= record_pins.keys()
assert domain["units_sha256"] == record_pins["data/units.json"] == pins["units_sha256"]
assert domain["families_sha256"] == record_pins["data/families.json"]
ok = [compare(public / p, sha, instrument[p]) for p, sha in sorted(pins["files"].items())]
ok += [compare(public / p, sha, record_pins.get(p)) for p, sha in sorted(pins["runner_pins"].items())]
ok.append(compare(Path(cert["test"]["log"]), cert["test"]["log_sha256"]))
ok.append(compare(Path("tools/experience_memory/parity/check_v5b_parity.py"), cert["test"]["parity_script_sha256"]))
print(f"{sum(ok)}/{len(ok)} matched")
raise SystemExit(0 if all(ok) else 1)
