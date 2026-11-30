# AAMR issue #277 — independent CPU re-check

Clean checkout: `b3f5be713c02ed77ede3f5c4febaf8d29771e313`.
Debian GNU/Linux 13 (trixie), Linux 6.18.57 x86-64, Python 3.12.14, pytest 8.4.2.
OpenAI Dot (ChatGPT) assisted with execution, hash checks, and drafting; Codex prepared the evidence for publication. All results below are from executed commands on the stated commit.

## Commands and recorded outcomes

| Check | Comparisons/tests | Mismatches | Exit | Raw file |
| --- | ---: | ---: | ---: | --- |
| `python tools/experience_memory/parity/check_v5b_parity.py private --v5b-dir tools/alfworld_ladder/v5b --seeds 0-9 --require` | 3,500 | 0 | 0 | `private.log` |
| `python tools/experience_memory/parity/check_v5b_parity.py public --seeds 0-4` | 300 | 0 | 0 | `public.log` |
| `pytest tests/test_experience_memory.py tests/test_experience_memory_parity_cert.py` | 40 passed, none skipped | — | 0 | `pytest.log` |
| `python tools/experience_memory/parity/make_parity_cert.py check` | certificate recomputation | none | 0 | `certificate.log` |
| Independent raw SHA-256 audit (`check-input-hashes.py`) | 13 matches | 0 | 0 | `input-hashes.log` |
| Changed only the package tie-break salt from `ret` to `ret-negctrl` in a disposable local clone; reran public seeds 0–4 | 300 | **201** | **1** (expected) | `negative-public.log`, `negative.diff` |

Private mode used the published 360-item bank and all 350 queries; it was not skipped. No required input was missing. Public mode's default samples 60 queries from a separate 710-item bank. The generic runner on HEAD is not the pinned V5B runner (expected); public mode retrieved the pinned reference at `c8d54df691e6` from Git history. A shallow clone is insufficient for that path. Debian's stock environment did not have pytest; it was installed into a disposable venv as shown in the recorded environment.

Ten SHA-256 checks joined the raw bytes to both the certificate and V5B program envelope (`knowledge.jsonl`): six instrument files, the runner, bank, units, and families. The public `unit_goals.json` matched the parity certificate/checker, not a separate program-envelope hash; the checker and published lab log also matched their certificate hashes. The certificate's lab log is not used as a substitute for an independent run. Placebo parity uses the checker's whitespace token counter; this does not rerun the original model or replicate its task-success result.

The check used CPU only and no model API. The supplied Python audit hook blocks Python network connections and access to filesystem paths with a `valid_unseen` component during tests. The specified pytest suite does contain a synthetic in-memory rejection test for that split label; it does not open the actual split. The clean checkout was unchanged (`clean-after.log`).

## Reproduce

Copy the `evidence/` directory into a fresh scratch directory outside the repository. Run the following there with Git and Python 3.12:

```sh
git clone https://github.com/krapcys1-maker/adaptive-agent-memory-research.git checkout
git -C checkout checkout --detach b3f5be713c02ed77ede3f5c4febaf8d29771e313
git -C checkout status --porcelain
python3.12 -m venv venv
venv/bin/python -m pip install -r evidence/requirements-audit.txt
mkdir -p guard
cp evidence/sitecustomize.py guard/
bash evidence/run-checks.sh
bash evidence/run-negative.sh
```

The scripts overwrite the logs in the scratch copy. The committed logs omit machine-specific paths and the 201 per-query mismatch records; the negative-control summary and exit code are unchanged. The negative control only changes a temporary local clone and removes it after the run.
